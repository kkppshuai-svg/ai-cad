"""Build, train and compare real BRep surface-and-mount configurations."""

from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import math
import random
import sys

from curved_bodies import BODY_TYPES, make_body
from mount_interfaces import INTERFACE_TYPES, mount_body


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "scripts"))
ACTIONS = ("straighten_curve", "shorten_curve", "align_mount", "reinforce_mount")
FAMILIES = [(body, interface) for body, interface in product(BODY_TYPES, INTERFACE_TYPES)]
SEED = 482763
EPOCHS = 6
BUDGET = 4
# Envelope, height, alignment, stock and restricted axial reach.
REQUIREMENTS = (
    (1, 1, 1, 1, 0), (1, 0, 1, 1, 0), (1, 1, 1, 0, 0),
    (0, 1, 1, 1, 0), (1, 1, 0, 1, 0), (1, 0, 1, 0, 0),
    (0, 0, 1, 1, 0), (1, 0, 0, 1, 0), (0, 1, 1, 0, 0),
    (1, 1, 0, 0, 1), (0, 0, 1, 0, 0), (0, 0, 0, 0, 0),
)
BASELINES = ("stock", "fixed", "repair3", "repair", "learned")


def write_json(path, data):
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))+"\n",
                       encoding="utf-8")
    scratch.replace(path)


def load(path):
    return json.loads(path.read_bytes())


