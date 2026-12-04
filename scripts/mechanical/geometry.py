"""Analytic CadQuery solids and independently dimensioned mating gauges, in mm."""
import math
from dataclasses import dataclass
from functools import lru_cache
import cadquery as cq

def B(x,y,z,dx,dy,dz):
    return cq.Solid.makeBox(dx,dy,dz,(x-dx/2,y-dy/2,z-dz/2))
def C(x,y,z,r,h,axis="z"):
    direction={"x":(1,0,0),"y":(0,1,0),"z":(0,0,1)}[axis]
    origin=tuple(a-h*d/2 for a,d in zip((x,y,z),direction))
    return cq.Solid.makeCylinder(r,h,origin,direction)
def P(points,h,z=0):
    return cq.Workplane("XY").polyline(points).close().extrude(h).val().translate((0,0,z-h/2))
def turn(part,angle):
    return part.rotate((0,0,0),(0,0,1),angle)
def bar(x,y,X,Y,w,h,z=0):
    length=math.hypot(X-x,Y-y)
    return turn(B(0,0,z,length+w,w,h),math.degrees(math.atan2(Y-y,X-x))).translate(((x+X)/2,(y+Y)/2,0))
def ring(r,inner,h,z=0):
    return C(0,0,z,r,h).cut(C(0,0,z,inner,h+2))
def regular(n,r,h,z=0):
    return P([(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n)) for i in range(n)],h,z)
def teeth(n,r,R,h,asym=False):
    pts=[]
    for i in range(n):
        for phase,radius in [(0,r),(.18 if not asym else .74,R),(.55 if not asym else .86,R),(.75 if not asym else .94,r)]:
            a=2*math.pi*(i+phase)/n
            pts.append((radius*math.cos(a),radius*math.sin(a)))
    return P(pts,h)
def disk(x,y,r,h=2,z=0): return C(x,y,z,r,h)
def pin(x,y,r=1,h=12): return C(x,y,0,r,h)
def block(x,y,dx=1,dy=1,h=1,z=0): return B(x,y,z,dx,dy,h)
def holes(points,r=1.6,h=30): return [pin(x,y,r,h) for x,y in points]
def join(parts):
    return parts[0] if len(parts)==1 else parts[0].fuse(*parts[1:])
@dataclass
class Recipe:
    mechanism:str
    stock:list
    cuts:list
    material:list
    clear:list
    method:str
    def solid(self):
        s=join(self.stock)
        if self.cuts: s=s.cut(*self.cuts)
        return s.clean()
def R(principle,stock,cuts,material,clear,method):
    return Recipe(principle,stock,cuts,material,clear,method)
