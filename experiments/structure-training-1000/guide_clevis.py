"""CAD training cases for linear slides and pin-and-clevis assemblies."""

import cadquery as cq


_VOLUME_TOLERANCE = 1e-6


def box(dx, dy, dz, x, y, z):
    return cq.Solid.makeBox(dx, dy, dz, cq.Vector(x, y, z))


def pin_x(radius, length, start_x, pivot_z):
    return cq.Solid.makeCylinder(radius, length, cq.Vector(start_x, 0, pivot_z), cq.Vector(1, 0, 0))


def intersection_volume(left, right):
    return left.intersect(right).Volume()


def slide_task(index, split):
    # The fractional holdout offset keeps the actual CAD dimensions disjoint.
    variation = index + (0.37 if split == "test" else 0.0)
    mode = ("top_access", "anti_lift", "general")[index % 3]
    return {
        "mode": mode,
        "slide_width_mm": 14.0 + 0.19 * variation,
        "slide_length_mm": 17.0 + 0.23 * variation,
        "slide_height_mm": 2.8 + 0.04 * variation,
        "travel_mm": 12.0 + 0.53 * variation,
        "minimum_clearance_mm": 0.18,
        "lift_check_mm": 0.75,
    }


def slide_state(task):
    return task["mode"]


def evaluate_slide(task, action):
    width = task["slide_width_mm"]
    length = task["slide_length_mm"]
    height = task["slide_height_mm"]
    travel = task["travel_mm"]
    retained = action == "captured_slide"
    base_height = 2.0
    clearance = 0.25
    wall = 2.2
    lip_width = 1.25
    lip_height = 0.85
    rail_length = length + travel + 4.0
    half_channel = width / 2.0 + clearance
    slide_z = base_height + clearance
    slide_top = slide_z + height
    wall_top = slide_top + clearance if retained else slide_top - 0.55
    outer_half = half_channel + wall
    base = box(rail_length, 2 * outer_half, base_height, -rail_length / 2, -outer_half, 0)
    side_walls = [
        box(rail_length, wall, wall_top - base_height, -rail_length / 2, y, base_height)
        for y in (-outer_half, half_channel)
    ]
    rail = base.fuse(*side_walls)
    if retained:
        lips = [
            box(rail_length, wall + lip_width, lip_height, -rail_length / 2, y, wall_top)
            for y in (-outer_half, half_channel - lip_width)
        ]
        rail = rail.fuse(*lips)
    rail = rail.clean()
    slider = box(length, width, height, -length / 2, -width / 2, slide_z)
    swept = box(length + travel, width, height, -(length + travel) / 2, -width / 2, slide_z)
    tolerance = task["minimum_clearance_mm"]
    clearance_sweep = box(
        length + travel, width + 2 * tolerance, height + 2 * tolerance,
        -(length + travel) / 2, -width / 2 - tolerance, slide_z - tolerance,
    )
    # For a rectangular prismatic carriage, this solid is the exact union of
    # its translated solid over the entire requested stroke, plus Y/Z gauges.
    swept_overlap = intersection_volume(rail, swept)
    clearance_overlap = intersection_volume(rail, clearance_sweep)
    lift_probe = slider.translate((0, 0, task["lift_check_mm"]))
    lift_overlap = intersection_volume(rail, lift_probe)
    access_distance = rail.BoundingBox().zmax - slider.BoundingBox().zmin + 0.5
    removal_sweep = box(length, width, height + access_distance, -length / 2, -width / 2, slide_z)
    removal_overlap = intersection_volume(rail, removal_sweep)
    end_margin = (rail.BoundingBox().xlen - swept.BoundingBox().xlen) / 2
    checks = {
        "entire_x_stroke_has_no_overlap": swept_overlap <= _VOLUME_TOLERANCE,
        "minimum_lateral_and_vertical_clearance": clearance_overlap <= _VOLUME_TOLERANCE,
        "track_extends_at_least_1_mm_beyond_each_end": end_margin >= 1.0,
    }
    if task["mode"] == "anti_lift":
        checks["centered_lift_probe_is_retained"] = lift_overlap > _VOLUME_TOLERANCE
    if task["mode"] == "top_access":
        checks["centered_vertical_removal_has_no_overlap"] = removal_overlap <= _VOLUME_TOLERANCE
    return {
        "parts": {"rail": rail, "carriage": slider},
        "checks": checks,
        "measurements": {
            "x_stroke_mm": swept.BoundingBox().xlen - slider.BoundingBox().xlen,
            "x_stroke_overlap_mm3": swept_overlap,
            "clearance_gauge_mm": tolerance,
            "clearance_gauge_overlap_mm3": clearance_overlap,
            "extra_track_at_each_end_mm": end_margin,
            "centered_lift_probe_mm": task["lift_check_mm"],
            "centered_lift_probe_overlap_mm3": lift_overlap,
            "centered_vertical_removal_overlap_mm3": removal_overlap,
        },
    }


def clevis_task(index, split):
    variation = index + (0.41 if split == "test" else 0.0)
    mode = ("compact", "large_ear_root", "general")[index % 3]
    clevis_gap = 11.8 + 0.23 * variation
    ear_length = 12.0 + 0.12 * variation
    minimum_root_area = (6.0 if mode == "large_ear_root" else 4.0) * ear_length
    return {
        "mode": mode,
        "gap_mm": clevis_gap,
        "ear_length_mm": ear_length,
        "pin_radius_mm": 2.2 + 0.021 * variation,
        "max_yoke_width_mm": clevis_gap + (6.0 if mode == "compact" else 13.0),
        "minimum_root_area_mm2": minimum_root_area,
        "minimum_pin_radial_clearance_mm": 0.12,
        "minimum_annular_wall_mm": 0.8,
    }


