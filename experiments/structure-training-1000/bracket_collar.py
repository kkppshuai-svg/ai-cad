"""CAD-backed angle brackets and shaft collars with geometric acceptance gates."""

import cadquery as cq


VOLUME_TOLERANCE = 1e-5


def vector(x, y, z):
    return cq.Vector(x, y, z)


def box(width, depth, height, origin):
    return cq.Solid.makeBox(width, depth, height, vector(*origin))


def cylinder(radius, height, origin, direction=(0, 0, 1)):
    return cq.Solid.makeCylinder(radius, height, vector(*origin), vector(*direction))


def volume_in(shape, probe):
    return abs(shape.intersect(probe).Volume())


def volume_clear(volume):
    return volume <= VOLUME_TOLERANCE


def bracket_task(index, split):
    offset = 0.27 if split == "train" else 0.68
    width = 38 + (index * 7 % 17) + offset
    depth = 34 + (index * 5 % 13) + offset
    height = 38 + (index * 3 % 17) + offset
    mode = ("open", "center_access", "edge_access")[index % 3]
    return {
        "intent": mode,
        "width_mm": width,
        "depth_mm": depth,
        "height_mm": height,
        "sheet_mm": 3.4 + (index % 4) * 0.6,
        "bolt_radius_mm": 2.2 + (index % 4) * 0.35,
        "minimum_gusset_section_mm2": 0 if mode == "open" else 0.029 * width * depth,
        "access_corridor_center_x_mm": 0.32 * width if mode == "edge_access" else 0,
    }


def bracket_gusset(x, width, sheet, reach_y, reach_z):
    root = sheet - 0.05
    return (
        cq.Workplane("YZ", origin=(x - width / 2, 0, 0))
        .polyline([(root, root), (reach_y, root), (root, reach_z)])
        .close()
        .extrude(width)
        .val()
    )


def evaluate_bracket(task, action):
    width, depth, height = (task[k] for k in ("width_mm", "depth_mm", "height_mm"))
    sheet, bolt_radius = task["sheet_mm"], task["bolt_radius_mm"]
    reach_y, reach_z = 0.65 * depth, 0.65 * height
    base = box(width, depth, sheet, (-width / 2, 0, 0))
    upright = box(width, sheet, height, (-width / 2, 0, 0))
    bracket = base.fuse(upright)
    centers = {"plain": (), "center_rib": (0,), "side_ribs": (-0.32 * width, 0.32 * width)}[action]
    if centers:
        bracket = bracket.fuse(*(bracket_gusset(x, 0.14 * width, sheet, reach_y, reach_z) for x in centers))

    bores = []
    for x in (-0.25 * width, 0.25 * width):
        bores.append(((x, 0.78 * depth, -0.5), (0, 0, 1)))
        bores.append(((x, -0.5, 0.76 * height), (0, 1, 0)))
    bracket = bracket.cut(*(cylinder(bolt_radius, sheet + 1, origin, direction) for origin, direction in bores)).clean()
    voids = [
        volume_in(bracket, cylinder(bolt_radius - 0.04, sheet + 1, origin, direction))
        for origin, direction in bores
    ]
    slice_height = 0.2
    probe_z = sheet + 0.38 * (reach_z - sheet)
    gusset_probe = box(width, reach_y - sheet, slice_height, (-width / 2, sheet, probe_z))
    section = volume_in(bracket, gusset_probe) / slice_height
    corridor_width = 0.19 * width
    corridor = box(
        corridor_width, 0.28 * depth, 0.22 * height,
        (task["access_corridor_center_x_mm"] - corridor_width / 2, sheet + 0.08 * depth, sheet + 0.08 * height),
    )
    blocked = volume_in(bracket, corridor) if task["intent"] != "open" else 0.0
    bounds = bracket.BoundingBox()
    return {
        "parts": {"bracket": bracket},
        "checks": {
            "single_angle_solid": len(bracket.Solids()) == 1 and bracket.isValid(),
            "four_mounting_passages_clear": all(map(volume_clear, voids)),
            "requested_gusset_section": section + VOLUME_TOLERANCE >= task["minimum_gusset_section_mm2"],
            "tool_corridor_clear": volume_clear(blocked),
            "within_envelope": all(
                measured <= limit + VOLUME_TOLERANCE
                for measured, limit in zip((bounds.xlen, bounds.ylen, bounds.zlen), (width, depth, height))
            ),
        },
        "measurements": {
            "bbox_mm": [bounds.xlen, bounds.ylen, bounds.zlen],
            "bolt_passage_obstruction_mm3": voids,
            "gusset_slice_z_mm": probe_z,
            "gusset_slice_mean_area_mm2": section,
            "tool_corridor_obstruction_mm3": blocked,
        },
    }


