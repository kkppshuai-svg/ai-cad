"""Each function specifies a distinct component and independent functional gauges."""
from geometry import *
FAMILIES={}
BUILD={}
def family(name):
    def register(fn):
        BUILD[fn.__name__]=fn
        FAMILIES[fn.__name__]=name
        return fn
    return register
loc=family("workholding")
support=family("load_support")
drive=family("power_connection")
guide=family("motion_adjustment")
case=family("enclosure")
seal=family("fluid_control_blind")

@loc
def vee_block():
    return R("Two inclined lands locate round stock",[B(0,0,0,30,18,16)],[B(0,0,11,16,22,16).rotate((0,0,11),(0,1,11),45)],[block(-12,0,2,8,2),block(12,0,2,8,2)],[C(0,0,7,4.7,16,"y")],"bar seating envelope")
@loc
def drill_bushing():
    return R("Hardened bore guides a drill; shoulder sets axial datum",[C(0,0,0,6,14),C(0,0,6,9,3)],[pin(0,0,3,22)],[block(7.5,0,1,2,1,6)],[pin(0,0,2.8,21)],"tool passage and flange")
@loc
def diamond_locator():
    return R("Relieved pin locates one transverse axis without overconstraint",[C(0,0,-3,7,4),C(0,0,2,4,8)],[B(0,5,3,12,6,9),B(0,-5,3,12,6,9)],[block(3,0,1,1,3,2)],[block(0,3.5,3,2,3,3)],"relieved transverse saddle")
@loc
def toe_clamp():
    return R("Offset toe bears on a low work edge under bolt preload",[B(0,0,2,28,10,5),B(10,0,-1,8,10,5),B(-11,0,-1,6,10,5)],[pin(-2,0,2.2,14)],[block(11,0,3,3,2,-2)],[pin(-2,0,2,14),block(2,0,6,5,1,-2)],"toe contact and bolt passage")
@loc
def strap_clamp():
    return R("Slotted bridge distributes stud preload between two supports",[B(0,0,0,32,11,6)],[B(0,0,0,14,4,10)],[block(-12,0,4,4,3),block(12,0,4,4,3)],[B(0,0,0,12,3,10)],"stud adjustment stroke")
@loc
def angle_plate():
    return R("Perpendicular fixture faces establish a right-angle datum",[B(0,0,-5,26,20,4),B(-11,0,3,4,20,20)],[C(-11,0,7,3,8,"x"),pin(4,0,2.5,20)],[block(-11,5,2,2,7,3)],[C(-11,0,7,2.7,12,"x"),pin(4,0,2)],"two orthogonal fastener axes")
@loc
def eccentric_clamp():
    return R("Offset pivot changes radial reach as the cam turns",[disk(0,0,11,6)],[pin(-4,0,2.5)],[block(8,0,2,2,2)],[pin(-4,0,2.2)],"eccentric pivot and outer lobe")
@loc
def expanding_collet():
    body=C(0,0,0,8,20); cuts=[pin(0,0,4,24)]
    cuts += [turn(B(6,0,4,9,1.2,14),a) for a in (0,120,240)]
    return R("Axial slots isolate radially compliant jaws",[body],cuts,[block(6,0,1,1,2,-7)],[pin(0,0,3.8,26),block(6,0,2,.8,6,5)],"jaw separation and common heel")
@loc
def taper_arbor():
    return R("Cone centers a ring against an axial shoulder",[cq.Solid.makeCone(7,3,16,(0,0,-6)),C(0,0,-7,10,3)],[],[block(5,0,1,1,2,-4)],[block(5.8,0,1,1,2,7)],"taper lead-in and seat")
@loc
def dowel_jig():
    return R("Two separated bushings transfer a precision pin pitch",[B(0,0,0,32,12,9)],[pin(-9,0,2.6),pin(9,0,2.6)],[block(0,0,6,4,4)],[pin(-9,0,2.4),pin(9,0,2.4)],"paired pin registration")
@loc
def soft_vise_jaw():
    return R("Stepped jaw captures a thin workpiece above a lower ledge",[B(0,0,0,28,14,14)],[B(0,5,6,32,7,6),C(-8,0,-2,2,20,"y"),C(8,0,-2,2,20,"y")],[block(0,5,8,2,2,1)],[block(0,5,14,3,3,6)],"workpiece ledge clearance")
@loc
def fixture_stop():
    return R("End fence arrests translation against a vertical face",[B(0,0,-3,26,14,4),B(9,0,3,6,14,14)],[pin(-6,0,2.5)],[block(9,0,2,6,6,4)],[block(2,0,6,8,4,4)],"stock approach to stop")
@loc
def alignment_fork():
    return R("Open fork straddles a stud for lateral installation",[B(0,0,0,28,18,5)],[B(8,0,0,18,8,9)],[block(7,6,6,2,2),block(7,-6,6,2,2)],[block(10,0,16,6,8)],"lateral stud sweep")
