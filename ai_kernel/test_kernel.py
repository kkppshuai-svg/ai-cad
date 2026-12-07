import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
EXAMPLE = json.loads((HERE / "examples" / "plate-fail.json").read_text())


class KernelCLI(unittest.TestCase):
    def run_cli(self, request, dest):
        p = subprocess.run([sys.executable, str(HERE / "kernel.py"), "-", "--out", str(dest)],
                           input=json.dumps(request), text=True, capture_output=True, timeout=45)
        return p.returncode, json.loads(p.stdout)

    def test_invalid_input(self):
        request = {**EXAMPLE, "units": "in"}
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "no-output"
            code, r = self.run_cli(request, out)
            self.assertEqual((code, r["error"]["code"]), (1, "INVALID_REQUEST"))
            self.assertFalse(out.exists())

    def test_reject_holes_breaking_plate_edge(self):
        request = {**EXAMPLE, "part": {**EXAMPLE["part"], "pitch_x": 57}}
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "no-output"
            code, r = self.run_cli(request, out)
            self.assertEqual((code, r["error"]["code"]), (1, "INVALID_REQUEST"))
            self.assertFalse(out.exists())

    def test_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)
            code, r = self.run_cli(EXAMPLE, out)
            self.assertEqual((code, r["error"]["code"]), (1, "OUTPUT_DIRECTORY_ERROR"))
            self.assertFalse(list(out.iterdir()))

    def test_tolerance_boundary(self):
        request = {**EXAMPLE, "part": {**EXAMPLE["part"], "pitch_x": 40.2}}
        with tempfile.TemporaryDirectory() as root:
            code, r = self.run_cli(request, Path(root) / "bound")
            self.assertEqual(code, 0, r)
            self.assertTrue(r["ok"])
            self.assertEqual(r["checks"]["pitch_x"][0]["measured"], 40.2)


class KernelMCP(unittest.IsolatedAsyncioTestCase):
    async def test_agent_repairs_part_without_changing_requirements(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = StdioServerParameters(command=sys.executable,
                       args=[str(HERE/"mcp_server.py"), "--out-root", tmp])
            async with stdio_client(server) as streams:
                async with ClientSession(*streams) as client:
                    await client.initialize()
                    self.assertEqual([t.name for t in (await client.list_tools()).tools],
                                     ["build_mounting_plate"])
                    part = dict(EXAMPLE["part"])
                    requirements = EXAMPLE["requirements"]
                    args = {"part": part, "requirements": requirements}
                    first = await client.call_tool("build_mounting_plate", args)
                    self.assertFalse(first.isError, first)
                    r = first.structuredContent
                    self.assertFalse(r["ok"])
                    self.assertTrue(r["step_readback_valid"])
                    self.assertEqual(r["checks"]["pitch_x"][0]["out_of_tolerance_by"], 0.15)
                    change, = r["suggested_changes"]
                    self.assertEqual(change["path"], "/part/pitch_x")
                    part["pitch_x"] = change["value"]
                    second = await client.call_tool("build_mounting_plate", args)
                    self.assertFalse(second.isError, second)
                    corrected = second.structuredContent
                    self.assertTrue(corrected["ok"])
                    self.assertEqual(corrected["checks"]["pitch_x"][0]["measured"], 40.0)
                    self.assertEqual(corrected["checks"]["pitch_x"][0]["allowed"], [39.8, 40.2])
                    self.assertNotEqual(r["step"], corrected["step"])
                    for report in (r, corrected):
                        self.assertTrue(Path(report["step"]).is_file())
                        self.assertEqual(json.loads(Path(report["report_file"]).read_text()), report)


if __name__ == "__main__":
    unittest.main()
