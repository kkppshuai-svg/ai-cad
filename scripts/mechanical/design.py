"""Select civil mechanical recipes and export a verified solid in at most two trials."""
import argparse
import json
from pathlib import Path
import cadquery as cq
import numpy as np
from catalog import FAMILIES
from fixed_fixture import fixed
from qualification import qualify
from run import COMP, attempt, proto

SPANS = json.loads(Path(__file__).with_name("envelopes.json").read_text())

def design(req, output=None):
    target = req["drawing"]
    seeds = req["candidates"]
    scale, cooling, tolerance = (float(req[k]) for k in ("scale", "cooling", "tolerance"))
    if target not in SPANS or not seeds or any(c not in SPANS for c in seeds):
        return {"qualified": False, "reason": "unsupported_drawing_or_candidate"}
    if not (.78 <= scale <= 1.35 and 0 <= cooling <= .019 and .0028 <= tolerance <= .006):
        return {"qualified": False, "reason": "outside_verified_parameter_range"}
    upper = np.ceil(proto(target)[2]*scale/5)*5
    families = {FAMILIES[c] for c in seeds}
    def offset(c):
        return np.abs(np.array(SPANS[c])*scale-(upper-2.5))
    added = sorted((c for c in SPANS if FAMILIES[c] in families and max(offset(c)) <= 2.500001),
                   key=lambda c:(max(offset(c)), c))
    names = list(dict.fromkeys([*seeds,*added]))
    options = [(c,a) for c in names for a in range(len(COMP))]
    lot = min(3,int(cooling/.005))
    history = []
    def priority(op):
        c,a = op
        geom = offset(c)/5
        outside = max(geom) > .5000002
        residual = abs(COMP[a]*(1-(lot+.5)*.005)-1)/tolerance
        bad = same = False
        bonus = 0
        if history:
            prior,b,built,passed,errors,measurement = history[-1]
            same = prior == c
            bad = any(e.startswith(("contact_", "insertion_")) for e in errors)
            bonus = 6*(not same)*any("contact" in e or "insertion" in e for e in errors)
            if measurement:
                shrink = np.median(np.array(measurement[:3])/(np.array(SPANS[prior])*scale*COMP[b]))
                residual = abs(shrink*COMP[a]-1)/tolerance
            else:
                residual = 0
        score = -3*sum(np.maximum(geom-.5,0))-np.mean(geom)-residual+bonus
        return (not (bad and same), not outside, c in seeds, score)
    for _ in range(2):
        c,a = max(options,key=priority)
        options.remove((c,a))
        row = fixed(target,c,a,req,qualify(c,a,req,attempt(target,c,a,req)))
        history.append([c,a,*row])
        if row[1]:
            if output:
                cq.exporters.export(proto(c)[1].scale(scale*(1-cooling)*COMP[a]),str(output))
            break
    return {"qualified":history[-1][3],"attempts":history,"candidates":names}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--request",type=Path,required=True)
    parser.add_argument("--step",type=Path)
    args = parser.parse_args()
    result = design(json.loads(args.request.read_text()),args.step)
    print(json.dumps(result))
    raise SystemExit(0 if result["qualified"] else 1)