@loc
def rest_button():
    return R("Raised replaceable face sets a work support plane",[C(0,0,2,8,3),C(0,0,-3,3,8)],[],[block(6,0,1,1,1,2)],[block(5,0,2,2,3,-3)],"press stem and raised face")
@loc
def edge_wedge():
    return R("Inclined bearing face converts horizontal travel to lift",[P([(-12,-5),(12,-5),(12,6),(-12,-2)],10)],[],[block(8,0,2,2,3)],[block(-8,2,2,2,4)],"wedge slope profile")
@loc
def toggle_link():
    return R("Unequal lever arms transmit toggle clamp pull through three pivots",[P([(-14,-5),(12,-5),(9,10),(-14,4)],5)],[pin(-9,0,2),pin(5,5,1.8),pin(8,-1,1.6)],[block(-2,0,3,2,2)],[pin(-9,0,1.7),pin(5,5,1.5),pin(8,-1,1.3)],"three pivot fits")
@loc
def bench_dog():
    return R("Square post keys against rotation and presents an elevated fence",[B(0,0,-3,8,8,16),B(2,0,6,13,9,4)],[],[block(6,0,2,3,2,6)],[block(6,0,2,3,5,-2)],"keyed post and fence overhang")
@loc
def quarter_turn_lug():
    return R("Radial locking tabs bear behind a panel after insertion",[C(0,0,0,4,12),B(0,0,4,19,5,3)],[],[block(8,0,2,2,1,4)],[block(8,0,2,2,4,0)],"under-tab panel clearance")
@loc
def pull_stud():
    return R("Enlarged mushroom head permits axial drawbar capture",[C(0,0,-3,4,10),C(0,0,3,2.7,5),C(0,0,6,5.5,3)],[],[block(4,0,1,1,1,6)],[block(4,0,1,1,1,3)],"gripper neck access")
@loc
def spherical_washer():
    ball=cq.Solid.makeSphere(10,angleDegrees1=-90)
    body=ball.intersect(B(0,0,5.5,22,22,5))
    return R("Spherical bearing surface accommodates angular seating error",[body],[pin(0,0,3,24)],[block(5,0,1,1,1,5)],[pin(0,0,2.6,24),block(9,0,1,1,1,7)],"spherical shoulder and bolt axis")
@support
def pillow_block():
    return R("Pedestal transfers journal load to two foundation bolts",[B(0,0,-6,34,12,4),B(0,0,-1,16,12,12),C(0,0,4,9,12,"y")],[C(0,0,4,5.2,18,"y"),pin(-13,0,1.8,20),pin(13,0,1.8,20)],[block(0,0,3,4,2,-3)],[C(0,0,4,5,20,"y"),pin(13,0,1.5,20)],"journal insertion and supported pedestal")
@drive
def sleeve_coupling():
    return R("Keyed sleeve transmits torque between coaxial shafts",[C(0,0,0,9,22)],[pin(0,0,4,26),B(0,4,0,2.6,3,26)],[block(7,0,2,2,10)],[pin(0,0,3.8,26),block(0,4.5,1.8,1.1,24)],"shaft plus key insertion")
@guide
def dovetail_slide():
    s=P([(-12,-6),(12,-6),(12,6),(6,6),(9,-1),(-9,-1),(-6,6),(-12,6)],22)
    return R("Undercut ways retain a prismatic carriage against lift-off",[s],[],[block(9,4,2,2,12),block(0,-4,10,2,12)],[P([(-8,-.5),(8,-.5),(5,5),(-5,5)],30)],"continuous captured slider stroke")
@case
def instrument_tray():
    return R("Recessed walls protect electronics over an integral bottom",[B(0,0,0,36,24,14)],[B(0,0,3,31,19,16)],[block(0,0,20,10,1,-6)],[block(0,0,30,18,12,2)],"electronics placement volume")
@seal
def check_valve_seat():
    return R("Conical annular seat supports a ball while allowing upstream inflow",[C(0,0,0,9,9)],[pin(0,0,3,14),cq.Solid.makeCone(3,6,5,(0,0,0))],[block(7,0,1,2,3)],[pin(0,0,2.8,14),block(4,0,1,1,1,4)],"throat and conical seat relief")
@support
def thrust_pad():
    return R("Annular face carries axial thrust while a center shaft passes",[ring(12,5,4)],[],[block(8,0,3,4,2),block(-8,0,3,4,2)],[pin(0,0,4.7)],"opposed axial bearing lands")
@support
def trunnion_cradle():
    return R("Two coaxial cheeks carry a swivelling trunnion",[B(0,0,-6,28,24,4),B(0,9,2,18,4,18),B(0,-9,2,18,4,18)],[C(0,0,5,3.5,28,"y")],[block(0,9,3,2,3,-1)],[C(0,0,5,3.2,30,"y"),block(0,0,14,12,8,3)],"coaxial pivot and body swing pocket")
