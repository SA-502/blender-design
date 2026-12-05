"""Load a MakeHuman (CC0) base human straight from its data files, without MPFB code.

Data files (from the MPFB data folder, all CC0):
  3dobjs/base.obj                 mesh (Y-up, decimetres) with body + helper groups
  rigs/standard/rig.<name>.json   bones: head/tail default positions (metres, Z-up)
  rigs/standard/weights.<name>.json  per-bone [vertex index, weight] lists

load_human(data_dir, rig_name="cmu_mb", clothing=True) -> dict with
  body, rig, tights (bodysuit helper, used as the base for torn clothes),
  eye_l / eye_r (eye centres in world space)
"""
import json
import os

import bpy
from mathutils import Vector


def _read_obj(path):
    verts, uvs, faces = [], [], {}
    group = None
    with open(path) as fh:
        for line in fh:
            if line.startswith("v "):
                _, x, y, z = line.split()[:4]
                # OBJ is Y-up decimetres -> Blender Z-up metres
                verts.append((float(x) * 0.1, -float(z) * 0.1, float(y) * 0.1))
            elif line.startswith("vt "):
                _, u, v = line.split()[:3]
                uvs.append((float(u), float(v)))
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                vi, ti = [], []
                for tok in line.split()[1:]:
                    parts = tok.split("/")
                    vi.append(int(parts[0]) - 1)
                    ti.append(int(parts[1]) - 1 if len(parts) > 1 and parts[1] else -1)
                faces.setdefault(group, []).append((vi, ti))
    return verts, uvs, faces


def _make_mesh(name, verts, uvs, faces, offset_z, weights):
    used = sorted({i for f, _ in faces for i in f})
    remap = {old: new for new, old in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata([(verts[i][0], verts[i][1], verts[i][2] + offset_z) for i in used], [],
                   [[remap[i] for i in f] for f, _ in faces])
    uv = me.uv_layers.new(name="UVMap")
    k = 0
    for _, t in faces:
        for ti in t:
            uv.data[k].uv = uvs[ti] if ti >= 0 else (0, 0)
            k += 1
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for bone, pairs in weights.items():
        vg = None
        for vi, w in pairs:
            if vi in remap:
                if vg is None:
                    vg = ob.vertex_groups.new(name=bone)
                vg.add([remap[vi]], w, "REPLACE")
    return ob


def _group_centre(verts, faces, offset_z):
    idx = {i for f, _ in faces for i in f}
    c = Vector()
    for i in idx:
        c += Vector(verts[i])
    c /= max(1, len(idx))
    c.z += offset_z
    return c


def load_human(data_dir, rig_name="cmu_mb", clothing=True, name="Human"):
    verts, uvs, faces = _read_obj(os.path.join(data_dir, "3dobjs", "base.obj"))
    body_faces = faces["body"]
    min_z = min(verts[i][2] for f, _ in body_faces for i in f)
    offset_z = -min_z  # feet on the ground
    rig_def = json.load(open(os.path.join(data_dir, "rigs", "standard", "rig.%s.json" % rig_name)))
    wdata = json.load(open(os.path.join(data_dir, "rigs", "standard", "weights.%s.json" % rig_name)))
    weights = wdata["weights"]

    body = _make_mesh(name, verts, uvs, body_faces, offset_z, weights)

    arm = bpy.data.armatures.new(name + "_rig")
    rig = bpy.data.objects.new(name + "_rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    pending = dict(rig_def)
    while pending:  # parents before children
        for bn, d in list(pending.items()):
            par = d.get("parent") or ""
            if par and par not in made:
                continue
            b = arm.edit_bones.new(bn)
            h, t = d["head"]["default_position"], d["tail"]["default_position"]
            b.head = (h[0], h[1], h[2] + offset_z)
            b.tail = (t[0], t[1], t[2] + offset_z)
            b.roll = d.get("roll", 0.0)
            if par:
                b.parent = made[par]
                b.use_connect = bool(d.get("use_connect")) and (b.parent.tail - b.head).length < 1e-4
            made[bn] = b
            del pending[bn]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"

    def bind(ob):
        mod = ob.modifiers.new("rig", "ARMATURE")
        mod.object = rig
        ob.parent = rig

    bind(body)
    out = {"body": body, "rig": rig,
           "eye_l": _group_centre(verts, faces["helper-l-eye"], offset_z),
           "eye_r": _group_centre(verts, faces["helper-r-eye"], offset_z)}
    if clothing:
        tights = _make_mesh(name + "_tights", verts, uvs, faces["helper-tights"], offset_z, weights)
        bind(tights)
        out["tights"] = tights
    return out
