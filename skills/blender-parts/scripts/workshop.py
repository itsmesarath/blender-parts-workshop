"""Blender Parts Workshop. Static meshes, editable native Geometry Nodes, explicit exports."""
from pathlib import Path
import math, json, os, sys, re, argparse, hashlib, struct
from collections import defaultdict, Counter
import bpy, bmesh
from mathutils import Vector as V, Matrix

TAG='WorkshopPart'
MIN_TRIANGLE_AREA=1e-13
def check(cond,why):
    if not cond: raise ValueError(why)
def digest(file):
    with open(file,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def decode(file):
    return json.loads(Path(file).read_text(encoding='utf-8-sig')) if file else {}
def snap(m):
    m.calc_loop_triangles()
    return len(m.loop_triangles)
def bounds(points):
    rows=list(zip(*points))
    check(len(rows)==3 and all(math.isfinite(x) for r in rows for x in r),'Empty or invalid coordinates')
    return [[round(f(r),7) for r in rows] for f in (min,max)]
def bbox(obj):
    return bounds([obj.matrix_world@v.co for v in obj.data.vertices])
def center(b):
    return (V(b[0])+V(b[1]))*.5
def size(b):
    return (V(b[1])-V(b[0])).length
def mesh_summary(obj):
    m=obj.data
    return dict(name=obj.name,vertices=len(m.vertices),faces=len(m.polygons),triangles=snap(m),
                bounds=bbox(obj),uv=[u.name for u in m.uv_layers],
                materials=[s.name if s else None for s in m.materials],
                groups=[g.name for g in obj.vertex_groups],modifiers=[q.type for q in obj.modifiers])
def topology(mesh):
    """Read mesh connectivity without welding seams or triangulating the cage."""
    bm=bmesh.new(use_operators=False)
    try:
        bm.from_mesh(mesh)
        counts=dict.fromkeys(('triangleFaces','quadFaces','ngonFaces','interiorPoles',
                             'looseVertices','wireEdges','boundaryEdges','multiFaceEdges',
                             'windingConflicts'),0)
        samples={}
        def record(key,index):
            counts[key]+=1
            if counts[key]<=8:samples.setdefault(key,[]).append(index)
        for i,face in enumerate(bm.faces):
            sides=len(face.verts)
            if sides==4:counts['quadFaces']+=1
            else:record('triangleFaces' if sides==3 else 'ngonFaces',i)
        for i,edge in enumerate(bm.edges):
            if edge.is_wire:record('wireEdges',i)
            elif edge.is_boundary:record('boundaryEdges',i)
            elif not edge.is_manifold:record('multiFaceEdges',i)
            elif not edge.is_contiguous:record('windingConflicts',i)
        for i,vert in enumerate(bm.verts):
            valence=len(vert.link_edges)
            if not valence:record('looseVertices',i)
            elif valence!=4 and not vert.is_boundary and vert.is_manifold:
                record('interiorPoles',i)
        return dict(counts,samples=samples)
    finally:bm.free()

def source(file):
    check(file.is_file(),f'Missing input {file}')
    if file.suffix.lower()=='.blend':
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
    elif file.suffix.lower() in ('.glb','.gltf'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(file),merge_vertices=False)
    else: raise ValueError('Expected .blend, .glb or .gltf')
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.view_layer.update()
def choose(names):
    allmeshes={o.name:o for o in bpy.context.scene.objects if o.type=='MESH' and len(o.data.polygons)}
    if names:
        check(set(names)<=set(allmeshes),'Missing mesh names '+str(set(names)-set(allmeshes)))
        return [allmeshes[k] for k in names]
    return [o for o in allmeshes.values() if o.visible_get() and not o.hide_render]
def island_keys(m,stitch=False):
    roots=list(range(len(m.vertices)))
    def root(a):
        while a!=roots[a]:
            roots[a]=roots[roots[a]]
            a=roots[a]
        return a
    for edge in m.edges:
        a,b=edge.vertices
        roots[root(b)]=root(a)
    if stitch:
        # Match coincident edges across glTF UV/normal seams without welding any vertices.
        edges={}
        points=[tuple(round(v,7) for v in x.co) for x in m.vertices]
        for edge in m.edges:
            a,b=edge.vertices
            key=tuple(sorted((points[a],points[b])))
            if key in edges:roots[root(edges[key])]=root(a)
            else:edges[key]=a
    names={}
    for f in m.polygons:
        k=root(f.vertices[0])
        yield names.setdefault(k,'Island %03d'%(len(names)+1))
def buckets(o,mode):
    m=o.data
    if mode=='objects':
        return {o.name:list(range(len(m.polygons)))}
    if mode in ('islands','shells'):names=island_keys(m,mode=='shells')
    elif mode=='materials':
        slots=[s.name if s else 'Bare' for s in m.materials] or ['Bare']
        names=[slots[f.material_index] for f in m.polygons]
    elif mode=='groups':
        groups=[{g.group for g in v.groups if g.weight>.5} for v in m.vertices]
        names=[]
        for f in m.polygons:
            matches=set.intersection(*(groups[i] for i in f.vertices))
            check(len(matches)<=1,f'Ambiguous groups on face {f.index} of {o.name}')
            names.append(o.vertex_groups[next(iter(matches))].name if matches else 'Remainder')
    else:raise ValueError(mode)
    groups=defaultdict(list)
    for i,k in enumerate(names):groups[k].append(i)
    return dict(groups)
def extract(obj,indices,name,collection,keep_cage=False):
    if keep_cage:
        check(len(indices)==len(obj.data.polygons),'A modifier stack needs the complete cage')
        piece=obj.copy()
        piece.data=obj.data.copy()
        piece.name='Edit | '+name
    else:
        piece=bpy.data.objects.new('Edit | '+name,obj.data.copy())
    collection.objects.link(piece)
    if not keep_cage:piece.matrix_world=obj.matrix_world.copy()
    for g in obj.vertex_groups:
        if not piece.vertex_groups.get(g.name):piece.vertex_groups.new(name=g.name)
    keep=set(indices)
    if len(keep)!=len(obj.data.polygons):
        bm=bmesh.new()
        try:
            bm.from_mesh(piece.data)
            bm.faces.index_update()
            normals=[tuple(q.vector) for q in obj.data.corner_normals]
            layer=bm.loops.layers.int.new('WorkshopCorner')
            for f,src in zip(bm.faces,obj.data.polygons):
                for loop,idx in zip(f.loops,src.loop_indices):loop[layer]=idx
            toss=[f for f in bm.faces if f.index not in keep]
            bmesh.ops.delete(bm,geom=toss,context='FACES')
            incoming=[normals[loop[layer]] for f in bm.faces for loop in f.loops]
            bm.loops.layers.int.remove(layer)
            bm.to_mesh(piece.data)
            piece.data.normals_split_custom_set(incoming)
        finally:bm.free()
    piece.data.update()
    check(len(piece.data.polygons)==len(indices),f'Face count changed for {name}')
    piece[TAG]=name
    piece['Source mesh']=obj.name
    piece['Source faces']=len(indices)
    return piece

def graph(parts,assembly,extent):
    tree=bpy.data.node_groups.new('Parts | Assembly','GeometryNodeTree')
    tree.is_modifier=True
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    control=tree.interface.new_socket(name='Explode',in_out='INPUT',socket_type='NodeSocketFloat')
    control.default_value=0.;control.min_value=0.;control.max_value=1.
    control.description='Separate the parts for inspection. Use zero to see the assembled asset.'
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def item(cls,label,x,y):
        node=tree.nodes.new(cls);node.location=(x,y);node.label=label
        return node
    link=tree.links.new
    join=item('GeometryNodeJoinGeometry','Assemble',390,100)
    out=item('NodeGroupOutput','Final assembly',640,100)
    link(join.outputs['Geometry'],out.inputs['Geometry'])
    ctr=center(extent)
    for i,piece in enumerate(parts):
        y=(len(parts)-1)*182-i*364
        frame=item('NodeFrame',piece[TAG],-680,y)
        frame.label_size=22
        frame.use_custom_color=True
        frame.color=[(.10,.19,.23),(.22,.15,.09),(.15,.16,.24)][i%3]
        info=item('GeometryNodeObjectInfo','Source',0,0)
        info.parent=frame
        info.transform_space='RELATIVE'
        info.inputs['Object'].default_value=piece
        info.inputs['As Instance'].default_value=False
        for pin in info.outputs:
            if pin.name!='Geometry':pin.hide=True
        amount=item('NodeGroupInput','Inspect',0,-188)
        amount.parent=frame
        amount.outputs['Geometry'].hide=True
        delta=item('ShaderNodeVectorMath','Exploded view',213,-90)
        delta.parent=frame
        delta.operation='SCALE'
        vec=center(bbox(evaluate(piece) if piece.modifiers else piece))-ctr
        if vec.length<.05*size(extent):
            vec=V((math.sin(i*2.39),math.cos(i*2.39),.12))
        delta.inputs[0].default_value=vec.normalized()*size(extent)*(.31+.095*(i%3))
        link(amount.outputs['Explode'],delta.inputs['Scale'])
        move=item('GeometryNodeTransform','Place',440,0)
        move.parent=frame
        link(info.outputs['Geometry'],move.inputs['Geometry'])
        link(delta.outputs['Vector'],move.inputs['Translation'])
        link(move.outputs['Geometry'],join.inputs['Geometry'])
        frame.location=(-620,y)
    mod=assembly.modifiers.new('Parts Workshop','NODES')
    mod.node_group=tree

    assembly['WorkshopControl']=control.identifier
    assembly['WorkshopParts']=json.dumps([o[TAG] for o in parts],ensure_ascii=False)
    return mod

def check_cage(o):
    check(o.visible_get() and not o.parent and not o.data.animation_data and not o.rigid_body,
          'Use a visible, unparented static modeling cage: '+o.name)
    for mod in o.modifiers:
        check(mod.type in {'MIRROR','BEVEL','SOLIDIFY','SUBSURF'},
              f'Unsupported cage modifier {mod.type} on {o.name}')
        check(mod.type!='MIRROR' or not mod.mirror_object,
              'Use a local Mirror plane on '+o.name)

def workbench(objects,by,aliases=None,maximum=80,adjust_ui=True,keep_cages=False):
    """Split once, retain all input faces, and build a linked assembly."""
    check(objects,'Select one or more visible source meshes')
    check(not keep_cages or by=='objects','Keep modeling cages requires splitting by objects')
    aliases=aliases or {}
    classes=[]
    for o in objects:
        check(o.type=='MESH' and not o.data.shape_keys and (keep_cages or not o.modifiers) and not o.constraints and not o.animation_data
              and not o.find_armature() and not o.library and not o.data.library,
              'Requires an editable static mesh with no live deformer, animation or linked data. Inspect '+o.name)
        if keep_cages and o.modifiers:check_cage(o)
        check(all(s.link=='DATA' for s in o.material_slots),'Resolve object material overrides on a copy: '+o.name)
        check(abs(o.matrix_world.to_3x3().determinant())>1e-10,'Singular transform on '+o.name)
        groups=buckets(o,by)
        for k,ids in groups.items():
            label=o.name+' / '+k if len(objects)>1 and by!='objects' else k
            classes.append((o,label,ids))
    check(set(aliases)<=set(k for _,k,_ in classes),'Unknown alias source')
    grouped={}
    for o,k,ids in classes:
        label=aliases.get(k,k)
        check(isinstance(label,str) and label.strip() and len(label.encode())<=54,'Name must be 1..54 UTF-8 bytes')
        if label not in grouped:grouped[label]=(o,[])
        check(grouped[label][0]==o,'Cannot combine differently transformed objects under '+label)
        grouped[label][1].extend(ids)
    check(0<len(grouped)<=maximum,f'{len(grouped)} parts. Group related regions or adjust --max-parts.')
    # Compare against the visible surface before hiding the input half-models.
    surfaces=[evaluate(o) if o.modifiers else o for o in objects]
    totals=0
    for surface in surfaces:
        totals+=snap(surface.data)
        if surface.modifiers:
            check(surface.data.loop_triangles and all(t.area>=MIN_TRIANGLE_AREA for t in surface.data.loop_triangles),
                  'Empty or degenerate cage surface on '+surface.name)
    b=bounds([o.matrix_world@v.co for o in surfaces for v in o.data.vertices])
    coll=bpy.data.collections.new('Parts | Edit individually')
    bpy.context.scene.collection.children.link(coll)
    parts=[extract(o,ids,label,coll,keep_cages and bool(o.modifiers)) for label,(o,ids) in grouped.items()]
    for o in objects:
        o.hide_set(True);o.hide_render=True
    for p in parts:
        p.hide_set(True);p.hide_render=True
    m=bpy.data.meshes.new('Assembled')
    assembly=bpy.data.objects.new('Assembly | '+objects[0].name,m)
    bpy.context.scene.collection.objects.link(assembly)
    bpy.context.view_layer.update()
    graph(parts,assembly,b)
    assembly['OriginalTriangles']=totals
    assembly['OriginalBounds']=json.dumps(b)
    bpy.ops.object.select_all(action='DESELECT')
    assembly.select_set(True)
    bpy.context.view_layer.objects.active=assembly
    bpy.context.view_layer.update()
    report=validate(assembly,parts,unchanged=True)
    if adjust_ui:layout(assembly,report['bounds'])
    return assembly,parts
def layout(assembly,b):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.shading.color_type='MATERIAL'
                space.shading.show_cavity=True
                space.shading.cavity_type='BOTH'
                space.overlay.show_overlays=False
                space.region_3d.view_distance=max(.01,size(b)*1.24)
                space.region_3d.view_location=center(b)
            if area.type=='PROPERTIES':
                try:area.spaces.active.context='MODIFIER'
                except TypeError: pass
def find_assembly():
    a=[o for o in bpy.context.scene.objects if o.get('WorkshopControl')]
    check(len(a)==1,'Expected one Parts Workshop assembly')
    assembled=a[0]
    mod=next((m for m in assembled.modifiers if m.type=='NODES' and m.node_group),None)
    check(mod,'Missing assembly nodes')
    pieces=[n.inputs['Object'].default_value for n in mod.node_group.nodes if n.bl_idname=='GeometryNodeObjectInfo']
    check(all(p and p.type=='MESH' and p.get(TAG) for p in pieces),'Missing part or lost part identifier')
    check(Counter(p[TAG] for p in pieces)==Counter(json.loads(assembled['WorkshopParts'])),'Missing, duplicate or untracked part')
    return assembled,pieces
def slide(assembly,v):
    mod=next(m for m in assembly.modifiers if m.type=='NODES')
    key=assembly['WorkshopControl']
    if hasattr(mod,'properties') and hasattr(mod.properties,'inputs'):
        getattr(mod.properties.inputs,key).value=float(v)
    else:mod[key]=float(v)
    assembly.update_tag()
    bpy.context.view_layer.update()
def evaluate(assembly):
    return assembly.evaluated_get(bpy.context.evaluated_depsgraph_get())
def validate(assembly,parts,unchanged=False):
    slide(assembly,0.)
    result=evaluate(assembly)
    m=result.data
    actual=snap(m)
    check(all(snap(evaluate(p).data)>0 for p in parts),'An editable part is empty')
    expected=sum(snap(evaluate(p).data) for p in parts)
    check(actual and actual==expected,f'Assembly has {actual} triangles. Components have {expected}.')
    b=bbox(result)
    if unchanged:
        check(actual==assembly['OriginalTriangles'],'Split changed triangle count')
        original=json.loads(assembly['OriginalBounds'])
        check(max((V(a)-V(v)).length for a,v in zip(b,original))<max(1e-5,1e-5*size(b)),'Split displaced the mesh')
    uv=set(u.name for p in parts for u in p.data.uv_layers)
    check(uv<=set(t.name for t in m.uv_layers),'Assembly lost UV layers')
    check(all(math.isfinite(x) for lay in m.uv_layers for row in lay.data for x in row.uv),'Non-finite UV')
    check(all(t.material_index < max(1,len(m.materials)) for t in m.loop_triangles),'Invalid material assignment')
    # At hard seams, valid split normals can cancel in a vertex average.
    used={q.vertex_index for q in m.loops}
    check(len(used)==len(m.vertices),'Isolated vertex in the assembly')
    check(len(m.corner_normals)==len(m.loops) and all(.90<n.vector.length<1.10 for n in m.corner_normals),
          'Non-unit or invalid shading normals in the assembly')
    bad=sum(t.area<MIN_TRIANGLE_AREA for t in m.loop_triangles)
    check(not bad,f'{bad} degenerate triangles in assembly')
    return dict(triangles=actual,originalTriangles=assembly['OriginalTriangles'],bounds=b,
                originalBounds=json.loads(assembly['OriginalBounds']),uv=sorted(uv),pieces=[
                dict(part=p[TAG],object=p.name,bounds=bbox(evaluate(p)),triangles=snap(evaluate(p).data),
                     sourceFaces=p['Source faces'],design=p.get('WorkshopDesign','Original')) for p in parts])
def refine(parts,recipe):
    by={p[TAG]:p for p in parts}
    check(set(recipe)<=set(by),'Unknown part names: '+str(set(recipe)-set(by)))
    for k,r in recipe.items():
        p=by[k]
        check(set(r)<=set(('offset','scale','bevel','segments','angle','finish','roughness','metallic','weld')),'Unsupported operation on '+k)
        if 'weld' in r:
            tol=float(r['weld'])
            check(0.<tol<size(bbox(p))*.01,'Weld tolerance must be positive and below one percent of the part size')
            bm=bmesh.new()
            original=snap(p.data)
            try:
                bm.from_mesh(p.data)
                bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=tol)
                bm.to_mesh(p.data)
            finally:bm.free()
            p.data.update()
            check(snap(p.data)==original,'Welding eliminated geometry on '+k)
        if 'scale' in r:
            v=r['scale']
            check(len(v)==3 and min(v)>0,'Expected positive XYZ scales')
            # A half-cage's centre would move the mirror plane during a width edit.
            mesh=evaluate(p).data if any(m.type=='MIRROR' for m in p.modifiers) else p.data
            c=center(bounds([v.co for v in mesh.vertices]))
            p.matrix_world=p.matrix_world@Matrix.Translation(c)@Matrix.Diagonal((*v,1.))@Matrix.Translation(-c)
        if 'offset' in r:p.matrix_world=Matrix.Translation(V(r['offset']))@p.matrix_world
        if 'bevel' in r:
            check(r['bevel']>0 and 1<=r.get('segments',2)<=16,'Invalid bevel recipe')
            prior=snap(evaluate(p).data)
            bevel=p.modifiers.new('Edge highlights','BEVEL')
            bevel.width=r['bevel']
            bevel.segments=r.get('segments',2)
            bevel.limit_method='ANGLE';bevel.angle_limit=math.radians(r.get('angle',38))
            bevel.use_clamp_overlap=True
            bevel.harden_normals=True
            p.modifiers.new('Flat panels','WEIGHTED_NORMAL').keep_sharp=True
            bpy.context.view_layer.update()
            check(snap(evaluate(p).data)>prior,'No bevel geometry on '+k+'. Check the angle, coincident seams or disconnected faces.')
        if 'finish' in r:
            col=r['finish']
            check(len(col)==3 and max(col)<=1 and min(col)>=0,'Expected a linear RGB colour')
            mat=bpy.data.materials.new('Finish | '+k)
            mat.use_nodes=True
            mat.diffuse_color=(*col,1.)
            node=mat.node_tree.nodes.get('Principled BSDF')
            node.inputs['Base Color'].default_value=mat.diffuse_color
            mat.metallic=node.inputs['Metallic'].default_value=r.get('metallic',.0)
            mat.roughness=node.inputs['Roughness'].default_value=r.get('roughness',.36)
            p.data.materials.clear();p.data.materials.append(mat)
            for poly in p.data.polygons:poly.material_index=0
    bpy.context.view_layer.update()