@support
def cantilever_gusset():
    return R("Triangular web carries an overhung shelf back to a wall",[P([(0,0),(28,0),(0,22)],5)],[],[block(3,12,2,4,2),block(18,2,4,2,2)],[block(20,14,4,4,4)],"compression web and underside clearance")
@support
def I_joist():
    return R("Separated flanges resist bending with a central shear web",[B(0,0,0,3,32,20),B(0,0,9,18,32,3),B(0,0,-9,18,32,3)],[],[block(7,0,2,12,1,9),block(0,0,2,12,8)],[block(6,0,5,15,10)],"web and opposing flange section")
@support
def torsion_box():
    return R("Closed rectangular cell carries torsion around its perimeter",[B(0,0,0,22,28,15)],[B(0,0,0,17,32,10)],[block(9.5,0,1,12,6),block(0,0,8,12,1,6)],[block(0,0,15,32,8)],"closed section and clear core")
@support
def cable_saddle():
    return R("Curved saddle spreads radial cable load over an arc",[B(0,0,0,24,14,12)],[C(0,0,7,8,18,"y")],[block(0,0,5,7,2,-4)],[C(0,0,7,7.8,18,"y")],"cable cradle fit")
@support
def flange_bearing():
    return R("Pilot boss registers a radial bearing to a three-bolt wall flange",[regular(3,18,4,-3),C(0,0,1,7,10)],[pin(0,0,4,18),*holes([(12,0),(-6,10),(-6,-10)],1.4)],[block(5.5,0,1,1,4,2)],[pin(0,0,3.8,16),pin(12,0,1.2,16)],"pilot seat and bolt circle")
@support
def counterbored_seat():
    return R("Annular shoulder retains a bearing outer race at assembly depth",[C(0,0,0,12,12)],[pin(0,0,5,20),C(0,0,3,8,8)],[block(6.5,0,1,1,2,-3)],[C(0,0,3,7.8,7),pin(0,0,4.7,18)],"outer race shoulder and shaft clearance")
@support
def foot_leveler():
    return R("Broad floor pad distributes force from a central adjustment post",[C(0,0,-3,14,4),C(0,0,3,4,10)],[],[block(10,0,3,3,1,-3),block(0,0,3,3,5,3)],[block(8,0,3,3,5,3)],"floor footprint and exposed stem")
@support
def standoff():
    return R("Hex spacer establishes board separation around a through bolt",[regular(6,6,18)],[pin(0,0,2,22)],[block(3.5,0,1,2,12)],[pin(0,0,1.8,22)],"bolt and full height spacer wall")
@support
def line_hanger():
    return R("Overhead eye suspends a pipe ring from a separate pin",[ring(11,8,4),disk(0,12,4.5,4)],[pin(0,13,1.8),pin(0,0,8)],[block(0,9,1,1,2)],[pin(0,0,7.7,12),pin(0,13,1.5)],"hanger eye and pipe passage")
@support
def axle_fork():
    return R("Parallel dropouts allow lateral wheel axle removal",[B(0,0,-5,20,22,4),B(0,-9,1,14,4,14),B(0,9,1,14,4,14)],[B(0,0,7,5,28,12)],[block(5,9,2,2,5,3)],[B(0,0,8,4,26,12)],"open opposed axle slots")
@support
def shallow_arch():
    outer=C(0,0,0,14,9,"y").cut(C(0,0,0,10,14,"y"))
    return R("Curved compression member bridges an opening", [outer.intersect(B(0,0,8,30,12,16))],[],[block(0,0,2,3,2,12)],[block(0,0,12,12,5,4)],"crown thickness and spanned opening")
@support
def tripod_spider():
    return R("Three radial feet stabilize a central instrument post",[C(0,0,0,5,8),*[turn(B(8,0,-2,18,4,4),a) for a in (0,120,240)]],[pin(0,0,2,12)],[block(14,0,3,2,2,-2)],[pin(0,0,1.8),block(-9,0,3,3,3,-2)],"post engagement and outrigger")
@support
def leaf_spring():
    return R("Thin bending strip bridges two mounting eyes",[B(0,0,0,34,6,2),disk(-17,0,4,2),disk(17,0,4,2)],[pin(-17,0,1.7),pin(17,0,1.7)],[block(0,0,12,4,1)],[pin(-17,0,1.5),pin(17,0,1.5),block(0,0,12,4,2,-3)],"working length and flexure space")
@support
def diaphragm_flexure():
    return R("Thin annular diaphragm carries a moving center boss",[C(0,0,0,14,1.4),ring(14,11,4),C(0,0,0,4,5)],[],[block(8,0,2,2,.7),block(0,0,3,3,3)],[block(8,0,3,2,1,2)],"diaphragm deflection gap")
@support
def lintel_corbel():
    return R("Stepped bearing ledges transfer beam reaction into a wall",[B(0,0,-5,22,14,6),B(-4,0,0,14,14,6),B(-7,0,5,8,14,6)],[],[block(8,0,3,4,3,-5),block(-7,0,3,4,4,5)],[block(7,0,5,5,4,1)],"stepped load introduction")