def identity(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def family_id(body, interface):
    return f"{body}--{interface}"


def task_for(body, interface, split, index):
    key = family_id(body, interface)
    stream = int.from_bytes(sha256(f"{SEED}:{key}:{split}:{index}".encode()).digest()[:8], "big")
    rng = random.Random(stream)
    rotate = int.from_bytes(sha256(key.encode()).digest()[:2], "little")
    envelope, compact, alignment, thick, rigid_reach = REQUIREMENTS[
        (rotate + index + (4 if split == "test" else 0)) % len(REQUIREMENTS)
    ]
    length = rng.uniform(26, 42)
    return {
        "body": body, "interface": interface,
        "length": round(length, 5), "width": round(rng.uniform(11, 15.6), 5),
        "depth": round(rng.uniform(8, 11.3), 5), "drift": round(rng.uniform(1.15, 2.9), 5),
        "twist": round(rng.uniform(.16, .37), 6), "bulge": round(rng.uniform(.16, .29), 6),
        "shift": round(rng.uniform(0.95, 1.85), 5) if alignment else 0.0,
        "min_stock": round(rng.uniform(4.6, 5.15), 4) if thick else round(rng.uniform(3.15, 3.47), 4),
        "core_envelope_factor": round(rng.uniform(.956, .979), 6) if envelope else 1.075,
        "total_height_limit": round(length + (rng.uniform(2.05, 2.85) if compact else rng.uniform(6.2, 7.4)), 5),
        "min_reach": round(length*(.92 if rigid_reach else .82), 5),
        "evaluation_seed": stream,
    }


def available(task, mask):
    return [i for i in range(len(ACTIONS)) if not (mask & (1 << i)) and (i != 2 or task["shift"])]


class CadCase:
    def __init__(self, task):
        self.task = task
        self.bodies = {}
        self.results = {}
        self.parts = {}
        _, box = self.body(0)
        self.allowed_width = max(box.xlen, box.ylen) * task["core_envelope_factor"]

    def body(self, mask):
        from cadquery_build import precise_bounds

        key = mask & 3
        if key not in self.bodies:
            solid = make_body(self.task["body"], self.task, straighten=bool(key & 1), shorten=bool(key & 2))
            self.bodies[key] = solid, precise_bounds(solid)
        return self.bodies[key]

    def inspect(self, mask):
        if mask in self.results:
            return self.results[mask]

        from cadquery_build import precise_bounds

        body, bounds = self.body(mask)
        part, checked, measured = mount_body(self.task["interface"], body, self.task,
                                              align=bool(mask & 4), reinforce=bool(mask & 8))
        total = precise_bounds(part)
        kinds = Counter(face.geomType() for face in part.Faces())
        volume = part.Volume()
        checks = {**checked,
                  "valid_brep": part.isValid() and len(part.Solids()) == 1 and math.isfinite(volume) and volume > 0,
                  "spline_wall": kinds["BSPLINE"] + kinds["BEZIER"] > 0,
                  "core_envelope": max(bounds.xlen, bounds.ylen) <= self.allowed_width + 1e-5,
                  "total_height": total.zlen <= self.task["total_height_limit"] + 1e-5,
                  "required_reach": bounds.zmax >= self.task["min_reach"] - 1e-5}
        fact = {"checks": {k: bool(v) for k, v in checks.items()}, "passed": all(checks.values()),
                "volume_mm3": volume, "size_mm": [total.xlen, total.ylen, total.zlen],
                "core_size_mm": [bounds.xlen, bounds.ylen, bounds.zlen],
                "allowed_core_span_mm": self.allowed_width, "face_types": dict(kinds), "mount": measured}
        self.results[mask] = fact
        return fact


def states(task, mask, fact):
    flags = ",".join(key for key, ok in sorted(fact["checks"].items()) if not ok)
    return f"{mask}|{int(task['min_reach'] / task['length'] > .90)}|{flags}"


def heuristic(fact):
    checks = fact["checks"]
    alignment = not checks.get("interfaceClearance", True)
    stock = not checks.get("stockThickness", True)
    return [2 * (not checks["core_envelope"]), 2 * (not checks["total_height"]) - 3 * (not checks["required_reach"]),
            2 * alignment, 2 * stock]


def travel(case, method, policy=None):
    task = case.task
    rng = random.Random(task["evaluation_seed"] ^ 0xa5cfa2)
    path = [0]
    budget = 3 if method == "repair3" else BUDGET
    while True:
        mask = path[-1]
        fact = case.inspect(mask)
        moves = available(task, mask)
        if fact["passed"] or method == "stock" or len(path) == budget + 1 or not moves:
            return {"passes": fact["passed"], "path": path, "mask": mask, "builds": len(path)}

        guidance = heuristic(fact)
        if method == "fixed":
            action = moves[0]
        elif method == "explore":
            action = rng.choice(moves)
        elif method == "learned":
            scores = policy.get(states(task, mask, fact))
            if scores is None:
                action = max(moves, key=lambda i: guidance[i])
            else:
                action = max(moves, key=lambda i: (scores[i], guidance[i]))
        else:
            action = max(moves, key=lambda i: guidance[i])
        path.append(mask | (1 << action))


def initialize():
    from OCP.OSD import OSD_ThreadPool

    OSD_ThreadPool.DefaultPool_s(1)


def measure(job, policy):
    task, split, index, signature, path = job
    case = CadCase(task)
    methods = ("repair", "explore") if split == "train" else BASELINES
    policies = {method: travel(case, method, policy) for method in methods}
    record = {"family": family_id(task["body"], task["interface"]),
              "split": split, "index": index, "signature": signature, "task": task,
              "attempts": {str(mask): fact for mask, fact in sorted(case.results.items())},
              "policies": policies}
    write_json(path, record)
    return record


def campaign(pool, out, split, count, stamp, seen, policy=None):
    path = out / "checkpoints" / split
    path.mkdir(exist_ok=True, parents=True)
    records, jobs = [], []
    for index in range(count):
        for body, interface in FAMILIES:
            key = family_id(body, interface)
            task = task_for(body, interface, split, index)
            task_identity = identity([key, {k: v for k, v in task.items() if k != "evaluation_seed"}])
            assert task_identity not in seen, (key, index, split)
            seen.add(task_identity)
            signature = sha256(stamp+identity([split, index, task]).encode()).hexdigest()
            entry = path / f"{key}-{index:03d}.json"
            if entry.is_file():
                cached = load(entry)
                if cached["signature"] == signature:
                    records.append(cached)
                    continue
            jobs.append((task, split, index, signature, entry))

    # Shuffle only execution order. Q replay uses a separate, stable order.
    random.Random(SEED).shuffle(jobs)
    print(f"{split.upper()} total={len(records)+len(jobs)} reused={len(records)} pending={len(jobs)}", flush=True)
    futures = {pool.submit(measure, job, policy): job for job in jobs}
    errors = []
    for number, future in enumerate(as_completed(futures), 1):
        try:
            records.append(future.result())
        except Exception as exc:
            job = futures[future]
            errors.append(exc)
            print(f"FAILED {job[4].name}: {exc}", flush=True)
        if number % 50 == 0 or number == len(jobs):
            print(f"{split.upper()} verified={len(records)} of {count*len(FAMILIES)}", flush=True)
    if errors:
        raise ExceptionGroup(f"{split} task builds failed", errors)
    assert len(records) == count * len(FAMILIES)
    return sorted(records, key=lambda row: (row["family"], row["index"]))


def train(records):
    values, updates = {}, 0
    # Every update uses a measured successor with one additional physical edit.
    walks = []
    for row in records:
        for method in ("repair", "explore"):
            masks = row["policies"][method]["path"]
            walks.append((row, list(zip(masks, masks[1:]))))
    for epoch in range(EPOCHS):
        schedule = list(walks)
        random.Random(SEED + epoch).shuffle(schedule)
        for row, transitions in schedule:
            task, facts = row["task"], row["attempts"]
            for before, after in reversed(transitions):
                start, finish = facts[str(before)], facts[str(after)]
                action = (before ^ after).bit_length() - 1
                state = states(task, before, start)
                q = values.setdefault(state, [0.0]*len(ACTIONS))
                options = available(task, after)
                if finish["passed"]:
                    target = 8.0 - 0.35 * after.bit_count()
                elif after.bit_count() == BUDGET or not options:
                    target = -3.0
                else:
                    successor = values.get(states(task, after, finish), [0.0]*len(ACTIONS))
                    target = -0.7 + 0.88*max(successor[i] for i in options)
                q[action] += .10 * (target - q[action])
                updates += 1
    return {"format": "aicad-composed-surface-edit-v1", "actions": ACTIONS, "editBudget": BUDGET,
            "seed": SEED, "epochs": EPOCHS, "updates": updates, "values": values}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--gate", type=Path)
    cli.add_argument("--train-per-family", type=int, default=20)
    cli.add_argument("--test-per-family", type=int, default=3)
    cli.add_argument("--workers", type=int, default=8)
    cli.add_argument("--smoke", action="store_true")
    opts = cli.parse_args()
    assert len(BODY_TYPES) == len(INTERFACE_TYPES) == 10
    if not opts.smoke:
        if opts.gate is None:
            cli.error("--gate must contain the measured pass-rate comparison")
        improvement = load(opts.gate)
        for split in ("legacy", "fresh"):
            metrics = improvement[split]
            if metrics["enhancedPasses"] <= max(metrics["originalQPasses"], metrics["originalRulePasses"]):
                raise ValueError(f"{split}: measured pass rate did not improve")

    out = opts.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    sources = [Path(__file__), HERE/"curved_bodies.py", HERE/"mount_interfaces.py"]
    stamp = sha256(b"".join(file.read_bytes() for file in sources)).digest()
    seen = set()
    with ProcessPoolExecutor(max_workers=opts.workers, initializer=initialize) as pool:
        train_rows = campaign(pool, out, "train", opts.train_per_family, stamp, seen)
        weights = train(train_rows)
        checkpoint = out/"curved-combination-policy.json"
        write_json(checkpoint, weights)
        checksum = sha256(checkpoint.read_bytes()).hexdigest()
        print(f"FROZEN updates={weights['updates']} sha256={checksum}", flush=True)
        test_rows = campaign(pool, out, "test", opts.test_per_family, stamp+bytes.fromhex(checksum),
                             seen, weights["values"])
    from surface_100_report import deliver
    deliver(out, train_rows, test_rows, weights, opts.gate, sources)


if __name__ == "__main__":
    main()