def collar_task(index, split):
    offset = 0.19 if split == "train" else 0.61
    shaft_radius = 5.8 + (index * 3 % 11) * 0.55 + offset
    return {
        "intent": ("continuous_ring", "radial_fastener", "blocked_shaft_ends")[index % 3],
        "shaft_radius_mm": shaft_radius,
        "radial_clearance_mm": 0.19 + (index % 4) * 0.06,
        "axial_width_mm": 11 + (index * 7 % 9) * 0.9 + offset,
        "radial_wall_mm": 3.5 + (index % 3) * 0.65,
        "fastener_radius_mm": 1.3 + (index % 4) * 0.14,
        "split_gap_mm": 0.55 + (index % 4) * 0.07,
    }


def split_collar(ring, outer, width, gap, fastener_radius):
    ear_width = 3.5 + fastener_radius
    ear_depth = 0.61 * outer
    for start_x in (-outer - ear_width + 0.8, outer - 0.8):
        ear = box(ear_width, 2 * ear_depth, width, (start_x, -ear_depth, 0))
        ring = ring.fuse(ear)
    bolt_x = outer - 0.8 + 0.52 * ear_width
    holes = [
        cylinder(fastener_radius, 2 * ear_depth + 1, (x, -ear_depth - 0.5, width / 2), (0, 1, 0))
        for x in (-bolt_x, bolt_x)
    ]
    ring = ring.cut(*holes)
    extent = outer + ear_width + 1
    upper = ring.intersect(box(2 * extent, extent, width, (-extent, gap / 2, 0))).clean()
    lower = ring.intersect(box(2 * extent, extent, width, (-extent, -extent - gap / 2, 0))).clean()
    return {"upper_jaw": upper, "lower_jaw": lower}


def evaluate_collar(task, action):
    shaft, clearance, width, wall, fastener, requested_gap = (
        task[k] for k in (
            "shaft_radius_mm", "radial_clearance_mm", "axial_width_mm",
            "radial_wall_mm", "fastener_radius_mm", "split_gap_mm",
        )
    )
    bore = shaft + clearance
    outer = bore + wall
    origin = (0, 0, 0)
    ring = cylinder(outer, width, origin).cut(cylinder(bore, width + 1, (0, 0, -0.5)))
    radial_path = (bore - 0.5, 0, width / 2)
    if action == "set_screw":
        ring = ring.cut(cylinder(fastener, wall + 1, radial_path, (1, 0, 0)))
    parts = split_collar(ring, outer, width, requested_gap, fastener) if action == "split_clamp" else {"collar": ring.clean()}

    shaft_witness = cylinder(shaft + 0.8 * clearance, width, origin)
    # A thin annular witness at mid-width measures circumferential material coverage.
    band_origin = (0, 0, width / 2 - 0.1)
    band = cylinder(bore + 0.85, 0.2, band_origin).cut(cylinder(bore + 0.15, 0.2, band_origin))
    screw_probe = cylinder(fastener - 0.04, wall + 1, radial_path, (1, 0, 0))
    shaft_intrusion = sum(volume_in(body, shaft_witness) for body in parts.values())
    band_fraction = sum(volume_in(body, band) for body in parts.values()) / band.Volume()
    screw_intrusion = sum(volume_in(body, screw_probe) for body in parts.values())
    seam_gap = None
    jaw_overlap = None
    if "upper_jaw" in parts:
        upper, lower = parts["upper_jaw"], parts["lower_jaw"]
        seam_gap = upper.BoundingBox().ymin - lower.BoundingBox().ymax
        jaw_overlap = volume_in(upper, lower)

    mode = task["intent"]
    return {
        "parts": parts,
        "checks": {
            "each_body_is_one_valid_solid": all(body.isValid() and len(body.Solids()) == 1 for body in parts.values()),
            "shaft_clearance_witness_clear": volume_clear(shaft_intrusion),
            "support_band_continuous_if_required": mode != "continuous_ring" or band_fraction >= 0.9995,
            "radial_fastener_path_clear_if_required": mode != "radial_fastener" or volume_clear(screw_intrusion),
            "separable_jaws_for_blocked_ends": mode != "blocked_shaft_ends" or (
                seam_gap is not None and seam_gap >= requested_gap - 0.001 and volume_clear(jaw_overlap)
            ),
        },
        "measurements": {
            "shaft_clearance_witness_obstruction_mm3": shaft_intrusion,
            "circumferential_support_fraction": band_fraction,
            "radial_fastener_obstruction_mm3": screw_intrusion,
            "jaw_seam_gap_mm": seam_gap,
            "jaw_overlap_mm3": jaw_overlap,
            "part_count": len(parts),
        },
    }


FAMILIES = {
    "angle_bracket": {
        "label": "直角支座",
        "actions": ("plain", "center_rib", "side_ribs"),
        "baseline": "center_rib",
        "task": bracket_task,
        "state": lambda task: task["intent"],
        "evaluate": evaluate_bracket,
    },
    "shaft_collar": {
        "label": "轴夹环",
        "actions": ("plain_ring", "set_screw", "split_clamp"),
        "baseline": "set_screw",
        "task": collar_task,
        "state": lambda task: task["intent"],
        "evaluate": evaluate_collar,
    },
}
