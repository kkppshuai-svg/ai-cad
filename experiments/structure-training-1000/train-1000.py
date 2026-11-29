"""Replay the 500-group checkpoint and train 1,000 additional CAD tasks."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
from hashlib import sha256
import importlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from batch1000_tasks import make_task


core = importlib.import_module("run-training")
TRAIN, HOLDOUT = 125, 16
KEYS = ("previousPolicy", "learned", "bestMeasured")
SOURCE_FILES = (
    "train-1000.py", "run-training.py", "batch1000_tasks.py", "extended_mount.py",
    "production_families.py", "flange_spacer.py", "guide_clevis.py", "bracket_collar.py",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def choice(policy, state):
    row = policy["q"].get(state)
    return max(policy["actions"], key=row.get) if row else policy["defaultAction"]


def capture_seed(old_runs):
    first, second = (Path(path).resolve() for path in old_runs)
    starting_file = second / "candidate-policy.json"
    weight = read(starting_file)
    assert weight["trainingGroups"] == 500 and weight["rewardUpdates"] == 1313
    forms = {}
    for family in weight["families"]:
        history = []
        for stage, run in [(200, first), (300, second)]:
            data = read(run / "families" / f"{family}.json")
            if stage == 300:
                assert data["q"] == weight["families"][family]["q"]
            history.append({"batch": stage, "train": [row["task"] for row in data["training"]],
                            "test": [{"state": row["state"], "task": row["task"],
                                      "attempts": {action: {key: result[key] for key in ("passed", "reward")}
                                                   for action, result in row["attempts"].items()}} for row in data["test"]]})
        forms[family] = history
    return {"weight": weight, "sourcePolicySha256": sha256(starting_file.read_bytes()).hexdigest(), "history": forms}


def check_splits(history, train, test):
    all_splits = []
    for batch in history:
        all_splits.extend([batch["train"], [row["task"] for row in batch["test"]]])
    all_splits.extend([train, test])
    counts = sum(map(len, all_splits))
    assert len({core.canonical(task) for split in all_splits for task in split}) == counts


def verify_learning(report, old):
    q = deepcopy(old["q"])
    actions = report["actions"]
    for row in q.values():
        for action in actions:
            row.setdefault(action, 0.0)
    assert len(report["training"]) == TRAIN and len(report["test"]) == HOLDOUT
    assert all(result["checks"]["validBRep"] for sample in report["training"] + report["test"]
               for result in sample["attempts"].values())
    for sample in report["training"]:
        row = q.setdefault(sample["state"], dict.fromkeys(actions, 0.0))
        for action in actions:
            result = sample["attempts"][action]
            assert result["passed"] == all(result["checks"].values())
            row[action] += core.LEARNING_RATE * (result["reward"] - row[action])
    assert q == report["q"]
    for sample in report["test"]:
        assert sample["previousPolicy"] == choice(old, sample["state"])
        assert sample["learned"] == choice(report, sample["state"])
        assert sample["bestMeasured"] == max(actions, key=lambda action: sample["attempts"][action]["reward"])
    assert report["example"]["stepReimportPassed"]


def compare_prior(family, old, report, history):
    by_batch = []
    for batch in history:
        before = after = loss = additional_builds = 0
        gained = []
        for row in batch["test"]:
            first = choice(old, row["state"])
            next_action = choice(report, row["state"])
            known = row["attempts"]
            prior = known[first]["passed"]
            evidence = known.get(next_action)
            if evidence is None:
                evidence, _ = core.assess(family, row["task"], next_action)
                additional_builds += 1
            current = evidence["passed"]
            before += prior
            after += current
            loss += prior and not current
            if current and not prior:
                gained.append({"task": row["task"], "action": next_action, "evidence": evidence})
        by_batch.append({"batch": batch["batch"], "before": before, "after": after,
                         "lost": loss, "additionalBuilds": additional_builds, "gained": gained})
    return by_batch


def write_delivery(out, seed_path, seed, reports, prior):
    groups = sum(len(row["training"]) for row in reports)
    tests = sum(len(row["test"]) for row in reports)
    updates = sum(row["updates"] for row in reports)
    builds = sum(row["heldOutBuilds"] for row in reports)
    assert groups == 1000 and tests == 128
    metrics = {key: {name: sum(row["metrics"][key][name] for row in reports) for name in ("passes", "totalReward")} for key in KEYS}
    batch_metrics = {}
    for batch in (200, 300):
        rows = [row for family in prior.values() for row in family if row["batch"] == batch]
        batch_metrics[str(batch)] = {key: sum(row[key] for row in rows) for key in ("before", "after", "lost", "additionalBuilds")}
    fresh_lost = sum(sample["attempts"][sample["previousPolicy"]]["passed"] and
                     not sample["attempts"][sample["learned"]]["passed"] for row in reports for sample in row["test"])
    mounted = next(row for row in reports if row["id"] == "mount")
    slot_test = [row for row in mounted["test"] if row["task"]["pinCount"] == 4 and row["task"]["travelMm"] > 0]
    slot_summary = {"movingFourPinTasks": len(slot_test),
                    "fourSlotsPassed": sum(row["attempts"]["four_slots"]["passed"] for row in slot_test),
                    "passesAddedByActualCandidate": sum(row["attempts"]["four_slots"]["passed"] and not (
                        row["attempts"]["twin_slots"]["passed"] or row["attempts"]["four_holes"]["passed"]) for row in slot_test)}
    slot_case = next((row for row in slot_test if row["attempts"]["four_slots"]["passed"]), None)
    slot_link = ""
    if slot_case:
        mount_family = importlib.import_module("extended_mount").FAMILIES["mount"]
        example = core.export_example(out, "mount-four-slots", mount_family, slot_case, "four_slots")
        slot_summary["example"] = example
        slot_link = f"[四槽通过示例]({example['file']})"
    policy = {"format": "aicad-multistructure-experiment-v1", "trainingGroups": groups + seed["weight"]["trainingGroups"],
              "rewardUpdates": updates + seed["weight"]["rewardUpdates"], "incrementalTrainingGroups": groups,
              "incrementalRewardUpdates": updates, "learningRate": core.LEARNING_RATE, "orderSeed": core.SEED,
              "sourcePolicySha256": seed["sourcePolicySha256"],
              "families": {row["id"]: {key: row[key] for key in ("label", "actions", "defaultAction", "q")} for row in reports}}
    core.write_json(out / "candidate-policy.json", policy)
    core.write_json(out / "prior-regression.json", prior)
    summary = {"trainingGroups": groups, "cumulativeTrainingGroups": policy["trainingGroups"], "rewardUpdates": updates,
               "cumulativeRewardUpdates": policy["rewardUpdates"], "heldOutGroups": tests, "heldOutBuilds": builds,
               "metrics": metrics, "oldHoldouts": batch_metrics, "newHoldoutLost": fresh_lost,
               "fourSlotHoldout": slot_summary, "allFamiliesRewardReplayMatches": True,
               "families": [{key: row[key] for key in ("id", "label", "metrics", "example", "updates")} for row in reports]}
    core.write_json(out / "summary.json", summary)
    rows = []
    for row in reports:
        cells = [f"{row['metrics'][key]['passes']}/{HOLDOUT}" for key in KEYS]
        rows.append(f"| {row['label']} | {TRAIN} | {row['updates']} | " + " | ".join(cells) + f" | [STEP]({row['example']['file']}) |")
    eight = "\n".join(rows)
    original, current, feasible = (metrics[key]["passes"] for key in KEYS)
    prior_200 = batch_metrics["200"]
    prior_300 = batch_metrics["300"]
    (out / "report.md").write_text(f"""# AI-CAD 多结构续训 · 1,000 组

