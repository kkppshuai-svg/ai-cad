"""Physically repair legacy freeform models while retaining their original gauges."""

from contextlib import contextmanager
from functools import partial
import math

import cadquery as cq
import blade_surfaces as blade
import flow_surfaces as flow
import shell_surfaces as shell


@contextmanager
def replace_builders(module, **builders):
    """Each CAD worker swaps only geometry constructors and invokes the original evaluator."""
    saved = {name: getattr(module, name) for name in builders}
    for name, builder in builders.items():
        setattr(module, name, builder)
    try:
        yield
    finally:
        for name, builder in saved.items():
            setattr(module, name, builder)


def fitted_port(task, t, mask, twisted):
    peak = math.sin(math.pi * t) ** 2
    transition = t * t * (3 - 2 * t)
    base_x = (1 - t) * task["inletHalfX"] + t * task["exitHalfX"]
    base_y = (1 - t) * task["inletHalfY"] + t * task["exitHalfY"]
    mid_x = (task["inletHalfX"] + task["exitHalfX"]) * 0.5
    mid_y = (task["inletHalfY"] + task["exitHalfY"]) * 0.5
    # Fit each throat semiaxis to its own gauge instead of widening both by a fixed amount.
    throat_x = task["minThroatHalfX"] + 0.09 - mid_x
    throat_y = task["minThroatHalfY"] + 0.09 - mid_y
    # Only the middle stock changes. The original inlet/outlet and both interface poses remain.
    stock = 1.03 + peak * max(0, task["minSideWall"] + 0.08 - 1.03)
    return (transition * task["offsetX"], t * task["offsetY"] + peak * 0.21,
            t * task["length"], base_x + peak * throat_x,
            base_y + peak * throat_y, stock, 4.60 - 2.60 * transition if twisted else 2.,
            task["twistRad"] * transition)


def widened_saddle(extra, length, w, floor, drift, radius, wide, recessed):
    sections = [shell.saddle_section(pos * length/2, pos, w, floor, drift,
                                    radius + extra, False, recessed)
                for pos in (-1., -.63, -.28, .06, .42, .72, 1.)]
    return cq.Solid.makeLoft(sections)


def shallow_roof(a, b, h, lean, widened):
    # Keep the lower cavity and flange pattern. Broaden only the upper cavity
    # and terminate it below the outer crown, with genuine retained roof stock.
    gain = 2.25 if widened else 0.
    rows = (
        (-.65, a - 8.15 + gain, b - 6.15, 0., 0.),
        (2.65, a - 8.15 + gain, b - 6.15, 0., 0.),
        (.43*h, a - 8.45 + gain, b - 6.7, .19*lean, -.3),
        (.68*h, a - 9.15 + .75*gain, b - 7.8, .67*lean, -.6),
        (.86*h, a - 9.6, b - 7.7, .86*lean, -1.05),
        (h - .74, a - 11.8, b - 9.3, .93*lean, -.93),
    )
    return cq.Solid.makeLoft([shell.ellipse_wire(*row) for row in rows])


def fitted_blade(trim, task, mask):
    span = task["spanMm"]
    pitch = task["minimumTipPitchDeg"] + .6 if mask & 1 else task["stockPitchDeg"]
    root_length = 6.28 if mask & 2 else 4.17
    root_width = .77 * task["rootChordMm"]
    root_thickness = task["rootThicknessMm"] + 1.06
    sections = [blade.profile(root_width, root_thickness, 0, 0, (0, 0), z, key=True)
                for z in (-root_length, -.22)]
    for fraction in (.05, .18, .36, .55, .75, .90, 1.):
        forward = fraction**1.08
        reduction = max(0., (fraction - .48)/.52)**1.42
        chord = ((1-forward)*task["rootChordMm"] + forward*task["tipChordMm"]) * (1 - trim*reduction)
        thickness = ((1-forward)*task["rootThicknessMm"] + forward*task["tipThicknessMm"]) * (1 - .18*reduction)
        camber = (.14 + .86*fraction)*task["tipCamberMm"]*(1 - .18*reduction)
        azimuth = math.radians(3.1 + (pitch-3.1)*fraction**1.37)
        center = (task["tipSweepMm"]*fraction**2, .34*math.sin(1.62*math.pi*fraction))
        sections.append(blade.profile(chord, thickness, camber, azimuth, center, fraction*span))
    return cq.Solid.makeLoft(sections, ruled=False)


def recipe(family, task, failure):
    """Yield ordered repairs based on the original task, never modify its requirements."""
    if family in flow.FAMILIES:
        yield "fit_throat_stock_and_centerline", flow, {"port": fitted_port}, 7
    elif family == "variable_curvature_guide_saddle":
        floor_level = task["minimum_body_floor_mm"] - .035
        gauge_level = task["swept_center_z_mm"]
        # An open-top saddle cannot provide material above its required central
        # clearance at the same transverse position. Leave the conflict visible.
        if gauge_level - .23 < floor_level:
            return
        recessed = gauge_level < task["stock_floor_mm"] + .65
        offset = int(bool(task["anchor_offset_mm"])) * 4
        for extra in (4.7, 6.5):
            yield f"widen_curved_saddle_{extra:g}", shell, {
                "saddle_surface": partial(widened_saddle, extra)}, 1 | (2 if recessed else 0) | offset
    elif family == "asymmetric_protective_shell" and not failure["checks"]["installationEnvelope"]:
        crown = task["max_installed_height_mm"] - .09
        if crown - task["module_top_mm"] < .80:
            return
        original_surface = shell.cover_surface

        def capped_surface(a, b, h, lean, raised):
            return original_surface(a, b, crown, lean, False)

        broad = task["flange_half_x_mm"] - task["module_shoulder_x_mm"] < 8.
        yield "height_limited_real_roof", shell, {
            "cover_surface": capped_surface, "cover_cavity": shallow_roof
        }, int(broad)*2 | int(bool(task["anchor_offset_mm"]))*4
    elif family == "variable_twist_blade":
        root = int(task["minimumRootEngagementMm"] > 4.17) * 2
        for trim in (.43, .53):
            yield f"fit_tip_chord_{trim:g}", blade, {"loft_blade": partial(fitted_blade, trim)}, (1 | root | 4)
