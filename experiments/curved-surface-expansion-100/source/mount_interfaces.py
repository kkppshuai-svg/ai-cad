"""Ten physical attachment interfaces for vertically lofted bodies."""

from collections import namedtuple
from math import cos, sin, sqrt, tau

import cadquery as cq
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt


PAD_TOP = 0.2
PAD_X = 29.0
PAD_Y = 25.0
STOCK = 3.7
REINFORCED_STOCK = 5.7
MARGIN = 0.16
FEATURE_GAUGES = 8

Feature = namedtuple("Feature", "cutter clear support")


def _circle_points(x, y, z, radius):
    return [(x + radius * cos(t * tau / FEATURE_GAUGES),
             y + radius * sin(t * tau / FEATURE_GAUGES), z) for t in range(FEATURE_GAUGES)]


def _bore(x, y, radius, base, depth=None):
    bottom = base if depth is None else PAD_TOP - depth
    cutter_start = bottom - 1 if depth is None else bottom
    cutter = cq.Solid.makeCylinder(radius, PAD_TOP + 1 - cutter_start,
                                   cq.Vector(x, y, cutter_start))
    clear = [(x, y, (bottom + PAD_TOP) / 2)]
    clear += _circle_points(x, y, PAD_TOP - .25, radius - MARGIN)
    clear += _circle_points(x, y, bottom + .25, radius - MARGIN)
    support = [(x, y, bottom - .20)] if depth is not None else []
    return Feature(cutter, clear, support)


def _profile_bore(x, y, base, recess, core, head, tapered):
    end = PAD_TOP - recess
    shoulder = [] if tapered else [(head, end)]
    section = [(0, base - 1), (core, base - 1), (core, end), *shoulder,
               (head, PAD_TOP), (head, PAD_TOP + 1), (0, PAD_TOP + 1)]
    cutter = (cq.Workplane("XZ").polyline(section).close()
              .revolve(360, (0, 0), (0, 1)).val().translate(cq.Vector(x, y, 0)))
    layer = PAD_TOP - .28
    radius = head if not tapered else core + (head - core) * (layer - end) / recess
    clear = _circle_points(x, y, layer, radius - MARGIN)
    clear += _circle_points(x, y, base + .22, core - MARGIN)
    support = _circle_points(x, y, end - .22, (head + core) / 2)
    return Feature(cutter, clear, support)


def _bolt_array(base, shift):
    return [_bore(x + shift, y, 2.15, base) for x in (-20, 20) for y in (-17, 17)]


def _slots(base, shift):
    features = []
    for x in (-19, 19):
        x += shift
        cutter = (cq.Workplane("XY", origin=(x, 0, base - 1))
                  .slot2D(16.0, 4.4, 90).extrude(PAD_TOP - base + 2).val())
        clear = [(x + u, y, z) for u, y in
                 ((0, -7.7), (0, 7.7), (-2.02, -5.7), (-2.02, 5.7),
                  (2.02, -5.7), (2.02, 5.7), (0, 0))
                 for z in (PAD_TOP - .3, base + .3)]
        features.append(Feature(cutter, clear, []))
    return features


def _counterbore_array(base, shift):
    return [_profile_bore(x + shift, y, base, 1.55, 1.85, 3.45, False)
            for x, y in ((-20, -17), (-20, 17), (20, 0))]


def _countersunk_pair(base, shift):
    return [_profile_bore(x + shift, y, base, 1.9, 1.75, 3.45, True)
            for x, y in ((-20, 13), (20, -13))]


def _dowel_register(base, shift):
    return [*[_bore(x + shift, 17, 1.6, base, depth=2.4) for x in (-19, 19)],
            *[_bore(x + shift, -17, 2.3, base) for x in (-20, 20)]]


def _keyhole_slots(base, shift):
    features = []
    neck = 1.6
    entry = 3.4
    junction = sqrt(entry * entry - neck * neck)
    tail = 6.0
    for x, y in ((-18 + shift, -18), (14 + shift, 18)):
        work = cq.Workplane("XY", origin=(x, y, base - 1))
        cutter = (work.moveTo(junction, -neck).lineTo(tail, -neck)
                  .threePointArc((tail + neck, 0), (tail, neck)).lineTo(junction, neck)
                  .threePointArc((-entry, 0), (junction, -neck)).close()
                  .extrude(PAD_TOP - base + 2).val())
        clear = [(x + u, y + v, z) for u, v in
                 ((-3.20, 0), (0, -3.20), (0, 3.20), (0, 0),
                  (5.3, -1.39), (5.3, 1.39), (7.37, 0))
                 for z in (PAD_TOP - .3, base + .3)]
        features.append(Feature(cutter, clear, []))
    return features


def _open_edge_notches(base, shift):
    features = []
    for sign in (-1, 1):
        x = sign * 29.5
        y = sign * 12 + shift
        cutter = (cq.Workplane("XY", origin=(x, y, base - 1))
                  .slot2D(13, 4.3).extrude(PAD_TOP - base + 2).val())
        clear = [(sign * u, y + v, z) for u, v in
                 ((23.25, 0), (25.6, 1.89), (25.6, -1.89), (28.5, 0))
                 for z in (PAD_TOP - .25, base + .25)]
        features.append(Feature(cutter, clear, []))
    return features


