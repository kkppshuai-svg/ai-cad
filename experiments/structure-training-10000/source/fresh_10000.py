"""Reproducible fresh CAD task contracts for the 100-family continuation."""

from fresh_tasks import ASSEMBLY_DIMS, RADIAL_DIMS, fresh_task
from continued_tasks import DIMENSIONS


TRAIN_PER_FAMILY = 100
HOLDOUT_PER_FAMILY = 12

PANEL_DATUMS = {
    "joggled_panel_seam": "leaf_length_mm",
    "bulkhead_edge_grommet": "panel_thickness_mm",
    "raised_floor_drain_tray": "tray_length_mm",
    "cabinet_door_overlap_baffle": "seam_length_mm",
    "pcb_card_guide_pair": "card_length_mm",
    "pcb_standoff_frame": "pcb_width_mm",
    "recessed_panel_handle": "pocket_length_mm",
    "din_rail_equipment_foot": "rail_length_mm",
    "rack_ear_pair": "housing_width_mm",
    "keyhole_panel_hanger": "hanger_length_mm",
}

# The scales keep changes to close shaft fits smaller than changes to frame lengths.
DRIVE_DATUMS = {
    "oldham_cross_slider": (("key_length_mm", 0.68),),
    "cardan_cross_yokes": (("base_journal_mm", 0.16), ("required_journal_mm", 0.16)),
    "belt_idler_tension_slot": (("travel_mm", 0.38), ("axle_radius_mm", 0.12)),
    "miter_axis_bearing_carrier": (("shaft_radius_mm", 0.19),),
    "roller_freewheel_ramp": (("travel_mm", 0.19), ("roller_radius_mm", 0.035)),
    "dual_nut_preload_cartridge": (("screw_radius_mm", 0.23),),
    "detent_indexing_drum": (("drum_radius_mm", 0.68),),
    "slip_spline_coupling": (("core_radius_mm", 0.26), ("stroke_mm", 0.22)),
    "captured_face_cam_follower": (("track_radius_mm", 0.62),),
    "over_center_toggle_links": (("half_span_mm", 0.68), ("joint_radius_mm", 0.12)),
}

PROPORTIONAL_LIMITS = {
    "clevis_pin": "minimum_root_area_mm2",
    "angle_bracket": "minimum_gusset_section_mm2",
    "finned_heat_sink": "min_area_mm2",
}


def fresh_mount(generator, index, split, delta):
    case = generator(index, split)
    # Move neighboring slots and terminal washer positions without crossing
    # the configured range for pitch, travel, or the clearance state.
    if case["travelMm"]:
        case["travelMm"] = round(case["travelMm"] + 0.14 * delta, 8)
    case["pitchMm"] = round(case["pitchMm"] + 0.54 * delta, 8)
    case["minSeatFraction"] = round(case["minSeatFraction"] + 0.013 * delta, 8)
    return case


def inherited_contract(module, name, generator, index, split, delta):
    case = fresh_task(module, name, generator, index, split)
    if name in RADIAL_DIMS or name in ("ball_end_joint", "ball_check_cage", "fluid_elbow"):
        delta *= 0.36
    if module == "power_families":
        case["outerRadiusMm"] += 0.38 * delta
        case["faceWidthMm"] += delta
        return case
    if name in ASSEMBLY_DIMS:
        field, related_limit, factor = ASSEMBLY_DIMS[name]
        case[field] += delta
        if related_limit is not None:
            case[related_limit] += factor * delta
        return case

    fields = ("widthMm",) if name == "beam" else DIMENSIONS[name]
    field_before = case[fields[0]]
    for field in fields:
        case[field] += delta
    if name in PROPORTIONAL_LIMITS:
        case[PROPORTIONAL_LIMITS[name]] *= case[fields[0]] / field_before
    elif name == "ball_check_cage":
        case["max_height_mm"] += 2 * delta
    return case


def make_task(module, family_id, family, index, split):
    """Sample new physical dimensions while retaining known requirement modes."""
    limits = {"train": TRAIN_PER_FAMILY, "test": HOLDOUT_PER_FAMILY}
    if split not in limits or not 0 <= index < limits[split]:
        raise ValueError((family_id, index, split))
    generator = family["task"]
    holdout = split == "test"
    phase = ((index * 363 + (856 if holdout else 169)) % 1031) / 1030
    delta = (0.37981 if holdout else 0.15947) + 0.19013 * phase
    if family_id == "mount":
        return fresh_mount(generator, index, split, delta)
    if module in ("process_families", "drive_families", "panel_families", "mechanism_families"):
        case = generator(index % (8 if holdout else 30), split)
        if module == "process_families":
            case["bore_radius_mm"] += 0.16 * delta
            case["offset_mm"] += 0.045 * delta
        elif module == "drive_families":
            for field, scale in DRIVE_DATUMS[family_id]:
                case[field] += scale * delta
        elif module == "panel_families":
            case[PANEL_DATUMS[family_id]] += 0.32 * delta
        else:
            case["referenceSizeMm"] += 0.92 * delta
        return case
    return inherited_contract(
        module, family_id, generator, index % (8 if holdout else 40), split, delta
    )
