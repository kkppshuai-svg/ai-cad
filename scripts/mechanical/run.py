"""Civil CAD build and functional inspection."""
from functools import lru_cache
import math
import numpy as np
from catalog import BUILD
COMP=(1.0,1.009,1.018,1.0045,1.0135)  # Indices 3 and 4 are opt-in half-step repairs.
@lru_cache(16)
def proto(name):
    recipe=BUILD[name]()
    part=recipe.solid()
    box=part.BoundingBox()
    return recipe,part,np.array([box.xlen,box.ylen,box.zlen]),part.Volume()

@lru_cache(128)
def inspection(target,candidate):
    req=proto(target)[0]
    _,s,_,_=proto(candidate)
    errors=[]
    for kind,gauges in [("contact",req.material),("insertion",req.clear)]:
        for j,g in enumerate(gauges):
            common=s.intersect(g).Volume()
            residual=abs(g.Volume()-common) if kind=="contact" else abs(common)
            errors.append([kind,j,residual])
    return errors

def attempt(t,c,a,q):
    try:
        _,s,dims,volume=proto(c)
        ratio=(1-q["cooling"])*COMP[a]
        scale=q["scale"]*ratio
        part=s.scale(scale)
        b=part.BoundingBox()
        dim=np.array([b.xlen,b.ylen,b.zlen])
        measured=part.Volume()
        failed=[]
        if not part.isValid() or len(part.Solids())!=1 or not math.isclose(measured,volume*scale**3,rel_tol=1e-6): failed.append("invalid_solid")
        # Mating gauges are dimensionless profile gauges attached to the part datum.
        # Separately inspect finished absolute dimensions against installation tolerance.
        for kind,j,res in inspection(t,c):
            if res*scale**3>1e-5: failed.append(f"{kind}_{j}")
        desired=proto(t)[2]*q["scale"]
        discrepancy=(dim-desired)/desired
        if min(discrepancy)<-q["tolerance"]: failed.append("undersize")
        if max(discrepancy)>q["tolerance"]: failed.append("oversize")
        return [True,not failed,failed,[*dim,measured]]
    except Exception as e: return [False,False,[type(e).__name__+": "+str(e)],[]]
