"""Run distinct structure tasks through CAD and one-step tabular Q-learning."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from copy import deepcopy
import hashlib
import importlib
import json
import math
from pathlib import Path
import random
import sys
import time
import warnings


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "scripts"))
MODULES = ("production_families", "flange_spacer", "guide_clevis", "bracket_collar")
TRAIN_SIZE, TEST_SIZE = 25, 8
LEARNING_RATE = 0.2
SEED = 42


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def shape_for(part):
    return part.val() if hasattr(part, "val") else part


def assess(family, task, action):
    from cadquery_build import precise_bounds

    raw = family["evaluate"](task, action)
    shapes = {key: shape_for(part) for key, part in raw["parts"].items()}
    assert shapes and raw["checks"], "missing BRep solids or engineering checks"
    geometry = {}
    for key, shape in shapes.items():
        box = precise_bounds(shape)
        volume = shape.Volume()
        valid = shape.isValid() and len(shape.Solids()) == 1 and math.isfinite(volume) and volume > 0
        geometry[key] = {"valid": bool(valid), "volumeMm3": volume, "bboxMm": [box.xlen, box.ylen, box.zlen]}
    checks = {"validBRep": all(part["valid"] for part in geometry.values()),
              **{key: bool(value) for key, value in raw["checks"].items()}}
    total_volume = sum(part["volumeMm3"] for part in geometry.values())
    passed = all(checks.values())
    reward = 1 + 25 / (25 + total_volume / 1000) if passed else -1 - sum(not ok for ok in checks.values()) / len(checks)
    record = {"passed": passed, "reward": reward, "checks": checks, "measurements": raw["measurements"],
              "geometry": geometry, "totalVolumeMm3": total_volume}
    return record, shapes


def export_example(output, family_id, family, entry, action):
    import cadquery as cq

    replay, shapes = assess(family, entry["task"], action)
    assert replay["passed"], (family_id, action, "replicated CAD evidence")
    original = entry["attempts"][action]
    assert math.isclose(replay["totalVolumeMm3"], original["totalVolumeMm3"], rel_tol=1e-8)
    directory = output / "examples"
    directory.mkdir(exist_ok=True)
    destination = directory / f"{family_id}.step"
    assembly = cq.Assembly(name=family_id)
    for key, shape in shapes.items():
        assembly.add(shape, name=key)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        assembly.save(str(destination))
    imported = cq.importers.importStep(str(destination)).val()
    assert imported.isValid() and len(imported.Solids()) == len(shapes), family_id
    assert math.isclose(imported.Volume(), replay["totalVolumeMm3"], rel_tol=1e-6, abs_tol=1e-5), family_id
    return {"file": f"examples/{destination.name}", "testIndex": entry["index"], "action": action,
            "solidCount": len(shapes), "stepReimportPassed": True}


def train_family(module_name, family_id, output, signature, continuation=None):
    start = time.perf_counter()
    family = importlib.import_module(module_name).FAMILIES[family_id]
    actions = tuple(family["actions"])
    baseline = family["baseline"]
    assert len(set(actions)) == len(actions) and baseline in actions
    if continuation is None:
        training_tasks = [family["task"](index, "train") for index in range(TRAIN_SIZE)]
        testing_tasks = [family["task"](index, "test") for index in range(TEST_SIZE)]
        previous_policy = None
    else:
        training_tasks = continuation["train"]
        testing_tasks = continuation["test"]
        previous_policy = continuation["previousPolicy"]
        assert set(previous_policy["actions"]) <= set(actions), family_id
    train_keys = set(map(canonical, training_tasks))
    test_keys = set(map(canonical, testing_tasks))
    assert len(train_keys) == len(training_tasks) and len(test_keys) == len(testing_tasks) and not train_keys & test_keys, family_id
    q = deepcopy(previous_policy["q"]) if previous_policy else {}
    for row in q.values():
        for action in actions:
            row.setdefault(action, 0.0)
    averages = {action: 0.0 for action in actions}
    training = []
    order = list(enumerate(training_tasks))
    random.Random(SEED).shuffle(order)
    for index, task in order:
        key = str(family["state"](task))
        row = q.setdefault(key, {action: 0.0 for action in actions})
        attempts = {}
        for action in actions:
            attempts[action], _ = assess(family, task, action)
            reward = attempts[action]["reward"]
            row[action] += LEARNING_RATE * (reward - row[action])
            averages[action] += reward / len(training_tasks)
        training.append({"index": index, "state": key, "task": task, "attempts": attempts})

    global_action = max(actions, key=averages.get)
    heldout = []
    for index, task in enumerate(testing_tasks):
        key = str(family["state"](task))
        learned = max(actions, key=q[key].get) if key in q else global_action
        attempts = {action: assess(family, task, action)[0] for action in actions}
        oracle = max(actions, key=lambda action: attempts[action]["reward"])
        heldout.append({"index": index, "state": key, "task": task, "attempts": attempts,
                        "stockBaseline": baseline, "trainingBestFixed": global_action,
                        "learned": learned, "bestMeasured": oracle})
        if previous_policy:
            previous_row = previous_policy["q"].get(key)
            heldout[-1]["previousPolicy"] = max(previous_policy["actions"], key=previous_row.get) if previous_row else previous_policy["defaultAction"]
    metrics_keys = ["stockBaseline", "trainingBestFixed", "learned", "bestMeasured"]
    if previous_policy:
        metrics_keys.append("previousPolicy")
    metrics = {policy: {"passes": sum(entry["attempts"][entry[policy]]["passed"] for entry in heldout),
                        "totalReward": sum(entry["attempts"][entry[policy]]["reward"] for entry in heldout)}
               for policy in metrics_keys}
    feasible = [entry for entry in heldout if entry["attempts"][entry["learned"]]["passed"]]
    assert feasible, f"no accepted example from the learned policy for {family_id}"
    example = export_example(output, family_id, family, feasible[0], feasible[0]["learned"])
    result = {"signature": signature, "id": family_id, "label": family["label"], "actions": actions,
              "updates": len(training) * len(actions), "heldOutBuilds": len(heldout) * len(actions),
              "q": q, "defaultAction": global_action, "metrics": metrics, "example": example,
              "training": training, "test": heldout, "durationSeconds": round(time.perf_counter() - start, 2)}
    write_json(output / "families" / f"{family_id}.json", result)
    return result


def finish(output, reports):
    totals = {key: sum(report["metrics"][key]["passes"] for report in reports)
              for key in ("stockBaseline", "trainingBestFixed", "learned", "bestMeasured")}
    updates = sum(report["updates"] for report in reports)
    test_builds = sum(report["heldOutBuilds"] for report in reports)
    groups = sum(len(report["training"]) for report in reports)
    heldout = sum(len(report["test"]) for report in reports)
    assert groups == 200 and heldout == 64 and len(reports) == 8
    failed_cads = sum(not attempt["checks"]["validBRep"] for report in reports
                      for entry in report["training"] + report["test"] for attempt in entry["attempts"].values())
    policy = {"format": "aicad-structure-training-200-v1", "trainingGroups": groups, "rewardUpdates": updates,
              "learningRate": LEARNING_RATE, "orderSeed": SEED,
              "families": {report["id"]: {key: report[key] for key in ("label", "actions", "defaultAction", "q")} for report in reports}}
    write_json(output / "candidate-policy.json", policy)
    write_json(output / "summary.json", {"trainingGroups": groups, "rewardUpdates": updates, "heldOutGroups": heldout,
               "heldOutBuilds": test_builds, "invalidBRep": failed_cads, "passes": totals,
               "families": [{key: report[key] for key in ("id", "label", "updates", "metrics", "example", "durationSeconds")} for report in reports]})
    rows = []
    for report in reports:
        values = [str(report["metrics"][key]["passes"]) + "/8" for key in totals]
        rows.append(f'| {report["label"]} | 25 | {report["updates"]} | ' + " | ".join(values) +
                    f' | [STEP]({report["example"]["file"]}) · [逐案证据](families/{report["id"]}.json) |')
    report = f"""# AI-CAD 多结构训练 · 200 组