@support
def isolator_mount():
    return R("Waisted elastomer web isolates two load spreading pads",[C(0,0,0,5,12),C(0,0,-6,10,3),C(0,0,6,10,3)],[],[block(0,0,4,4,7),block(8,0,1,1,1,6)],[block(8,0,2,2,6)],"radial bulging space under compression")
@support
def knife_edge_pivot():
    return R("Triangular ridge provides a narrow rocking fulcrum",[P([(-10,-4),(10,-4),(0,5)],18)],[],[block(0,3,.8,.8,10)],[block(5,3,2,2,10)],"narrow fulcrum and rocking relief")
@drive
def spur_gear():
    n=18; pitch=9.; base=pitch*math.cos(math.radians(20)); root=7.75; tip=10.
    def theta(r):
        v=math.sqrt(max(0,(r/base)**2-1))
        return math.pi/(2*n)-.012+math.tan(math.radians(20))-math.radians(20)-(v-math.atan(v))
    pts=[]
    for i in range(n):
        angle=2*math.pi*i/n
        flank=[(root,theta(base))]+[(r,theta(r)) for r in (base,(base+tip)/2,tip)]
        for r,a in [(r,angle-d) for r,d in flank]+[(r,angle+d) for r,d in reversed(flank)]:
            pts.append((r*math.cos(a),r*math.sin(a)))
    return R("Involute tooth flanks transmit rotation between parallel shafts",[P(pts,5)],[pin(0,0,2.5)],[block(9,0,.5,.5,3)],[pin(0,0,2.3),turn(block(9,0,.6,.4,7),10)],"tooth land, mating tooth space and shaft fit")
@drive
def chain_sprocket():
    blank=disk(0,0,13,4); pockets=[turn(C(12,0,0,2.1,8),30*i) for i in range(12)]
    return R("Roller pockets index a chain around a pitch circle",[blank],[pin(0,0,3),*pockets],[turn(block(11,0,1,1,2),15)],[C(12,0,0,1.9,8),pin(0,0,2.8)],"roller seating and tooth separation")
@drive
def v_belt_sheave():
    profile=cq.Workplane("XZ").polyline([(3,-5),(13,-5),(13,-3.5),(9,0),(13,3.5),(13,5),(3,5)]).close().revolve().val()
    return R("Conical groove flanks transmit belt traction",[profile],[],[block(11,0,1,1,1,4)],[block(11.8,0,1,1,1),pin(0,0,2.8,14)],"belt groove and shaft fit")
@drive
def crank():
    return R("Offset pin converts rotation into connecting rod motion",[bar(0,0,15,0,6,4),disk(0,0,5,5),C(15,0,3,2.8,6)],[pin(0,0,2.4)],[block(15,0,2,2,3,4)],[pin(0,0,2.1),block(9,4,2,2,3,4)],"crank throw and big-end clearance")
@drive
def bellcrank():
    return R("Two lever arms redirect a pull through a right angle",[bar(0,0,15,0,5,4),bar(0,0,0,12,5,4),disk(0,0,4,4)],[pin(0,0,1.8),pin(14,0,1.3),pin(0,11,1.3)],[block(7,0,4,2,2)],[pin(14,0,1),pin(0,11,1),pin(0,0,1.5)],"perpendicular link pin locations")
@drive
def connecting_rod():
    return R("A rigid link transmits reciprocation between dissimilar journal eyes",[bar(-12,0,11,0,5,4),disk(-12,0,6,5),disk(11,0,4,5)],[pin(-12,0,3.7),pin(11,0,2)],[block(0,0,8,2,2)],[pin(-12,0,3.4),pin(11,0,1.7)],"two journal fits and connecting web")
@drive
def oldham_disk():
    return R("Orthogonal sliding tongues accommodate parallel shaft offset",[disk(0,0,12,4),B(0,0,2.5,21,4,3),B(0,0,-2.5,4,21,3)],[],[block(8,0,2,2,1,3),block(0,8,2,2,1,-3)],[block(6,4,5,2,1,3),block(4,6,2,5,1,-3)],"orthogonal tongue engagement and slide relief")
@drive
def universal_cross():
    return R("Two perpendicular journals intersect at a universal joint center",[C(0,0,0,3,23,"x"),C(0,0,0,3,23,"y"),C(0,0,0,5,6)],[],[block(9,0,3,2,2),block(0,9,2,3,2)],[block(8,8,3,3,4)],"cross journal and yoke articulation pocket")
@drive
def jaw_coupler():
    return R("Three radial dogs engage a compliant spider",[disk(0,0,11,4),*[turn(B(7,0,3,6,4,5),a) for a in (0,120,240)]],[pin(0,0,3)],[block(7,0,2,2,2,4)],[turn(block(7,0,3,2,2,4),60),pin(0,0,2.8)],"dog flank and insert pocket")
