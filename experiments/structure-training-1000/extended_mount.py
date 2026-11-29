"""Four-slot mounting candidate for the offline structure benchmark."""

from cadquery_build import build_part
from production_families import FAMILIES as ORIGINAL_FAMILIES
from structure_rl import checked, fixture_checks, fixture_evidence


def evaluate_four_slots(task):
    pitch, count, travel, seat = checked(task)
    coordinates = [-pitch / 2, pitch / 2]
    slot_centers = [(x, y) for x in coordinates for y in coordinates]
    pins = slot_centers[:int(count)]
    slot_width = 4.4
    slot_length = slot_width + max(4, travel)
    features = [
        {"type": "slot", "axis": "x", "width": slot_width, "length": slot_length,
         "center": [x, y, 0]}
        for x, y in slot_centers
    ]
    plate = build_part({
        "primitives": [{"type": "box", "size": [pitch + 28, pitch + 18, 4]}],
        "features": features,
    })
    facts = fixture_evidence(plate, pins, travel)
    measurements = {**facts, "slotCentersMm": slot_centers, "slotLengthMm": slot_length,
                    "slotWidthMm": slot_width, "slotLigamentAlongXmm": pitch - slot_length}
    return {"parts": {"plate": plate}, "checks": fixture_checks(facts, seat), "measurements": measurements}


def extend_mount(family):
    """Add four slots while retaining the two existing CAD candidate actions."""
    original_evaluate = family["evaluate"]

    def evaluate(task, action):
        if action == "four_slots":
            return evaluate_four_slots(task)
        return original_evaluate(task, action)

    return {**family, "actions": (*family["actions"], "four_slots"), "evaluate": evaluate}


FAMILIES = {"mount": extend_mount(ORIGINAL_FAMILIES["mount"])}
