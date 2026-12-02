"""Publish audited results and round-tripped STEP evidence for the 100 CAD combinations."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from math import isclose
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
import json
import shutil
import sys

import cadquery as cq

from curved_bodies import BODY_TYPES, make_body
from mount_interfaces import INTERFACE_TYPES, mount_body


HERE = Path(__file__).resolve().parent
CURVES = HERE.parent / "curved-surface-training"
sys.path.append(str(CURVES))
sys.path.append(str(HERE.parents[1] / "scripts"))

from cadquery_build import precise_bounds
from surface_report import find_curvature


METHODS = {
    "stock": "原始几何",
    "fixed": "固定顺序",
    "repair3": "三步规则",
    "repair": "四步规则",
    "learned": "四步学习策略",
}
TRAIN_METHODS = ("repair", "explore")
GEOMETRY_FIELDS = ("body", "interface", "length", "width", "depth", "drift", "twist", "bulge", "shift")
BODY_FAMILIES = {f"{body}--{interface}" for body, interface in product(BODY_TYPES, INTERFACE_TYPES)}
EDIT_NAMES = ("降低弯曲偏移", "缩短曲面主体", "对准安装界面", "加厚底座")


def write_json(path, value):
    work = path.with_suffix(".tmp")
    work.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    work.replace(path)


def verify_split(rows, split, methods, expected, identities, stock_geometries, signatures):
    family_counts = Counter(row["family"] for row in rows)
    assert set(family_counts) == BODY_FAMILIES
    assert set(family_counts.values()) == {expected}, family_counts
    identifiers = set()
    for row in rows:
        task = row["task"]
        assert row["split"] == split and row["family"] == f"{task['body']}--{task['interface']}"
        key = (row["family"], row["index"])
        signature = row["signature"]
        parameters = tuple(task[field] for field in GEOMETRY_FIELDS)
        assert key not in identifiers and 0 <= row["index"] < expected
        assert parameters not in identities and signature not in signatures
        identities.add(parameters)
        signatures.add(signature)
        identifiers.add(key)
        assert set(row["policies"]) == set(methods)
        candidates = row["attempts"]
        assert "0" in candidates and len(candidates) <= 16
        assert all(0 <= int(bits) < 16 and fact["passed"] == all(fact["checks"].values())
                   for bits, fact in candidates.items())
        stock = candidates["0"]
        # A second novelty check uses measured shape descriptors, independent of task IDs.
        descriptor = (
            round(stock["volume_mm3"], 6), *(round(n, 6) for n in stock["size_mm"]),
            tuple(sorted(stock["face_types"].items())),
        )
        stock_geometries.add(descriptor)
        visited = set()
        for method in methods:
            path = row["policies"][method]["path"]
            result = row["policies"][method]
            budget = 0 if method == "stock" else 3 if method == "repair3" else 4
            assert result["builds"] == len(path) and 1 <= len(path) <= budget + 1
            assert path[0] == 0 and path[-1] == result["mask"]
            assert all(before & after == before and (before ^ after).bit_count() == 1
                       for before, after in zip(path, path[1:]))
            assert all(not candidates[str(mask)]["passed"] for mask in path[:-1])
            assert result["passes"] == candidates[str(result["mask"])]["passed"]
            visited.update(map(str, path))
        assert visited == set(candidates)


def policy_stats(rows, methods):
    return {
        method: {
            "passes": sum(row["policies"][method]["passes"] for row in rows),
            "builds": sum(row["policies"][method]["builds"] for row in rows),
            "meanBuilds": mean(row["policies"][method]["builds"] for row in rows),
            "cumulativePassesByEditDepth": [
                sum(row["policies"][method]["passes"] and row["policies"][method]["builds"] - 1 <= depth
                    for row in rows)
                for depth in range(5)
            ],
        }
        for method in methods
    }


def statistics(rows, methods):
    measurements = [fact for row in rows for fact in row["attempts"].values()]
    result = {
        "groups": len(rows), "uniqueCandidateBuilds": len(measurements),
        "validBrepCandidates": sum(item["checks"]["valid_brep"] for item in measurements),
        "splineCandidates": sum(item["checks"]["spline_wall"] for item in measurements),
        "observedFeasibleGroups": sum(any(fact["passed"] for fact in row["attempts"].values()) for row in rows),
        "policies": policy_stats(rows, methods),
        "candidateFaceTypes": dict(sum((Counter(fact["face_types"]) for fact in measurements), Counter())),
    }
    if "learned" in methods:
        extra = sum(row["policies"]["learned"]["passes"] and not row["policies"]["repair"]["passes"] for row in rows)
        losses = sum(not row["policies"]["learned"]["passes"] and row["policies"]["repair"]["passes"] for row in rows)
        result["learnedVersusRepair"] = {"extraPasses": extra, "lostPasses": losses, "netPasses": extra - losses}
    return result


def export_specimen(out, body_kind, heldout, training, used_interfaces):
    options = []
    for rows, methods in ((heldout, ("learned", "repair", "repair3", "fixed", "stock")),
                          (training, TRAIN_METHODS)):
        for row in rows:
            for rank, method in enumerate(methods):
                result = row["policies"][method]
                if result["passes"]:
                    priority = (
                        row["split"] == "test", method == "learned",
                        row["task"]["interface"] not in used_interfaces, -rank,
                        result["mask"].bit_count(), -row["index"],
                    )
                    options.append((priority, row, method, result["mask"]))
                    break
    if not options:
        return None

    revisited = set()
    for _, row, method, mask in sorted(options, key=lambda value: value[0], reverse=True):
        key = (row["signature"], mask)
        if key in revisited:
            continue
        revisited.add(key)
        task = row["task"]
        shape = make_body(body_kind, task, straighten=bool(mask & 1), shorten=bool(mask & 2))
        part, checks, _ = mount_body(task["interface"], shape, task, align=bool(mask & 4), reinforce=bool(mask & 8))
        evidence = row["attempts"][str(mask)]
        assert all(checks.values()) and evidence["passed"]
        assert part.isValid() and len(part.Solids()) == 1 and part.Volume() > 0
        assert isclose(part.Volume(), evidence["volume_mm3"], rel_tol=5e-6, abs_tol=1e-3)
        source_bounds = precise_bounds(part)
        original_size = (source_bounds.xlen, source_bounds.ylen, source_bounds.zlen)
        assert all(isclose(a, b, abs_tol=0.01) for a, b in zip(original_size, evidence["size_mm"], strict=True))
        with TemporaryDirectory() as temporary:
            candidate = Path(temporary) / f"{body_kind}.step"
            cq.exporters.export(part, str(candidate))
            readback = cq.importers.importStep(str(candidate)).val()
            solids = readback.Solids()
            assert readback.isValid() and len(solids) == 1 and solids[0].isValid()
            assert all(shell.wrapped.Closed() for shell in solids[0].Shells())
            new_bounds = precise_bounds(readback)
            reopened_size = (new_bounds.xlen, new_bounds.ylen, new_bounds.zlen)
            assert isclose(readback.Volume(), part.Volume(), rel_tol=3e-3, abs_tol=0.02)
            assert all(isclose(a, b, abs_tol=0.015) for a, b in zip(original_size, reopened_size, strict=True))
            witness = find_curvature(readback)
            if not witness:
                continue
            target = out / "examples" / candidate.name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(candidate, target)
        used_interfaces.add(task["interface"])
        return {
            "file": target.relative_to(out).as_posix(), "family": row["family"], "body": body_kind,
            "interface": task["interface"], "split": row["split"], "index": row["index"],
            "sourcePolicy": method, "mask": mask, "edits": [name for bit, name in enumerate(EDIT_NAMES) if mask & (1 << bit)],
            "validClosedSolid": True, "stepReimportPassed": True, "sizeMm": list(reopened_size),
            "curvatureWitness": witness,
        }
    return None


def gate_section(gate):
    if gate is None:
        return "本次为冒烟运行，输入未包含旧曲面通过率验收数据。"
    lines = []
    for key, title in (("legacy", "旧留出回归"), ("fresh", "独立新工况")):
        row = gate[key]
        n = row["groups"]
        first, second = row["originalQPasses"], row["enhancedPasses"]
        points = 100 * (second - first) / n
        lines.append(f"| {title} | {first}/{n} | {second}/{n} | {points:+.2f} 个百分点 | "
                     f"{row['rescuedByThirdEdit']} | {row['rescuedByLocalGeometry']} |")
    return """旧五类曲面先在同一工况、同一验收条件下复核。修订方案允许追加第三次编辑，并对仍失败的工况实际重建局部曲面。此处记录修复流程的变化。