def normal_basis(mesh):
    """Blender 5.3 calculates tangents from the editor-active layer, not the render layer."""
    default=next((layer.name for layer in mesh.uv_layers if layer.active_render),None)
    requests={}
    for idx in {face.material_index for face in mesh.polygons}:
        mat=mesh.materials[idx] if idx<len(mesh.materials) else None
        if not mat or not mat.node_tree:continue
        for n in mat.node_tree.nodes:
            if n.type!='NORMAL_MAP' or n.mute or n.space!='TANGENT' or not n.outputs[0].is_linked:continue
            basis=n.uv_map or default
            check(basis and basis in mesh.uv_layers,f'{mat.name}: missing tangent UV set {basis!r}')
            if n.inputs['Color'].is_linked:
                src=n.inputs['Color'].links[0].from_node
                if src.type=='TEX_IMAGE':
                    links=src.inputs['Vector'].links
                    sampled=default
                    if links:
                        if links[0].from_node.type=='UVMAP':sampled=links[0].from_node.uv_map or default
                        else:sampled=None  # cannot infer arbitrary coordinate transformations
                    check(not sampled or sampled==basis,f'{mat.name}: normal texture and tangent UVs differ')
            requests[mat.name]=basis
    check(len(set(requests.values()))<=1,
          'Multiple tangent UV layers. Use a common normal UV set or export those parts separately.')
    if requests:
        mesh.uv_layers.active_index=mesh.uv_layers.find(next(iter(requests.values())))
    return requests

