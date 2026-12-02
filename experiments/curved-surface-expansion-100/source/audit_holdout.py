"""Check whether any allowed edit combination can rescue held-out failures."""

from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from train_surface_expansion import ACTIONS, CadCase, initialize, load, write_json


def search(row):
    case = CadCase(row["task"])
    measured = dict(row["attempts"])
    initial = set(measured)
    for mask in range(1 << len(ACTIONS)):
        if mask & 4 and not row["task"]["shift"]:
            continue
        if str(mask) not in measured:
            measured[str(mask)] = case.inspect(mask)
    feasible = [int(mask) for mask, item in measured.items() if item["passed"]]
    return {
        "family": row["family"], "index": row["index"], "task": row["task"],
        "signature": row["signature"], "bestMasks": feasible,
        "additionalBuilds": len(set(measured)-initial), "attempts": measured,
        "failedChecksAtLearnedEnd": [
            key for key, ok in row["attempts"][str(row["policies"]["learned"]["mask"])]["checks"].items()
            if not ok
        ],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    config = parser.parse_args()
    rows = [load(file) for file in sorted((config.run/"checkpoints"/"test").glob("*.json"))]
    assert len(rows) == 300
    failures = [row for row in rows if not row["policies"]["learned"]["passes"]]
    with ProcessPoolExecutor(max_workers=config.workers, initializer=initialize) as pool:
        proof = list(pool.map(search, failures))
    metrics = {
        "totalHeldOut": len(rows),
        "failedByPolicy": len(failures),
        "withPassingCombination": sum(bool(row["bestMasks"]) for row in proof),
        "noPassingCombination": sum(not row["bestMasks"] for row in proof),
        "additionalCadBuilds": sum(row["additionalBuilds"] for row in proof),
        "failedGateCounts": dict(Counter(key for row in proof for key in row["failedChecksAtLearnedEnd"])),
        "cases": proof,
    }
    write_json(config.run/"failure-audit.json", metrics)
    print({k:v for k,v in metrics.items() if k != "cases"}, flush=True)


if __name__ == "__main__":
    main()
