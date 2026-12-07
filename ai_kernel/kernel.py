"""Task-level JSON interface over CadQuery/OCCT. All lengths are mm."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

EPS = 1e-6  # Numerical comparison only, not a design tolerance.


class InputError(ValueError):
    pass


def record(value, keys, where):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        raise InputError(f"{where} requires exactly: {keys}")
    return value


def number(value, name, positive=True):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or not (EPS < value <= 10000 if positive else 0 <= value <= 10000)):
        raise InputError(f"{name} must be a finite number in the supported mm range")
    return float(value)


def parse(raw):
    task = record(raw, "schema operation units part requirements", "request")
    if type(task["schema"]) is not int or task["schema"] != 1 or task["units"] != "mm":
        raise InputError("Only schema 1 and mm are supported")
    if task["operation"] != "mounting_plate":
        raise InputError("Only mounting_plate is supported")
    part = record(task["part"], "length width thickness hole_diameter pitch_x pitch_y", "part")
    p = {k: number(v, k) for k, v in part.items()}
    for size, pitch in (("length", "pitch_x"), ("width", "pitch_y")):
        if p[pitch] <= p["hole_diameter"] + EPS:
            raise InputError(f"{pitch}: holes overlap or touch")
        if p[pitch] + p["hole_diameter"] >= p[size] - EPS:
            raise InputError(f"{pitch}: holes must stay inside the plate")
    req = record(task["requirements"], "pitch_x pitch_y hole_diameter", "requirements")
    checks = {}
    for name, spec in req.items():
        spec = record(spec, "nominal tolerance", f"requirements.{name}")
        nominal = number(spec["nominal"], f"{name}.nominal")
        tol = number(spec["tolerance"], f"{name}.tolerance", positive=False)
        if tol >= nominal:
            raise InputError(f"{name}.tolerance must be smaller than nominal")
        checks[name] = (nominal, tol)
    return p, checks


def is_valid(solid):
    from OCP.BRepCheck import BRepCheck_Analyzer
    analyzer = BRepCheck_Analyzer(solid.wrapped)
    analyzer.SetExactMethod(True)
    return analyzer.IsValid()


def inspect(shape):
    """Measure only this operation's four vertical through-cylinders."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder

    solids = shape.Solids()
    if len(solids) != 1 or not is_valid(solids[0]):
        raise ValueError("Expected one valid BRep solid")
    solid = solids[0]
    bb = solid.BoundingBox()
    holes = []
    for face in solid.Faces():
        surface = BRepAdaptor_Surface(face.wrapped)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cylinder = surface.Cylinder()
        axis = cylinder.Axis()
        if abs(abs(axis.Direction().Z()) - 1) > EPS:
            raise ValueError("Hole axis is not vertical")
        fb = face.BoundingBox()
        if abs(fb.zmin - bb.zmin) > EPS or abs(fb.zmax - bb.zmax) > EPS:
            raise ValueError("Cylinder does not span the plate")
        # Surface normals of hole walls face the axis (positive cylinders point out).
        pt = face.positionAt((surface.FirstUParameter() + surface.LastUParameter()) / 2,
                             (surface.FirstVParameter() + surface.LastVParameter()) / 2)
        n = face.normalAt(pt)
        center = axis.Location()
        if (pt.x - center.X()) * n.x + (pt.y - center.Y()) * n.y >= 0:
            raise ValueError("Cylinder is not an interior hole wall")
        holes.append((center.X(), center.Y(), 2 * cylinder.Radius()))
    if len(holes) != 4:
        raise ValueError(f"Expected four through-hole wall faces; found {len(holes)}")
    by_y = sorted(holes, key=lambda h: h[1])
    rows = [sorted(by_y[i:i+2]) for i in (0, 2)]
    a, b = rows[0]
    c, d = rows[1]
    if max(abs(a[1]-b[1]), abs(c[1]-d[1]), abs(a[0]-c[0]), abs(b[0]-d[0])) > EPS:
        raise ValueError("Holes do not form the expected rectangular pattern")
    return {"pitch_x": [b[0]-a[0], d[0]-c[0]], "pitch_y": [c[1]-a[1], d[1]-b[1]],
            "hole_diameter": [h[2] for row in rows for h in row]}


