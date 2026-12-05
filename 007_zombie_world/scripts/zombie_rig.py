"""Procedural rigged zombie for Blender 5.x.

build_zombie(style, seed)  -> (rig, body)
animate_walk(rig, frame_start, frame_end, params) -> bakes a shambling walk
Bodies come from a Skin modifier over a joint skeleton, so they are one
connected mesh and skin cleanly with automatic weights.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector

# joint name -> (position, skin radius x, skin radius y)
SKELETON = {
    "pelvis": ((0.0, 0.0, 0.95), 0.15, 0.11),
    "spine1": ((0.0, 0.02, 1.15), 0.13, 0.10),
    "chest": ((0.0, 0.03, 1.33), 0.16, 0.11),
    "neck": ((0.0, 0.02, 1.52), 0.055, 0.055),
    "head": ((0.0, -0.01, 1.62), 0.095, 0.11),
    "headtop": ((0.0, -0.01, 1.78), 0.085, 0.09),
    "hip.L": ((0.1, 0.0, 0.9), 0.085, 0.085),
    "knee.L": ((0.11, -0.02, 0.5), 0.058, 0.06),
    "ankle.L": ((0.11, 0.02, 0.08), 0.045, 0.05),
    "toe.L": ((0.11, -0.13, 0.03), 0.04, 0.03),
    "shoulder.L": ((0.19, 0.03, 1.42), 0.055, 0.055),
    "elbow.L": ((0.4, 0.05, 1.24), 0.042, 0.042),
    "wrist.L": ((0.58, 0.03, 1.08), 0.033, 0.026),
    "hand.L": ((0.67, 0.0, 1.0), 0.03, 0.016),
}
EDGES = [("pelvis", "spine1"), ("spine1", "chest"), ("chest", "neck"), ("neck", "head"),
         ("head", "headtop"), ("pelvis", "hip.L"), ("hip.L", "knee.L"), ("knee.L", "ankle.L"),
         ("ankle.L", "toe.L"), ("chest", "shoulder.L"), ("shoulder.L", "elbow.L"),
         ("elbow.L", "wrist.L"), ("wrist.L", "hand.L")]
# bone name -> (head joint, tail joint, parent bone)
BONES = [
    ("hips", "pelvis", "spine1", None),
    ("spine", "spine1", "chest", "hips"),
    ("chest", "chest", "neck", "spine"),
    ("neck", "neck", "head", "chest"),
    ("head", "head", "headtop", "neck"),
    ("thigh.L", "hip.L", "knee.L", "hips"),
    ("shin.L", "knee.L", "ankle.L", "thigh.L"),
    ("foot.L", "ankle.L", "toe.L", "shin.L"),
    ("clavicle.L", "chest", "shoulder.L", "chest"),
    ("upper_arm.L", "shoulder.L", "elbow.L", "clavicle.L"),
    ("forearm.L", "elbow.L", "wrist.L", "upper_arm.L"),
    ("hand.L", "wrist.L", "hand.L", "forearm.L"),
]


def _mirror(name):
    return name[:-2] + ".R" if name.endswith(".L") else name


def _full_skeleton(head_scale=1.0, thin=1.0):
    joints = {}
    for k, (p, rx, ry) in SKELETON.items():
        s = head_scale if k in ("head", "headtop") else thin
        joints[k] = (Vector(p), rx * s, ry * s)
        if k.endswith(".L"):
            joints[_mirror(k)] = (Vector((-p[0], p[1], p[2])), rx * s, ry * s)
    if head_scale != 1.0:  # bigger head: push the top up so it stays round
        p, rx, ry = joints["headtop"]
        joints["headtop"] = (p + Vector((0, 0, 0.12 * (head_scale - 1))), rx, ry)
    edges = []
    for a, b in EDGES:
        edges.append((a, b))
        if a.endswith(".L") or b.endswith(".L"):
            edges.append((_mirror(a), _mirror(b)))
    return joints, edges


def _make_body(name, joints, edges, seed):
    names = list(joints)
    me = bpy.data.meshes.new(name)
    me.from_pydata([joints[n][0] for n in names], [(names.index(a), names.index(b)) for a, b in edges], [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    skin = ob.modifiers.new("skin", "SKIN")
    skin.use_smooth_shade = True
    sv = me.skin_vertices[0].data
    for i, n in enumerate(names):
        sv[i].radius = (joints[n][1], joints[n][2])
        sv[i].use_root = n == "pelvis"
    sub = ob.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 2
    # bake the generated shape so it can be skinned and sculpted
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    # gaunt, lumpy flesh
    tex = bpy.data.textures.new(name + "_lumps", "CLOUDS")
    tex.noise_scale = 0.06
    d = ob.modifiers.new("lumps", "DISPLACE")
    d.texture = tex
    d.strength = 0.012
    bpy.ops.object.modifier_apply(modifier="lumps")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _make_rig(name, joints):
    arm = bpy.data.armatures.new(name + "_arm")
    rig = bpy.data.objects.new(name + "_rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm.edit_bones.new("root")
    root.head, root.tail = (0, 0, 0), (0, 0.3, 0)
    root.use_deform = False
    made = {"root": root}
    for bn, h, t, par in BONES:
        for side_bn, sh, st, sp in ((bn, h, t, par),
                                    (_mirror(bn), _mirror(h), _mirror(t), _mirror(par) if par else None)):
            if side_bn in made:
                continue
            b = arm.edit_bones.new(side_bn)
            b.head, b.tail = joints[sh][0], joints[st][0]
            b.parent = made[sp] if sp else root
            b.use_connect = bool(sp) and b.parent.tail == b.head
            made[side_bn] = b
    # extend the hand bone a bit so fingers get weights
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    return rig


def _skin_to_rig(body, rig):
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    body.select_set(False)
    # catch any vertex the heat solver missed
    groups = {g.index for g in body.vertex_groups}
    missing = [v.index for v in body.data.vertices if not any(g.group in groups for g in v.groups)]
    return len(missing)


def _eyes(body, rig, mat, cartoon):
    hp, _, _ = SKELETON["head"]
    out = []
    for side in (-1, 1):
        r = 0.022 if not cartoon else 0.05
        y = hp[1] - (0.1 if not cartoon else 0.2)
        z = hp[2] + (0.03 if not cartoon else 0.1)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(side * (0.04 if not cartoon else 0.075), y, z))
        e = bpy.context.object
        e.data.materials.append(mat)
        mw = e.matrix_world.copy()
        e.parent = rig
        e.parent_type = "BONE"
        e.parent_bone = "head"
        bpy.context.view_layer.update()
        e.matrix_world = mw
        out.append(e)
    return out


def build_zombie(name, style="realistic", seed=0, materials=None):
    random.seed(seed)
    cartoon = style == "cartoon"
    joints, edges = _full_skeleton(head_scale=2.0 if cartoon else 1.0, thin=1.25 if cartoon else 1.0)
    # each zombie gets a slightly different build
    var = random.uniform(0.92, 1.08)
    for k in list(joints):
        p, rx, ry = joints[k]
        joints[k] = (p, rx * var, ry * var)
    body = _make_body(name, joints, edges, seed)
    rig = _make_rig(name, joints)
    missing = _skin_to_rig(body, rig)
    if materials:
        body.data.materials.append(materials["body"])
        if "eye" in materials:
            _eyes(body, rig, materials["eye"], cartoon)
    return rig, body, missing


# ------------------------------------------------------------------ animation
def _aim(pb, direction, extra=(0, 0, 0)):
    """Euler (bone-local) that points the bone along `direction` (armature space),
    assuming its parents are near rest."""
    from mathutils import Euler
    rest = pb.bone.matrix_local.to_quaternion()
    d0 = (pb.bone.tail_local - pb.bone.head_local).normalized()
    q = d0.rotation_difference(Vector(direction).normalized())
    local = rest.inverted() @ q @ rest
    e = local.to_euler("XYZ")
    return (e.x + extra[0], e.y + extra[1], e.z + extra[2])


def _key(pb, f, rot):
    pb.rotation_euler = rot
    pb.keyframe_insert("rotation_euler", frame=f)


def animate_walk(rig, f0, f1, start, heading, seed=0, speed=0.45, limp=0.5, arms="reach",
                 cycle=36, step=2):
    """Shambling walk baked every `step` frames from f0 to f1.
    start: (x, y) world start, heading: radians around Z (0 = toward -Y),
    speed: metres per second, limp: 0..1 how much one leg drags."""
    rnd = random.Random(seed)
    ph = rnd.uniform(0, 1)
    arm_lift = rnd.uniform(1.0, 1.35)
    head_tilt = rnd.uniform(-0.45, 0.45)
    lean = rnd.uniform(0.18, 0.35)
    jit = [rnd.uniform(0, 100) for _ in range(8)]
    P = rig.pose.bones
    fps = bpy.context.scene.render.fps
    fwd = Vector((math.sin(heading), -math.cos(heading), 0))
    rig.rotation_euler = (0, 0, heading)

    def n(i, f, k=0.21):  # cheap smooth noise
        return math.sin(f * k + jit[i]) * 0.6 + math.sin(f * k * 2.3 + jit[i] * 1.7) * 0.4

    for f in list(range(f0, f1 + 1, step)) + [f1]:
        t = (f - f0) / cycle + ph
        a = t * math.tau
        s = math.sin(a)
        c = math.cos(a)
        # legs: right leg drags (smaller swing, foot scrapes)
        l_amp, r_amp = 0.42, 0.42 * (1 - 0.55 * limp)
        _key(P["thigh.L"], f, (-s * l_amp, 0, 0.04))
        _key(P["thigh.R"], f, (s * r_amp, 0, -0.04))
        _key(P["shin.L"], f, (max(0.0, c) * 0.75 + 0.08, 0, 0))
        _key(P["shin.R"], f, (max(0.0, -c) * 0.75 * (1 - 0.6 * limp) + 0.08, 0, 0))
        _key(P["foot.L"], f, (-max(0.0, -c) * 0.3, 0, 0))
        _key(P["foot.R"], f, (-max(0.0, c) * 0.3 + 0.15 * limp, 0, 0))
        # torso: lean forward, lurch side to side, twist with the stride
        _key(P["hips"], f, (0.0, s * 0.08, s * 0.1))
        _key(P["spine"], f, (lean * 0.5 + 0.03 * n(0, f), -s * 0.06, -s * 0.08))
        _key(P["chest"], f, (lean * 0.5, 0.05 * n(1, f), -s * 0.06))
        _key(P["neck"], f, (-0.25 + 0.08 * n(2, f), 0, 0.1 * n(3, f)))
        _key(P["head"], f, (-0.15 + 0.12 * n(4, f, 0.33), head_tilt + 0.1 * n(5, f), 0.15 * n(6, f, 0.17)))
        # arms reach forward and sway, out of step with each other
        for side, sg in (("L", 1), ("R", -1)):
            sway = math.sin(a + (0.0 if side == "L" else 1.9)) * 0.12
            if arms == "reach":
                d = (sg * (0.18 + 0.05 * n(1, f + sg * 3)), -1.0, -0.25 * arm_lift + 0.5 * sway)
                _key(P["upper_arm." + side], f, _aim(P["upper_arm." + side], d))
                _key(P["forearm." + side], f, (0.1 * n(7, f + sg * 9), 0, sg * 0.2))
            else:  # dangling, swinging loosely
                _key(P["upper_arm." + side], f, (-0.15 - sway * 2.0, 0, sg * -0.55))
                _key(P["forearm." + side], f, (-0.3, 0, 0))
            _key(P["hand." + side], f, (0.3 * n(7, f + sg * 5, 0.4), 0, 0))
        # root: forward travel with a heavy bob on each step
        sec = (f - f0) / fps
        pos = Vector((start[0], start[1], 0)) + fwd * speed * sec
        rig.location = (pos.x, pos.y, -abs(s) * 0.04)
        rig.keyframe_insert("location", frame=f)