def glb_summary(path,bases):
    """Check Blender's output at the primitive level. This is not a full glTF validator."""
    with path.open('rb') as stream:
        magic,version,length,size,kind=struct.unpack('<4sIII4s',stream.read(20))
        check((magic,version,kind)==(b'glTF',2,b'JSON') and length==path.stat().st_size,
              'Expected a complete GLB 2.0 file')
        data=json.loads(stream.read(size))
    images=data.get('images',[])
    report=[]
    for mesh in data.get('meshes',[]):
        for primitive in mesh['primitives']:
            if 'material' not in primitive:continue
            mat=data['materials'][primitive['material']]
            name=mat.get('name','')
            pbr=mat.get('pbrMetallicRoughness',{})
            attrs=primitive['attributes']
            maps={}
            for role,ref in [('color',pbr.get('baseColorTexture')),
                             ('metallicRoughness',pbr.get('metallicRoughnessTexture')),
                             ('normal',mat.get('normalTexture')),('occlusion',mat.get('occlusionTexture')),
                             ('emissive',mat.get('emissiveTexture'))]:
                if ref is None:continue
                index=ref.get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',ref.get('texCoord',0))
                check('TEXCOORD_'+str(index) in attrs,f'{name}: missing UV coordinates for {role}')
                texture=data['textures'][ref['index']]
                image=texture.get('source')
                if image is not None:
                    check('bufferView' in images[image],f'{name}: missing embedded image for {role}')
                maps[role]=dict(image=image,uv=index)
            if 'normal' in maps:
                check('TANGENT' in attrs and 'NORMAL' in attrs,f'{name}: missing normal or tangent data')
                if name in bases:
                    check(bases[name]==maps['normal']['uv'],f'{name}: exported normal UV differs from tangent basis')
            report.append(dict(material=name,maps=maps))
    return dict(images=len(images),materials=len(data.get('materials',[])),primitives=report)