@drive
def ratchet_wheel():
    return R("Asymmetric teeth allow pawl overrunning in one direction",[teeth(12,8,11,4,True)],[pin(0,0,2.5)],[turn(block(9.5,0,.4,.4,2),24)],[block(10,0,.5,.5,6),pin(0,0,2.2)],"pawl stop face and root clearance")
@drive
def geneva_star():
    slots=[turn(B(10,0,0,11,2.8,8),a) for a in (0,90,180,270)]
    relief=[turn(C(11,11,0,6,8),a) for a in (0,90,180,270)]
    return R("Driver pin enters radial slots for intermittent indexing",[disk(0,0,13,4)],[*slots,*relief,pin(0,0,2)],[block(4,3,1,1,2)],[block(9,0,8,2,7),pin(0,0,1.7)],"driver pin radial entry")
@drive
def rack():
    points=[(-15,-3),(15,-3),(15,1)]
    for x in range(12,-16,-3): points.extend([(x+2.8,1),(x+2.2,3),(x+1,3),(x+.4,1)])
    points.append((-15,1))
    return R("Linear tooth pitch converts pinion rotation to translation",[P(points,6)],[],[block(1.6,2,.5,.5,3)],[block(.1,2,.4,.4,8)],"tooth head and mating tooth gap")
@drive
def splined_hub():
    grooves=[turn(B(4.6,0,0,2.3,1.6,18),60*i) for i in range(6)]
    return R("Multiple axial splines distribute shaft torque",[disk(0,0,9,12)],[pin(0,0,4,18),*grooves],[turn(block(5,0,.7,.8,7),30)],[block(5,0,.6,1,16),pin(0,0,3.7,16)],"spline tooth engagement and entry")
@drive
def shaft_key():
    return R("Parallel key bridges hub and shaft keyways in shear",[B(0,0,0,16,5,4),disk(8,0,2.5,4),disk(-8,0,2.5,4)],[],[block(0,0,12,4,3)],[block(9.5,2.8,1,1,5)],"parallel side lands and rounded end relief")
@drive
def friction_clutch_plate():
    return R("Separated annular friction track transmits an axial clutch load",[ring(15,3.5,2),ring(15,10,3)],[],[block(12,0,2,3,2.5)],[pin(0,0,3.2),block(6,0,2,2,.6,1.6)],"friction track and recessed hub")
@drive
def capstan():
    return R("Drum transmits cable tension through wrap friction",[C(0,0,0,8,18),C(0,0,-9,12,2),C(0,0,9,12,2)],[pin(0,0,2.6,26)],[block(7,0,1,2,12)],[block(10,0,2,2,14),pin(0,0,2.3,26)],"wrap space between end flanges")
@drive
def face_spanner_nut():
    return R("Opposed face sockets accept a pin spanner in confined space",[ring(11,4,6)],[pin(-7,0,1.6),pin(7,0,1.6)],[block(0,7,2,2,3)],[pin(-7,0,1.4),pin(7,0,1.4),pin(0,0,3.7)],"axial pin tool access")
@drive
def clevis_pin():
    return R("Headed pivot pin is retained by a transverse cotter",[C(0,0,0,3.5,22),C(0,0,-10,6,3)],[C(0,0,8,1.1,10,"x")],[block(0,0,3,3,9)],[C(0,0,8,.9,11,"x")],"cotter insertion and bearing shank")
@drive
def hinge_leaf():
    return R("Rolled knuckles transmit hinge load while leaving a mating knuckle gap",[B(0,4,0,28,9,3),C(-10,-1,1,3.5,8,"x"),C(10,-1,1,3.5,8,"x")],[C(0,-1,1,1.7,36,"x"),B(0,-2,1,11,4,8)],[block(0,5,10,3,1)],[C(0,-1,1,1.4,36,"x"),block(0,-2,8,2,4,1)],"hinge pin path and interleaving knuckle")
@guide
def linear_bushing():
    return R("Long cylindrical guide constrains a translating shaft",[ring(8,4,26)],[],[block(6,0,2,2,18)],[pin(0,0,3.8,36)],"straight shaft stroke")
@guide
def twin_rail_carriage():
    return R("Separated sliding shafts prevent carriage roll",[B(0,0,0,26,14,12)],[C(-8,0,0,3.1,20,"y"),C(8,0,0,3.1,20,"y")],[block(0,0,5,8,5)],[C(-8,0,0,2.9,28,"y"),C(8,0,0,2.9,28,"y")],"two parallel rail sweeps")
@guide
def t_slot_runner():
    return R("Undercut foot captures a sliding anchor within a T track",[B(0,0,-2,14,18,4),B(0,0,2,7,18,5)],[pin(0,0,2,14)],[block(5,0,2,8,2,-2)],[block(5.5,0,2,20,3,2),pin(0,0,1.7)],"track lip and fastener clearance")
@guide
def slotted_quadrant():
    arc=ring(13,9,9).intersect(B(8,8,0,16,16,12))
    return R("Arcuate slot sets lever angle about a fixed pivot",[disk(0,0,16,4)],[arc,pin(0,0,2.6)],[block(-6,0,3,4,2)],[turn(pin(11,0,1.4),45),pin(0,0,2.3)],"pivot and curved clamp-bolt travel")