| 旧五类曲面 | 原 Q 策略 | 增强修复 | 通过率变化 | 第三次编辑补救 | 局部曲面补救 |
| --- | ---: | ---: | ---: | ---: | ---: |
""" + "\n".join(lines) + """

旧留出的原策略结果使用已记录几何证据重放。独立新工况从旧五类模板的另外一段参数重新构建，本批未按结果筛选。两组仍各有一例鞍座工况的通行和最小底厚条件冲突。本节逐案证据见[验收数据](gate/lift-summary.json)。"""


def write_report(out, summary):
    test = summary["heldout"]
    stats = test["policies"]
    deltas = test["learnedVersusRepair"]
    candidate_table = "\n".join(
        f"| {title} | {stats[key]['passes']}/{test['groups']} | {stats[key]['builds']:,} | "
        f"{stats[key]['meanBuilds']:.2f} |" for key, title in METHODS.items()
    )
    depth_table = "\n".join(
        f"| {title} | " + " | ".join(map(str, stats[key]["cumulativePassesByEditDepth"])) + " |"
        for key, title in METHODS.items()
    )
    body_table = "\n".join(
        f"| {value['label']} | {value['combinations']} | {value['trainingGroups']} | "
        f"{value['heldout']['policies']['learned']['passes']}/{value['heldout']['groups']} |"
        for value in summary["byBody"].values()
    )
    interface_list = "、".join(INTERFACE_TYPES.values())
    specs = []
    for example in summary["examples"]:
        side = "留出" if example["split"] == "test" else "训练"
        method = METHODS.get(example["sourcePolicy"], example["sourcePolicy"])
        dims = " × ".join(f"{d:.2f}" for d in example["sizeMm"])
        name = f"{BODY_TYPES[example['body']]} ＋ {INTERFACE_TYPES[example['interface']]}"
        specs.append(f"- [{name}]({example['file']}) · {side}的 {method} · {dims} mm")
    residual = summary["failureAudit"]
    checked = ""
    if residual is not None:
        checked = (
            f"对学习策略未通过的 {residual['failedByPolicy']} 组继续实际构建并验收剩余编辑组合。"
            f"补充构建 {residual['additionalCadBuilds']} 个候选，"
            f"其中 {residual['withPassingCombination']} 组找到合格组合，"
            f"{residual['noPassingCombination']} 组在本轮动作范围内没有合格组合。"
            " [逐案复核数据](failure-audit.json)\n\n"
        )
    title = "# AI-CAD 复杂曲面组合训练" + (" · 冒烟检查" if summary["smoke"] else "")
    text = f"""{title}

