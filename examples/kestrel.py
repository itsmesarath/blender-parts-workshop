"""Generate the original Kestrel 09 coupe. Run with Blender 5.3 in background.
Coordinates are metres, Z up, nose along -X. Only a new file is written.
"""
import bpy
import bmesh
import math
import sys
from pathlib import Path
from mathutils import Vector, Matrix
from math import pi, sin, cos

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
if out.exists() or out.suffix != '.blend':
    raise ValueError('Choose an unused path ending in .blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
fair = '--fair' in sys.argv[sys.argv.index('--')+2:]
scene.unit_settings.system = 'METRIC'
palette = []

def paint(name, rgb, rough=.32, metal=.0, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb,1)
    m.use_nodes = True
    s = m.node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value = (*rgb,1)
    s.inputs['Roughness'].default_value = rough
    s.inputs['Metallic'].default_value = metal
    if glow:
        s.inputs['Emission Color'].default_value = (*rgb,1)
        s.inputs['Emission Strength'].default_value = glow
    palette.append(m)
    return len(palette)-1

primer = paint('Ceramic primer',(.38,.47,.51),.31,.48)
coal = paint('Black anodised',(.014,.019,.027),.29,.55)
rubber = paint('Rubber',(.009,.011,.014),.61)
alloy = paint('Machined alloy',(.52,.61,.66),.21,.86)
bronze = paint('Bronze',(.58,.235,.048),.24,.75)
glass = paint('Smoked glass',(.008,.028,.045),.13,.53)
led = paint('Ice lamp',(.7,.93,1),.2,.1,4)
red = paint('Stop lamp',(1,.023,.004),.2,.2,3)
amber = paint('Amber',(1,.23,.015),.2,.3,2)
white = paint('Bone',(.87,.86,.75),.36,.1)

# Groups form a disjoint partition. Every face has one semantic owner.
verts,faces,slots,smooth,groups = [],[],[],[],{}
def solid(part, material, points, polys, bevel=0, shade=False):
    bm = bmesh.new()
    vs = [bm.verts.new(x) for x in points]
    for f in polys:
        face = bm.faces.new([vs[j] for j in f])
        face.smooth = shade
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel:
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=bevel,segments=3,
                        affect='EDGES',clamp_overlap=True)
    bm.verts.index_update()
    base = len(verts)
    verts.extend(tuple(v.co) for v in bm.verts)
    groups.setdefault(part,[]).extend(range(base,len(verts)))
    for f in bm.faces:
        faces.append([base+v.index for v in f.verts])
        slots.append(material)
        smooth.append(f.smooth)
    bm.free()

def bridge(part, mat, a,b, radius=0):
    n=len(a)
    solid(part,mat,a+b,[list(range(n)), list(range(n,2*n))]+
          [[i,(i+1)%n,n+(i+1)%n,n+i] for i in range(n)], radius)

