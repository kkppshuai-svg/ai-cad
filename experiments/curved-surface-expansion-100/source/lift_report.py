"""Rebuild rescued CAD specimens and render a paired validation report."""

from importlib import import_module
from pathlib import Path

import cadquery as cq

from lift_existing import BASE, CORE, CURVES, HERE, SOURCE_MODULE, load, metric
from repair_geometry import recipe, replace_builders
from surface_report import find_curvature


LABELS = {
    "spline_reducer_pipe": "变截面弯管",
    "twisted_offset_diffuser": "扭转偏心风道",
    "variable_twist_blade": "扭转叶片",
    "asymmetric_protective_shell": "偏置防护罩",
    "variable_curvature_guide_saddle": "变曲率鞍座",
}


def rebuild(output, row):
    family = row["family"]
    strategy = row["enhanced"]["method"]
    game = BASE.evidence_family(import_module(SOURCE_MODULE[family]).FAMILIES[family])
    result = row["realGeometryFallback"][strategy]
    mask = result.get("mask", 7)
    # export_example reconstructs and validates the saved measurements, then
    # re-imports the actual STEP and compares the solid count and volume.
    key = family
    entry = {"task": row["task"], "attempts": {mask: result}, "index": row["index"]}
    if strategy == "all_three_edits":
        specimen = CORE.export_example(output, key, game, entry, mask)
    else:
        edit, module, builders, chosen = next(
            choice for choice in recipe(family, row["task"], row["realGeometryFallback"]["all_three_edits"])
            if choice[0] == strategy
        )
        assert edit == strategy and chosen == mask
        with replace_builders(module, **builders):
            specimen = CORE.export_example(output, key, game, entry, mask)
    shape = cq.importers.importStep(str(output / specimen["file"])).val()
    curvature = find_curvature(shape)
    assert curvature and shape.isValid()
    return {
        **specimen, "family": family, "repair": strategy, "label": LABELS[family],
        "curvature": curvature, "geometry": result["geometry"],
    }


def build_report(out):
    summary = load(out / "lift-summary.json")
    datasets = ("legacy", "fresh")
    rows = {split: [load(path) for path in sorted((out/"cases"/split).glob("*.json"))]
            for split in datasets}
    for split in datasets:
        assert metric(rows[split]) == {k:v for k,v in summary[split].items() if k != "byFamily"}
    known = {
        (case["family"], case["index"]): case
        for case in (load(path) for path in (CURVES / "run-200/checkpoints/test").glob("*.json"))
    }
    assert all(row["task"] == known[row["family"], row["index"]]["task"] for row in rows["legacy"])
    assert all(row["originalMasks"] == known[row["family"], row["index"]]["attempts"] for row in rows["legacy"])
    assert len(rows["legacy"]) == 60 and len(rows["fresh"]) == 40
    assert all(len({CORE.canonical(case["task"]) for case in rows["fresh"] if case["family"] == family}) == 8
               for family in SOURCE_MODULE)
    sample_rows = {}
    for split in datasets:
        for row in rows[split]:
            if row["enhanced"]["passes"] and not row["originalPolicies"]["trained"]["passes"]:
                family = row["family"]
                current = sample_rows.get(family)
                if current is None or (current["enhanced"]["method"] == "all_three_edits"
                                       and row["enhanced"]["method"] != "all_three_edits"):
                    sample_rows[family] = row
    assert set(sample_rows) == set(SOURCE_MODULE)
    samples = [rebuild(out, sample_rows[family]) for family in SOURCE_MODULE]
    CORE.write_json(out/"replayed-specimens.json",samples)
    scores = []
    for split, lbl in zip(datasets, ("历史留出工况", "独立新工况")):
        s = summary[split]
        n = s["groups"]
        scores.append(f"| {lbl} | {s['originalQPasses']}/{n} | {s['originalRulePasses']}/{n} | "
                      f"{s['enhancedPasses']}/{n} | {s['rescuedByThirdEdit']} | {s['rescuedByLocalGeometry']} | "
                      f"{s['originalPolicyBuilds']} → {s['enhancedPolicyBuilds']} |")
    excerpts = "\n".join(f"- [{sample['label']}]({sample['file']}) · {sample['solidCount']} 个有效实体"
                        for sample in samples)
    report = f"""# AI-CAD 复杂曲面通过率验证

沿用原 Q-learning 权重和工程验收。先验证第三个真实编辑的组合；仍失败时，按照约束调整曲面本身，包括流道喉口与中段偏移、壳体冠部内腔、鞍座曲率半径和叶尖弦长。所有候选都由 CadQuery/OpenCascade 构建后，按原工况的量规、包络和配合要求重新验收。

| 工况集 | 原 Q 策略 | 原规则修复 | 改进后 | 第三步新增通过 | 曲面重拟合新增通过 | 策略构建次数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(scores)}

历史工况对照复用上轮已保存的 BRep 测量，补救候选现场重建。独立新工况每类选原生成器的第 80–87 组，按连续索引整批测试。原策略与改进后策略使用同一组各工况的真实测量。两批中原来可通过的工况在改进后均通过。

两批各剩 1 个未通过的开口鞍座工况。该工况要求同一横向位置的净空低于需保留的地板高度。在当前开口通道结构下保留失败判定。

## 通过修复的 STEP 样件

{excerpts}

样件按逐案证据复建为真实 BRep，经 STEP 回读核对实体数与体积，并核查样件上的双曲率曲面。

[配对验证数据](lift-summary.json) · [样件回读证据](replayed-specimens.json)
"""
    (out/"report.md").write_text(report,encoding="utf-8")
    print(f"CHECKED {len(samples)} rescued STEP specimens", flush=True)


if __name__ == "__main__":
    build_report(HERE/"pass-lift")
