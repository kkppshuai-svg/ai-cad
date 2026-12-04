"""Certify the fixture at its specified size, independent of actual process contraction."""
from functools import lru_cache
from itertools import product
import math
from run import proto,COMP

@lru_cache(120)
def margins(target,candidate):
    req=proto(target)[0]
    s=proto(candidate)[1]
    out=[]
    for kind,gs in (("contact",req.material),("insertion",req.clear)):
        for j,g in enumerate(gs):
            b=g.BoundingBox()
            rad=max(math.sqrt(x*x+y*y+z*z) for x,y,z in product((b.xmin,b.xmax),(b.ymin,b.ymax),(b.zmin,b.zmax)))
            dist=min(shell.distance(g) for shell in s.Shells())
            out.append((kind,j,g,dist,rad))
    return out

def fixed(target,candidate,a,q,row):
    if not row[1]:return row
    reasons=[]
    try:
        ratio=(1-q["cooling"])*COMP[a]
        unit=proto(candidate)[1]
        for kind,j,g,clearance,radius in margins(target,candidate):
            # Maximum displacement bounds all points of a nominally cleared/filled gauge.
            if clearance>radius*abs(1/ratio-1)+1e-7:continue
            gauge=g.scale(1/ratio)
            common=unit.intersect(gauge).Volume()
            residual=abs(gauge.Volume()-common) if kind=="contact" else abs(common)
            if residual*(ratio*q["scale"])**3>1e-5:reasons.append("fixed_"+kind+"_"+str(j))
    except Exception as exc:reasons.append("missing_fixed_fixture_evidence:"+repr(exc))
    return [row[0],not reasons,reasons,row[3]]
