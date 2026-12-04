"""Shop screens and mechanism-specific bench checks on the actual kernel solids."""
import math
from functools import lru_cache
import cadquery as cq
from shapely import affinity
from shapely.geometry import LineString
from shapely.ops import polygonize
from run import COMP,proto

@lru_cache(128)
def certificate(name):
    spec,s,box,_=proto(name)
    thickness=[]
    # Measure chord lengths at each required material witness, in three axes.
    for g in spec.material:
        p=g.Center()
        for axis in ((1,0,0),(0,1,0),(0,0,1)):
            d=cq.Vector(*axis)
            e=cq.Edge.makeLine(p-d*100,p+d*100)
            chord=[q.Length() for q in s.intersect(e).Edges() if q.distance(cq.Vertex.makeVertex(*p.toTuple()))<1e-6]
            if not chord: raise ValueError("missing material chord")
            thickness.append(max(chord))
    evidence={"minimumWitnessChordMm":min(thickness),"maximumSpanMm":max(box)}
    if name in ("pillow_block","standoff","thrust_pad","foot_leveler","rest_button"):
        section_z={"pillow_block":-3.5,"standoff":0,"thrust_pad":0,"foot_leveler":1,"rest_button":-2}[name]
        plane=cq.Face.makePlane(120,120,(0,0,section_z))
        evidence["bearingSectionMm2"]=s.intersect(plane).Area()
    if name=="spur_gear":
        face=cq.Workplane(obj=s).faces(">Z").val()
        lines=[LineString([edge.startPoint().toTuple()[:2],edge.endPoint().toTuple()[:2]]) for edge in face.outerWire().Edges()]
        # Round the OCC vertices to join floating-point endpoints on the face.
        lines=[LineString([(round(x,7),round(y,7)) for x,y in line.coords]) for line in lines]
        gear=max(polygonize(lines),key=lambda g:g.area)
        area=[];backlash=[]
        for i in range(41):
            a=i/2
            left=affinity.rotate(gear,a,origin=(0,0))
            right=affinity.translate(affinity.rotate(gear,10-a,origin=(0,0)),18,0)
            area.append(left.intersection(right).area);backlash.append(left.distance(right))
        evidence.update(meshPhases=len(area),maximumMeshOverlapMm2=max(area),maximumFlankGapMm=max(backlash))
    return evidence

def qualify(name,a,q,row):
    built,valid,reasons,measure=row
    reasons=list(reasons)
    if built:
        try:
            cert=certificate(name);scale=q["scale"]*(1-q["cooling"])*COMP[a]
            if cert["minimumWitnessChordMm"]*scale<.70:reasons.append("undersized_local_wall")
            if cert["maximumSpanMm"]*scale>60:reasons.append("shop_envelope_exceeded")
            # Every delivered axis must have at least this much manufacturing tolerance.
            if min(measure[:3])*q["tolerance"]<.010:reasons.append("process_repeatability")
            if "bearingSectionMm2" in cert and cert["bearingSectionMm2"]*scale**2*8 < 2*120:
                reasons.append("compressive_section")
            if "meshPhases" in cert and (cert["maximumMeshOverlapMm2"]*scale**2>1e-5 or cert["maximumFlankGapMm"]*scale>.4):
                reasons.append("gear_mesh_clearance")
        except Exception as exc:reasons.append("missing_shop_evidence:"+repr(exc))
    return [built,bool(valid and not reasons),reasons,measure]
