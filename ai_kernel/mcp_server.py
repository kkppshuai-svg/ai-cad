"""Local stdio MCP entry point. The host chooses where files may be saved."""
import argparse
import json
from pathlib import Path
import tempfile

from mcp.server.fastmcp import FastMCP
from typing_extensions import TypedDict
from pydantic import StrictFloat

from kernel import InputError, error, execute, parse


class Plate(TypedDict):
    length: StrictFloat
    width: StrictFloat
    thickness: StrictFloat
    hole_diameter: StrictFloat
    pitch_x: StrictFloat
    pitch_y: StrictFloat


class Limit(TypedDict):
    nominal: StrictFloat
    tolerance: StrictFloat


class Requirements(TypedDict):
    pitch_x: Limit
    pitch_y: Limit
    hole_diameter: Limit


def make_server(output_root):
    server = FastMCP("AI CAD Kernel")

    @server.tool(structured_output=True)
    def build_mounting_plate(part: Plate, requirements: Requirements) -> dict[str, object]:
        """Build a centered rectangular plate with 4 through holes, in mm.
        Requirements are independent of the candidate geometry. Returns STEP readback
        measurements and suggested candidate changes; does not change requirements.
        A result with ok=false may still contain geometrically valid STEP.
        """
        raw = {"schema": 1, "units": "mm", "operation": "mounting_plate",
               "part": part, "requirements": requirements}
        try:
            parse(raw)
        except (InputError, OverflowError) as exc:
            return error("INVALID_REQUEST", "parse", exc)
        try:
            run = Path(tempfile.mkdtemp(prefix="plate-", dir=output_root))
            step = run / "plate.step"
            report = execute(raw, step)
            if "step" in report:
                report["step"] = str(step)
            report_file = run / "report.json"
            report["report_file"] = str(report_file)
            report_file.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                   encoding="utf-8")
            return report
        except OSError as exc:
            return error("OUTPUT_DIRECTORY_ERROR", "save_artifact", exc)
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.out_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    make_server(root).run(transport="stdio")