def box(part, mat, pos, dims, r=.006, angle=0, axis='Y'):
    rot = Matrix.Rotation(angle,3,axis)
    def side(z):
        return [Vector(pos)+rot@Vector((x*dims[0]/2,y*dims[1]/2,z*dims[2]/2))
                for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    bridge(part,mat,side(-1),side(1),r)

def panel(part,mat,xz,y0,y1,r=.005):
    bridge(part,mat,[(x,y0,z) for x,z in xz],[(x,y1,z) for x,z in xz],r)

def lathe(part,mat,pos,profile,steps=64):
    x,y,z=pos
    rings=[[(x+r*cos(2*pi*j/steps),y+d,z+r*sin(2*pi*j/steps)) for j in range(steps)] for d,r in profile]
    n=len(profile)
    polys=[]
    for i in range(n):
        for j in range(steps):
            def ix(a,b): return (a%n)*steps+b%steps
            polys.append([ix(i,j),ix(i,j+1),ix(i+1,j+1),ix(i+1,j)])
    solid(part,mat,sum(rings,[]),polys,shade=True)

# The sheet metal is lofted over longitudinal stations. The arches are
# openings in the loft and follow the same wheel centres as the brake discs.
import numpy as np
from math import exp, sqrt
from bisect import bisect_right
carbon=paint('Twill',(.018,.021,.024),.34,.4)
silk=paint('Helmet red',(1,.023,.006),.26,.39)
ink=paint('Ink',(.002,.003,.006),.48)
hood=paint('Pearl deck',(.34,.38,.42),.28,.44)
for m in [primer,hood,silk,glass,carbon]:
    b=palette[m].node_tree.nodes['Principled BSDF']
    b.inputs['Coat Weight'].default_value=.55
    b.inputs['Coat Roughness'].default_value=.16

def patch(part,ma,n,m,fn,flip=False):
    base=len(verts)
    verts.extend(fn(i/n,j/m) for i in range(n+1) for j in range(m+1))
    groups.setdefault(part,[]).extend(range(base,len(verts)))
    for i in range(n):
        for j in range(m):
            a=base+i*(m+1)+j
            order=[a,a+m+1,a+m+2,a+1]
            faces.append(order[::-1] if flip else order)
            slots.append(ma)
            smooth.append(True)

def tube(part,mat,points,r,n=7):
    points=list(map(Vector,points))
    path=[]
    for i,p in enumerate(points):
        tangent=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        if i==0:
            up=Vector((0,0,1)) if abs(tangent.z)<.87 else Vector((1,0,0))
        left=tangent.cross(up).normalized()
        up=left.cross(tangent).normalized()
        path.append([tuple(p+r*(left*cos(a*2*pi/n)+up*sin(a*2*pi/n))) for a in range(n+1)])
    patch(part,mat,len(path)-1,n,lambda i,j:path[round(i*(len(path)-1))][round(j*n)])

def curve(points,x):
    i=min(len(points)-2,max(0,bisect_right([p[0] for p in points],x)-1))
    a,b=points[i:i+2]
    prev=points[max(0,i-1)]
    nex=points[min(len(points)-1,i+2)]
    d=b[0]-a[0]
    t=max(0,min(1,(x-a[0])/d))
    return (a[1]+(b[1]-a[1])*t*t*(3-2*t)+d*t*(1-t)*(
        (1-t)*(b[1]-prev[1])/(b[0]-prev[0])-t*(nex[1]-a[1])/(nex[0]-a[0])))

L,R=-2.36,2.29
axles=[-1.395,1.395]
def span(x):
    return curve([(L,.884),(-2.10,1.032),(-1.43,1.106),(-.67,.994),(.14,.957),
                  (1.29,1.137),(1.72,1.122),(2.07,1.051),(R,.946)],x)
def belt(x):
    return curve([(L,.531),(-2.13,.718),(-1.77,.893),(-1.38,.953),(-.86,.877),
                  (-.24,.822),(.38,.866),(1.25,1.004),(1.6,.998),(2.13,.903),(R,.91)],x)
def crown(x):
    return curve([(L,.552),(-2.15,.608),(-1.46,.695),(-.89,.781),
                  (.45,.85),(1.35,.903),(1.75,.885),(R,.933)],x)
def gauss(q):return exp(-q*q)
def deck(x,k):
    t=abs(k)
    factor=t**3*(4-3*t)
    z=crown(x)+(belt(x)-crown(x))*factor
    z+=.032*gauss((t-.815)/.118)-.041*t**16
    z-=.038*gauss((t-.46)/.136)*gauss((x+1.54)/.54)
    return (x,k*span(x),z)
def sidepoint(x,z,h=0):
    t=min(1,max(0,(belt(x)-.041-z)/.64))
    return span(x)+.016*sin(2*pi*t)-.049*t+.02*gauss((z-.32)/.068)+h
def lower(x):
    dx=min(abs(x-k) for k in axles)
    if dx<=.44:return .406+sqrt(max(0,.44**2-dx**2))
    return .172+.234*max(0,1-(dx-.44)/.023)
xs=np.linspace(L,R,145).tolist()
for ax in axles:
    xs.extend(ax+.44*cos(j*pi/42) for j in range(43))
    xs.extend([ax-.463,ax+.463])
xs=sorted(set(round(x,6) for x in xs))
def station(u):return xs[round(u*(len(xs)-1))]
patch('Body',hood,len(xs)-1,44,lambda u,v:deck(station(u),2*v-1))
box('Chassis',carbon,(0,0,.197),(4.44,1.45,.104),.04)
for side,tag in [(-1,'Left'),(1,'Right')]:
    def flank(u,v):
        x=station(u)
        z=lower(x)*(1-v)+(belt(x)-.041)*v
        return x,side*sidepoint(x,z),z
    patch(tag+' quarter',primer,len(xs)-1,10,flank,side>0)
    for axle in axles:
        def arch(u,v):
            angle=pi*u
            rad=.437+.036*v
            x=axle+rad*cos(angle)
            z=.406+rad*sin(angle)
            return x,side*sidepoint(x,z,.009+.019*sin(v*pi)),z
        patch(tag+' arches',carbon,60,5,arch,side<0)
        patch(tag+' arches',ink,52,2,lambda u,v:(arch(u,0)[0],arch(u,0)[1]-side*.345*v,arch(u,0)[2]),side<0)
        for i in range(9):
            x,y,z=arch((i+.5)/9,.5)
            box(tag+' arches',alloy,(x,y,z),(.011,.009,.011),.003,i*.27)
    # Shoulder seams and the narrow swept intake behind the doors.
    for x0 in [-.709,.488]:
        def door(t):
            z=.241+t*.535
            x=x0+.053*(t-.5)**2+.07*t
            return x,side*sidepoint(x,z,.003),z
        tube('Trim',ink,[door(t/18) for t in range(19)],.004,5)
    def scoop(u,v):
        x=.494+.389*u+.107*v
        z=.342+.233*u+(.032+.156*u)*v
        return x,side*sidepoint(x,z,.016+.035*u*v),z
    patch('Side intakes',ink,12,4,scoop,side>0)
    tube('Side intakes',carbon,[scoop(1,i/12) for i in range(13)],.024)
    tube('Side intakes',carbon,[scoop(i/14,1) for i in range(15)],.014)
    box('Trim',coal,(.39,side*sidepoint(.39,.748,.006),.748),(.136,.028,.024),.008,-.064)
    panel('Skirts',carbon,[(-.95,.145),(-.91,.236),(.73,.202),(.95,.324),(.94,.138)],side*.86,side*1.04,.012)
    box('Skirts',silk,(0,side*1.043,.155),(1.87,.016,.018),.005)
    tube('Trim',ink,[(x,y,z+.003) for x,y,z in [deck(x,side*(.56+.07*(x+2.2))) for x in np.linspace(-2.3,-.89,33)]],.0035)
    for j in range(5):
        x=-1.60+.068*j
        tube('Bonnet vents',carbon,[(xx,y,z+.009) for xx,y,z in [deck(x-.033*v,side*(.28+.183*v)) for v in np.linspace(0,1,7)]],.018)

# A curved canopy with a black frit around the glass.
def roofline(x):
    return curve([(-1.04,.744),(-.83,.883),(-.32,1.219),(-.047,1.309),(.35,1.331),
                  (.68,1.305),(1.05,1.212),(1.42,1.054),(1.91,.854)],x)
def fair_curve(anchors):
    """Natural cubic with shared curvature at each join, evaluated by all trim pieces."""
    x,y=np.asarray(anchors).T
    h=np.diff(x)
    matrix=np.diag(2*(h[1:]+h[:-1]))+np.diag(h[1:-1],1)+np.diag(h[1:-1],-1)
    second=np.r_[0,np.linalg.solve(matrix,6*np.diff(np.diff(y)/h)),0]
    def height(u):
        j=min(len(h)-1,max(0,bisect_right(x,u)-1))
        t=(u-x[j])/h[j]
        s=1-t
        return s*y[j]+t*y[j+1]+((s**3-s)*second[j]+(t**3-t)*second[j+1])*h[j]**2/6
    return height

if fair:
    # Preserve the front and rear contacts. Lift the intermediate stations
    # to prevent a reversal in the curvature of the main reflection.
    roofline=fair_curve([(-1.04,.744),(-.83,.902),(-.32,1.219),(-.047,1.309),
                        (.35,1.331),(.68,1.305),(1.05,1.212),(1.42,1.065),(1.91,.854)])

def mirror_cap(side,ma,section):
    # Swept housing, dark gasket and lens share the same loft axis.
    steps=20
    vertices=[]
    for x,radius in section:
        for i in range(steps):
            a=2*pi*i/steps
            y=.116*radius*cos(a)
            z=.048*radius*sin(a)
            vertices.append((x+.145*z+.092*y,side*(1.066+y),1.017+z-.052*y))
    last=len(vertices)-steps
    quads=[[j+i,j+(i+1)%steps,j+steps+(i+1)%steps,j+steps+i]
           for j in range(0,last,steps) for i in range(steps)]
    solid('Mirrors',ma,vertices,quads+[list(range(steps)),list(range(last,last+steps))],shade=True)

def width(x):
    return .637+.143*((x-.32)/1.46)**2
def screen(x,v):
    return x,width(x)*v,roofline(x)-.060*v*v-.025*v**8
patch('Greenhouse',glass,78,26,lambda u,v:screen(-1.04+2.95*u,2*v-1))
patch('Roof',carbon,22,22,lambda u,v:tuple(Vector(screen(-.148+.896*u+.065*(2*v-1)**2,2*v-1))+Vector((0,0,.009))))
for side in [-1,1]:
    def window(x,v):
        _,y,z=screen(x,side)
        return x,side*(.889+(abs(y)-.889)*v+.032*sin(pi*v)),.673+(z-.673)*v
    patch('Greenhouse',glass,66,8,lambda u,v:window(-.986+2.76*u,v),side>0)
    tube('Window trim',coal,[screen(x,side) for x in np.linspace(-.9,1.75,50)],.024)
    tube('Window trim',coal,[window(.512-.018*t,t) for t in np.linspace(.15,1,14)],.031)
    tube('Window trim',silk,[screen(x,side) for x in np.linspace(-.8,1.48,50)],.012)
    tube('Mirrors',carbon,[(-.437,.702*side,.907),(-.49,side*1.05,.99)],.021)
    if fair:
        mirror_cap(side,silk,[(-.578,.11),(-.571,.39),(-.552,.68),(-.513,.91),
                              (-.464,1),(-.437,.998),(-.430,.96)])
        mirror_cap(side,ink,[(-.431,.958),(-.424,.961),(-.417,.88)])
        mirror_cap(side,glass,[(-.419,.85),(-.415,.84),(-.412,.79),(-.410,.43)])
    else:
        box('Mirrors',silk,(-.494,side*1.069,1.015),(.157,.213,.088),.043,-.19)
        box('Mirrors',glass,(-.42,side*1.07,1.024),(.014,.164,.058),.006,-.19)
    for axle,which in zip(axles,['Front','Rear']):
        owner=which+(' left' if side<0 else ' right')
        pos=(axle,side*.927,.406)
        lathe(owner,rubber,pos,[(-.163,.298),(-.163,.363),(-.146,.389),(-.114,.406),
                    (.114,.406),(.146,.389),(.163,.363),(.163,.298)],80)
        lathe(owner,coal,pos,[(-.15,.269),(-.15,.312),(.155,.312),(.155,.269)])
        outer=(axle,side*1.099,.406)
        for radius,ma in [(.311,alloy),(.293,bronze),(.33,coal),(.38,rubber),(.085,alloy)]:
            lathe(owner,ma,outer,[(-.011,radius-.006),(-.01,radius),(.012,radius),(.012,radius-.006)])
        lathe(owner,alloy,(axle,side*1.029,.406),[(-.013,.018),(-.012,.246),(.012,.246),(.013,.018)])
        for k in range(34):
            a=2*pi*k/34
            box(owner,ink,(axle+.215*cos(a),side*1.042,.406+.215*sin(a)),(.012,.003,.012),0,-a)
        box(owner,silk,(axle+.176,side*1.059,.426),(.088,.046,.2),.019)
        for j in range(7):
            ang=2*pi*j/7
            def spoke(r,a,d):
                return (axle+r*cos(ang+a),side*(1.076+d),.406+r*sin(ang+a))
            for s in (-1,1):
                a=[spoke(.063,-.14,d) for d in [0,.03]]
                b=[spoke(.296,.15+s*.123,d) for d in [.014,.041]]
                bridge(owner,bronze,[a[0],a[1],spoke(.063,.22,.03),spoke(.063,.22,0)],
                        [b[0],b[1],spoke(.296,.217+s*.123,.041),spoke(.296,.217+s*.123,.014)],.003)
            box(owner,alloy,spoke(.066,.03,.044),(.014,.013,.014),.003,-ang)
        lathe(owner,coal,outer,[(-.02,.001),(-.019,.083),(.019,.083),(.02,.001)])
        box(owner,silk,(axle,side*1.123,.406),(.052,.017,.052),.005,.785)
        for j in range(62):
            a=2*pi*j/62
            box(owner,rubber,(axle+.402*cos(a),side*.927,.406+.402*sin(a)),(.006,.23,.016),0,-a)
            if j%31 in [3,4,5,6,7,8,9,10,11,12]:
                box(owner,white,(axle+.354*cos(a),side*1.093,.406+.354*sin(a)),(.025,.003,.018),0,-a+.19)

# Unfold the vertical faces into the margins of the deck artwork. A planar
# XY projection alone collapses the entire nose and tail into two lines.
end_u={}
def end(x,u,t):
    _,y,z=deck(x,u)
    pt=(x,y*(.957+.043*t),.172+t*(z-.172))
    end_u[pt]=x+(-1 if x==L else 1)*(1-t)*(z-.172)
    return pt
for x,name in [(L,'Nose'),(R,'Tail')]:
    patch(name,hood,44,8,lambda u,v:end(x,2*u-1,v),x==L)
# Curved lower lip, divided air intakes and swept DRLs.
def lip(u,v):
    y=2.02*(u-.5)
    return L-.164+.135*y*y+.38*v,y,.139+.036*y*y+.022*v
patch('Splitter',carbon,52,5,lip)
tube('Splitter',silk,[lip(t,0) for t in np.linspace(0,1,48)],.013)
box('Splitter',coal,(-2.218,0,.178),(.372,1.81,.061),.025)
box('Nose',ink,(L-.014,0,.326),(.057,1.626,.269),.027)
for i in range(-27,28):
    box('Nose',coal,(L-.045,.029*i,.325),(.018,.006,.22),0)
for i in range(6):
    box('Nose',coal,(L-.048,0,.217+.04*i),(.015,1.57,.006),0)
for s in [-1,1]:
    tube('Nose',silk,[(L-.064,s*.635,.186),(L-.063,s*.478,.46),(L-.061,s*.265,.463)],.024)
    box('Nose',carbon,(L-.014,s*.704,.316),(.099,.354,.287),.047)
    box('Nose',ink,(L-.063,s*.705,.315),(.021,.235,.213),.01)
    for j in range(3):
        box('Nose',coal,(L-.08,s*.705,.245+j*.036),(.026,.216,.012),.004)
    tube('Nose',silk,[(L-.08,s*.834,.172),(L-.08,s*.834,.379),(L-.072,s*.803,.449),(L-.072,s*.538,.449)],.013)
    def lamp(u,v):
        x=L+.028+.394*u+.166*v
        k=.524+.388*u-.158*v
        _,y,z=deck(x,s*k)
        return x,y,z+.013
    patch('Headlamps',ink,22,5,lamp,s>0)
    for v in [.19,.61]:
        tube('Headlamps',led,[tuple(Vector(lamp(t,v))+Vector((0,0,.009))) for t in np.linspace(.04,.973,20)],.011)
    tube('Headlamps',led,[tuple(Vector(lamp(.03,t))+Vector((0,0,.009))) for t in np.linspace(.19,.61,9)],.012)
    for j in range(3):
        box('Nose',led,(L-.09,s*(.66+.046*j),.388),(.012,.024,.062),.004)
    panel('Spoiler stays',carbon,[(1.76,.873),(1.89,.868),(2.09,1.256),(2.001,1.236)],s*.594,s*.626,.008)
    panel('Rear wing',silk,[(1.89,1.199),(1.985,1.342),(2.292,1.366),(2.27,1.185)],s*.994,s*1.022,.009)
def blade(u,v):
    y=2*u-1
    return 1.925+.335*v+.03*y*y,y,1.252+.04*v-.024*sin(pi*v)+.016*y*y
patch('Rear wing',carbon,24,12,blade,True)
tube('Rear wing',silk,[blade(t,1) for t in np.linspace(0,1,25)],.015)
box('Tail',carbon,(R,0,.663),(.096,1.814,.364),.045)
box('Tail',red,(R+.048,0,.738),(.02,1.732,.037),.009)
box('Diffuser',carbon,(R-.005,0,.354),(.15,1.768,.35),.061)
for side in [-1,1]:
    for j in range(2):
        def tip(u,v):
            angle=2*pi*u
            return R+.064+v*.08,side*(.56+.165*j)+.065*cos(angle),.404+.065*sin(angle)
        patch('Diffuser',alloy,24,2,tip)
        tube('Diffuser',coal,[tip(i/24,1) for i in range(25)],.01)
for i in range(-5,6):
    box('Diffuser',carbon,(2.237,i*.155,.222),(.38,.022,.15),.006,-.16)
for i in range(6):
    x=1.041+i*.117
    tube('Louvers',carbon,[tuple(Vector(screen(x,v))+Vector((0,0,.022))) for v in np.linspace(-.94,.94,20)],.031)
box('Badge',silk,(L-.017,0,.501),(.038,.062,.062),.005,.785,'X')
mesh=bpy.data.meshes.new('Kestrel shell')
mesh.from_pydata(verts,[],faces)
mesh.update()
for m in palette: mesh.materials.append(m)
for poly,slot,sm in zip(mesh.polygons,slots,smooth):
    poly.material_index=slot
    poly.use_smooth=sm
# Project body graphics separately from the deck. Other materials tile
# along their two most exposed axes. A single UV set survives assembly.
layer=mesh.uv_layers.new(name='Surface')
for poly in mesh.polygons:
    axis=max(range(3),key=lambda j:abs(poly.normal[j]))
    for loop in poly.loop_indices:
        x,y,z=verts[mesh.loops[loop].vertex_index]
        if poly.material_index==primer:uv=(.5+x/5,z/2.25+(.5 if y>0 else 0))
        elif poly.material_index==hood:uv=(.5+end_u.get((x,y,z),x)/6.25,.5+y/2.5)
        else:uv=[(y,z),(x,z),(x,y)][axis]
        layer.data[loop].uv=uv
obj=bpy.data.objects.new('Kestrel 09',mesh)
scene.collection.objects.link(obj)
for name,ids in groups.items():
    obj.vertex_groups.new(name=name).add(ids,1,'REPLACE')
obj.select_set(True)
bpy.context.view_layer.objects.active=obj
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
print('Kestrel:',len(groups),'groups,',len(faces),'faces')
