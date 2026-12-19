"""Parts Workshop. Optional session-local sidebar for Blender 5.3. No preference writes."""
from pathlib import Path
import bpy,sys,importlib.util
from bpy.props import StringProperty,EnumProperty,IntProperty,BoolProperty,PointerProperty
spec=importlib.util.spec_from_file_location('blender_parts_workshop',Path(__file__).with_name('workshop.py'))
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

def piece_at(i):
    body,parts=w.find_assembly()
    w.check(0<=i<len(parts),'Choose a part first')
    return body,parts,parts[i]
def node_for(body,part):
    tree=next(m.node_group for m in body.modifiers if m.type=='NODES' and m.node_group)
    rows=[n for n in tree.nodes if n.bl_idname=='GeometryNodeObjectInfo' and n.inputs['Object'].default_value==part]
    w.check(len(rows)==1,'Expected a single linked source for '+part.name)
    return rows[0]
def versions(part):
    return [p for p in bpy.context.scene.objects if p.get(w.TAG)==part[w.TAG] and p.get('Source mesh')==part.get('Source mesh')]
def focus(context,body,parts,edit=None,context_meshes=False,frame=False):
    if context.mode=='EDIT_MESH':bpy.ops.object.mode_set(mode='OBJECT')
    w.check(context.mode=='OBJECT','Switch to Object Mode or Edit Mesh')
    w.slide(body,0.)
    bpy.ops.object.select_all(action='DESELECT')
    body.hide_set(edit is not None)
    body.hide_render=False
    for p in parts:
        p.hide_set(edit!=p and not context_meshes)
        p.hide_render=True
        if p.get('WorkshopSavedDisplay'):
            p.display_type=p['WorkshopSavedDisplay']
            del p['WorkshopSavedDisplay']
        if context_meshes and p!=edit:
            p['WorkshopSavedDisplay']=p.display_type
            p.display_type='WIRE'
    active=edit if edit else body
    context.view_layer.objects.active=active
    active.select_set(True)
    context.view_layer.update()
    if context.area and context.area.type=='VIEW_3D':
        context.space_data.overlay.show_overlays=bool(edit)
        if frame:
            reg=next((r for r in context.area.regions if r.type=='WINDOW'),None)
            if reg:
                with context.temp_override(region=reg):
                    if bpy.ops.view3d.view_selected.poll():bpy.ops.view3d.view_selected(use_all_regions=False)

def change(context,index,existing=None,label=None):
    body,parts,p=piece_at(index)
    focus(context,body,parts)
    if existing is None:
        w.check(label and label.strip() and len(label.encode())<=48,'Enter a short design name')
        w.check(not any(o.get('WorkshopDesign','Original')==label for o in versions(p)),'Choose a distinct name')
        alt=p.copy()
        alt.data=p.data.copy()
        p.users_collection[0].objects.link(alt)
        alt.name='Edit | '+p[w.TAG]+' | '+label
        alt['WorkshopDesign']=label
        alt['WorkshopChecked']=False
        # Separate material settings while continuing to share the source texture images.
        for slot in alt.material_slots:
            if slot.material:slot.material=slot.material.copy()
    else:
        alt=bpy.data.objects.get(existing)
        w.check(alt in versions(p) and alt!=p,'Missing or unrelated alternative')
    node=node_for(body,p)
    alt.hide_set(True);alt.hide_render=True
    node.inputs['Object'].default_value=alt
    context.view_layer.update()
    try:
        bb,pp=w.find_assembly()
        w.check(pp[index]==alt,'Branch was not switched')
        w.validate(bb,pp)
    except Exception:
        node.inputs['Object'].default_value=p
        context.view_layer.update()
        raise
    focus(context,bb,pp,alt if existing is None else None,False,True)
def ready(context):
    return context.window_manager.blender_parts
class BWP_Settings(bpy.types.PropertyGroup):
    split:EnumProperty(name='Separate by',items=[('objects','Objects','One part per object'),
        ('materials','Materials','Use existing material slots'),('groups','Vertex groups','Every vertex in a face needs the same owner'),
        ('shells','Shells','Trace edges across UV splits'),('islands','Islands','Use connected faces')],default='objects')
    index:IntProperty(default=0,min=0)
    search:StringProperty(name='Filter parts',options={'TEXTEDIT_UPDATE'})
    budget:IntProperty(name='Triangle limit',min=0,default=0,description='Zero disables the export ceiling')
    note:StringProperty()