def result(value, nominal, tolerance):
    low, high = nominal - tolerance, nominal + tolerance
    excess = max(low-value, value-high, 0)
    return {"measured": round(value, 9), "nominal": nominal,
            "allowed": [round(low, 9), round(high, 9)], "pass": excess <= EPS,
            "out_of_tolerance_by": 0 if excess <= EPS else round(excess, 9)}


def error(code, stage, details):
    return {"schema": 1, "ok": False, "error": {"code": code, "stage": stage, "details": str(details)}}


def execute(raw, step_path):
    try:
        p, checks = parse(raw)
    except (InputError, OverflowError) as exc:
        return error("INVALID_REQUEST", "parse", exc)

    stage = "build"
    try:
        import cadquery as cq
        import OCP

        centers = [(x*p["pitch_x"]/2, y*p["pitch_y"]/2) for x in (-1, 1) for y in (-1, 1)]
        wp = cq.Workplane("XY").box(p["length"], p["width"], p["thickness"])
        plate = wp.faces(">Z").workplane().pushPoints(centers).hole(p["hole_diameter"]).val()
        stage = "verify_native"
        native_measures = inspect(plate)
        stage = "export_step"
        cq.exporters.export(plate, str(step_path), exportType="STEP")
        stage = "verify_readback"
        measured = inspect(cq.importers.importStep(str(step_path)).val())
        for key in checks:
            if any(abs(a-b) > EPS for a,b in zip(native_measures[key], measured[key], strict=True)):
                raise ValueError(f"{key} changed after STEP round trip")
    except ImportError as exc:
        return error("MISSING_BACKEND", stage, exc)
    except Exception as exc:
        return error("GEOMETRY_OR_IO_ERROR", stage, exc)

    report = {key: [result(v, *checks[key]) for v in measured[key]] for key in checks}
    # Patch a candidate parameter, never the requirement. Do not silently apply it.
    suggestions = [{"path": f"/part/{key}", "value": checks[key][0]} for key, rows in report.items()
                   if not all(row["pass"] for row in rows)]
    return {"schema": 1, "ok": not suggestions, "operation": "mounting_plate", "units": "mm",
            "occt_binding": OCP.__version__, "native_brep_valid": True,
            "step_readback_valid": True, "measured_on": "step_readback",
            "step": step_path.name, "checks": report, "suggested_changes": suggestions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", help="JSON request filename, or - for stdin")
    parser.add_argument("--out", required=True, type=Path, help="New directory for this run")
    args = parser.parse_args()
    try:
        def unique_keys(pairs):
            out = {}
            for key, value in pairs:
                if key in out:
                    raise InputError(f"Repeated JSON key: {key}")
                out[key] = value
            return out
        if args.request == "-":
            data = sys.stdin.read(65537)
        else:
            with open(args.request, encoding="utf-8") as stream:
                data = stream.read(65537)
        if len(data) > 65536:
            raise InputError("JSON input too large")
        raw = json.loads(data, object_pairs_hook=unique_keys)
        parse(raw)
    except (ValueError, OSError, OverflowError, RecursionError) as exc:
        print(json.dumps(error("INVALID_REQUEST", "parse", exc)))
        return 1
    try:
        args.out.mkdir()
    except OSError as exc:
        print(json.dumps(error("OUTPUT_DIRECTORY_ERROR", "prepare_output", exc)))
        return 1
    report = execute(raw, args.out / "plate.step")
    output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    try:
        (args.out / "report.json").write_text(output + "\n", encoding="utf-8")
    except OSError as exc:
        print(json.dumps(error("OUTPUT_DIRECTORY_ERROR", "save_report", exc)))
        return 1
    print(output)
    return 1 if "error" in report else 0 if report["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