def export_glb(assembly,path,slot=None):
    """Export a disposable evaluated copy. Optional slot flattens materials on UV-coded meshes only."""
    check(not path.exists(),'Choose an unused GLB path')
    slide(assembly,0.)
    dup=bpy.data.meshes.new_from_object(evaluate(assembly),preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
    obj=bpy.data.objects.new(path.stem,dup)
    obj.matrix_world=assembly.matrix_world.copy()
    bpy.context.scene.collection.objects.link(obj)
    try:
        if slot:
            check(len(dup.uv_layers)>0,'Packed slots require UVs')
            dup.materials.clear()
            dup.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
            for p in dup.polygons:p.material_index=0
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True);bpy.context.view_layer.objects.active=obj
        # Only the disposable export mesh needs triangulation for MikkTSpace.
        active_bases=normal_basis(dup)
        bases={name:dup.uv_layers.find(uv) for name,uv in active_bases.items()}
        tangent_maps=bool(bases)
        if tangent_maps and any(len(p.vertices) > 4 for p in dup.polygons):
            bm = bmesh.new()
            try:
                bm.from_mesh(dup)
                bmesh.ops.triangulate(bm, faces=[p for p in bm.faces if len(p.verts) > 4])
                bm.to_mesh(dup)
                dup.update()
                normal_basis(dup)
            finally:
                bm.free()
        result=bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,
                   export_tangents=tangent_maps,
                   export_yup=True,export_skins=False,export_animations=False,export_materials='EXPORT',
                   export_texcoords=True,export_normals=True,export_cameras=False,export_lights=False)
        check('FINISHED' in result and path.is_file() and path.stat().st_size>128,'No GLB was exported')
        return glb_summary(path,bases)
    finally:
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(dup)
        assembly.select_set(True);bpy.context.view_layer.objects.active=assembly
