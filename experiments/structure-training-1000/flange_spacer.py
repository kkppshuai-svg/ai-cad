"""Exact BRep tasks for mounting flanges and shaft locating spacers."""

from math import cos, pi, sin, tau

import cadquery as cq


FLANGE_ACTIONS = {
    "four_bolts": (4, 2.5),
    "six_bolts": (6, 3.2),
    "eight_bolts": (8, 4.2),
}
SPACER_ACTIONS = ("straight", "one_shoulder", "two_shoulders")
TOL = 1e-6


def cylinder(radius, length, z=0.0, x=0.0, y=0.0):
    return cq.Solid.makeCylinder(radius, length, cq.Vector(x, y, z))


def end_area(solid, z):
    return sum(
        face.Area() for face in solid.Faces()
        if face.geomType() == "PLANE" and abs(face.Center().z - z) < TOL
    )


def clearance_volume(body, radius, height, x=0.0, y=0.0):
    gauge = cylinder(radius, height + 2, z=-1, x=x, y=y)
    return body.intersect(gauge).Volume()


def split_offset(split):
    return {"train": 0.15, "test": 0.55}[split]


def flange_task(index, split):
    tier = index % 3
    bolt_count, rim = tuple(FLANGE_ACTIONS.values())[tier]
    offset = split_offset(split)
    bore_diameter = 12 + 0.8 * (index // 3) + offset
    bolt_diameter = 4.5 + 0.3 * (index % 4)
    pitch_radius = bore_diameter / 2 + 11 + 0.5 * (index % 4)
    outer_radius = pitch_radius + bolt_diameter / 2 + rim
    min_seat = pi * ((outer_radius - 0.25) ** 2 - (bore_diameter / 2) ** 2 - bolt_count * (bolt_diameter / 2) ** 2)
    return {
        "min_bolts": bolt_count,
        "bore_diameter_mm": bore_diameter,
        "bolt_diameter_mm": bolt_diameter,
        "pitch_radius_mm": pitch_radius,
        "plate_thickness_mm": 5 + 0.6 * (index % 5),
        "max_outer_diameter_mm": 2 * outer_radius + 0.4,
        "min_outer_rim_mm": rim - 0.2,
        "min_seating_area_mm2": min_seat,
    }


def flange_state(task):
    return f"min_bolts_{task['min_bolts']}"


def evaluate_flange(task, action):
    bolt_count, rim = FLANGE_ACTIONS[action]
    bore = task["bore_diameter_mm"] / 2
    bolt = task["bolt_diameter_mm"] / 2
    pitch = task["pitch_radius_mm"]
    thickness = task["plate_thickness_mm"]
    outer_radius = pitch + bolt + rim
    coordinates = [(pitch * cos(tau * n / bolt_count), pitch * sin(tau * n / bolt_count)) for n in range(bolt_count)]
    cutters = [cylinder(bore, thickness + 2, z=-1)]
    cutters.extend(cylinder(bolt, thickness + 2, z=-1, x=x, y=y) for x, y in coordinates)
    plate = cylinder(outer_radius, thickness).cut(*cutters)
    gauge_intersections = [clearance_volume(plate, bolt - 0.04, thickness, x, y) for x, y in coordinates]
    clear_bolts = sum(volume < TOL for volume in gauge_intersections)
    bore_intersection = clearance_volume(plate, bore - 0.04, thickness)
    bbox = plate.BoundingBox()
    diameter = max(bbox.xlen, bbox.ylen)
    actual_rim = diameter / 2 - pitch - bolt
    contact_area = end_area(plate, thickness)
    return {
        "parts": {"flange": plate},
        "checks": {
            "主轴通孔贯通": bore_intersection < TOL,
            "螺栓孔数量和贯通": clear_bolts == bolt_count and clear_bolts >= task["min_bolts"],
            "外径包络": diameter <= task["max_outer_diameter_mm"] + TOL,
            "孔外缘余量": actual_rim + TOL >= task["min_outer_rim_mm"],
            "端面压紧面积": contact_area + TOL >= task["min_seating_area_mm2"],
        },
        "measurements": {
            "clear_bolt_count": clear_bolts,
            "outer_diameter_mm": diameter,
            "bolt_pitch_radius_mm": pitch,
            "outer_rim_mm": actual_rim,
            "seating_area_mm2": contact_area,
            "max_bolt_gauge_interference_mm3": max(gauge_intersections),
            "shaft_gauge_interference_mm3": bore_intersection,
        },
    }


def spacer_task(index, split):
    shoulder_count = index % 3
    shaft_radius = 5 + 0.6 * (index // 3) + split_offset(split)
    bore = shaft_radius + 0.20
    neck = shaft_radius + 2.0 + 0.15 * (index % 4)
    shoulder = neck + 1.8
    small_area = pi * ((neck - 0.16) ** 2 - bore ** 2)
    big_area = pi * ((shoulder - 0.16) ** 2 - bore ** 2)
    return {
        "shaft_radius_mm": shaft_radius,
        "min_radial_clearance_mm": 0.14,
        "max_radial_clearance_mm": 0.26,
        "neck_radius_mm": neck,
        "axial_length_mm": 10 + 0.8 * (index % 5) + split_offset(split),
        "max_diameter_mm": 2 * (neck if shoulder_count == 0 else shoulder) + 0.3,
        "min_base_contact_mm2": big_area if shoulder_count else small_area,
        "min_top_contact_mm2": big_area if shoulder_count == 2 else small_area,
    }


def spacer_state(task):
    bore = task["shaft_radius_mm"] + 0.20
    bare_end_area = pi * (task["neck_radius_mm"] ** 2 - bore ** 2)
    larger_ends = sum(task[key] > bare_end_area for key in ("min_base_contact_mm2", "min_top_contact_mm2"))
    return f"outer_supports_{larger_ends}"


def evaluate_spacer(task, action):
    shoulders = SPACER_ACTIONS.index(action)
    height = task["axial_length_mm"]
    neck = task["neck_radius_mm"]
    shaft = task["shaft_radius_mm"]
    lip_thickness = 2.2
    shoulder = neck + 1.8
    outer = cylinder(neck, height)
    if shoulders:
        outer = outer.fuse(cylinder(shoulder, lip_thickness))
    if shoulders == 2:
        outer = outer.fuse(cylinder(shoulder, lip_thickness, z=height - lip_thickness))
    spacer = outer.cut(cylinder(shaft + 0.20, height + 2, z=-1)).clean()
    bbox = spacer.BoundingBox()
    diameter = max(bbox.xlen, bbox.ylen)
    lower_area = end_area(spacer, 0)
    upper_area = end_area(spacer, height)
    shaft_intersection = clearance_volume(spacer, shaft + task["min_radial_clearance_mm"], height)
    oversize_intersection = clearance_volume(spacer, shaft + task["max_radial_clearance_mm"], height)
    return {
        "parts": {"spacer": spacer},
        "checks": {
            "轴孔间隙": shaft_intersection < TOL and oversize_intersection > TOL,
            "外径包络": diameter <= task["max_diameter_mm"] + TOL,
            "轴向定位长度": abs(bbox.zlen - height) < TOL,
            "下端支承面积": lower_area + TOL >= task["min_base_contact_mm2"],
            "上端支承面积": upper_area + TOL >= task["min_top_contact_mm2"],
        },
        "measurements": {
            "outer_diameter_mm": diameter,
            "axial_length_mm": bbox.zlen,
            "base_contact_mm2": lower_area,
            "top_contact_mm2": upper_area,
            "shaft_gauge_interference_mm3": shaft_intersection,
            "oversize_gauge_interference_mm3": oversize_intersection,
        },
    }


FAMILIES = {
    "rotary_flange": {
        "label": "多孔安装法兰", "actions": tuple(FLANGE_ACTIONS), "baseline": "four_bolts",
        "task": flange_task, "state": flange_state, "evaluate": evaluate_flange,
    },
    "shaft_spacer": {
        "label": "轴用台阶隔套", "actions": SPACER_ACTIONS, "baseline": "straight",
        "task": spacer_task, "state": spacer_state, "evaluate": evaluate_spacer,
    },
}
