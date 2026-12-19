"""Apply a UV wrap to the split Workshop before running assemble.
The input is a Workshop.blend. Keep the output in the same project.
"""
from pathlib import Path
import bpy,sys,numpy as np
src,dst=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:])
if dst.exists() or dst.suffix!='.blend':raise ValueError('Use a new .blend output')
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
rng=np.random.default_rng(9)
def texture(mat,name,pixels):
    h,w,_=pixels.shape
    image=bpy.data.images.new(name,w,h,alpha=False)
    image.colorspace_settings.name='sRGB'
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(pixels/255,0,1)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    tree=bpy.data.materials[mat].node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-480,360)
    tree.links.new(tex.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
ivory=(243,238,215)
red=(251,43,15)
navy=(9,23,32)
sea=(21,195,192)
black=(5,9,13)
def artwork(side,reverse=False):
    w,h=4096,1024 if side else 2048
    u=(np.arange(w,dtype='f')/w-.5)*5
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
        a[(q>.59)&(dot<(.014*np.clip(2-q,0,1))**2)]=sea
        # Number roundel with a hand-drawn slanted 9.
        x=(u+.264)*(-1 if reverse else 1)-.245*(z-.55)
        y=z-.552
        r=(u+.264)**2+y*y
        a[r<.051]=navy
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
    a+=rng.normal(0,2.4,(h,w,1)).astype('f')
    return a
texture('Ceramic primer','09 - Quarter panels',np.vstack((artwork(True),artwork(True,True))))
texture('Pearl deck','09 - Double stripe',artwork(False))
y,x=np.indices((1024,1024),dtype='f')/16
a,b=x+y,x-y
grain=np.where((np.floor(a)+np.floor(b))%4<2,22+26*np.sin(np.pi*(a%1)),12+16*np.sin(np.pi*(b%1)))
def mono(g):
    return g[:,:,None]*np.array([.89,.965,1],dtype='f')
texture('Twill','Bias weave',mono(grain+rng.normal(0,3,grain.shape)))
texture('Rubber','Track compound',mono(rng.normal(25,7,grain.shape)))
bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
