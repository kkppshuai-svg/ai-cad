"""Pair an enhanced geometry-repair strategy with the saved two-edit policy."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
CURVES = HERE.parent / "curved-surface-training"
sys.path.insert(0, str(CURVES))
sys.path.append(str(CURVES / "run-200/source-dependencies"))
BASE = import_module("run-curved")
CORE = import_module("run-training")
SOURCE_MODULE = {key: name for name in BASE.MODULES
                 for key in import_module(name).FAMILIES}
WEIGHTS = CURVES / "run-hard-200/curved-edit-policy.json"
OLD = CURVES / "run-200/checkpoints/test"
SIGNATURE = sha256(
    b"".join((path.read_bytes() for path in (
        Path(__file__), HERE / "repair_geometry.py", WEIGHTS,
        CURVES / "run-curved.py", CURVES / "flow_surfaces.py",
        CURVES / "shell_surfaces.py", CURVES / "blade_surfaces.py",
    )))
).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def candidate(game, task, mask):
    evidence = CORE.assess(game, task, mask)[0]
    assert evidence["passed"] == all(evidence["checks"].values())
    return evidence


def run_case(source, output):
    from repair_geometry import recipe, replace_builders

    name, index, task = (source[key] for key in ("family", "index", "task"))
    family = import_module(SOURCE_MODULE[name]).FAMILIES[name]
    game = BASE.evidence_family(family)
    state = str(family["state"](task))
    assert state == source.get("state", state)
    signature = sha256((SIGNATURE + CORE.canonical(source)).encode()).hexdigest()
    if output.exists():
        old_result = load(output)
        if old_result["signature"] == signature:
            return old_result
    weights = load(WEIGHTS)["families"][name]
    from_archive = "attempts" in source
    attempts = source["attempts"] if from_archive else {
        str(mask): candidate(game, task, mask) for mask in BASE.MASKS
    }
    assert all(a["passed"] == all(a["checks"].values()) for a in attempts.values())
    paths = {
        key: BASE.trajectory(key, family, state, weights, lambda mask: attempts[str(mask)])
        for key in ("trained", "repair")
    }
    baseline = paths["trained"]
    extra = {}
    enhanced = {"passes": baseline["passes"], "method": "two_edit_policy",
                "trace": list(map(str, baseline["path"])), "builds": baseline["builds"]}
    if not baseline["passes"]:
        extra["all_three_edits"] = candidate(game, task, 7)
        enhanced["trace"].append("all_three_edits")
        if extra["all_three_edits"]["passed"]:
            enhanced.update(passes=True, method="all_three_edits")
        else:
            for edit, module, builders, mask in recipe(name, task, extra["all_three_edits"]):
                enhanced["trace"].append(edit)
                try:
                    with replace_builders(module, **builders):
                        result = candidate(game, task, mask)
                    extra[edit] = {"mask": mask, **result}
                except (AssertionError, ValueError, RuntimeError) as error:
                    extra[edit] = {"mask": mask, "passed": False,
                                   "error": str(error), "errorType": type(error).__name__}
                    continue
                if result["passed"]:
                    enhanced.update(passes=True, method=edit)
                    break
        enhanced["builds"] += len(extra)
    row = {"family": name, "index": index, "task": task, "state": state,
           "signature": signature, "baselineEvidence": "saved" if from_archive else "regenerated",
           "originalMasks": attempts, "originalPolicies": paths,
           "realGeometryFallback": extra, "enhanced": enhanced,
           "twoEditFeasible": any(item["passed"] for item in attempts.values())}
    CORE.write_json(output, row)
    return row


def metric(rows):
    return {
        "groups": len(rows),
        "originalQPasses": sum(row["originalPolicies"]["trained"]["passes"] for row in rows),
        "originalRulePasses": sum(row["originalPolicies"]["repair"]["passes"] for row in rows),
        "oldTwoEditOraclePasses": sum(row["twoEditFeasible"] for row in rows),
        "enhancedPasses": sum(row["enhanced"]["passes"] for row in rows),
        "rescuedByThirdEdit": sum(row["enhanced"]["method"] == "all_three_edits" for row in rows),
        "rescuedByLocalGeometry": sum(row["enhanced"]["passes"] and row["enhanced"]["method"]
                                      not in ("all_three_edits", "two_edit_policy") for row in rows),
        "originalPolicyBuilds": sum(row["originalPolicies"]["trained"]["builds"] for row in rows),
        "enhancedPolicyBuilds": sum(row["enhanced"]["builds"] for row in rows),
        "candidateRebuilds": sum((7 if row["baselineEvidence"] == "regenerated" else 0)
                                 + len(row["realGeometryFallback"]) for row in rows),
        "remainingFailures": [[row["family"], row["index"]] for row in rows
                              if not row["enhanced"]["passes"]],
        "repairMethods": dict(Counter(row["enhanced"]["method"] for row in rows
                                       if row["enhanced"]["passes"])),
    }


def run_group(out, key, sources, workers):
    folder = out / "cases" / key
    folder.mkdir(exist_ok=True, parents=True)
    rows = []
    with ProcessPoolExecutor(max_workers=workers, initializer=BASE.initialize,
                             initargs=(CURVES / "run-200/source-dependencies", None)) as executor:
        futures = {
            executor.submit(run_case, row, folder / f"{row['family']}-{row['index']:03}.json"):
                (row["family"], row["index"]) for row in sources
        }
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            if len(rows) % 10 == 0 or len(rows) == len(sources):
                print(f"LIFT {key} {len(rows)}/{len(sources)}", flush=True)
    rows.sort(key=lambda row: (row["family"], row["index"]))
    stats = metric(rows)
    stats["byFamily"] = {name: metric([row for row in rows if row["family"] == name])
                         for name in SOURCE_MODULE}
    CORE.write_json(out / f"{key}-summary.json", stats)
    print(f"LIFT {key} " + json.dumps({k:v for k,v in stats.items() if k != "byFamily"}), flush=True)
    return stats


def fresh_cases(offset, count, prior):
    sources = []
    # Exclude all saved train and holdout requirements from both earlier campaigns.
    archives = [path for split in ("train", "test")
                for path in (CURVES / "run-200/checkpoints" / split).glob("*.json")]
    archives += [path for split in ("train", "test")
                 for path in (CURVES / "run-hard-200/trials" / split).glob("*.json")]
    seen = {(row["family"], CORE.canonical(row["task"])) for row in prior}
    for path in archives:
        row = load(path)
        seen.add((row["family"], CORE.canonical(row["task"])))
    for name, mod in SOURCE_MODULE.items():
        family = import_module(mod).FAMILIES[name]
        for i in range(offset, offset+count):
            task = family["task"](i, "test")
            key = name, CORE.canonical(task)
            assert key not in seen, (name, i, "task repeated")
            seen.add(key)
            sources.append({"family": name, "index": i, "task": task})
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "pass-lift")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--fresh-count-per-family", type=int, default=8)
    parser.add_argument("--fresh-start-index", type=int, default=80)
    parser.add_argument("--legacy-only", action="store_true")
    args = parser.parse_args()
    if args.workers < 1 or not 64 <= args.fresh_start_index < 200:
        parser.error("positive workers and fresh start index 64–199 required")
    if not 1 <= args.fresh_count_per_family <= 200-args.fresh_start_index:
        parser.error("fresh batch exceeds factory bounds")
    old_rows = [load(path) for path in sorted(OLD.glob("*.json"))]
    assert len(old_rows) == 60 and set(row["family"] for row in old_rows) == set(SOURCE_MODULE)
    assert all(len(row["attempts"]) == 7 for row in old_rows)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = {"sourceStamp": SIGNATURE, "previousPolicySha256": sha256(WEIGHTS.read_bytes()).hexdigest(),
              "legacy": run_group(out, "legacy", old_rows, args.workers)}
    if not args.legacy_only:
        tasks = fresh_cases(args.fresh_start_index, args.fresh_count_per_family, old_rows)
        result["fresh"] = run_group(out, "fresh", tasks, args.workers)
    CORE.write_json(out/"lift-summary.json",result)


if __name__ == "__main__":
    main()