class BWP_Action:
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            self.perform(context)
            return {'FINISHED'}
        except (RuntimeError,ValueError,TypeError,KeyError,StopIteration,OSError) as exc:
            self.report({'ERROR'},str(exc) or 'No assembly is linked')
            return {'CANCELLED'}

class BWP_OT_split(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.split'
    bl_label='Split selected meshes'
    bl_description='Keep the source and build a linked assembly. Use Save As for the new file'
    def perform(self,context):
        s=ready(context)
        w.check(context.mode=='OBJECT','Switch to Object Mode')
        w.check(not any(o.get('WorkshopControl') for o in context.scene.objects),'Use one assembly per scene')
        chosen=[o for o in context.selected_objects if o.type=='MESH' and o.visible_get() and len(o.data.polygons)]
        w.check(chosen and len(chosen)==len(context.selected_objects),'Select static meshes only')
        body,parts=w.workbench(chosen,s.split,adjust_ui=False)
        s.index=0;s.search='';s.note=f'{len(parts)} parts. Use Save As to keep a copy.'
        focus(context,body,parts,frame=True)

class BWP_OT_focus(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.focus'
    bl_label='Inspect piece'
    bl_description='Work on the selected input or review the linked assembly'
    index:IntProperty(default=-1)
    view:EnumProperty(items=[('PART','Isolate','Focus on just this part'),('FIT','Fit','See the other parts in wireframe'),
          ('ALL','Assembly','Show all the parts together'),('OPEN','Explode','Spread the components out')])
    def perform(self,context):
        s=ready(context)
        if self.index>=0:s.index=self.index
        body,parts,p=piece_at(s.index)
        edit=self.view in {'PART','FIT'}
        focus(context,body,parts,p if edit else None,self.view=='FIT',self.view!='OPEN')
        if self.view=='OPEN':
            w.slide(body,.68)
            if context.area and context.area.type=='VIEW_3D':
                b=w.bbox(w.evaluate(body))
                context.space_data.region_3d.view_location=w.center(b)
                context.space_data.region_3d.view_distance=w.size(b)*1.12
        if edit:p['WorkshopChecked']=False
        s.note=''

class BWP_OT_design(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.design'
    bl_label='New part design'
    bl_description='Duplicate the current design with its own mesh and materials, then edit it'
    label:StringProperty(name='Design',default='Revision')
    def invoke(self,context,event):
        s=ready(context)
        self.label='Revision '+str(len(versions(piece_at(s.index)[2])))
        return context.window_manager.invoke_props_dialog(self)
    def perform(self,context):
        s=ready(context)
        change(context,s.index,label=self.label.strip())
        s.note='Edit the new mesh. Other designs are retained.'

class BWP_OT_switch(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.switch'
    bl_label='Use alternative'
    bl_description='Link this version to the assembly and retain the other designs'
    target:StringProperty()
    def perform(self,context):
        s=ready(context)
        change(context,s.index,self.target)
        s.note='Design switched. Check the fit.'

def review(context):
    s=ready(context)
    body,parts=w.find_assembly()
    focus(context,body,parts)
    record=w.save_graph(body,parts,None,budget=s.budget)
    delta=record['triangles']-record['originalTriangles']
    s.note=f"{record['triangles']:,} tris ({delta:+,}) | {len(parts)} parts"
    return body,record
class BWP_OT_check(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.check'
    bl_label='Check assembly'
    bl_description='Return to the fitted pose and check references, positions, shading data, UVs and triangle counts'
    def perform(self,context):
        review(context)
        self.report({'INFO'},ready(context).note)
class BWP_OT_mark(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.mark'
    bl_label='Mark reviewed'
    bl_description='Record a visual review of this version after checking the contacts'
    def perform(self,context):
        p=piece_at(ready(context).index)[2]
        p['WorkshopChecked']=not p.get('WorkshopChecked',False)
class BWP_OT_export(BWP_Action,bpy.types.Operator):
    bl_idname='workshop.export'
    bl_label='Export checked GLB'
    bl_description='Write a new assembled GLB only after validation. No file replacements'
    filepath:StringProperty(subtype='FILE_PATH')
    filter_glob:StringProperty(default='*.glb',options={'HIDDEN'})
    def invoke(self,context,event):
        self.filepath=bpy.path.abspath('//Assembled.glb')
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def perform(self,context):
        w.check(self.filepath.strip(),'Choose a new GLB path')
        dest=Path(bpy.path.abspath(self.filepath)).with_suffix('.glb').resolve()
        w.check(dest.parent.is_dir() and not dest.exists(),'Choose an unused path in an existing folder')
        body,info=review(context)
        w.export_glb(body,dest)
        self.report({'INFO'},'Saved '+dest.name)
class BWP_PT_panel(bpy.types.Panel):
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Parts'
    bl_label='Parts Workshop'
    def draw(self,context):
        ui=self.layout
        s=ready(context)
        if not any(o.get('WorkshopControl') for o in context.scene.objects):
            ui.label(text='Select static meshes to begin.')
            ui.prop(s,'split')
            ui.operator('workshop.split',icon='GEOMETRY_NODES')
            ui.label(text='Use Save As for a new copy.')
            return
        try:body,parts=w.find_assembly()
        except (ValueError,KeyError,RuntimeError) as e:
            ui.label(text=str(e),icon='ERROR')
            return
        if not 0<=s.index<len(parts):
            op=ui.operator('workshop.focus',text='Load assembly')
            op.index=0;op.view='ALL'
            return
        p=parts[s.index]
        row=ui.row(align=True)
        row.operator('workshop.focus',text='Assemble',icon='GEOMETRY_NODES').view='ALL'
        row.operator('workshop.focus',text='Explode',icon='ORIENTATION_LOCAL').view='OPEN'
        control=body['WorkshopControl']
        m=next(m for m in body.modifiers if m.type=='NODES')
        row=ui.row()
        row.enabled=not body.hide_get()
        if hasattr(m,'properties') and hasattr(m.properties,'inputs'):
            row.prop(getattr(m.properties.inputs,control),'value',text='Spread',slider=True)
        else:row.prop(m,'["'+control+'"]',text='Spread',slider=True)
        count=sum(bool(o.get('WorkshopChecked')) for o in parts)
        ui.label(text=f'{count} / {len(parts)} reviewed')
        b=ui.box()
        b.label(text=p[w.TAG],icon='MESH_DATA')
        b.label(text=p.get('WorkshopDesign','Original')+'   |   '+format(len(p.data.polygons),',')+' faces')
        row=b.row(align=True)
        row.operator('workshop.focus',text='Isolate',icon='HIDE_OFF').view='PART'
        row.operator('workshop.focus',text='Check fit',icon='MOD_WIREFRAME').view='FIT'
        b.operator('workshop.design',icon='DUPLICATE')
        for q in versions(p):
            if q!=p:b.operator('workshop.switch',text='Use '+q.get('WorkshopDesign','Original'),icon='FILE_REFRESH').target=q.name
        b.operator('workshop.mark',text='Reviewed' if p.get('WorkshopChecked') else 'Mark reviewed',icon='CHECKBOX_HLT' if p.get('WorkshopChecked') else 'CHECKBOX_DEHLT')
        box=ui.box()
        box.prop(s,'budget')
        row=box.row(align=True)
        row.operator('workshop.check',text='Check',icon='CHECKMARK')
        row.operator('workshop.export',text='New GLB',icon='EXPORT')
        if s.note:box.label(text=s.note)
        ui.prop(s,'search',text='',icon='VIEWZOOM')
        col=ui.column(align=True)
        for i,k in enumerate(parts):
            if s.search.casefold() not in k[w.TAG].casefold():continue
            row=col.row(align=True)
            op=row.operator('workshop.focus',text=k[w.TAG],icon='CHECKMARK' if k.get('WorkshopChecked') else 'MESH_CUBE',depress=i==s.index)
            op.index=i;op.view='PART'


CLASSES=[BWP_Settings,BWP_OT_split,BWP_OT_focus,BWP_OT_design,BWP_OT_switch,BWP_OT_mark,BWP_OT_check,BWP_OT_export,BWP_PT_panel]
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.WindowManager.blender_parts=PointerProperty(type=BWP_Settings)
def unregister():
    del bpy.types.WindowManager.blender_parts
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
def show_parts():
    if bpy.context.window:
        for area in bpy.context.window.screen.areas:
            if area.type!='VIEW_3D':continue
            ui=next((r for r in area.regions if r.type=='UI'),None)
            if ui and hasattr(ui,'active_panel_category'):
                try:ui.active_panel_category='Parts'
                except (TypeError,RuntimeError):pass
            area.tag_redraw()
if __name__=='__main__':
    register()
    if not bpy.app.background and bpy.context.window:
        for area in bpy.context.window.screen.areas:
            if area.type=='VIEW_3D':area.spaces.active.show_region_ui=True
        bpy.app.timers.register(show_parts,first_interval=.6)
