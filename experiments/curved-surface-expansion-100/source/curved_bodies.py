"""Families of smooth, solid CAD bodies with a compatible mounting datum.

Dimensions are millimetres (twist is radians). Width and depth denote nominal
half spans. The small overlap at the foot is intentional for a fused flange.
"""

from math import copysign, cos, pi, sin, tau

import cadquery as cq
from OCP.Approx import Approx_ParametrizationType
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections


BODY_TYPES = {
    "sweep_elbow_core": "S 形弯流道型芯",
    "rounded_rect_transition": "圆转圆角矩形渐扩体",
    "twisted_hydrofoil": "变弦长扭转翼型体",
    "shield_dome": "拱顶三边防护体",
    "kidney_manifold_core": "凹腰肾形汇流型芯",
    "trilobe_coupler": "三瓣渐变联接体",
    "saddle_guide": "双曲率鞍形导向体",
    "eccentric_d_reducer": "偏心 D 形渐缩体",
    "helical_oval_scroll": "螺旋偏心椭圆蜗形体",
    "double_waisted_form": "双鼓腰曲面成形块",
}
_STATIONS = (0.0, 0.17, 0.35, 0.56, 0.78, 1.0)
_ANGLES = tuple(tau * i / 24 for i in range(24))


def _power(x, exponent):
    return copysign(abs(x) ** exponent, x)


def _elbow_profile(a, t):
    return cos(a), sin(a) * (1.0 - 0.11 * t * cos(a))


def _rectangle_profile(a, t):
    exponent = 1.0 - 0.50 * t
    return _power(cos(a), exponent), _power(sin(a), exponent)


def _foil_profile(a, t):
    x, s = cos(a), sin(a)
    return x, s * (0.71 - 0.25 * x) + (0.20 + 0.10 * t) * s * s


def _shield_profile(a, t):
    radius = 0.88 + (0.11 + 0.05 * t) * cos(3 * a + pi / 2)
    return radius * cos(a), radius * sin(a)


def _kidney_profile(a, t):
    return cos(a), 0.79 * sin(a) + (0.25 + 0.11 * t) * cos(2 * a)


def _trilobe_profile(a, t):
    radius = 0.87 + (0.10 + 0.07 * t) * cos(3 * (a - 0.20 * t))
    return radius * cos(a), radius * sin(a)


def _saddle_profile(a, t):
    x, s = cos(a), sin(a)
    return _power(x, 0.67), s * (0.64 + 0.07 * cos(2 * a)) + (0.29 + 0.07 * t) * cos(2 * a)


def _d_profile(a, t):
    x, y = cos(a), sin(a)
    flat_side = max(0.0, -x)
    return x + (0.31 + 0.23 * t) * flat_side * flat_side, y * (0.94 + 0.06 * x)


def _oval_profile(a, t):
    return cos(a), sin(a)


def _diamond_profile(a, t):
    exponent = 1.20 + 0.46 * t
    return _power(cos(a), exponent), _power(sin(a), exponent)


# Section scale along local axes, center offsets in units of drift, and azimuth
# in units of the task's twist. Each body follows its own section evolution.
def _elbow_sections(t, bulge):
    arch = sin(pi * t)
    return (0.63 + 0.29 * t + 0.50 * bulge * arch,
            0.65 + 0.20 * t + 0.38 * bulge * arch,
            0.75 * sin(1.65 * pi * t) * t**0.45, 0.48 * t*t, 0.56 * t)


def _rectangle_sections(t, bulge):
    return (0.60 + 0.37 * t + 0.36 * bulge * sin(pi * t),
            0.64 + 0.34 * t + 0.26 * bulge * sin(pi * t),
            -0.44 * t**1.5, 0.31 * t, 0.48 * t)


def _foil_sections(t, bulge):
    arch = sin(pi * t)
    return (0.65 - 0.12 * t + (0.26 + 0.22 * bulge) * arch,
            0.59 - 0.34 * t + 0.24 * bulge * arch,
            0.90 * t**1.75, -0.44 * t*t, 1.55 * t**1.20)


def _shield_sections(t, bulge):
    shoulder = sin(pi * t)**1.25
    return (0.61 - 0.30 * t*t + (0.38 + 0.38 * bulge) * shoulder,
            0.61 - 0.21 * t*t + (0.28 + 0.45 * bulge) * shoulder,
            0.18 * t, 0.74 * t*t, -0.60 * t)