def clevis_state(task):
    return task["mode"]


def clevis_rib(inner_x, sign, outer_x, base_z, top_z, ear_length):
    # A triangular web lies outside the clevis gap and below the whole bore.
    cross_section = [
        cq.Vector(inner_x, -ear_length / 2, base_z),
        cq.Vector(outer_x, -ear_length / 2, base_z),
        cq.Vector(inner_x, -ear_length / 2, top_z),
    ]
    if sign > 0:
        cross_section.reverse()
    wire = cq.Wire.makePolygon(cross_section, close=True)
    return cq.Solid.extrudeLinear(wire, [], cq.Vector(0, ear_length, 0))


def evaluate_clevis(task, action):
    ribbed = action == "ribbed_ears"
    gap = task["gap_mm"]
    ear_length = task["ear_length_mm"]
    pin_radius = task["pin_radius_mm"]
    ear_thickness = 2.5
    outer_ear = gap / 2 + ear_thickness
    rib_overhang = 3.0 if ribbed else 0.0
    half_yoke = outer_ear + rib_overhang
    base_z = 2.5
    pivot_z = base_z + pin_radius + 5.0
    bore_radius = pin_radius + 0.2
    ear_cut_z = pivot_z + bore_radius + task["minimum_annular_wall_mm"] + 0.7
    starts = (-outer_ear, gap / 2)
    foot = box(2 * half_yoke, ear_length, base_z, -half_yoke, -ear_length / 2, 0)
    ears = [box(ear_thickness, ear_length, ear_cut_z - base_z, x, -ear_length / 2, base_z) for x in starts]
    body = foot.fuse(*ears)
    if ribbed:
        ribs = [clevis_rib(sign * outer_ear, sign, sign * half_yoke, base_z, base_z + 3.0, ear_length) for sign in (-1, 1)]
        body = body.fuse(*ribs)
    bore_start = -half_yoke - 1.0
    bore_span = 2 * (half_yoke + 1.0)
    body = body.cut(pin_x(bore_radius, bore_span, bore_start, pivot_z)).clean()
    tongue_width = gap - 0.5
    tongue_radius = bore_radius + 1.3
    tongue_boss = pin_x(tongue_radius, tongue_width, -tongue_width / 2, pivot_z)
    tongue_arm = box(tongue_width, 10.0, 2 * tongue_radius, -tongue_width / 2, 0, pivot_z - tongue_radius)
    tongue = tongue_boss.fuse(tongue_arm).cut(pin_x(bore_radius, bore_span, bore_start, pivot_z)).clean()
    pin = pin_x(pin_radius, bore_span, bore_start, pivot_z)
    clearance_gauge = pin_x(pin_radius + task["minimum_pin_radial_clearance_mm"], bore_span, bore_start, pivot_z)
    hole_overlap = intersection_volume(body, clearance_gauge) + intersection_volume(tongue, clearance_gauge)
    tongue_overlap = intersection_volume(body, tongue)
    bearing_fractions = []
    for ear_x in starts:
        ear_shell = pin_x(bore_radius + task["minimum_annular_wall_mm"], ear_thickness, ear_x, pivot_z).cut(
            pin_x(bore_radius, ear_thickness, ear_x, pivot_z)
        )
        bearing_fractions.append(intersection_volume(body, ear_shell) / ear_shell.Volume())

    # Measure the combined material section immediately above the base by
    # intersecting an exact BRep sampling slab and dividing by its thickness.
    sample_thickness = 0.10
    sample = box(2 * half_yoke, ear_length, sample_thickness, -half_yoke, -ear_length / 2, base_z + 0.05)
    root_area = intersection_volume(body, sample) / sample_thickness
    yoke_width = body.BoundingBox().xlen
    return {
        "parts": {"yoke": body, "tongue": tongue, "pin": pin},
        "checks": {
            "aligned_pin_clearance_gauge_is_empty": hole_overlap <= _VOLUME_TOLERANCE,
            "centered_tongue_has_no_interference": tongue_overlap <= _VOLUME_TOLERANCE,
            "two_supported_annular_bearing_seats": min(bearing_fractions) >= 1.0 - 1e-6,
            "ear_root_material_cross_section": root_area + 1e-6 >= task["minimum_root_area_mm2"],
            "yoke_width_within_envelope": yoke_width <= task["max_yoke_width_mm"] + 1e-6,
        },
        "measurements": {
            "pin_clearance_gauge_mm": task["minimum_pin_radial_clearance_mm"],
            "pin_clearance_gauge_overlap_mm3": hole_overlap,
            "centered_tongue_overlap_mm3": tongue_overlap,
            "bearing_annulus_each_ear_fraction": bearing_fractions,
            "bearing_annulus_required_wall_mm": task["minimum_annular_wall_mm"],
            "ear_root_section_mean_area_mm2": root_area,
            "ear_root_section_sample_center_above_base_mm": 0.10,
            "yoke_width_mm": yoke_width,
        },
    }


FAMILIES = {
    "linear_guide_slide": {
        "label": "直线滑轨与滑块",
        "actions": ("open_slide", "captured_slide"),
        "baseline": "open_slide",
        "task": slide_task,
        "state": slide_state,
        "evaluate": evaluate_slide,
    },
    "clevis_pin": {
        "label": "叉耳、舌板和销轴",
        "actions": ("straight_ears", "ribbed_ears"),
        "baseline": "straight_ears",
        "task": clevis_task,
        "state": clevis_state,
        "evaluate": evaluate_clevis,
    },
}