从 500 组候选权重出发，为同样的 8 类结构各增加 125 组。实际构建 {updates} 个训练候选并更新 Q 表 {updates} 次。冻结权重后，在全新 128 组留出任务上实际构建 {builds} 个候选。对相同任务，每个策略只提交一个首选给同一几何和工程门禁。逐个试完全部候选得到本次选项空间的通过上限。

| 结构 | 新增训练组 | 更新 | 起始策略 | 续训策略 | 实测上限 | CAD 示例 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
{eight}
| **合计** | **{groups}** | **{updates}** | **{original}/{tests}** | **{current}/{tests}** | **{feasible}/{tests}** | |

安装板增加了四调节槽。使用原有的销全行程扫掠和垫圈端点压紧面积检查，并保留各任务的原始门槛。新留出集有 {slot_summary['movingFourPinTasks']} 个四销滑动任务，四槽本身通过 {slot_summary['fourSlotsPassed']} 个，为现有两种选项均不合格的任务增加了 {slot_summary['passesAddedByActualCandidate']} 个合格选项。{slot_link}

在此前两轮各 64 组的留出数据上复核历史证据。200 组实验的留出通过数从 {prior_200['before']} 变为 {prior_200['after']}，300 组实验从 {prior_300['before']} 变为 {prior_300['after']}。仅当新首选缺少历史实测时才补建候选。此前已通过但本轮首选不通过的任务为 {prior_200['lost'] + prior_300['lost']}，新留出集中对应数量为 {fresh_lost}。

