"""Wire PBR images into Principled BSDF materials for Blender Parts Workshop.

Use in Blender 5.3. See SKILL.md for the JSON interface. Images are packed
into a new project. Shared materials are copied only for the selected part.
"""
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector


INPUTS = {"color": "Base Color", "roughness": "Roughness",
          "metallic": "Metallic", "normal": "Normal"}


def connect(material, maps, *, coat=None, strength=1.0, replace=False):
    """Connect Blender image datablocks. Supply OpenGL tangent normals."""
    if set(maps) - INPUTS.keys():
        raise ValueError(f"Unknown maps: {set(maps) - INPUTS.keys()}")
    if not material.use_nodes:
        raise ValueError("This helper needs a node-based material")
    tree = material.node_tree
    shaders = [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']
    if len(shaders) != 1:
        raise ValueError("Use a single Principled BSDF per material")
    shader = shaders[0]
    if not any(link.to_node.type == 'OUTPUT_MATERIAL' and link.to_node.is_active_output
               for link in shader.outputs[0].links):
        raise ValueError("Connect Principled BSDF directly to the material output")
    if not 0 <= strength <= 1 or (coat is not None and not 0 <= coat <= 1):
        raise ValueError("Strength and coat must lie in [0, 1]")
    for role, image in maps.items():
        expected = 'sRGB' if role == 'color' else 'Non-Color'
        if image.colorspace_settings.name != expected or min(image.size) < 1:
            raise ValueError(f"{role} requires a loaded {expected} texture")
        if shader.inputs[INPUTS[role]].is_linked and not replace:
            raise ValueError(f"{role} already linked. Explicitly enable replace on a copy.")
    if coat is not None:
        if shader.inputs['Coat Weight'].is_linked:
            raise ValueError("Coat Weight already linked")
        shader.inputs['Coat Weight'].default_value = coat
    for role, image in maps.items():
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.label = role
        row = list(INPUTS).index(role)
        tex.location = shader.location + Vector((-710, 300 - 330 * row))
        output = tex.outputs["Color"]
        if role == "normal":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.location = shader.location + Vector((-330, -690))
            normal.inputs["Strength"].default_value = strength
            tree.links.new(output, normal.inputs["Color"])
            output = normal.outputs["Normal"]
        tree.links.new(output, shader.inputs[INPUTS[role]])


def run(source, config, dest):
    if dest.exists() or dest.suffix.lower() != '.blend':
        raise ValueError("Choose a new .blend output")
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    recipes = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(recipes, list) or not recipes:
        raise ValueError("Provide a non-empty list of texture recipes")
    for recipe in recipes:
        part, = [o for o in bpy.context.scene.objects
                 if o.get('WorkshopPart') == recipe['part']]
        if not part.data.uv_layers.active:
            raise ValueError(f"{part.name} has no active UV set")
        if part.data.users > 1:
            part.data = part.data.copy()
        slot, = [s for s in part.material_slots if s.material and s.material.name == recipe['material']]
        if not any(part.material_slots[p.material_index].material == slot.material
                   for p in part.data.polygons):
            raise ValueError("Selected slot is unused")
        images = {}
        for role, path in recipe["maps"].items():
            file = (config.parent / path).resolve(strict=True)
            image = bpy.data.images.load(str(file), check_existing=False)
            image.colorspace_settings.name = 'sRGB' if role == "color" else 'Non-Color'
            image.pack()
            images[role] = image
        if not images:
            raise ValueError("Provide at least one map")
        material = slot.material.copy()
        material.name = recipe['part'] + ' | ' + recipe['material']
        connect(material, images, strength=recipe.get('strength', 1.0),
                coat=recipe.get('coat'), replace=recipe.get('replace') is True)
        slot.material = material
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--') + 1:]))
