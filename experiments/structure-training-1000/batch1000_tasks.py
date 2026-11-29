"""Physically distinct tasks for the eight-family, 1,000-group CAD experiment."""

from math import pi


FAMILIES = (
    "mount", "beam", "rotary_flange", "shaft_spacer", "linear_guide_slide",
    "clevis_pin", "angle_bracket", "shaft_collar",
)
TRAIN_PER_FAMILY = 125
TEST_PER_FAMILY = 16


def make_task(family_id, original_task, index, split):
    """Vary CAD dimensions and engineering limits without adding ID-only fields."""
    limits = {"train": TRAIN_PER_FAMILY, "test": TEST_PER_FAMILY}
    if split not in limits or not 0 <= index < limits[split]:
        raise ValueError(f"unsupported batch index {index} in {split}")
    family_number = FAMILIES.index(family_id)
    held_out = split == "test"
    # The two coprime sequences avoid confounding one dimension with another.
    primary = ((index * 197 + 41 * family_number + 159 * held_out + 23) % 997) / 996
    secondary = ((index * 331 + 53 * family_number + 78 * held_out + 11) % 991) / 990
    size = (1.097 + 0.025 * primary) if held_out else (0.949 + 0.123 * primary)
    cross = 0.947 + 0.111 * secondary

    if family_id == "mount":
        # Different fractional pitch grids also keep all CAD pitches distinct
        # from the earlier tasks, which use tenths or hundredths of a millimetre.
        pitch = round(17.407 + 1.91 * index, 3) if held_out else round(16.503 + 0.23 * index, 3)
        mode = index % 5
        count = 2 if mode in (1, 2) else 4
        travel = 2.75 + (4.45 * primary) if mode in (1, 3, 4) else 0
        seat_range = [(0.89, 0.94), (0.62, 0.73), (0.59, 0.73), (0.63, 0.74), (0.89, 0.94)][mode]
        seat = seat_range[0] + (seat_range[1] - seat_range[0]) * secondary
        return {"pitchMm": pitch, "pinCount": count, "travelMm": travel, "minSeatFraction": seat}

    task = original_task(index % 25, split)
    if family_id == "beam":
        task["lengthMm"] *= 0.979 + 0.048 * primary + 0.016 * held_out
        task["widthMm"] *= cross
        task["forceN"] = [force * (0.967 + 0.058 * primary) for force in task["forceN"]]
        task["youngMPa"] = [67600 + 740 * secondary, 71800 + 910 * primary]
        task["maxDeflectionMm"] *= 0.989 + 0.055 * secondary

    elif family_id == "rotary_flange":
        old_pitch = task["pitch_radius_mm"]
        old_bolt = task["bolt_diameter_mm"] / 2
        rim = task["max_outer_diameter_mm"] / 2 - 0.20 - old_pitch - old_bolt
        task["bore_diameter_mm"] *= size
        task["bolt_diameter_mm"] *= cross
        task["pitch_radius_mm"] = old_pitch * size + 0.21 * secondary
        task["plate_thickness_mm"] *= cross
        bolt = task["bolt_diameter_mm"] / 2
        outer = task["pitch_radius_mm"] + bolt + rim
        seat_radius = outer - 0.18 - 0.10 * secondary
        task["max_outer_diameter_mm"] = 2 * outer + 0.31 + 0.16 * primary
        task["min_outer_rim_mm"] = rim - 0.14 - 0.09 * secondary
        task["min_seating_area_mm2"] = pi * (
            seat_radius ** 2 - (task["bore_diameter_mm"] / 2) ** 2 - task["min_bolts"] * bolt ** 2
        )

    elif family_id == "shaft_spacer":
        contact_fields = ("min_base_contact_mm2", "min_top_contact_mm2")
        old_shaft, old_neck = task["shaft_radius_mm"], task["neck_radius_mm"]
        bare_area = pi * (old_neck ** 2 - (old_shaft + 0.20) ** 2)
        shoulders = {key: task[key] > bare_area for key in contact_fields}
        task["shaft_radius_mm"] *= size
        task["neck_radius_mm"] = task["shaft_radius_mm"] + (old_neck - old_shaft) * cross
        task["axial_length_mm"] *= 0.955 + 0.106 * secondary
        task["min_radial_clearance_mm"] = 0.126 + 0.045 * primary
        task["max_radial_clearance_mm"] = 0.227 + 0.055 * secondary
        neck, bore = task["neck_radius_mm"], task["shaft_radius_mm"] + 0.20
        for key, has_shoulder in shoulders.items():
            seat_radius = neck + 1.8 * has_shoulder - 0.11 - 0.08 * secondary
            task[key] = pi * (seat_radius ** 2 - bore ** 2)
        task["max_diameter_mm"] = 2 * (neck + 1.8 * any(shoulders.values())) + 0.21 + 0.15 * primary

    elif family_id == "linear_guide_slide":
        task["slide_width_mm"] *= size
        task["slide_length_mm"] *= cross
        task["slide_height_mm"] *= 0.965 + 0.085 * secondary
        task["travel_mm"] *= 0.913 + 0.195 * primary
        task["minimum_clearance_mm"] = 0.162 + 0.063 * secondary
        task["lift_check_mm"] = 0.661 + 0.174 * primary

    elif family_id == "clevis_pin":
        allowance = task["max_yoke_width_mm"] - task["gap_mm"]
        root_area_per_length = task["minimum_root_area_mm2"] / task["ear_length_mm"]
        task["gap_mm"] *= size
        task["ear_length_mm"] *= cross
        task["pin_radius_mm"] *= 0.971 + 0.072 * primary
        task["max_yoke_width_mm"] = task["gap_mm"] + allowance + 0.35 * (secondary - 0.5)
        task["minimum_root_area_mm2"] = root_area_per_length * task["ear_length_mm"] * (0.978 + 0.048 * secondary)
        task["minimum_pin_radial_clearance_mm"] = 0.101 + 0.076 * secondary
        task["minimum_annular_wall_mm"] = 0.761 + 0.11 * primary

    elif family_id == "angle_bracket":
        task["width_mm"] *= size
        task["depth_mm"] *= cross
        task["height_mm"] *= 0.965 + 0.087 * primary
        task["sheet_mm"] *= 0.969 + 0.068 * secondary
        task["bolt_radius_mm"] *= 0.962 + 0.081 * primary
        task["minimum_gusset_section_mm2"] *= size * cross * (0.972 + 0.046 * secondary)
        task["access_corridor_center_x_mm"] *= size

    elif family_id == "shaft_collar":
        task["shaft_radius_mm"] *= size
        task["radial_clearance_mm"] += 0.006 + 0.045 * primary
        task["axial_width_mm"] *= cross
        task["radial_wall_mm"] *= 0.961 + 0.086 * secondary
        task["fastener_radius_mm"] *= 0.964 + 0.094 * primary
        task["split_gap_mm"] *= 0.929 + 0.132 * secondary

    return task