@guide
def scotch_yoke():
    return R("Transverse slot converts eccentric pin rotation to linear reciprocation",[B(0,0,0,21,14,5),B(16,0,0,22,4,4)],[B(0,0,0,15,5,9)],[block(18,0,9,2,2)],[block(0,0,14,4,8)],"crank pin transverse sweep")
@guide
def detent_sector():
    stops=[turn(pin(10,0,1.5),a) for a in (-45,0,45)]
    return R("A spring plunger engages discrete angular detents",[disk(0,0,14,5)],[pin(0,0,2),*stops],[block(-8,0,3,3,2)],[turn(pin(10,0,1.2),45),pin(0,0,1.7)],"pivot and indexed plunger access")
@guide
def helical_cam():
    # A roller follows a rising sequence of overlapping axial lands.
    sector=[(0,0)]+[(11*math.cos(a*math.pi/180),11*math.sin(a*math.pi/180)) for a in range(-4,36,4)]
    lands=[turn(P(sector,2+j*.7,(2+j*.7)/2),j*30) for j in range(12)]
    return R("Stepped face cam presents successive lift levels to an axial follower",[disk(0,0,11,3,-1),*lands],[pin(0,0,2.2,25)],[turn(block(8,0,1,1,1,6),280)],[turn(block(8,0,1,1,1,5),15),pin(0,0,2,25)],"indexed lift difference and spindle fit")
@guide
def parallelogram_flexure():
    return R("Parallel beams connect a translating stage to a fixed base",[B(-9,0,0,4,18,5),B(9,0,0,4,18,5),B(0,7,0,20,1.6,5),B(0,-7,0,20,1.6,5)],[],[block(0,7,10,1,3),block(0,-7,10,1,3)],[block(0,0,11,9,8)],"paired flexure ligaments and travel opening")
@guide
def crosshead_shoe():
    return R("Broad sliding shoe guides a wrist pin perpendicular to translation",[B(0,0,-3,26,16,4),B(0,0,2,12,12,10)],[C(0,0,3,2.8,20,"y")],[block(9,0,4,8,2,-3)],[C(0,0,3,2.6,22,"y"),block(9,0,4,10,4,2)],"wrist pin and projecting slide lands")
@guide
def gib_strip():
    return R("Trapezoidal insert takes up side clearance of an inclined way",[P([(-5,-3),(5,-3),(3,3),(-3,3)],26)],[],[block(0,0,4,3,16)],[block(4.8,2,1,1,30)],"bevel clearance along travel")
@guide
def fine_adjust_wheel():
    return R("Radial handle increases torque on an adjustment spindle",[ring(13,10,4),C(0,0,0,4.5,7),*[turn(B(6,0,0,12,2,3),a) for a in (0,120,240)]],[pin(0,0,2,14)],[block(8,0,3,1,2)],[turn(block(7,0,2,2,8),60),pin(0,0,1.7)],"open grip sectors and spindle connection")
@guide
def limit_flag():
    return R("A projecting vane interrupts a position sensor at end of travel",[B(0,0,-3,18,12,3),B(7,0,4,2,8,16)],[pin(-4,0,2,12)],[block(7,0,1,5,8,5)],[block(4,0,2,6,8,5),pin(-4,0,1.7)],"sensor fork clearance around vane")
@guide
def telescopic_stop():
    return R("Cross pin in an axial slot limits the extension of nested tubes",[ring(8,5.5,24)],[B(7,0,2,8,3.5,13)],[block(-7,0,1,1,12)],[block(7,0,7,2.6,11,2),pin(0,0,5.2,30)],"stop pin stroke and inner tube fit")
@guide
def swivel_base():
    return R("Turntable rotates about a pilot and is held down by a rim",[disk(0,0,14,4),C(0,0,-3,5,5)],[pin(0,0,2.2,18)],[block(11,0,3,3,2)],[pin(0,0,1.9,18),block(8,0,3,3,2,-4)],"pilot, axial retention and rotating face")
@guide
def cable_fairlead():
    return R("Flared guide eases cable entry without a sharp rim",[C(0,0,0,8,9)],[pin(0,0,3,15),cq.Solid.makeCone(3,6,4,(0,0,.5))],[block(6,0,2,2,2,-2)],[pin(0,0,2.8,15),block(4.2,0,.7,.7,.7,4)],"clear throat and flared cable mouth")
@guide
def index_comb():
    slots=[B(x,5,0,2.8,10,8) for x in (-9,-3,3,9)]
    return R("Comb gates a lever into separated linear selection positions",[B(0,0,0,28,14,4)],slots,[block(0,4,1,3,2)],[block(-3,5,2,9,7),block(3,5,2,9,7)],"adjacent gate paths and separating tooth")