def _dovetail_tracks(base, shift):
    features = []
    for y in (-16 + shift, 16 + shift):
        profile = [(-1.8, base - 1), (1.8, base - 1), (1.8, base),
                   (3.25, base + 2.0), (-3.25, base + 2.0), (-1.8, base)]
        cutter = (cq.Workplane("YZ", origin=(-PAD_X - 1, y, 0))
                  .polyline(profile).close().extrude(2 * PAD_X + 2).val())
        clear = [(x, y + u, base + v) for x in (-24, 0, 24) for u, v in
                 ((0, 1.0), (-1.70, .45), (1.70, .45), (-2.66, 1.62), (2.66, 1.62))]
        features.append(Feature(cutter, clear, [(0, y, base + 2.25)]))
    return features


def _lateral_pin(base, shift):
    center_y = 18.5 + shift
    center_z = PAD_TOP - 1.6
    cutter = cq.Solid.makeCylinder(1.12, 2 * PAD_X + 2,
                                   cq.Vector(-PAD_X - 1, center_y, center_z),
                                   cq.Vector(1, 0, 0))
    clear = [(x, center_y + .95 * cos(t * tau / FEATURE_GAUGES),
              center_z + .95 * sin(t * tau / FEATURE_GAUGES))
             for x in (-24, 0, 24) for t in range(FEATURE_GAUGES)]
    support = [(0, center_y, PAD_TOP - .22), (0, center_y, center_z - 1.36)]
    return [Feature(cutter, clear, support)]


def _locating_socket(base, shift):
    radius = 7.1
    depth = 2.25
    cutter = (cq.Workplane("XY", origin=(shift, 0, base - 1))
              .polygon(6, 2 * radius).extrude(1 + depth).val())
    clear = [(shift + (radius - .28) * cos(t * tau / 6),
              (radius - .28) * sin(t * tau / 6), base + z)
             for t in range(6) for z in (.28, depth - .28)]
    return [Feature(cutter, clear, [(shift, 0, base + depth + .25)])]


_DESIGNS = {
    "four_bolt_flange": ("四螺栓通孔法兰", _bolt_array, 0),
    "two_slot_plate": ("双长槽调节底板", _slots, 0),
    "counterbore_tripod": ("三点台阶沉孔座", _counterbore_array, 0),
    "countersunk_pair": ("对角双锥面沉头座", _countersunk_pair, 0),
    "dowel_clamp_register": ("双盲定位销与夹紧座", _dowel_register, 0),
    "keyhole_hanger_plate": ("双钥匙孔挂接底板", _keyhole_slots, 0),
    "open_edge_forks": ("开放式边缘双叉座", _open_edge_notches, 1),
    "paired_dovetail_rails": ("双底部燕尾导槽座", _dovetail_tracks, 1),
    "transverse_pin_sleeve": ("横向穿销底座", _lateral_pin, 1),
    "blind_hex_register": ("底部盲六角定位穴", _locating_socket, 0),
}

INTERFACE_TYPES = {kind: details[0] for kind, details in _DESIGNS.items()}


def mount_body(kind, body, task, align=False, reinforce=False):
    """Return the actual joined solid, its independent checks, and dimensions."""
    _, make_features, shift_axis = _DESIGNS[kind]
    stock = REINFORCED_STOCK if reinforce else STOCK
    base = PAD_TOP - stock
    shift = float(task["shift"])
    target_stock = float(task["min_stock"])
    features = make_features(base, shift)
    cutters = [feature.cutter for feature in features]
    if not align and shift:
        undo = cq.Vector(-shift if shift_axis == 0 else 0, -shift if shift_axis == 1 else 0, 0)
        cutters = [cutter.translate(undo) for cutter in cutters]

    plate = cq.Solid.makeBox(2 * PAD_X, 2 * PAD_Y, stock, cq.Vector(-PAD_X, -PAD_Y, base))
    plate = plate.cut(*cutters)
    solid = plate.fuse(body)
    solids = solid.Solids()
    single = len(solids) == 1
    if single:
        solid = solids[0]
    valid = single and solid.isValid() and solid.Volume() > 0
    bounds = solid.BoundingBox()
    measured_stock = PAD_TOP - bounds.zmin
    classifier = BRepClass3d_SolidClassifier(solid.wrapped)

    def classify(point):
        classifier.Perform(gp_Pnt(*point), 1e-6)
        return classifier.State()

    clear = [point for feature in features for point in feature.clear]
    supports = [(0, -22, PAD_TOP - .12), (0, -22, bounds.zmin + .12)]
    supports += [point for feature in features for point in feature.support]
    blocked = sum(classify(point) != TopAbs_OUT for point in clear)
    missing = sum(classify(point) != TopAbs_IN for point in supports)
    checks = {
        "validMountBrep": bool(valid),
        "interfaceClearance": blocked == 0,
        "interfaceSupport": missing == 0,
        "stockThickness": measured_stock + 1e-5 >= target_stock,
    }
    measurements = {
        "interface": kind,
        "clearanceChecks": len(clear),
        "blockedGaugePoints": blocked,
        "supportChecks": len(supports),
        "missingSupportPoints": missing,
        "stockThicknessMm": round(measured_stock, 6),
        "requiredStockThicknessMm": target_stock,
        "targetShiftMm": shift,
        "appliedShiftMm": shift if align else 0.0,
        "shiftAxis": "x" if shift_axis == 0 else "y",
    }
    return solid, checks, measurements
