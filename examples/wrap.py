"""Apply a UV wrap to the split Workshop before running assemble.
The input is a Workshop.blend. Keep the output in the same project.
"""
from pathlib import Path
import bpy,sys,numpy as np
src,dst=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:])
if dst.exists() or dst.suffix!='.blend':raise ValueError('Use a new .blend output')
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
rng=np.random.default_rng(9)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/blender-parts/scripts'))
from pbr import connect

def image(name,pixels,color=False):
    height,width=pixels.shape[:2]
    texture=bpy.data.images.new(name,width,height,alpha=False)
    texture.colorspace_settings.name='sRGB' if color else 'Non-Color'
    rgba=np.ones((height,width,4),dtype='f')
    rgba[:,:,:3]=np.clip(pixels,0,1)
    texture.pixels.foreach_set(rgba.ravel())
    texture.update()
    texture.pack()
    return texture

def finish(mat,rgb,rough,relief,coat,depth):
    dy,dx=np.gradient(relief.astype('f'))
    normal=np.stack([-dx,-dy,np.ones_like(dx)],axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    maps={'color':image(mat+' pigment',rgb/255,True),
          'roughness':image(mat+' roughness',rough[:,:,None]),
          'normal':image(mat+' grain',normal*.5+.5)}
    material=bpy.data.materials[mat]
    connect(material,maps,coat=coat,strength=depth)
    bsdf=material.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Coat Roughness'].default_value=.21

ivory=(243,238,215)
red=(237,29,9)
navy=(9,23,32)
sea=(12,177,177)
gold=(247,167,63)
black=(5,9,13)
def artwork(side,reverse=False):
    w,h=4096,1024 if side else 2048
    # Extra deck width covers the unfolded vertical ends of the car.
    u=(np.arange(w,dtype='f')/w-.5)*(5 if side else 6.25)
    v=np.arange(h,dtype='f')[:,None]/h
    a=np.full((h,w,3),ivory,dtype='f')
    if side:
        z=v*1.125
        q=u-1.42*(z-.48)
        a[q>.03]=red
        a[(q>.29)&(q<.33)]=ivory
        a[(q>.39)&(q<.53)]=sea
        a[q>.565]=navy
        a[(q<-.77)&(q>-.87)]=navy
        a[q<-.917]=red
        a[(q<-1.12)&(q>-1.15)]=navy
        a[z[:,0]<.306]=navy
        a[(z[:,0]<.328)&(z[:,0]>.309)]=sea
        a[z[:,0]<.201]=red
        # Halftone taper along the haunch.
        dot=((u%.035-.017)**2+(z%.035-.017)**2)
        a[(q>.59)&(dot<(.010*np.clip(1.76-q,0,1))**2)]=(18,103,114)
        a[(q>.535)&(q<.552)]=gold
        a[(q>-.909)&(q<-.885)]=gold
        a[(q>.68)&(q<1.56)&(z>.535)&(z<.545)]=sea
        for k in range(5):
            f=u-1.6*z+.059*k
            a[(f>.18)&(f<.216)&(z>.355)&(z<.705)]=red if k<3 else ivory
        a[(z[:,0]>.258)&(z[:,0]<.266)]=gold
        # Number roundel with a hand-drawn slanted 9.
        x=(u+.264)*(-1 if reverse else 1)-.245*(z-.55)
        y=z-.552
        r=(u+.264)**2+y*y
        a[r<.051]=navy
        a[r<.048]=gold
        a[r<.046]=ivory
        a[r<.042]=navy
        d=(x/.103)**2+((y-.052)/.084)**2
        a[((d<1)&(d>.19))|((x<.103)&(x>.025)&(y<.055)&(y>-.089))|
          ((x>-.087)&(x<.077)&(y<-.069)&(y>-.129))|((x-.023)**2+(y+.05)**2<.0061)&(y<-.071)]=ivory
        a[(x<-.045)&(x>-.092)&(y<-.069)&(y>-.129)]=red
        for j in range(3):
            a[(u>-.68+j*.053)&(u<-.643+j*.053)&(z>.377)&(z<.428)]=navy
        # Rubber pickup and road specks near the rocker.
        dust=rng.random((h,w))<.096*np.clip(1.7-z*4,0,1)
        a[dust]*=.48
    else:
        y=(v-.5)*2.5
        a[abs(y[:,0])<.17]=navy
        a[abs(y[:,0])<.123]=red
        a[abs(y[:,0])<.018]=ivory
        a[(abs(y[:,0])>.192)&(abs(y[:,0])<.223)]=sea
        q=u-1.32*(abs(y)-1)
        a[(q<-.91)&(abs(y)>.56)]=red
        a[(u>1.3)&(abs(y)>.54)]=navy
        a[(abs(y[:,0])>.171)&(abs(y[:,0])<.185)]=gold
        a[(abs(y)>.68)&(q<-.96)&(q>-1.017)]=navy
        a[(abs(y)>.68)&(q<-1.036)&(q>-1.061)]=gold
        # A rally scrutineering plate on the bonnet.
        x=y-.23*(u+1.81)
        h=u+1.81
        r=y*y+h*h
        a[r<.043]=ivory
        a[r<.04]=navy
        a[r<.034]=gold
        a[r<.032]=navy
        d=(x/.1)**2+((h-.049)/.081)**2
        a[((d<1)&(d>.19))|((x<.10)&(x>.026)&(h<.05)&(h>-.097))|
          ((x>-.08)&(x<.088)&(h<-.06)&(h>-.113))]=ivory
    a+=rng.normal(0,2.4,(*a.shape[:2],1)).astype('f')
    return a
# Fine clearcoat variation over the paint, satin vinyl and trim.
for name,rgb in [('Ceramic primer',np.vstack((artwork(True),artwork(True,True)))),
                 ('Pearl deck',artwork(False))]:
    crop=rgb[::2,::2]
    satin=(crop[:,:,0]<65).astype('f')
    rough=.233+.128*satin+rng.normal(0,.026,satin.shape)
    peel=rng.normal(0,.094,satin.shape)
    finish(name,rgb,rough,peel,.44,.24)
y,x=np.indices((1024,1024),dtype='f')/13.47368421
a,b=x+y,x-y
thread=np.where((np.floor(a)+np.floor(b))%4<2,1.,.51)
weave=np.where(thread>.7,np.sin(np.pi*(a%1)),np.sin(np.pi*(b%1)))
grain=weave*thread
def mono(g):
    return g[:,:,None]*np.array([.89,.965,1],dtype='f')
finish('Twill',mono(13+42*grain),.29+.15*(1-grain),grain*1.25,.48,.59)
grit=rng.normal(0,1,grain.shape)
finish('Rubber',mono(24+grit*6),.61+.083*grit,grit*.31,.015,.42)
# Directional machining on the forged wheels.
tool=np.sin((x+y*.05)*5.31)+rng.normal(0,.35,x.shape)
finish('Bronze',mono(1+tool*.028)*np.array([203,146,69]),.246+tool*.062,tool*.11,.23,.33)
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
