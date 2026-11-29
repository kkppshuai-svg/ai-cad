"""Replay, describe, and archive the 100-family continuation evidence."""

from hashlib import sha256
from importlib.metadata import version
import json
from math import isfinite
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from audit_delivery import core, last, mount_challenge
from experiment_report import replay_verification_filter


ARCHIVE = "AI-CAD-100-families-training-10000.zip"
FAMILY_COUNT = 100
TRAIN_PER_FAMILY = 100
TEST_PER_FAMILY = 12
PRIOR_HOLDOUT_COUNT = 816
METRIC_ORDER = ("previousPolicy", "trainingBestFixed", "learned", "bestMeasured")


def compare_decisions(cases):
    """Summarize changes in the first action using the same held-out BRep evidence."""
    return {
        "groups": len(cases),
        "changedActions": sum(row["previousAction"] != row["action"] for row in cases),
        "before": sum(row["previousPassed"] for row in cases),
        "after": sum(row["passed"] for row in cases),
        "improved": sum(not row["previousPassed"] and row["passed"] for row in cases),
        "lost": sum(row["previousPassed"] and not row["passed"] for row in cases),
    }


def historical_regression(seed, families, policies):
    old = seed["weight"]["families"]
    evidence = []
    assert set(seed["latestHeldout"]) == set(old) == set(families)
    for name, cases in seed["latestHeldout"].items():
        family = families[name]
        for index, row in enumerate(cases):
            state = str(family["state"](row["task"]))
            before = last.active_choice(old[name], row["state"])
            after = last.active_choice(policies[name], state)
            prior = row["attempts"][before]
            checked = row["attempts"].get(after)
            new_geometry = None
            if checked is None:
                checked, _ = core.assess(family, row["task"], after)
                new_geometry = checked
            evidence.append({
                "family": name, "index": index, "task": row["task"],
                "previousState": row["state"], "state": state,
                "previousAction": before, "action": after,
                "previousPassed": prior["passed"], "passed": checked["passed"],
                "previousReward": prior["reward"], "reward": checked["reward"],
                "newGeometryEvidence": new_geometry,
            })
    counts = compare_decisions(evidence)
    assert counts["groups"] == PRIOR_HOLDOUT_COUNT
    counts["rebuiltCandidates"] = sum(row["newGeometryEvidence"] is not None for row in evidence)
    return {"metrics": counts, "cases": evidence}


def new_decisions(records):
    evidence = []
    for record in records:
        for row in record["test"]:
            before, after = row["previousPolicy"], row["learned"]
            evidence.append({
                "previousAction": before, "action": after,
                "previousPassed": row["attempts"][before]["passed"],
                "passed": row["attempts"][after]["passed"],
            })
    return compare_decisions(evidence)


def verify_archive(out, records, sources, extra_example):
    import cadquery as cq

    examples = [row["example"] for row in records]
    if extra_example:
        examples.append(extra_example)

    files = ["report.md", "summary.json", "seed.json", "candidate-policy.json", "historical-regression.json"]
    evidence = [f"families/{row['id']}.json" for row in records]
    paths = files + evidence + [row["file"] for row in examples]
    bundled_sources = {f"experiment-source/{source.name}": source for source in sources}
    assert len(bundled_sources) == len(sources)
    assert len(paths) == len(set(paths))

    target = out / ARCHIVE
    pending = target.with_suffix(".tmp")
    with ZipFile(pending, "w", ZIP_DEFLATED, compresslevel=6) as archive:
        for name in paths:
            archive.write(out / name, name)
        for name, source in bundled_sources.items():
            archive.write(source, name)

    with ZipFile(pending) as archive, TemporaryDirectory() as scratch:
        expected = set(paths) | set(bundled_sources)
        assert set(archive.namelist()) == expected and len(archive.namelist()) == len(expected)
        assert archive.testzip() is None
        for name, source in bundled_sources.items():
            code = archive.read(name)
            assert code == source.read_bytes(), name
            compile(code, name, "exec")
        packed_policy = json.loads(archive.read("candidate-policy.json"))["families"]
        for name, row in zip(evidence, records, strict=True):
            packed = json.loads(archive.read(name))
            assert core.canonical(packed) == core.canonical(row), name
            assert packed["q"] == packed_policy[row["id"]]["q"], name
        for sample in examples:
            name = sample["file"]
            assert archive.read(name) == (out / name).read_bytes(), name
            imported = cq.importers.importStep(archive.extract(name, scratch)).val()
            solids = imported.Solids()
            assert len(solids) == sample["solidCount"] and solids, name
            assert imported.isValid() and all(solid.isValid() for solid in solids), name
            assert isfinite(imported.Volume()) and imported.Volume() > 0, name
    pending.replace(target)
    return sha256(target.read_bytes()).hexdigest()