def save_graph(a,parts,dest,glb=None,slot=None,budget=None):
    info=validate(a,parts)
    if budget:check(info['triangles']<=budget,'Triangle budget exceeded')
    if len(parts)>1:
        slide(a,1.)
        before=info['bounds']
        after=bbox(evaluate(a))
        check(before!=after,'Explode control has no effect')
        info['explodedBounds']=after
        slide(a,0.)
        check(bbox(evaluate(a))==before,'Assembly did not reset')
    if glb:
        details=export_glb(a,glb,slot)
        info['export']=dict(file=glb.name,sha256=digest(glb),packed_slot=slot,**details)
    if dest:
        layout(a,info['bounds'])
        bpy.context.scene['Parts Workshop']='Select Assembly and vary Explode in the modifier. Edit the individual inputs under Parts. Export with Explode set to zero.'
        result=bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,copy=True)
        check('FINISHED' in result and dest.exists(),'Unable to save workshop')
    return info
def main(argv):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['inspect','split','assemble'])
    p.add_argument('source',type=Path)
    p.add_argument('--out',type=Path,required=True,help='A new local output directory')
    p.add_argument('--by',choices=['objects','materials','islands','shells','groups'],default='objects')
    p.add_argument('--objects',nargs='+')
    p.add_argument('--keep-cages',action='store_true',
                   help='Split by objects with live local Mirror, Bevel, Solidify and Subdivision Surface modifiers')
    p.add_argument('--topology',action='store_true',
                   help='Inspect cage and viewport face types, poles, edge connectivity and winding')
    p.add_argument('--max-parts',type=int,default=80)
    p.add_argument('--rename',type=Path,help='JSON source name to display name')
    p.add_argument('--edits',type=Path,help='JSON per-part design edits')
    p.add_argument('--triangles',type=int)
    p.add_argument('--glb',action='store_true')
    p.add_argument('--packed-slot',help='Only for an existing palette shader that decodes UV0')
    args=p.parse_args(argv)
    check(not args.topology or args.action=='inspect','--topology requires inspect')
    check(not args.keep_cages or (args.action=='split' and args.by=='objects'),
          '--keep-cages requires split --by objects')
    file=args.source.resolve(strict=True)
    target=args.out.resolve()
    check(not target.exists(),f'Choose an unused output path. Found {target}')
    aliases=decode(args.rename);recipe=decode(args.edits)
    sha=digest(file)
    source(file)
    target.mkdir(parents=True)
    info={'source':file.name,'sourceSha256':sha,'blender':bpy.app.version_string}
    if args.action=='inspect':
        info['objects']=[]
        workshop=not args.objects and any(o.get('WorkshopControl') for o in bpy.context.scene.objects)
        if workshop:
            a,selected=find_assembly()
            info['assembly']=a.name
        else:selected=choose(args.objects)
        for o in selected:
            groups=buckets(o,args.by)
            extents={}
            for name,ids in groups.items():
                points={i for j in ids for i in o.data.polygons[j].vertices}
                extents[name]=bounds([o.matrix_world@o.data.vertices[i].co for i in points])
            row=dict(mesh_summary(o),regions={k:len(v) for k,v in groups.items()},regionBounds=extents)
            if args.topology:row['topology']=topology(o.data)
            surface=o
            if o.modifiers:
                surface=evaluate(o)
                row['viewport']=dict(triangles=snap(surface.data),
                                     bounds=bbox(surface) if surface.data.vertices else None)
                if args.topology:row['viewport']['topology']=topology(surface.data)
            if workshop:
                row.update(part=o[TAG],design=o.get('WorkshopDesign','Original'),
                           usedMaterials=sorted({o.material_slots[p.material_index].material.name
                               for p in surface.data.polygons if p.material_index<len(o.material_slots)
                               and o.material_slots[p.material_index].material}))
            info['objects'].append(row)
        check(info['objects'],'No visible input meshes')
    else:
        if args.action=='split':
            check(not any(o.get('WorkshopControl') for o in bpy.context.scene.objects),
                  'This file is already a Workshop. Use inspect, a surface recipe or assemble.')
            a,parts=workbench(choose(args.objects),args.by,aliases,args.max_parts,keep_cages=args.keep_cages)
        else:a,parts=find_assembly()
        if recipe:refine(parts,recipe)
        # Workspaces can be saved during a fit review with some inputs visible.
        for p in parts:
            p.hide_render=True
            p.hide_set(True)
            if p.get('WorkshopSavedDisplay'):
                p.display_type=p['WorkshopSavedDisplay']
                del p['WorkshopSavedDisplay']
        a.hide_set(False);a.hide_render=False
        info.update(save_graph(a,parts,target/'Workshop.blend',target/'Assembled.glb' if args.glb else None,args.packed_slot,args.triangles))
        info['edits']=recipe
    check(digest(file)==sha,'Source file changed during authoring')
    (target/'Review.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    if args.action=='inspect':
        print('RESULT',args.action,target,len(info['objects']),'objects',sum(len(o['regions']) for o in info['objects']),'regions')
    else:print('RESULT',args.action,target,len(info['pieces']),'parts')
if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:])