## 旧五类曲面的通过率验收

{gate_section(summary['gate'])}

## 100 种机械组合

此次以十种曲面主体组合十种实际加工界面，形成 **{summary['combinations']} 种**结构族。每族 {summary['trainingPerFamily']} 组训练、{summary['heldoutPerFamily']} 组留出，合计 **{summary['trainingGroups']:,} 组训练和 {summary['heldoutGroups']:,} 组留出**。按实际生成尺寸及几何变化参数去除标签和随机种子后，共 {summary['uniqueTaskGeometries']:,} 套不同参数。起始 BRep 的包络、体积和面类型组合也分别核对，得到 {summary['distinctMeasuredStockDescriptors']:,} 套不同测量描述。

训练实际检查 {summary['trainingCandidateBuilds']:,} 个 BRep 候选，留出另检查 {summary['heldoutCandidateBuilds']:,} 个。每个工况的不同建模编辑掩码独立构建，同工况同掩码的物理结果供比较策略共享。六轮 Q 值更新使用真实状态转移，共更新 **{summary['qUpdates']:,}** 次。留出在权重冻结后执行。

| 曲面主体 | 组合数 | 训练工况 | 学习策略留出通过 |
| --- | ---: | ---: | ---: |
{body_table}

安装界面包括{interface_list}。主体变化来自不同样条截面及纵向演化，接口变化来自实际孔、槽和定位切除几何。通过条件包含实体有效性、曲面证据、接口净空及支撑、底座厚度、整体包络与轴向到达范围。

## 同一留出上的策略比较

| 策略 | 通过 | 轨迹访问的候选 | 平均每组候选 |
| --- | ---: | ---: | ---: |
{candidate_table}

四步学习策略与四步规则共用动作和预算。逐案比较中，学习策略新增通过 {deltas['extraPasses']} 组，少通过 {deltas['lostPasses']} 组，净变化 {deltas['netPasses']:+d} 组。实际检查过的组合中，{test['observedFeasibleGroups']}/{test['groups']} 组至少出现一个通过候选。

