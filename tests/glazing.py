"""Parts Workshop regression suite for the real Blender API, geometry and sidebar."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import bpy
import numpy as np

args = sys.argv[sys.argv.index('--')+1:]
out = Path(args[0]).resolve()
out.mkdir(parents=True,exist_ok=False)
root = Path(args[1]).resolve() if len(args)>1 else Path(__file__).resolve().parents[1]/'skills/blender-parts'
sys.path.insert(0,str(root/'scripts'))
import workshop as w
import glazing as g
import glass_review as review
import panel
from mathutils import Vector

checks=[]
def verify(test,description):
    if not test:
        raise AssertionError(description)
    checks.append(description)

def fails(work,reason):
    try:
        work()
    except (ValueError,RuntimeError) as e:
        verify(reason.lower() in str(e).lower(),f'{reason} rejected: {str(e)[:70]}')
    else:
        raise AssertionError('Did not reject '+reason)

def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new('Metre blank')
    mesh.from_pydata([(-.1,-.54,1.),(.55,-.54,1.),(.55,.54,1.),(-.1,.54,1.)],[],[(0,1,2,3)])
    mesh.update()
    uv=mesh.uv_layers.new(name='Base UV')
    for loop,value in zip(uv.data,[(0.,0.),(1.,0.),(1.,1.),(0.,1.)]):
        loop.uv=value
    mesh.materials.append(bpy.data.materials.new('Retain me'))
    obj = bpy.data.objects.new('Test roof',mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    a,parts=w.workbench([obj],'objects')
    w.save_graph(a,parts,source)
    verify(parts[0][w.TAG]=='Test roof','Source has the expected name')

source=out/'Roof.blend'
setup()
original=w.digest(source)
demo=json.loads((root/'assets/pane-example.json').read_text(encoding='utf-8-sig'))
demo['source_sha256']=original
file=out/'Profile.json'
def write(cfg):
    file.write_text(json.dumps(cfg,ensure_ascii=False),encoding='utf-8')

write(demo)
expected=2616
r=g.run(source,file,out/'First')
verify(r['preview']['triangles']==expected,'Default 30 by 16 grid and two sweeps')
verify(r['before']['triangles']==2 and r['after']['triangles']==4498,'One donor quad and closed shells')
verify(r['panes'][0]['contact']=={'points_per_edge':92,'max_gap_mm':0.},'All shared boundary vertices')
verify(r['panes'][0]['clearance']['tested']==2447,'Nonempty set of vertex and centroid tests')
verify(all(abs(r['panes'][0]['clearance'][k]-4.)<.003 for k in ['min_mm','max_mm','median_mm']),
       'Known 4 mm offset above a 1 m high backing')
verify(all(k['closed'] and k['volume_cm3']>0 for k in r['panes'][0]['layers']),'Positive closed volumes')
verify(w.digest(source)==original and r['reopened'],'Source bytes and round trip')
a,children=w.find_assembly()
body=next(c for c in children if c[w.TAG]=='Test roof')
verify(len(children)==4 and body.data.materials[0].name=='Retain me' and body.data.uv_layers[0].name=='Base UV',
       'Original material and named UV survived')
verify(np.allclose([tuple(p.co) for p in body.data.vertices],
    [(-.1,-.54,1.),(.55,-.54,1.),(.55,.54,1.),(-.1,.54,1.)]),'Original donor coordinates unchanged')
w.slide(a,1.)
verify(w.bbox(w.evaluate(a))!=r['after']['bounds'],'Explode separates fitted parts')
w.slide(a,0.)
verify(w.bbox(w.evaluate(a))==r['after']['bounds'],'Reversible reassembly')
audit=review.run(out/'First',out/'Independent')
verify(audit['imported']['zones']=={0:960,1:920,2:736} and audit['imported']['max_bounds_delta_mm']<.02,
       'GLB re-import preserved scale, mesh and encoded UV zones')
verify(audit['cut']['rim_samples']>=184 and audit['cut']['max_gap_mm']<=.02,
       'Independent shell cut matches the removed pane')
old=w.digest(out/'First'/'Fit.json')
fails(lambda:g.run(source,file,out/'First'),'new output')
verify(old==w.digest(out/'First'/'Fit.json'),'Completed review untouched on retry')

def bad_input(key,value,reason,top=False):
    cfg=deepcopy(demo)
    (cfg if top else cfg['panes'][0])[key]=value
    write(cfg)
    fails(lambda:g.run(source,file,out/'Invalid'),reason)
    verify(not (out/'Invalid').exists() and original==w.digest(source),reason+' preserved inputs')

bad_input('source_sha256','0'*64,'source revision',True)
bad_input('basis',[[1,0,0],[0,1,0],[0,0,-1]],'right-handed')
bad_input('grid',[2,12,4],'Invalid grid')
bad_input('drift_mm',[[4,0,4]],'matching drift')
bad_input('lift_mm',float('nan'),'finite numbers')
bad_input('lift_mm',.65,'clearance outside')
bad_input('lift_mm',6.5,'clearance outside')
bad_input('backing',['Missing trim'],'missing or ambiguous',True)
bad_input('max_exterior_triangles',expected-1,'Exterior has',True)
bad_input('panes',demo['panes']*2,'duplicate pane',True)
bad_input('guards_mm',[38,0.,.05],'guard height')
bad_input('unrecognized',3,'Unexpected keys')
bad_input('origin_mm',[3000.,0.,0.],'no backing')
bad_input('rails',[dict(name='Blade',finish='arm',sections_mm=[[[1,2,3]]]*2)],'Ring size')
# Counterexample for a one-use iterator losing the first cap on the GLB path.
rail=g.rail(dict(name='Cap regression',finish='blade',
    sections_mm=[[[0,y,8],[6,y,8],[6,y,0],[0,y,0]] for y in (0,15)]))
verify(all(len(f)>=3 for f in rail.live) and rail.closed()['exterior_triangles']==12,'Both rail caps exported')
write(demo)
w.source(source)
panel.register()
try:
    code=bpy.ops.workshop.glazing(filepath=str(file))
    sibling=out/'Roof-Glass-01'
    verify('FINISHED' in code and (sibling/'Fitted.blend').is_file(), 'Sidebar operator builds a new sibling')
    verify(Path(bpy.data.filepath).resolve()==source and len(w.find_assembly()[1])==1,
           'Sidebar preserves the live scene')
    verify(json.loads((sibling/'Fit.json').read_text())['preview']['triangles']==expected,
           'Sidebar and command line agree')
    verify(w.digest(source)==original,'No writes to source in child session')
finally:
    panel.unregister()

(out/'results.json').write_text(json.dumps(dict(passed=len(checks),checks=checks),indent=2),encoding='utf-8')
print('GLAZING TESTS PASSED',len(checks),flush=True)
