"""Two CAD task families driven by AI-CAD's existing verification functions."""

from cadquery_build import build_part, geometry_validation
from engineering_verification import evaluate
from structure_rl import checked, fixture_checks, fixture_evidence, state as fixture_state


def mount_task(index, split):
    count, travel, seat = [(4, 0, 0.9), (2, 4, 0.65), (2, 0, 0.65), (4, 6, 0.9)][index % 4]
    return {"pitchMm": 17 + 0.9 * index + (0.35 if split == "test" else 0.1),
            "pinCount": count, "travelMm": travel, "minSeatFraction": seat}


def mount_state(task):
    _, count, travel, seat = checked(task)
    return fixture_state(count, travel, seat)


def mount_evaluate(task, action):
    pitch, count, travel, seat = checked(task)
    xs = [-pitch / 2, pitch / 2]
    ys = [-pitch / 2, pitch / 2]
    pins = [(x, y) for x in xs[:int(count) // 2] for y in ys]
    if action == "four_holes":
        cuts = [{"type": "hole", "diameter": 4.4, "center": [x, y, 0]} for x in xs for y in ys]
    else:
        cuts = [{"type": "slot", "axis": "x", "width": 4.4, "length": 4.4 + max(4, travel),
                 "center": [xs[0], y, 0]} for y in ys]
    plate = build_part({"primitives": [{"type": "box", "size": [pitch + 28, pitch + 18, 4]}], "features": cuts})
    facts = fixture_evidence(plate, pins, travel)
    return {"parts": {"plate": plate}, "checks": fixture_checks(facts, seat), "measurements": facts}


def beam_task(index, split):
    profile = index % 3
    length, width, force, limit = [(105, 24, [4, 6], 0.24), (122, 22, [7, 10], 0.18), (149, 26, [10, 14], 0.13)][profile]
    return {"profile": ["compact", "general", "stiff"][profile],
            "lengthMm": length + (index // 3) * 0.38 + (0.25 if split == "test" else 0),
            "widthMm": width, "forceN": force, "youngMPa": [68000, 72000],
            "maxDeflectionMm": limit, "maxStressMPa": 16, "maxThicknessMm": 10}


def beam_state(task):
    return task["profile"]


def beam_evaluate(task, action):
    thickness = {"stock_6": 6, "stock_8": 8, "stock_10": 10}[action]
    size = [task["lengthMm"], task["widthMm"], thickness]
    part = {"id": "arm", "primitives": [{"type": "box", "size": size, "center": True}]}
    arm = build_part(part)
    report = geometry_validation("arm", arm, part=part)
    case = {
        "design": {"parts": [part]},
        "requirements": [
            {"id": "envelope", "kind": "envelope", "maxMm": [size[0] + 0.001, size[1] + 0.001, task["maxThicknessMm"] + 0.001]},
            {"id": "deflection", "kind": "deflection", "maxMm": task["maxDeflectionMm"]},
            {"id": "stress", "kind": "stress", "maxMPa": task["maxStressMPa"]},
        ],
        "loadCase": {"support": "ideal_clamp", "kind": "static_tip_force", "forceN": task["forceN"]},
        "material": {"youngMPa": task["youngMPa"]},
    }
    verdict = evaluate(case, geometry_reports=[report])
    claims = verdict["verification"]["claims"]
    return {"parts": {"arm": arm}, "checks": {claim["id"]: claim["decision"] == "pass" for claim in claims},
            "measurements": {"verification": verdict["verification"]}}


FAMILIES = {
    "mount": {"label": "安装板", "actions": ("four_holes", "twin_slots"), "baseline": "four_holes",
              "task": mount_task, "state": mount_state, "evaluate": mount_evaluate},
    "beam": {"label": "矩形悬臂支臂", "actions": ("stock_6", "stock_8", "stock_10"), "baseline": "stock_8",
             "task": beam_task, "state": beam_state, "evaluate": beam_evaluate},
}
