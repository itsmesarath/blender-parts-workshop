"""Read-only material, image and per-slot UV evidence for Blender Parts Workshop."""
from collections import defaultdict
import math
import re

import numpy as np


def linear(hex_color):
    """CSS sRGB bytes to Blender's default scene-linear RGB primaries."""
    if not isinstance(hex_color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', hex_color):
        raise ValueError("Use #RRGGBB for sRGB colors")
    values = bytes.fromhex(hex_color[1:])
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
                 for c in (v / 255. for v in values))


def srgb(values):
    def byte(c):
        c = min(1., max(0., c))
        return round(255 * (12.92*c if c <= .0031308 else 1.055*c**(1/2.4) - .055))
    return '#' + bytes(byte(c) for c in values[:3]).hex().upper()


def default_uv(mesh):
    return next((u.name for u in mesh.uv_layers if u.active_render), None)


def _array(items, prop, width, dtype=np.float32):
    data = np.empty(len(items)*width, dtype=dtype)
    items.foreach_get(prop, data)
    return data.reshape((-1, width))


class UVSample:
    """Compare the world and UV derivatives of just the triangles in one slot."""

    def __init__(self, obj, uv_name, slot):
        mesh = obj.data
        uv = mesh.uv_layers.get(uv_name) if uv_name else None
        if not uv:
            raise ValueError(f"{obj.name}: missing UV layer {uv_name!r}")
        mesh.calc_loop_triangles()
        rows = [t.loops[:] for t in mesh.loop_triangles if t.material_index == slot]
        if not rows:
            raise ValueError(f"{obj.name}: unused material slot {slot}")
        loops = np.asarray(rows, dtype=np.int32)
        corners = _array(mesh.loops, 'vertex_index', 1, np.int32).ravel()[loops]
        xyz = _array(mesh.vertices, 'co', 3)[corners].astype('d')
        uvw = _array(uv.data, 'uv', 2)[loops].astype('d')
        if not (np.isfinite(uvw).all() and np.isfinite(xyz).all()):
            raise ValueError(f"{obj.name}: non-finite UV or position")
        edges = (xyz[:, 1:] - xyz[:, :1]) @ np.asarray(obj.matrix_world.to_3x3()).T
        a, b = edges[:, 0], edges[:, 1]
        s = np.linalg.norm(a, axis=1)
        area = np.linalg.norm(np.cross(a, b), axis=1)  # double triangle area
        self.delta = uvw[:, 1:] - uvw[:, :1]
        det = np.linalg.det(self.delta)
        self.good = (area > 1e-16) & (np.abs(det) > 1e-14)
        self.info = dict(layer=uv_name, triangles=len(rows), collapsed=int((~self.good).sum()),
                         mirrored=int((det < -1e-14).sum()),
                         outsideUnitTile=int(((uvw < -1e-6) | (uvw > 1.000001)).any(axis=(1, 2)).sum()))
        # Row basis [length, 0], [parallel, perpendicular]. World scale is included.
        self.s = s[self.good]
        self.area = area[self.good]
        self.parallel = (a*b).sum(axis=1)[self.good] / self.s

    def metrics(self, width, height, metres_per_unit=1.):
        """Area-weighted density and principal stretch. Ignores tile repetition and overlap."""
        out = self.info.copy()
        if not len(self.s) or min(width, height) <= 0:
            return out
        diff = self.delta[self.good] * (width, height)
        dx = diff[:, 0] / self.s[:, None]
        dy = (diff[:, 1] - self.parallel[:, None]*dx) * (self.s/self.area)[:, None]
        jac = np.stack((dx, dy), axis=1)
        sv = np.linalg.svd(jac, compute_uv=False)
        density = np.sqrt(sv[:, 0]*sv[:, 1]) / metres_per_unit
        stretch = sv[:, 0] / np.maximum(sv[:, 1], 1e-18)

        def pct(values, percent):
            idx = np.argsort(values)
            totals = np.cumsum(self.area[idx])
            ix = np.searchsorted(totals, totals[-1] * percent / 100.)
            return round(float(values[idx[ix]]), 3)

        out['pxPerMetreP10P50P90'] = [pct(density, p) for p in (10, 50, 90)]
        out['stretchP95'] = pct(stretch, 95)
        return out


def _upstream(socket):
    """Trace linked sockets without descending into node groups or guessing hidden UVs."""
    seen, pending = set(), [socket]
    while pending:
        for link in pending.pop().links:
            if not link.is_valid or link.is_muted:
                continue
            node = link.from_node
            if node in seen:
                continue
            seen.add(node)
            yield node
            pending.extend(n for n in node.inputs if n.is_linked)


def _swatches(image):
    """Sample stored sRGB bytes, never scene-linearize a second time."""
    w, h = image.size
    if (image.is_float or image.channels != 4 or w*h > 16777216 or
            image.colorspace_settings.name != 'sRGB' or w*h == 0):
        return []
    raw = np.empty(w*h*4, dtype='f')
    image.pixels.foreach_get(raw)
    stride = max(1, int(math.sqrt(w*h / 65536.)))
    pixels = raw.reshape(h, w, 4)[::stride, ::stride].reshape(-1, 4)
    rgb = np.rint(np.clip(pixels[pixels[:, 3] > .5, :3], 0, 1)*255).astype('i')
    bins = (rgb >> 4) @ np.array([256, 16, 1])
    counts = np.bincount(bins)
    colors = []
    for key in counts.argsort()[::-1][:48]:
        if counts[key] < len(rgb)*.001:
            break
        tone = np.median(rgb[bins == key], axis=0)
        if all(np.linalg.norm(tone - c) >= 38. for c in colors):
            colors.append(tone)
        if len(colors) == 6:
            break
    return ['#' + c.round().astype('B').tobytes().hex().upper() for c in colors]


