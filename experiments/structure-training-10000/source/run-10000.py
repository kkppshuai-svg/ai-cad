"""Continue the 100-family AI-CAD policy on 10,000 new engineering tasks."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from subprocess import check_output
import sys


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "scripts"))
SOURCE_DIRS = ("structure-training-2500", "structure-training-3000", "structure-training-50",
               "structure-training-20", "structure-training-200")
for folder in SOURCE_DIRS:
    sys.path.append(str(HERE.parent / folder))
previous = import_module("run-2500")
core, verifier = previous.core, previous.last
read = previous.read
MODULES = previous.MODULES
TRAIN, HELDOUT = 100, 12
PRIOR_TOTALS = 100, 10000, 23573


def capture_seed(prior, kernel_revision):
    policy_path = prior / "candidate-policy.json"
    policy_bytes = policy_path.read_bytes()
    weight = read(policy_path)
    expected = (len(weight["families"]), weight["trainingGroups"], weight["rewardUpdates"])
    if expected != PRIOR_TOTALS:
        raise ValueError(f"expected the completed 100-family seed, got {expected}")
    history = read(prior / "seed.json")["previousTaskIndex"]
    task_index, latest = {}, {}
    for family, policy in weight["families"].items():
        result = read(prior / "families" / f"{family}.json")
        assert result["q"] == policy["q"] and result["actions"] == policy["actions"], family
        task_index[family] = history.get(family, []) + [row["task"] for row in result["training"] + result["test"]]
        latest[family] = [{key: row[key] for key in ("state", "task", "attempts")} for row in result["test"]]
    assert sum(map(len, latest.values())) == 816
    return {"weight": weight, "sourcePolicySha256": sha256(policy_bytes).hexdigest(),
            "baseGitCommit": kernel_revision, "previousTaskIndex": task_index, "latestHeldout": latest}


def supporting_sources():
    sources = [Path(__file__)] + previous.base_sources()
    helpers = ("fresh_10000", "fresh_tasks")
    return list(dict.fromkeys(sources + [Path(import_module(helper).__file__) for helper in helpers]))


def collect_jobs(modules, out, seed):
    from fresh_10000 import make_task

    stamp = sha256((out / "seed.json").read_bytes())
    stamp.update(version("cadquery").encode("ascii"))
    for path in sorted((REPO / "scripts").rglob("*.py")):
        stamp.update(path.relative_to(REPO).as_posix().encode("utf-8"))
        stamp.update(path.read_bytes())
    for path in supporting_sources():
        stamp.update(path.read_bytes())
    common = stamp.digest()

    families, workers, done = {}, {}, {}
    for module_name in modules:
        module = import_module(module_name)
        source = Path(module.__file__).read_bytes()
        if module_name == "mount_focus":
            source += Path(import_module("mount_upgrade").__file__).read_bytes()
            source += Path(import_module("extended_mount").__file__).read_bytes()
        digest = sha256(common + source).hexdigest()
        for key, family in module.FAMILIES.items():
            if module_name == "production_families" and key == "mount":
                continue
            assert key not in families, key
            initial = seed["weight"]["families"][key]
            assert list(family["actions"]) == initial["actions"], key
            train = [make_task(module_name, key, family, i, "train") for i in range(TRAIN)]
            test = [make_task(module_name, key, family, i, "test") for i in range(HELDOUT)]
            train_ids, test_ids = (set(map(core.canonical, rows)) for rows in (train, test))
            old_ids = set(map(core.canonical, seed["previousTaskIndex"][key]))
            assert (len(train_ids), len(test_ids)) == (TRAIN, HELDOUT), key
            assert not train_ids & test_ids and not (train_ids | test_ids) & old_ids, key
            training_states = {str(family["state"](case)) for case in train}
            testing_states = {str(family["state"](case)) for case in test}
            assert testing_states <= training_states, (key, testing_states - training_states)
            families[key] = family
            checkpoint = out / "families" / f"{key}.json"
            if checkpoint.is_file():
                row = read(checkpoint)
                if row["signature"] == digest and (out / row["example"]["file"]).is_file():
                    done[key] = row
                    continue
            workers[key] = module_name, digest, {"train": train, "test": test, "previousPolicy": initial}
    return families, workers, done


def run_workers(jobs, results, out, workers):
    if not jobs:
        return
    errors = []
    with ProcessPoolExecutor(max_workers=workers) as executor:
        submitted = {executor.submit(core.train_family, module, key, out, digest, setup): key
                     for key, (module, digest, setup) in jobs.items()}
        for future in as_completed(submitted):
            key = submitted[future]
            try:
                result = future.result()
            except Exception as exc:
                errors.append(exc)
                print(f"FAILED {key}: {exc}", flush=True)
                continue
            results[key] = result
            print(f"DONE {len(results)} {key} {result['updates']} updates "
                  f"{result['metrics']['learned']['passes']}/{HELDOUT} held out", flush=True)
    if errors:
        raise ExceptionGroup("CAD family training failed", errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    seed_flags = parser.add_mutually_exclusive_group(required=True)
    seed_flags.add_argument("--prior", type=Path, help="directory of the preceding 100-family training run")
    seed_flags.add_argument("--seed", type=Path, help="frozen seed.json from the evidence archive")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--modules", nargs="+", choices=MODULES, default=MODULES)
    args = parser.parse_args()
    if args.workers < 1 or len(set(args.modules)) != len(args.modules):
        parser.error("a positive worker count and unique modules are required")
    out = args.out.resolve()
    if args.prior and args.prior.resolve() == out:
        parser.error("choose an output directory separate from the prior run")
    (out / "families").mkdir(parents=True, exist_ok=True)
    seed_file = out / "seed.json"
    if args.prior:
        revision = check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        core.write_json(seed_file, capture_seed(args.prior, revision))
    elif args.seed.resolve() != seed_file:
        seed_file.write_bytes(args.seed.read_bytes())
    seed = read(seed_file)
    families, jobs, results = collect_jobs(args.modules, out, seed)
    print(f"CHECKPOINT retained={len(results)} pending={len(jobs)}", flush=True)
    run_workers(jobs, results, out, args.workers)
    for key in families:
        verifier.audit(results[key], seed["weight"]["families"][key], seed["previousTaskIndex"][key],
                       train_size=TRAIN, holdout_size=HELDOUT)

    if set(args.modules) == set(MODULES):
        from delivery_10000 import deliver

        assert len(families) == 100 and set(families) == set(seed["weight"]["families"])
        auxiliary = ("mount_upgrade", "extended_mount", "audit_delivery", "experiment_report")
        sources = supporting_sources() + [Path(import_module(name).__file__) for name in MODULES + auxiliary]
        deliver(out, seed, families, [results[key] for key in families], seed["baseGitCommit"],
                list(dict.fromkeys(sources)))


if __name__ == "__main__":
    main()