下表是各策略在同一留出集上，按允许编辑步数累计通过的工况数。零步表示检查原始 BRep，三步规则的路径预算止于三步。

| 策略 | 零步 | 一步内 | 两步内 | 三步内 | 四步内 |
| --- | ---: | ---: | ---: | ---: | ---: |
{depth_table}

{checked}## 实际 STEP 样件

{chr(10).join(specs)}

以上 {len(specs)} 件从对应工况和动作重建并重新导入 STEP，检查闭合有效实体、包络与体积，并逐面读取 B 样条或 Bézier 主曲率。单件示范对应一个实际主体和接口，几何验证以本轮合成工况所定义的约束为准。

[完整证据 ZIP]({summary['archive']}) · [数据汇总](summary.json) · [冻结权重](curved-combination-policy.json)
"""
    (out / "report.md").write_text(text, encoding="utf-8")


def archive(out, summary, sources, evidence, gate_path):
    files = {name: out / name for name in (
        "report.md", "summary.json", "curved-combination-policy.json",
        *evidence, *(spec["file"] for spec in summary["examples"]),
    )}
    if summary["failureAudit"] is not None:
        files["failure-audit.json"] = out / "failure-audit.json"
        files["experiment-source/audit_holdout.py"] = HERE / "audit_holdout.py"
    for source in [*map(Path, sources), Path(__file__)]:
        files[f"experiment-source/{source.name}"] = source
    files["replay/curved-surface-training/surface_report.py"] = CURVES / "surface_report.py"
    if gate_path is not None:
        for path in (out / "gate").rglob("*"):
            if path.is_file():
                files[path.relative_to(out).as_posix()] = path
        for path in (gate_path.parent / "cases").rglob("*.json"):
            files[f"gate/cases/{path.relative_to(gate_path.parent / 'cases').as_posix()}"] = path
        for name in ("lift_existing.py", "repair_geometry.py", "lift_report.py"):
            if (HERE / name).is_file():
                files[f"experiment-source/{name}"] = HERE / name
        for name in ("run-curved.py", "flow_surfaces.py", "blade_surfaces.py", "shell_surfaces.py"):
            files[f"replay/curved-surface-training/{name}"] = CURVES / name
        previous_weights = CURVES / "run-hard-200/curved-edit-policy.json"
        assert sha256(previous_weights.read_bytes()).hexdigest() == summary["gate"]["previousPolicySha256"]
        files["replay/curved-surface-training/run-hard-200/curved-edit-policy.json"] = previous_weights
        for directory in ("run-200/checkpoints", "run-hard-200/trials"):
            for path in (CURVES / directory).rglob("*.json"):
                files[f"replay/curved-surface-training/{path.relative_to(CURVES).as_posix()}"] = path
        support = CURVES / "run-200/source-dependencies/run-training.py"
        if support.is_file():
            files["replay/curved-surface-training/run-200/source-dependencies/run-training.py"] = support

    target = out / summary["archive"]
    scratch_path = target.with_suffix(".zip.tmp")
    with ZipFile(scratch_path, "w", ZIP_DEFLATED, compresslevel=6) as bundle:
        for name, path in files.items():
            bundle.write(path, name)
    with ZipFile(scratch_path) as bundle:
        assert bundle.testzip() is None and set(bundle.namelist()) == set(files)
        assert sha256(bundle.read("curved-combination-policy.json")).hexdigest() == summary["weightsSha256"]
        for name in files:
            if name.endswith(".py"):
                compile(bundle.read(name), name, "exec")
        for name in evidence:
            records = json.loads(bundle.read(name))
            assert len(records["train"]) == summary["trainingPerFamily"] * len(INTERFACE_TYPES)
            assert len(records["test"]) == summary["heldoutPerFamily"] * len(INTERFACE_TYPES)
    scratch_path.replace(target)
    print(f"VERIFIED {target.name} sha256={sha256(target.read_bytes()).hexdigest()}", flush=True)


def deliver(out, train_rows, test_rows, weights, gate_path, sources):
    out = Path(out)
    gate_path = Path(gate_path) if gate_path else None
    count = len(BODY_FAMILIES)
    n_train, extra_train = divmod(len(train_rows), count)
    n_test, extra_test = divmod(len(test_rows), count)
    assert count == 100 and extra_train == extra_test == 0 and n_train > 0 and n_test > 0
    assert gate_path is None or (n_train, n_test) == (20, 3)
    inputs, stock_geometries, signatures = set(), set(), set()
    verify_split(train_rows, "train", TRAIN_METHODS, n_train, inputs, stock_geometries, signatures)
    verify_split(test_rows, "test", METHODS, n_test, inputs, stock_geometries, signatures)
    store = (out / "curved-combination-policy.json").read_bytes()
    assert json.loads(store) == json.loads(json.dumps(weights))
    assert weights["editBudget"] == 4 and len(weights["actions"]) == 4
    derived_updates = weights["epochs"] * sum(
        row["policies"][method]["builds"] - 1 for row in train_rows for method in TRAIN_METHODS
    )
    assert weights["updates"] == derived_updates

    if gate_path:
        gate = json.loads(gate_path.read_bytes())
        for key in ("legacy", "fresh"):
            result = gate[key]
            assert result["enhancedPasses"] > max(result["originalQPasses"], result["originalRulePasses"]), key
        folder = out / "gate"
        folder.mkdir(exist_ok=True)
        shutil.copyfile(gate_path, folder / "lift-summary.json")
        for name in ("report.md", "legacy-summary.json", "fresh-summary.json", "replayed-specimens.json"):
            if (gate_path.parent / name).is_file():
                shutil.copyfile(gate_path.parent / name, folder / name)
        if (gate_path.parent / "examples").is_dir():
            shutil.copytree(gate_path.parent / "examples", folder / "examples", dirs_exist_ok=True)
    else:
        gate = None

    train_by_body, test_by_body, test_by_interface = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in train_rows:
        train_by_body[row["task"]["body"]].append(row)
    for row in test_rows:
        test_by_body[row["task"]["body"]].append(row)
        test_by_interface[row["task"]["interface"]].append(row)
    (out / "evidence").mkdir(exist_ok=True)
    evidence, specimens, body_groups, used_interfaces = [], [], {}, set()
    for body, label in BODY_TYPES.items():
        name = f"evidence/{body}.json"
        training, heldout = train_by_body[body], test_by_body[body]
        write_json(out / name, {"body": body, "label": label, "train": training, "test": heldout})
        evidence.append(name)
        specimen = export_specimen(out, body, heldout, training, used_interfaces)
        if specimen:
            specimens.append(specimen)
        body_groups[body] = {
            "label": label, "combinations": len({row["family"] for row in training}),
            "trainingGroups": len(training), "heldout": statistics(heldout, METHODS), "example": specimen,
        }
    training = statistics(train_rows, TRAIN_METHODS)
    heldout = statistics(test_rows, METHODS)
    audit_path = out / "failure-audit.json"
    audit_summary = None
    if audit_path.is_file():
        audit = json.loads(audit_path.read_bytes())
        assert audit["totalHeldOut"] == len(test_rows)
        assert audit["failedByPolicy"] == len(test_rows) - heldout["policies"]["learned"]["passes"]
        residual_signatures = {row["signature"] for row in test_rows if not row["policies"]["learned"]["passes"]}
        assert residual_signatures == {row["signature"] for row in audit["cases"]}
        audit_summary = {key: value for key, value in audit.items() if key != "cases"}
    summary = {
        "failureAudit": audit_summary,
        "smoke": gate is None, "combinations": count,
        "bodyTypes": BODY_TYPES, "interfaceTypes": INTERFACE_TYPES,
        "trainingPerFamily": n_train, "heldoutPerFamily": n_test,
        "trainingGroups": len(train_rows), "heldoutGroups": len(test_rows),
        "uniqueTaskGeometries": len(inputs), "distinctMeasuredStockDescriptors": len(stock_geometries),
        "trainingCandidateBuilds": training["uniqueCandidateBuilds"], "heldoutCandidateBuilds": heldout["uniqueCandidateBuilds"],
        "qUpdates": weights["updates"], "epochs": weights["epochs"], "weightsSha256": sha256(store).hexdigest(),
        "training": training, "heldout": heldout, "gate": gate, "byBody": body_groups,
        "byInterface": {key: {"label": label, **statistics(test_by_interface[key], METHODS)}
                        for key, label in INTERFACE_TYPES.items()},
        "examples": specimens,
        "archive": f"AI-CAD-surface-expansion-100-{len(train_rows)}.zip",
    }
    write_json(out / "summary.json", summary)
    write_report(out, summary)
    archive(out, summary, sources, evidence, gate_path)
    print(json.dumps({"trainingGroups": len(train_rows), "heldoutGroups": len(test_rows),
                      "heldout": heldout, "stepSamples": len(specimens)}, ensure_ascii=False), flush=True)
    return summary