def render_report(out, summary, records):
    metrics = summary["metrics"]
    history = summary["prior816Regression"]
    comparison = summary["firstChoiceComparison"]
    fallback = summary["verificationFallback"]
    challenge = summary["mountChallengeHoldout"]
    holdouts = summary["heldOutGroups"]

    def scores(values, count):
        return " | ".join(f"{values[name]['passes']}/{count}" for name in METRIC_ORDER)

    def rewards(values):
        return " | ".join(f"{values[name]['totalReward']:.3f}" for name in METRIC_ORDER)

    details = "\n".join(
        f"| `{row['id']}` | {row['label']} | {len(row['actions'])} | {row['updates']} | "
        f"{scores(row['metrics'], len(row['test']))} |"
        for row in records
    )
    ranges = "、".join(f"{count} 个候选的结构 {families} 类"
                       for count, families in summary["familiesByCandidateCount"].items())
    challenge_detail = ""
    if challenge:
        counts = scores(challenge["metrics"], challenge["groups"])
        challenge_detail = f"| 四销滑动安装板重点工况 | {counts} |\n"

    markdown = f"""# AI-CAD 机械结构续训 · 100 类新增 10,000 组

本轮继承上一轮的 100 类候选权重。每类新增 100 组训练与 12 组留出，逐类核对新任务、留出和既有任务索引。CadQuery/OpenCascade 为每个任务构建候选几何并记录验证测量、判定和奖励。训练实际完成 **{summary['rewardUpdates']:,} 次奖励更新**，留出评估另外构建 {summary['heldOutBuilds']:,} 个候选。累计训练 **{summary['cumulativeTrainingGroups']:,} 组**，累计奖励更新 {summary['cumulativeRewardUpdates']:,} 次。

本轮沿用的候选结构数为{ranges}。动作是人工定义的结构与参数方案，Q-learning 在工况状态内更新候选选择权重。

## 新留出结果

| 工况 | 上轮策略首选 | 训练集最佳固定方案 | 本轮策略首选 | 全量候选实测上限 |
| --- | ---: | ---: | ---: | ---: |
| 100 类合计 | {scores(metrics, holdouts)} |
| 安装板 | {scores(summary['mountHoldout'], TEST_PER_FAMILY)} |
{challenge_detail}

| 口径 | 上轮策略首选 | 训练集最佳固定方案 | 本轮策略首选 | 全量候选实测上限 |
| --- | ---: | ---: | ---: | ---: |
| 新留出总奖励 | {rewards(metrics)} |

每个首选策略在同一工况内提交一个候选，并按同一套几何规则判定。固定方案来自各类训练集。全量候选实测上限来自逐个验收所有可选动作。本轮相对上轮策略改选 {comparison['changedActions']:,} 组，新通过 {comparison['improved']:,} 组，原通过后失败 {comparison['lost']:,} 组。

按本轮 Q 值降序进行验证筛选。首选失败时，重新构建该工况的候选并按序验收，共检查 {fallback['sequentialChecks']:,} 个候选，最终通过 **{fallback['passesAfterFiltering']:,}/{holdouts:,}** 组。筛选路径见 `summary.json` 的 `verificationFallback`。

## 上轮 816 组回归

以相同任务和原始 BRep 测量重新核对本轮首选。上一轮首选通过 {history['before']}/{history['groups']}，本轮通过 {history['after']}/{history['groups']}。首选改选 {history['changedActions']} 组，原通过后失败 {history['lost']} 组，缺少测量并重新构建 {history['rebuiltCandidates']} 个候选。逐组判定随归档保存于 `historical-regression.json`。

## 逐类明细

| 记录 ID | 结构 | 候选数 | 更新次数 | 上轮首选 | 最佳固定 | 本轮首选 | 全测上限 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
{details}

归档内 `families/<记录 ID>.json` 包含完整逐组证据，`examples/<记录 ID>.step` 提供每类代表样件。全部 {summary['validStepExports']} 个 STEP 已重新导入并校验实体。留出和回归覆盖既定结构族及合成参数工况，测量对应适用的 BRep、配合、碰撞、通道、接触或动作姿态。结构族外设计能力和真实设备的寿命、强度或安全性需分别验证。

## 复现

以 AI-CAD 提交 `{summary['baseGitCommit']}` 为基础，将归档的 `experiment-source/` 文件放在仓库的 `workspace/structure-training-10000/` 中。使用 CadQuery {summary['cadqueryVersion']}，在仓库根目录运行 `python workspace/structure-training-10000/run-10000.py --seed <归档内 seed.json> --out <新输出目录>`。

[逐组证据与样件归档]({ARCHIVE}) · [汇总数据](summary.json) · [候选权重](candidate-policy.json)
"""
    (out / "report.md").write_text(markdown, encoding="utf-8")