累计 {policy['trainingGroups']} 组训练和 {policy['rewardUpdates']} 次奖励更新。本批、前两批训练和留出任务在每类内互不重叠。逐条奖励回放与候选 Q 表一致，8 类代表 STEP 和报告列出的四槽示例均经过回读。这里记录的是合成任务下的 CAD 数字核查，实体使用确认留给实测。候选权重作为离线实验产物独立保存。

## 复现

在仓库配置 CadQuery/OpenCascade 后，从仓库根目录执行。

```powershell
python experiments/structure-training-1000/train-1000.py --seed experiments/structure-training-1000/seed.json --out workspace/structure-training-1000-replay --workers 4
```

[完整逐案证据](AI-CAD-structure-training-1000.zip) · [汇总](summary.json) · [起始输入](seed.json) · [候选权重](candidate-policy.json)
""", encoding="utf-8")
    target = out / "AI-CAD-structure-training-1000.zip"
    with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for file in [out / name for name in ("report.md", "summary.json", "candidate-policy.json", "prior-regression.json")] + sorted((out / "families").glob("*.json")) + sorted((out / "examples").glob("*.step")):
            archive.write(file, file.relative_to(out).as_posix())
        archive.write(seed_path, "seed.json")
        for name in SOURCE_FILES:
            archive.write(core.HERE / name, f"experiment-source/{name}")
    with ZipFile(target) as archive:
        assert archive.testzip() is None
    print(json.dumps({key: value for key, value in summary.items() if key != "families"}, ensure_ascii=False), flush=True)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parent = parser.add_mutually_exclusive_group(required=True)
    parent.add_argument("--seed", type=Path)
    parent.add_argument("--history", nargs=2, metavar=("RUN200", "RUN300"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    out = args.out.resolve()
    if args.history and out in {Path(path).resolve() for path in args.history}:
        parser.error("use a separate output directory")
    (out / "families").mkdir(parents=True, exist_ok=True)
    seed_path = args.seed.resolve() if args.seed else out / "seed.json"
    if not args.seed:
        core.write_json(seed_path, capture_seed(args.history))
    seed = read(seed_path)
    assert seed["weight"]["trainingGroups"] == 500 and seed["weight"]["rewardUpdates"] == 1313
    libraries = ("extended_mount", "production_families", "flange_spacer", "guide_clevis", "bracket_collar")
    data, prior, pending, order = {}, {}, {}, []
    signature = sha256(seed_path.read_bytes() + b"\n".join((core.HERE / name).read_bytes() for name in SOURCE_FILES)).hexdigest()
    for module in libraries:
        for key, family in importlib.import_module(module).FAMILIES.items():
            if module == "production_families" and key == "mount":
                continue
            old = seed["weight"]["families"][key]
            train = [make_task(key, family["task"], index, "train") for index in range(TRAIN)]
            test = [make_task(key, family["task"], index, "test") for index in range(HOLDOUT)]
            check_splits(seed["history"][key], train, test)
            order.append(key)
            cached = out / "families" / f"{key}.json"
            if cached.exists():
                record = read(cached)
                if record["signature"] == signature and (out / record["example"]["file"]).is_file():
                    data[key] = record
                    print(f"RETAINED {key}", flush=True)
                    continue
            pending[key] = (module, {"train": train, "test": test, "previousPolicy": old})
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(core.train_family, module, key, out, signature, config): key
                   for key, (module, config) in pending.items()}
        for future in as_completed(futures):
            key = futures[future]
            data[key] = record = future.result()
            print(f"DONE {key}: {record['updates']} updates, held out "
                  f"{record['metrics']['previousPolicy']['passes']}→{record['metrics']['learned']['passes']}/{HOLDOUT}", flush=True)
    for module in libraries:
        for key, family in importlib.import_module(module).FAMILIES.items():
            if module == "production_families" and key == "mount":
                continue
            record = data[key]
            old = seed["weight"]["families"][key]
            verify_learning(record, old)
            prior[key] = compare_prior(family, old, record, seed["history"][key])
    write_delivery(out, seed_path, seed, [data[key] for key in order], prior)


if __name__ == "__main__":
    run()