8 类结构，各 25 个合成训练任务。每组重新构建 2–3 个 CAD 候选，实际获得 {updates} 次奖励更新。训练完成后冻结候选权重，在另外 {heldout} 组任务上做了 {test_builds} 次实际候选构建。训练和留出任务的完整输入集合无交集。总计 {updates + test_builds} 次训练和评估候选构建，另有 8 次入选示例重建与 STEP 回读。

| 结构类型 | 训练组 | 更新 | 固定默认 | 训练集最佳单动作 | 分状态策略 | 逐个验证选优 | 文件 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
{chr(10).join(rows)}
| 合计 | {groups} | {updates} | {totals['stockBaseline']}/{heldout} | {totals['trainingBestFixed']}/{heldout} | {totals['learned']}/{heldout} | {totals['bestMeasured']}/{heldout} | |

固定默认与训练集最佳单动作均在每个留出任务尝试一次。分状态策略给出一次首选，再用相同的 CAD 门禁计分。逐个验证选优用于计算本批候选空间的通过上限。候选通过几何和本类任务要求后获得正奖励，同一任务优先较小总体积。每次用对应状态及动作的实际奖励更新 Q 值。候选策略由本批专用的离散任务状态和结构选项组成。

装配验证覆盖各类定义的孔位、接触、干涉、间隙、行程或包络。悬臂类别另用既有解析挠度和应力检查。各类适用条件与实测量保存在逐案证据里。实体试验待补充。本批候选权重独立保存，生产活动策略继续由原有发布门禁管理。

[候选权重](candidate-policy.json) · [运行汇总数据](summary.json)
"""
    (output / "report.md").write_text(report, encoding="utf-8")
    print(f"FINISHED {groups} train + {heldout} held out, {updates} updates, {totals}", flush=True)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--modules", nargs="+", choices=MODULES, default=MODULES)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    output = args.out.resolve()
    (output / "families").mkdir(parents=True, exist_ok=True)
    results = {}
    ordered = []
    todo = {}
    references = [Path(__file__), REPO / "scripts/cadquery_build.py", REPO / "scripts/engineering_verification.py",
                  REPO / "scripts/structure_rl.py"]
    for module_name in args.modules:
        families = importlib.import_module(module_name).FAMILIES
        signature = hashlib.sha256(b"\n".join(file.read_bytes() for file in references + [HERE / f"{module_name}.py"])).hexdigest()
        for family_id in families:
            ordered.append(family_id)
            cached = output / "families" / f"{family_id}.json"
            if cached.is_file():
                payload = json.loads(cached.read_text(encoding="utf-8"))
                if payload["signature"] == signature and (output / payload["example"]["file"]).is_file():
                    results[family_id] = payload
                    print(f"RETAINED {family_id} {payload['updates']} updates", flush=True)
                    continue
            todo[family_id] = module_name, signature
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        by_future = {executor.submit(train_family, module, family_id, output, signature): family_id
                     for family_id, (module, signature) in todo.items()}
        for task in as_completed(by_future):
            family_id = by_future[task]
            results[family_id] = result = task.result()
            print(f"DONE {family_id}: {result['updates']} updates; held out {result['metrics']['learned']['passes']}/8; {result['durationSeconds']} s", flush=True)
    if len(results) == 8:
        finish(output, [results[key] for key in ordered])


if __name__ == "__main__":
    run()