def deliver(out, seed, families, records, commit, sources):
    prior = seed["weight"]
    assert len(records) == FAMILY_COUNT
    assert {row["id"] for row in records} == set(prior["families"]) == set(families)
    by_action_count = {}
    for row in records:
        name = row["id"]
        assert (len(row["training"]), len(row["test"])) == (TRAIN_PER_FAMILY, TEST_PER_FAMILY), name
        count = len(row["actions"])
        assert row["updates"] == TRAIN_PER_FAMILY * count, name
        assert row["heldOutBuilds"] == TEST_PER_FAMILY * count, name
        by_action_count[count] = by_action_count.get(count, 0) + 1

    groups = sum(len(row["training"]) for row in records)
    heldouts = sum(len(row["test"]) for row in records)
    updates = sum(row["updates"] for row in records)
    policy = {
        "format": "aicad-multistructure-experiment-v1",
        "trainingGroups": prior["trainingGroups"] + groups,
        "rewardUpdates": prior["rewardUpdates"] + updates,
        "incrementalTrainingGroups": groups, "incrementalRewardUpdates": updates,
        "sourcePolicySha256": seed["sourcePolicySha256"], "baseGitCommit": commit,
        "learningRate": core.LEARNING_RATE, "orderSeed": core.SEED,
        "families": {
            row["id"]: {key: row[key] for key in ("label", "actions", "defaultAction", "q")}
            for row in records
        },
    }
    regression = historical_regression(seed, families, policy["families"])
    mount = next(row for row in records if row["id"] == "mount")
    from mount_focus import is_challenge

    challenged = any(is_challenge(row["task"]) for row in mount["test"])
    challenge = mount_challenge(out, families["mount"], mount) if challenged else None
    example = challenge["example"] if challenge else None
    fallback = replay_verification_filter(families, records)
    comparison = new_decisions(records)
    metrics = last.metric(records)
    assert comparison["before"] == metrics["previousPolicy"]["passes"]
    assert comparison["after"] == metrics["learned"]["passes"] == fallback["firstChoicePasses"]
    summary = {
        "trainingGroups": groups, "rewardUpdates": updates,
        "cumulativeTrainingGroups": policy["trainingGroups"],
        "cumulativeRewardUpdates": policy["rewardUpdates"],
        "heldOutGroups": heldouts, "heldOutBuilds": sum(row["heldOutBuilds"] for row in records),
        "familiesByCandidateCount": dict(sorted(by_action_count.items())),
        "metrics": metrics, "firstChoiceComparison": comparison,
        "mountHoldout": last.metric([mount]), "mountChallengeHoldout": challenge,
        "prior816Regression": regression["metrics"], "verificationFallback": fallback,
        "validStepExports": len(records) + bool(example), "allRewardsReplayed": True,
        "baseGitCommit": commit, "cadqueryVersion": version("cadquery"),
        "families": [
            {key: row[key] for key in ("id", "label", "updates", "metrics", "example")}
            for row in records
        ],
    }
    core.write_json(out / "candidate-policy.json", policy)
    core.write_json(out / "summary.json", summary)
    core.write_json(out / "historical-regression.json", regression)
    render_report(out, summary, records)
    digest = verify_archive(out, records, list(dict.fromkeys([*sources, Path(__file__)])), example)
    print(json.dumps({
        "trainingGroups": groups, "rewardUpdates": updates, "heldOutGroups": heldouts,
        "metrics": metrics, "prior816Regression": regression["metrics"],
        "verifiedThroughFilter": fallback["passesAfterFiltering"], "validStepExports": summary["validStepExports"],
    }, ensure_ascii=False))
    print(f"VERIFIED {ARCHIVE} sha256={digest}", flush=True)
