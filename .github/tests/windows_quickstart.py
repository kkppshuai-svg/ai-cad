"""Drive the extracted workbench and inspect the file downloaded by Edge."""
import math
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

root = Path.cwd()
guide = root / "5分钟上手.md"
assert guide.is_file()
assert (root / "docs/windows-quickstart.md").is_file()
assert "加载带孔板示例" in guide.read_text(encoding="utf-8-sig")
with TemporaryDirectory() as tmp, sync_playwright() as tools:
    browser = tools.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(accept_downloads=True)
    page.set_default_timeout(90000)
    page.goto(sys.argv[1])
    page.get_by_role("button", name="加载带孔板示例").click()
    link = page.get_by_role("link", name="下载 STEP", exact=True)
    with page.expect_download() as event:
        link.click()
    part = Path(tmp) / event.value.suggested_filename
    assert part.suffix.lower() in (".stp", ".step")
    event.value.save_as(part)
    page.get_by_label("审查范围").select_option(label="仅核对几何证据")
    with page.expect_response(lambda response: response.url.endswith("/api/review")) as review:
        page.get_by_role("button", name="统一审查", exact=True).click()
    assert review.value.ok and review.value.json()["review"]["geometryDecision"] == "pass"
    page.locator("#unifiedReviewPanel").get_by_text("几何：通过", exact=False).first.wait_for()
    page.screenshot(path=str(Path(os.environ["RUNNER_TEMP"]) / "quickstart-edge.png"))
    browser.close()
    inspect = """import cadquery as cq, sys, math
s = cq.importers.importStep(sys.argv[1]).val()
b = s.BoundingBox()
assert s.isValid() and len(s.Solids()) == 1
assert all(abs(a-v)<1e-5 for a,v in zip((b.xlen,b.ylen,b.zlen),(40,30,6)))
assert math.isclose(s.Volume(), (40*30-math.pi*4**2)*6, rel_tol=1e-7)
print('Edge STEP download:', sys.argv[1], 'volume mm3:', s.Volume())"""
    subprocess.run([str(root / ".runtime/python/python.exe"), "-c", inspect, str(part)], check=True)