def shader_for(mat):
    tree = mat.node_tree if mat and mat.use_nodes else None
    if tree:
        shaders = [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']
        if len(shaders) == 1 and not shaders[0].mute and any(
                l.to_node.type == 'OUTPUT_MATERIAL' and l.to_node.is_active_output
                and l.to_socket.name == 'Surface' and l.is_valid and not l.is_muted
                for l in shaders[0].outputs[0].links):
            return shaders[0]
    raise ValueError("Use one Principled BSDF directly connected to the active Surface output")


def audit(objects, metres_per_unit):
    """Report source artwork separately from shader constants and camera appearance."""
    result = []
    palettes = {}
    for obj in objects:
        mesh = obj.data
        used = defaultdict(int)
        for face in mesh.polygons:
            used[face.material_index] += 1
        for slot, faces in sorted(used.items()):
            mat = obj.material_slots[slot].material if slot < len(obj.material_slots) else None
            row = dict(part=obj.get('WorkshopPart', obj.name), design=obj.get('WorkshopDesign', 'Original'),
                       slot=slot, faces=faces, material=mat.name if mat else None, images=[],
                       constants={}, warnings=[])
            result.append(row)
            warn = row['warnings'].append
            try:
                shader = shader_for(mat)
            except ValueError:
                warn('No direct single Principled shader. Inspect the material manually.')
                continue
            uv_cache = {}
            channels = {k: shader.inputs[k] for k in (
                'Base Color', 'Roughness', 'Metallic', 'Normal', 'Coat Weight',
                'Coat Roughness', 'Coat Normal', 'Alpha', 'Transmission Weight', 'Emission Color')}
            for n in mat.node_tree.nodes:
                if n.type == 'GROUP' and n.node_tree and n.node_tree.name in (
                        'glTF Material Output', 'glTF Settings') and n.inputs.get('Occlusion'):
                    channels['Occlusion'] = n.inputs['Occlusion']
            for name, sock in channels.items():
                if not sock.is_linked:
                    if name == 'Base Color':
                        row['constants'][name] = srgb(sock.default_value)
                    elif name in ('Roughness', 'Metallic', 'Coat Weight', 'Coat Roughness'):
                        row['constants'][name] = round(sock.default_value, 4)
                    continue
                nodes = list(_upstream(sock))
                tex = [n for n in nodes if n.type == 'TEX_IMAGE']
                if not tex or any(n.type in {'GROUP', 'TEX_NOISE', 'TEX_VORONOI'} for n in nodes):
                    warn(f'{name} uses a custom network. Inspect the baked or exported result.')
                normals = [n for n in nodes if n.type == 'NORMAL_MAP']
                if name in ('Normal', 'Coat Normal') and len(normals) != 1:
                    warn(f'{name} needs a manual tangent-space check.')
                for node in tex:
                    im = node.image
                    if not im or min(im.size) < 1:
                        warn(f'{name} image is missing or unreadable.')
                        continue
                    rec = dict(channel=name, name=im.name, pixels=list(im.size),
                               space=im.colorspace_settings.name, packed=bool(im.packed_file))
                    row['images'].append(rec)
                    if name in ('Base Color', 'Emission Color'):
                        if rec['space'] == 'Non-Color':
                            warn(f'{name} uses data interpretation. Confirm the encoding.')
                        if im not in palettes:
                            palettes[im] = _swatches(im)
                        rec['sourceSwatches'] = palettes[im]
                    elif name != 'Alpha' and rec['space'] == 'sRGB':
                        warn(f'{name} is reading color-encoded values. Verify data channels.')
                    vec = node.inputs['Vector']
                    uv = default_uv(mesh)
                    if vec.is_linked:
                        link = vec.links[0]
                        if link.from_node.type == 'UVMAP':
                            uv = link.from_node.uv_map or uv
                        elif link.from_node.type != 'TEX_COORD' or link.from_socket.name != 'UV':
                            warn(f'{name} coordinates are transformed or procedural. Check scale by eye.')
                            continue
                    if not uv or uv not in mesh.uv_layers:
                        warn(f'{name} has no matching render UV set.')
                        continue
                    if normals:
                        n = normals[0]
                        if n.space != 'TANGENT' or (n.uv_map or default_uv(mesh)) != uv:
                            warn(f'{name} tangent basis and image UVs may disagree.')
                        if not n.inputs['Strength'].is_linked:
                            rec['normalStrength'] = round(n.inputs['Strength'].default_value, 4)
                    if uv not in uv_cache:
                        uv_cache[uv] = UVSample(obj, uv, slot)
                    stats = uv_cache[uv].metrics(*im.size, metres_per_unit)
                    rec['uv'] = stats
                    if stats['collapsed']:
                        warn(f"{uv} has {stats['collapsed']} collapsed triangles on this slot.")
                    if stats.get('stretchP95', 0) > 4:
                        warn(f'{name} has strong directional stretch. Check the pattern at grazing angles.')
            row['warnings'] = list(dict.fromkeys(row['warnings']))
    return result