def _kidney_sections(t, bulge):
    arch = sin(pi * t)
    return (0.64 + 0.22 * t + 0.45 * bulge * arch,
            0.60 + 0.20 * t + 0.47 * bulge * arch,
            -0.58 * t*t, -0.62 * t * arch, 0.87 * t)


def _trilobe_sections(t, bulge):
    flare = sin(pi * t)
    return (0.60 + 0.32 * t + 0.38 * bulge * flare,
            0.63 + 0.23 * t + 0.45 * bulge * flare,
            0.30 * t, -0.62 * t**1.42, -1.13 * t)


def _saddle_sections(t, bulge):
    arch = sin(pi * t)
    return (0.66 + 0.15 * t + 0.42 * bulge * arch,
            0.55 + 0.13 * t + 0.58 * bulge * arch,
            0.75 * t * cos(pi * t), 0.67 * t * arch, -0.78 * t)


def _d_sections(t, bulge):
    ridge = sin(pi * t)**1.1
    return (0.65 - 0.16 * t + (0.24 + 0.34 * bulge) * ridge,
            0.66 - 0.22 * t + (0.15 + 0.36 * bulge) * ridge,
            -0.79 * t**1.5, 0.68 * t**1.3, 0.45 * t)


def _oval_sections(t, bulge):
    return (0.65 + 0.23 * t + 0.27 * bulge * sin(pi * t),
            0.61 - 0.10 * t + 0.34 * bulge * sin(pi * t),
            0.87 * t * sin(1.72 * pi * t), 0.83 * t * cos(1.72 * pi * t),
            1.8 * t)


def _waisted_sections(t, bulge):
    flare = sin(tau * t)**2
    return (0.65 + 0.11 * t + (0.14 + 0.33 * bulge) * flare,
            0.64 + 0.14 * t + (0.15 + 0.33 * bulge) * flare,
            -0.47 * t*t, 0.73 * t * sin(pi * t), -0.52 * t)


_CATALOG = {
    "sweep_elbow_core": (_elbow_profile, _elbow_sections),
    "rounded_rect_transition": (_rectangle_profile, _rectangle_sections),
    "twisted_hydrofoil": (_foil_profile, _foil_sections),
    "shield_dome": (_shield_profile, _shield_sections),
    "kidney_manifold_core": (_kidney_profile, _kidney_sections),
    "trilobe_coupler": (_trilobe_profile, _trilobe_sections),
    "saddle_guide": (_saddle_profile, _saddle_sections),
    "eccentric_d_reducer": (_d_profile, _d_sections),
    "helical_oval_scroll": (_oval_profile, _oval_sections),
    "double_waisted_form": (_diamond_profile, _waisted_sections),
}


def _section_wire(profile, layout, task, t, height, straighten):
    sx, sy, ox, oy, azimuth = layout(t, task["bulge"])
    displacement = task["drift"] * (0.30 if straighten else 1.0)
    cx = displacement * ox
    cy = displacement * oy
    reduction = 1.0 - (0.14 * t**0.65 if straighten else 0.0)
    angle = task["twist"] * azimuth
    ca, sa = cos(angle), sin(angle)
    points = []
    for a in _ANGLES:
        u, v = profile(a, t)
        x = u * task["width"] * sx * reduction
        y = v * task["depth"] * sy * reduction
        points.append((ca * x - sa * y, sa * x + ca * y))
    # Keep a common flange allowance even when a rounded-rectangle corner turns.
    limit_x = min(1.0, (18.75 - abs(cx)) / max(abs(x) for x, _ in points))
    limit_y = min(1.0, (18.75 - abs(cy)) / max(abs(y) for _, y in points))
    z = -0.25 + (height + 0.25) * t
    loop = [cq.Vector(cx + x * limit_x, cy + y * limit_y, z) for x, y in points]
    return cq.Wire.assembleEdges((cq.Edge.makeSpline(loop, periodic=True),))


def make_body(kind, task, straighten=False, shorten=False):
    """Return a solid freeform body seated on the Z=0 mounting datum."""
    profile, layout = _CATALOG[kind]
    height = task["length"] * (0.86 if shorten else 1.0)
    loft = BRepOffsetAPI_ThruSections(True, False, 1e-6)
    loft.SetMaxDegree(3)
    loft.SetParType(Approx_ParametrizationType.Approx_Centripetal)
    for t in _STATIONS:
        loft.AddWire(_section_wire(profile, layout, task, t, height, straighten).wrapped)
    loft.Build()
    if not loft.IsDone():
        raise RuntimeError(f"Surface loft failed for {kind}")
    return cq.Solid(loft.Shape())