@guide
def tape_guide():
    return R("Narrow side flanges keep a flat moving web laterally aligned",[B(0,0,-2,26,14,3),B(0,6,1,26,2,6),B(0,-6,1,26,2,6)],[],[block(0,6,12,1,3,1)],[block(0,0,32,9,2,1)],"continuous web passage between edges")
@guide
def scissors_arm():
    return R("Central hinge and two terminal pins form a pantograph link",[bar(-15,0,15,0,5,4),disk(0,0,4,4)],[pin(-15,0,1.4),pin(0,0,2),pin(15,0,1.4)],[block(8,0,4,2,2)],[pin(-15,0,1.1),pin(0,0,1.7),pin(15,0,1.1)],"central and terminal joint axes")
@guide
def spring_plunger_body():
    return R("Stepped bore guides a nose while retaining its larger spring",[C(0,0,0,6,18)],[pin(0,0,2,24),C(0,0,-3,3.8,14)],[block(3,0,1,1,2,6)],[pin(0,0,1.7,24),C(0,0,-4,3.5,10)],"nose stroke and spring pocket")
@case
def finned_heat_sink():
    fins=[B(x,0,3,1.5,22,12) for x in (-10,-5,0,5,10)]
    return R("Fins conduct heat from a common base to open air passages",[B(0,0,-3,26,22,4),*fins],[],[block(0,0,1,10,7,4)],[block(2.5,0,2.5,25,8,4)],"air passage and fin root")
@case
def fan_guard():
    bars=[turn(B(0,0,0,26,1.8,2),a) for a in (0,60,120)]
    return R("Concentric guard and spokes restrict access to a fan opening",[ring(15,12,3),ring(8,6.5,2),*bars],[],[block(10,0,3,1,1)],[turn(pin(10,0,1.2),30)],"guard bridge and airflow aperture")
@case
def labyrinth_cover():
    return R("Nested axial skirts obstruct direct dust ingress",[disk(0,0,3*5,3,-4),ring(15,13,8),ring(9,7,8)],[],[block(8,0,1,1,3,2)],[C(11,0,2,1.3,5)],"mating skirt pocket and inner barrier")
@case
def panel_grommet():
    return R("Two flexible lips straddle sheet metal around a cable",[ring(8,4,7),ring(11,4,2,-3),ring(11,4,2,3)],[],[block(9,0,1,1,1,3)],[pin(0,0,3.7),block(9.4,0,1.5,2,2)],"panel groove and cable passage")
@case
def bulkhead_feedthrough():
    return R("Flanged sleeve carries a service tube through a wall",[ring(6,3,19),ring(12,3,3,-3)],[pin(9,0,1.4,20),pin(-9,0,1.4,20)],[block(4.5,0,1,1,8)],[pin(0,0,2.7,25),pin(9,0,1.1,20)],"service bore and flange fastener")
@case
def terminal_barrier():
    walls=[B(x,0,3,2,14,12) for x in (-10,0,10)]
    return R("Insulating partitions separate adjacent terminal access bays",[B(0,0,-3,24,14,3),*walls],[],[block(0,0,1,6,6,4)],[block(5,0,6,9,10,4),block(-5,0,6,9,10,4)],"terminal bays and intervening barrier")
@case
def filter_frame():
    return R("Peripheral rebate seats a removable porous filter panel",[B(0,0,0,32,22,6)],[B(0,0,0,23,13,10),B(0,0,2,28,18,4)],[block(13,0,1,4,1,-2)],[block(0,0,27,17,2,2),block(0,0,20,10,10)],"filter seat and through-flow opening")
@case
def card_cage():
    stock=[B(0,0,-5,27,25,3),B(-12,0,1,3,25,14),B(12,0,1,3,25,14)]
    cuts=[B(0,0,z,24,28,1.8) for z in (0,4)]
    return R("Opposed grooves register plug-in circuit boards at two levels",stock,cuts,[block(11.8,0,.7,10,1,2)],[block(0,0,23.5,30,1.3),block(0,0,23.5,30,1.3,4)],"board insertion paths and separating rails")
@case
def louver_panel():
    stock=[B(0,0,0,25,23,2).cut(B(0,0,0,20,19,4))]
    for y in (-7,-2,3,8):
        stock.append(B(0,0,0,22,5,1).rotate((0,0,0),(1,0,0),30).translate((0,y,0)))
    return R("Tilted blades shield a vent while leaving passages for air",stock,[],[block(0,-2,8,.5,.4)],[block(0,.5,6,.35,.6)],"tilted slat and free vent throat")
@case
def sight_glass_bezel():
    return R("Annular rabbet retains a transparent inspection disk",[ring(14,8,5)],[C(0,0,2,11,3)],[block(9.5,0,1,1,1,-1)],[C(0,0,2,10.7,2),pin(0,0,7.5,10)],"window seat and optical aperture")
