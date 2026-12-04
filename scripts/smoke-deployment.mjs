import assert from "node:assert/strict";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const args = process.argv.slice(2);
if (args.length && (args.length !== 2 || args[0] !== "--url")) {
  throw new Error("Usage: node scripts/smoke-deployment.mjs [--url http://127.0.0.1:3101]");
}

async function getResponse(base, pathname, options) {
  const url = new URL(pathname, base);
  assert.equal(url.origin, base.origin, "Expected a local asset");
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(90_000) });
  assert.ok(response.ok, `${url.pathname} returned HTTP ${response.status}`);
  return response;
}

function waitForServer(child) {
  return new Promise((resolve, reject) => {
    let log = "";
    const timer = setTimeout(() => finish(new Error("AI-CAD did not start within 30 seconds")), 30_000);
    function finish(error, url) {
      clearTimeout(timer);
      child.off("error", finish);
      child.off("exit", exited);
      child.stdout.off("data", onOutput);
      child.stderr.off("data", onOutput);
      if (error) reject(new Error(`${error.message}\n${log.trim()}`));
      else resolve(new URL(url));
    }
    function exited(code, signal) {
      finish(new Error(`AI-CAD exited during startup (${code ?? signal})`));
    }
    function onOutput(chunk) {
      log = (log + chunk.toString()).slice(-4000);
      const match = log.match(/^AI CAD server: (http:\/\/127\.0\.0\.1:\d+)\r?$/m);
      if (match) finish(null, match[1]);
    }
    child.once("error", finish);
    child.once("exit", exited);
    child.stdout.on("data", onOutput);
    child.stderr.on("data", onOutput);
  });
}

async function smoke(base) {
  assert.equal(base.protocol, "http:");
  assert.equal(base.hostname, "127.0.0.1", "--url must use loopback");
  const health = await (await getResponse(base, "/api/health")).json();
  assert.equal(health.service, "ai-cad");
  assert.equal(health.ok, true);
  const home = await (await getResponse(base, "/")).text();
  assert.match(home, /id="usdDemoBtn"/, "Plate example button is missing");
  const three = await getResponse(base, "/vendor/three/three.module.js");
  await three.body.cancel();

  const status = await (await getResponse(base, "/api/status")).json();
  assert.ok(status.requestToken, "AI-CAD did not supply a request token");
  const part = await (await getResponse(base, "/usd-demo-plate.json")).json();
  const preview = await (await getResponse(base, "/api/preview", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-ai-cad-token": status.requestToken,
    },
    body: JSON.stringify({ engine: "cadquery", part }),
  })).json();
  assert.equal(preview.status, "done", JSON.stringify(preview).slice(0, 1200));
  assert.ok(preview.stepUrl, "CadQuery did not return a STEP download");
  const step = await (await getResponse(base, preview.stepUrl)).text();
  assert.match(step, /^ISO-10303-21;/, "Expected a STEP exchange file");
  assert.match(step, /MANIFOLD_SOLID_BREP/, "Expected a solid BRep");
  if (process.platform === "win32" && args.length) {
    const tmp = await mkdtemp(path.join(os.tmpdir(), "civil CAD "));
    try {
      const python = path.join(root, ".runtime", "python", "python.exe");
      const pageStep = path.join(tmp, "plate.step");
      const lid = path.join(tmp, "lid.step");
      const request = path.join(tmp, "request.json");
      await writeFile(pageStep, step);
      await writeFile(request, JSON.stringify({drawing:"snap_lid", candidates:["battery_cradle","strain_relief_comb"], scale:1, cooling:0.009, tolerance:0.004}));
      const result = JSON.parse(execFileSync(python, [path.join(root,"scripts","mechanical","design.py"),"--request",request,"--step",lid], {encoding:"utf8", shell:false}));
      assert.ok(result.qualified);
      for (const file of [pageStep,lid]) {
        execFileSync(python, ["-c","import sys,cadquery as cq; s=cq.importers.importStep(sys.argv[1]).val(); assert s.isValid() and len(s.Solids())==1 and s.Volume()>0; print(s.Volume())",file], {stdio:"inherit",shell:false});
      }
    } finally {
      await rm(tmp, {recursive:true,force:true});
    }
  }
  console.log(`AI-CAD deployment verified at ${base.origin}: browser assets, CadQuery and STEP BRep.`);
}

let child;
try {
  let base;
  if (args.length) {
    base = new URL(args[1]);
  } else {
    child = spawn(process.execPath, ["server.js"], {
      cwd: root,
      env: { ...process.env, HOST: "127.0.0.1", PORT: "0", AICAD_ALLOW_REMOTE: "0", USD_BREP_PYTHON: "" },
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    });
    base = await waitForServer(child);
    child.stdout.resume();
    child.stderr.resume();
  }
  await smoke(base);
} finally {
  if (child?.pid && child.exitCode === null && child.signalCode === null) {
    const stopped = once(child, "exit");
    child.kill();
    await stopped;
  }
}