@case
def strain_relief_comb():
    # A continuous web carries separate tie-down tongues for a wire harness.
    return R("Tie slots anchor a harness to a common bridge",[B(0,0,0,28,13,4)],[*[B(x,0,0,2,7,8) for x in (-9,-5,5,9)]],[block(-7,0,1,4,2)],[block(-9,0,1.4,6,7),block(-5,0,1.4,6,7)],"two tie paths and load-bearing bridge")
@case
def o_ring_gland():
    return R("Annular face groove controls compression of a static seal",[disk(0,0,14,6)],[ring(10,7,3,2.5),pin(0,0,4,12)],[block(8.5,0,1,1,1,-1)],[C(8.5,0,2.3,1,1.6),pin(0,0,3.7)],"seal cross-section and groove floor")
@case
def drip_hood():
    return R("Projecting roof and downturned lip shed water beyond a panel opening",[B(0,0,4,26,19,2),B(0,8,0,26,3,9),B(0,-8,2,26,2,5)],[],[block(0,-8,6,1,2,2)],[block(0,-2,19,8,6,-1)],"opening beneath drip edge")
@case
def tamper_shroud():
    return R("Protective collar blocks lateral tool access around a fastener",[ring(9,6.5,12),ring(9,2.5,2,-5)],[],[block(7.8,0,1,1,8)],[C(0,0,2,6.2,10),pin(0,0,2.2,16)],"socket approach and fastener seat")
@case
def snap_lid():
    return R("Two flexible hooks retain a cover behind enclosure ledges",[B(0,0,4,26,18,2),B(11,0,-1,2,8,10),B(-11,0,-1,2,8,10),B(12,0,-5,4,8,2),B(-12,0,-5,4,8,2)],[],[block(13,0,1,4,1,-5)],[block(13,0,1,4,4,-1),block(0,0,15,9,6,-1)],"snap undercut and internal volume")
@case
def drain_sump():
    return R("Recessed collector feeds a through drain at its lowest face",[B(0,0,0,25,20,12),C(0,0,-8,4,7)],[B(0,0,3,20,15,12),pin(0,0,2.4,28)],[block(5,0,3,3,1,-4)],[pin(0,0,2.1,28),block(0,0,17,12,7,2)],"collection pocket and drain continuity")
@case
def cable_splice_shell():
    main=B(0,0,0,30,16,12)
    return R("End apertures admit cables to an accessible splice chamber",[main],[B(0,0,2,22,12,11),C(0,0,1,3,36,"x")],[block(0,0,8,6,1,-5)],[C(0,0,1,2.7,36,"x"),block(0,0,18,9,5,2)],"opposed cable entries and splice cavity")
@case
def pushbutton_bezel():
    return R("Raised rim guards an actuator while allowing its axial stroke",[ring(12,6,3,-3),ring(9,6,10)],[],[block(7.5,0,1,2,6)],[pin(0,0,5.7,16),block(11,0,1,2,3,2)],"actuator stroke and protective rim")
@case
def battery_cradle():
    return R("Contoured trough supports a cylindrical cell between end stops",[B(0,0,0,30,17,12)],[C(0,0,5,7,25,"x")],[block(13.8,0,1,4,4,2),block(0,0,8,3,1,-4)],[C(0,0,5,6.6,24,"x")],"cell seating volume and axial stops")
@seal
def butterfly_disc():
    return R("Rotating disk throttles passage about a transverse spindle",[disk(0,0,12,3),C(0,0,0,3,23,"x")],[C(0,0,0,1.6,30,"x")],[block(0,8,3,2,1)],[C(0,0,0,1.3,30,"x")],"disc land and transverse spindle")
@seal
def orifice_plate():
    return R("Thin sharp-edged aperture meters flow through a flange",[disk(0,0,13,2),B(14,0,0,9,5,2)],[pin(0,0,2.2)],[block(4,0,2,2,1)],[pin(0,0,2)],"metering throat and surrounding land")
@seal
def spool_valve():
    return R("Two sealing lands uncover passages as the spool translates",[C(0,0,0,3,22),C(0,0,-7,6,4),C(0,0,7,6,4)],[],[block(5,0,1,1,2,7),block(5,0,1,1,2,-7)],[block(5,0,2,2,7)],"land spacing and open gallery")
@seal
def spray_nozzle():
    return R("Converging bore accelerates flow toward a small discharge orifice",[C(0,0,0,7,14)],[cq.Solid.makeCone(4.5,1.6,12,(0,0,-7)),pin(0,0,1.6,20)],[block(3,0,1,1,2,4)],[pin(0,0,1.4,20),C(0,0,-5,3.3,2)],"tapered inlet and discharge throat")
@seal
def strainer_basket():
    ports=[pin(x,y,1.4,18) for x,y in [(0,0),(-4,0),(4,0),(0,-4),(0,4)]]
    return R("Perforated floor retains debris in a removable cup",[C(0,0,0,9,12)],[C(0,0,3,7,14),*ports],[block(2,2,1,1,1,-5)],[pin(4,0,1.1,18),C(0,0,3,6.6,10)],"screen passage and collection chamber")
