"""Realistic graveyard v2: Gemini textures + real rigged zombies walking with CMU mocap.

    python3 -I graveyard_v2.py <out prefix> <width> <height> <samples> <frames e.g. 1,60,120> [zombies] [last frame]
Also runs inside Blender:  blender -b -P graveyard_v2.py -- <same args>
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import mh_human  # noqa: E402
import retarget  # noqa: E402
import zmat  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = ARGS[0] if ARGS else "/tmp/gy_"
W, H, SAMPLES = (int(ARGS[1]), int(ARGS[2]), int(ARGS[3])) if len(ARGS) > 3 else (640, 360, 16)
FRAMES = [int(x) for x in (ARGS[4] if len(ARGS) > 4 else "1,60,120").split(",")]
NZ = int(ARGS[5]) if len(ARGS) > 5 else 6
LAST = int(ARGS[6]) if len(ARGS) > 6 else max(FRAMES)
STYLE = "realistic"
REAL = True
TEX = os.path.join(HERE, "..", "textures", "realistic")
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection


# ---------------------------------------------------------------- helpers
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def flat(name, color, rough=0.8, metal=0.0, emit=None, strength=0.0):
    m, n, l, p = new_mat(name)
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m


def noisy(name, c1, c2, scale=4.0, rough=0.85, bump=0.4, moss=None):
    """Two-tone procedural material with bump (stone, bark, soil)."""
    m, n, l, p = new_mat(name)
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 12
    nz.inputs["Roughness"].default_value = 0.65
    l.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    l.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    out_col = ramp.outputs["Color"]
    if moss:
        nz2 = n.new("ShaderNodeTexNoise")
        nz2.inputs["Scale"].default_value = scale * 0.6
        nz2.inputs["Detail"].default_value = 6
        l.new(tc.outputs["Object"], nz2.inputs["Vector"])
        mr = n.new("ShaderNodeValToRGB")
        mr.color_ramp.elements[0].position = 0.55
        mr.color_ramp.elements[1].position = 0.62
        l.new(nz2.outputs["Fac"], mr.inputs["Fac"])
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        l.new(mr.outputs["Color"], mix.inputs["Factor"])
        l.new(out_col, mix.inputs[6])
        mix.inputs[7].default_value = (*moss, 1)
        out_col = mix.outputs[2]
    l.new(out_col, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    l.new(nz.outputs["Fac"], bp.inputs["Height"])
    l.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def obj_from_op(mat=None, name=None):
    o = bpy.context.object
    if mat:
        o.data.materials.append(mat)
    if name:
        o.name = name
    return o


def box(loc, size, mat, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = obj_from_op(mat)
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bevel
        b.segments = 2
    return o


def cyl_between(a, b, r1, r2, mat, verts=8):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=d.length, location=(a + b) / 2)
    o = obj_from_op(mat)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    return o


def smooth(o):
    for p in o.data.polygons:
        p.use_smooth = True


def img_mat(name, image, tile, bump=0.5, rough=(0.55, 0.95), uv=False, tint=None):
    """Gemini texture: UV tiling (big ground) or 3-side projection on object coords (props)."""
    m = bpy.data.materials.new(name)
    nd, lk = m.node_tree.nodes, m.node_tree.links
    p = nd["Principled BSDF"]
    t = nd.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, image), check_existing=True)
    mp = nd.new("ShaderNodeMapping")
    if uv:
        src = nd.new("ShaderNodeUVMap")
        lk.new(src.outputs["UV"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (tile, tile, tile)
    else:
        src = nd.new("ShaderNodeTexCoord")
        lk.new(src.outputs["Object"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = (1 / tile, 1 / tile, 1 / tile)
        t.projection = "BOX"
        t.projection_blend = 0.2
    lk.new(mp.outputs[0], t.inputs["Vector"])
    col_out = t.outputs["Color"]
    if tint:
        mul = nd.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        lk.new(col_out, mul.inputs[6])
        mul.inputs[7].default_value = (*tint, 1)
        col_out = mul.outputs[2]
    lk.new(col_out, p.inputs["Base Color"])
    bw = nd.new("ShaderNodeRGBToBW")
    lk.new(t.outputs["Color"], bw.inputs["Color"])
    bp = nd.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    lk.new(bw.outputs["Val"], bp.inputs["Height"])
    lk.new(bp.outputs["Normal"], p.inputs["Normal"])
    rr = nd.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough[1]
    rr.inputs["To Max"].default_value = rough[0]
    lk.new(bw.outputs["Val"], rr.inputs["Value"])
    lk.new(rr.outputs[0], p.inputs["Roughness"])
    return m


# ---------------------------------------------------------------- palette
if REAL:
    M = dict(
        ground=img_mat("ground", "mud_ground.jpg", 32, 0.8, (0.35, 0.95), uv=True, tint=(0.55, 0.55, 0.55)),
        stone=img_mat("stone", "granite.jpg", 0.7, 0.6, (0.5, 0.9), tint=(0.8, 0.8, 0.8)),
        bark=noisy("bark", (0.02, 0.018, 0.015), (0.07, 0.06, 0.05), 14.0, 0.9, 0.8),
        iron=flat("iron", (0.02, 0.02, 0.022), 0.45, 0.9),
        chapel=img_mat("chapel", "granite_cracked.jpg", 2.0, 0.7, (0.6, 0.95), tint=(0.7, 0.7, 0.7)),
        roof=noisy("roof", (0.03, 0.03, 0.035), (0.08, 0.08, 0.09), 9.0, 0.6, 0.4),
        window=flat("window", (0.0, 0.0, 0.0), 0.5, emit=(1.0, 0.45, 0.12), strength=18),
        skin=noisy("skin", (0.12, 0.13, 0.09), (0.22, 0.22, 0.16), 20.0, 0.6, 0.3),
        cloth=noisy("cloth", (0.03, 0.025, 0.02), (0.08, 0.06, 0.045), 30.0, 0.9, 0.3),
        eye=flat("eye", (0, 0, 0), 0.3, emit=(0.6, 1.0, 0.4), strength=25),
        bulb=flat("bulb", (1, 1, 1), 0.2, emit=(1.0, 0.6, 0.3), strength=60),
        grass=noisy("grass", (0.05, 0.06, 0.02), (0.16, 0.15, 0.07), 2.0, 0.7, 0.1),
        moon=flat("moon", (1, 1, 1), 1.0, emit=(0.85, 0.9, 1.0), strength=14),
        dirt=noisy("dirt", (0.05, 0.035, 0.022), (0.12, 0.08, 0.05), 7.0, 0.95, 0.9),
    )
else:
    M = dict(
        ground=flat("ground", (0.04, 0.22, 0.2), 1.0),
        stone=flat("stone", (0.55, 0.5, 0.75), 0.9),
        bark=flat("bark", (0.22, 0.09, 0.3), 0.9),
        iron=flat("iron", (0.12, 0.06, 0.2), 0.7),
        chapel=flat("chapel", (0.75, 0.45, 0.35), 0.9),
        roof=flat("roof", (0.45, 0.12, 0.35), 0.9),
        window=flat("window", (0, 0, 0), 0.5, emit=(1.0, 0.8, 0.2), strength=8),
        skin=flat("skin", (0.35, 0.85, 0.25), 0.7),
        cloth=flat("cloth", (0.25, 0.3, 0.75), 0.9),
        eye=flat("eye", (1, 1, 1), 0.3, emit=(1, 1, 0.6), strength=6),
        bulb=flat("bulb", (1, 1, 1), 0.2, emit=(1.0, 0.85, 0.3), strength=30),
        grass=flat("grass", (0.15, 0.55, 0.3), 1.0),
        moon=flat("moon", (1, 1, 1), 1.0, emit=(1.0, 0.92, 0.55), strength=6),
        dirt=flat("dirt", (0.35, 0.2, 0.15), 1.0),
        pupil=flat("pupil", (0.01, 0.01, 0.01), 0.4),
        pumpkin=flat("pumpkin", (1.0, 0.45, 0.05), 0.6, emit=(1.0, 0.5, 0.0), strength=0.6),
    )

# ---------------------------------------------------------------- ground
bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=160, size=90, location=(0, 10, 0))
g = obj_from_op(M["ground"], "ground")
tex = bpy.data.textures.new("hills", "CLOUDS")
tex.noise_scale = 6.0
d = g.modifiers.new("d", "DISPLACE")
d.texture = tex
d.strength = 0.9 if REAL else 0.6
d.mid_level = 0.5
smooth(g)

# grass tufts (instanced) for realism / round bushes for cartoon
if REAL:
    blades = []
    for i in range(12):
        a = random.uniform(0, math.tau)
        lean = random.uniform(0.1, 0.45)
        top = (math.cos(a) * lean * 0.3, math.sin(a) * lean * 0.3, random.uniform(0.18, 0.4))
        blades.append(cyl_between((0, 0, 0), top, 0.022, 0.0, M["grass"], 4))
    tuft = join(blades, "tuft")

else:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.35)
    tuft = obj_from_op(M["grass"], "tuft")
    tuft.scale = (0.7, 1, 1)
    bpy.ops.object.transform_apply(scale=True)
tuft.location = (0, 0, -50)
tuft.hide_render = True
# scatter tufts with Geometry Nodes (instances stay upright)
ng = bpy.data.node_groups.new("scatter", "GeometryNodeTree")
ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
nn, nl = ng.nodes, ng.links
gi, go = nn.new("NodeGroupInput"), nn.new("NodeGroupOutput")
dist = nn.new("GeometryNodeDistributePointsOnFaces")
dist.inputs["Density"].default_value = 5.0 if REAL else 0.06
oi = nn.new("GeometryNodeObjectInfo")
oi.inputs["Object"].default_value = tuft
oi.transform_space = "ORIGINAL"
iop = nn.new("GeometryNodeInstanceOnPoints")
rv = nn.new("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"
pass
rs = nn.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
def sock(socks, name, typ):
    return [x for x in socks if x.name == name and x.type == typ][0]
sock(rs.inputs, "Min", "VALUE").default_value = 0.6
sock(rs.inputs, "Max", "VALUE").default_value = 1.5
jg = nn.new("GeometryNodeJoinGeometry")
nl.new(gi.outputs[0], dist.inputs["Mesh"])
nl.new(dist.outputs["Points"], iop.inputs["Points"])
nl.new(oi.outputs["Geometry"], iop.inputs["Instance"])
sock(rv.inputs, "Max", "VECTOR").default_value = (0, 0, 6.283)
nl.new(sock(rv.outputs, "Value", "VECTOR"), iop.inputs["Rotation"])
nl.new(sock(rs.outputs, "Value", "VALUE"), iop.inputs["Scale"])
nl.new(gi.outputs[0], jg.inputs[0])
nl.new(iop.outputs[0], jg.inputs[0])
nl.new(jg.outputs[0], go.inputs[0])
gmod = g.modifiers.new("scatter", "NODES")
gmod.node_group = ng

# ---------------------------------------------------------------- graves
def tombstone(x, y, kind, s=1.0):
    parts = []
    w, t, h = 0.55 * s, 0.14 * s, 0.75 * s
    if kind == 0:  # rounded headstone
        parts.append(box((0, 0, h / 2), (w, t, h), M["stone"], bevel=0.02))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=w / 2, depth=t, location=(0, 0, h),
                                            rotation=(math.pi / 2, 0, 0))
        parts.append(obj_from_op(M["stone"]))
    elif kind == 1:  # cross
        parts.append(box((0, 0, h * 0.75), (0.13 * s, 0.13 * s, h * 1.5), M["stone"], bevel=0.015))
        parts.append(box((0, 0, h * 1.1), (0.55 * s, 0.13 * s, 0.13 * s), M["stone"], bevel=0.015))
    else:  # obelisk
        parts.append(box((0, 0, 0.12 * s), (0.5 * s, 0.5 * s, 0.24 * s), M["stone"], bevel=0.02))
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.22 * s, radius2=0.12 * s, depth=1.4 * s,
                                        location=(0, 0, 0.94 * s), rotation=(0, 0, math.pi / 4))
        parts.append(obj_from_op(M["stone"]))
    o = join(parts, "tomb")
    o.location = (x, y, 0.3)
    o.rotation_euler = (random.uniform(-0.12, 0.12), random.uniform(-0.15, 0.15),
                        random.uniform(-0.25, 0.25))
    # mound of earth in front
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1,
                                         location=(x, y - 0.9 * s, 0.3))
    mound = obj_from_op(M["dirt"])
    mound.scale = (0.45 * s, 0.85 * s, 0.14)
    return o


for row in range(5):
    for c in range(7):
        x = -9 + c * 2.6 + random.uniform(-0.5, 0.5)
        y = 3 + row * 3.0 + random.uniform(-0.5, 0.5)
        if abs(x - 0.5) < 2.2:  # keep the path clear
            continue
        if random.random() < 0.15:
            continue
        tombstone(x, y, random.choice([0, 0, 1, 2]), random.uniform(0.8, 1.3))

# ---------------------------------------------------------------- iron fence (back)
fence = []
for i in range(60):
    x = -24 + i * 0.8
    if abs(x - 0.5) < 2.2:
        continue
    fence.append(cyl_between((x, 19, 0.2), (x, 19, 2.0), 0.025, 0.025, M["iron"], 6))
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.06, depth=0.2, location=(x, 19, 2.1))
    fence.append(obj_from_op(M["iron"]))
for z in (0.6, 1.7):
    fence.append(cyl_between((-24, 19, z), (-1.7, 19, z), 0.02, 0.02, M["iron"], 6))
    fence.append(cyl_between((2.7, 19, z), (24, 19, z), 0.02, 0.02, M["iron"], 6))
join(fence, "fence")
# gate pillars
for x in (-1.9, 2.9):
    box((x, 19, 1.4), (0.5, 0.5, 2.8), M["stone"], bevel=0.03)

# ---------------------------------------------------------------- dead trees
def branch(parts, start, direction, length, radius, depth):
    end = Vector(start) + direction.normalized() * length
    parts.append(cyl_between(start, end, radius, radius * 0.62, M["bark"], 7))
    if depth == 0:
        return
    for _ in range(random.choice([2, 2, 3])):
        nd = direction.normalized() + Vector((random.uniform(-0.9, 0.9), random.uniform(-0.9, 0.9),
                                              random.uniform(-0.15, 0.5)))
        branch(parts, end, nd, length * random.uniform(0.6, 0.78), radius * 0.62, depth - 1)


def dead_tree(x, y, h):
    parts = []
    branch(parts, (x, y, 0.0), Vector((random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), 1)),
           h, h * 0.09, 4)
    return join(parts, "tree")


dead_tree(-7.5, 9, 3.4)
dead_tree(8.5, 13, 3.8)
dead_tree(-12, 17, 3.0)
dead_tree(13, 6, 2.6)

# ---------------------------------------------------------------- chapel
cx, cy = 1.5, 27
box((cx, cy, 3), (8, 6, 6), M["chapel"], bevel=0.05)
def gable(x, y, z, w, depth, h, mat):
    hw, hd = w / 2, depth / 2
    v = [(-hw, -hd, 0), (hw, -hd, 0), (0, -hd, h), (-hw, hd, 0), (hw, hd, 0), (0, hd, h)]
    f = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    me = bpy.data.meshes.new("roof")
    me.from_pydata(v, [], f)
    o = bpy.data.objects.new("roof", me)
    o.location = (x, y, z)
    col.objects.link(o)
    o.data.materials.append(mat)
    return o
gable(cx, cy, 6.0, 8.8, 6.6, 3.4, M["roof"])
box((cx, cy - 3.6, 5.5), (2.6, 2.6, 11), M["chapel"], bevel=0.05)  # tower
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=2.1, depth=4.0, location=(cx, cy - 3.6, 13),
                                rotation=(0, 0, math.pi / 4))
obj_from_op(M["roof"])
for wx in (-2.6, 2.6):  # arched windows, glowing
    box((cx + wx, cy - 3.02, 3.0), (1.0, 0.1, 2.2), M["window"])
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.5, depth=0.1,
                                        location=(cx + wx, cy - 3.02, 4.1), rotation=(math.pi / 2, 0, 0))
    obj_from_op(M["window"])
box((cx, cy - 4.92, 7.8), (0.8, 0.1, 1.3), M["window"])  # tower window
box((cx, cy - 4.93, 1.4), (1.3, 0.1, 2.6), M["roof"])  # door
il = bpy.data.lights.new("inside", "POINT")
il.energy = 600 if REAL else 300
il.color = (1.0, 0.5, 0.2)
ilo = bpy.data.objects.new("inside", il)
ilo.location = (cx, cy - 1.5, 3)
col.objects.link(ilo)

# ---------------------------------------------------------------- street lamp
lx, ly = -3.2, 11
cyl_between((lx, ly, 0.2), (lx, ly, 4.2), 0.07, 0.05, M["iron"], 10)
cyl_between((lx, ly, 4.1), (lx + 0.9, ly, 4.25), 0.035, 0.035, M["iron"], 8)
bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.3, radius2=0.08, depth=0.35,
                                location=(lx + 0.9, ly, 4.15))
obj_from_op(M["iron"])
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(lx + 0.9, ly, 3.98))
obj_from_op(M["bulb"])
sl = bpy.data.lights.new("lamp", "SPOT")
sl.energy = 4000 if REAL else 900
sl.color = (1.0, 0.62, 0.3)
sl.spot_size = math.radians(85)
sl.spot_blend = 0.6
sl.shadow_soft_size = 0.08
slo = bpy.data.objects.new("lamp", sl)
slo.location = (lx + 0.9, ly, 3.92)
col.objects.link(slo)

# ---------------------------------------------------------------- zombies
def zombie(x, y, yaw, s=1.0, arms_up=True):
    parts = []
    lean = random.uniform(0.1, 0.3)
    # legs
    for side in (-1, 1):
        step = random.uniform(-0.25, 0.25) * side
        parts.append(cyl_between((side * 0.11, step, 0.0), (side * 0.1, 0, 0.85), 0.07, 0.09, M["cloth"], 8))
    # torso
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=(0, 0.08, 1.2))
    t = obj_from_op(M["cloth"])
    t.scale = (0.24, 0.16, 0.38)
    t.rotation_euler = (lean, 0, 0)
    parts.append(t)
    # head (bigger in cartoon)
    hr = 0.13 if REAL else 0.24
    hz = 1.68 if REAL else 1.78
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=hr, location=(0, 0.25, hz))
    hd = obj_from_op(M["skin"])
    hd.rotation_euler = (0, random.uniform(-0.4, 0.4), 0)
    parts.append(hd)
    # eyes
    for side in (-1, 1):
        if REAL:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.018, location=(side * 0.045, 0.25 - hr * 0.93, hz + 0.02))
            parts.append(obj_from_op(M["eye"]))
        else:
            er = 0.09 if side < 0 else 0.075
            bpy.ops.mesh.primitive_uv_sphere_add(radius=er, location=(side * 0.09, 0.25 - hr * 0.85, hz + 0.05))
            parts.append(obj_from_op(M["eye"]))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=er * 0.45,
                                                 location=(side * 0.09 + 0.01, 0.25 - hr * 0.85 - er * 0.75, hz + 0.05))
            parts.append(obj_from_op(M["pupil"]))
    # arms: outstretched forward, uneven
    for side in (-1, 1):
        sh = Vector((side * 0.27, 0.05, 1.45))
        reach = random.uniform(0.45, 0.65) if arms_up else 0.2
        drop = random.uniform(-0.15, 0.1) if arms_up else -0.55
        hand = sh + Vector((side * random.uniform(0.0, 0.1), -reach, drop))
        parts.append(cyl_between(sh, hand, 0.055, 0.045, M["skin"], 8))
    o = join(parts, "zombie")
    smooth(o)
    o.scale = (s, s, s)
    o.location = (x, y, 0.28)
    o.rotation_euler = (0, 0, yaw)
    return o


fg = tombstone(5.6, 0.4, 1, 1.3)
fg2 = tombstone(-2.6, -0.6, 0, 1.1)

if not REAL:  # glowing pumpkins for the cartoon look
    for (px, py) in [(-2.4, 4.0), (3.4, 5.5), (-5.8, 7.4), (6.2, 11.5), (-1.5, 15.2)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.32, location=(px, py, 0.55))
        pk = obj_from_op(M["pumpkin"])
        pk.scale = (1.15, 1.15, 0.85)
        smooth(pk)

# ---------------------------------------------------------------- moon + sky
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=7 if REAL else 9,
                                     location=(22, 95, 24))
moon = obj_from_op(M["moon"])
smooth(moon)
if REAL:
    mm = M["moon"]
    mn, ml = mm.node_tree.nodes, mm.node_tree.links
    mz = mn.new("ShaderNodeTexNoise"); mz.inputs["Scale"].default_value = 2.5; mz.inputs["Detail"].default_value = 8
    mr2 = mn.new("ShaderNodeValToRGB")
    mr2.color_ramp.elements[0].color = (0.45, 0.48, 0.55, 1)
    mr2.color_ramp.elements[1].color = (0.95, 0.97, 1.0, 1)
    ml.new(mz.outputs["Fac"], mr2.inputs["Fac"])
    ml.new(mr2.outputs["Color"], mn["Principled BSDF"].inputs["Emission Color"])
    mn["Principled BSDF"].inputs["Emission Strength"].default_value = 5

world = bpy.data.worlds.new("sky")
sc.world = world
world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
bg = wn["Background"]
grad_tc = wn.new("ShaderNodeTexCoord")
sep = wn.new("ShaderNodeSeparateXYZ")
wl.new(grad_tc.outputs["Generated"], sep.inputs["Vector"])
ramp = wn.new("ShaderNodeValToRGB")
if REAL:
    ramp.color_ramp.elements[0].color = (0.012, 0.018, 0.035, 1)
    ramp.color_ramp.elements[1].color = (0.0, 0.002, 0.008, 1)
else:
    ramp.color_ramp.elements[0].color = (0.32, 0.08, 0.45, 1)
    ramp.color_ramp.elements[1].color = (0.02, 0.01, 0.12, 1)
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[1].position = 0.45
wl.new(sep.outputs["Z"], ramp.inputs["Fac"])
# stars
vor = wn.new("ShaderNodeTexVoronoi")
vor.inputs["Scale"].default_value = 260
st = wn.new("ShaderNodeValToRGB")
st.color_ramp.elements[0].position = 0.0
st.color_ramp.elements[1].position = 0.035
st.color_ramp.elements[0].color = (1, 1, 1, 1)
st.color_ramp.elements[1].color = (0, 0, 0, 1)
wl.new(grad_tc.outputs["Generated"], vor.inputs["Vector"])
wl.new(vor.outputs["Distance"], st.inputs["Fac"])
add = wn.new("ShaderNodeMix")
add.data_type = "RGBA"
add.blend_type = "ADD"
add.inputs["Factor"].default_value = 0.6 if REAL else 0.9
wl.new(ramp.outputs["Color"], add.inputs[6])
wl.new(st.outputs["Color"], add.inputs[7])
wl.new(add.outputs[2], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0

moon_light = bpy.data.lights.new("moonlight", "SUN")
moon_light.energy = 0.35 if REAL else 1.2
moon_light.color = (0.55, 0.68, 1.0) if REAL else (0.75, 0.7, 1.0)
moon_light.angle = math.radians(1.5)
mlo = bpy.data.objects.new("moonlight", moon_light)
mlo.rotation_euler = (math.radians(-62), math.radians(-18), 0)  # from behind: rim light
col.objects.link(mlo)
if not REAL:
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 0.5
    fill.color = (1.0, 0.75, 0.9)
    flo = bpy.data.objects.new("fill", fill)
    flo.rotation_euler = (math.radians(50), 0, math.radians(-35))
    col.objects.link(flo)

# ---------------------------------------------------------------- ground fog volume
bpy.ops.mesh.primitive_cube_add(location=(0, 14, 2.5))
fog = bpy.context.object
fog.name = "fog"
fog.scale = (30, 26, 2.5)
fm = bpy.data.materials.new("fog")
fm.use_nodes = True
fn, fl = fm.node_tree.nodes, fm.node_tree.links
fn.remove(fn["Principled BSDF"])
vol = fn.new("ShaderNodeVolumePrincipled")
vol.inputs["Color"].default_value = (0.55, 0.62, 0.78, 1) if REAL else (0.85, 0.7, 1.0, 1)
ftc = fn.new("ShaderNodeTexCoord")
fsep = fn.new("ShaderNodeSeparateXYZ")
fl.new(ftc.outputs["Generated"], fsep.inputs["Vector"])
fnz = fn.new("ShaderNodeTexNoise")
fnz.inputs["Scale"].default_value = 3.0
fl.new(ftc.outputs["Generated"], fnz.inputs["Vector"])
fr = fn.new("ShaderNodeMapRange")
fr.inputs["From Min"].default_value = 0.0
fr.inputs["From Max"].default_value = 0.55
fr.inputs["To Min"].default_value = 0.2 if REAL else 0.05
fr.inputs["To Max"].default_value = 0.0
fl.new(fsep.outputs["Z"], fr.inputs["Value"])
fmul = fn.new("ShaderNodeMath")
fmul.operation = "MULTIPLY"
fl.new(fr.outputs["Result"], fmul.inputs[0])
fl.new(fnz.outputs["Fac"], fmul.inputs[1])
fl.new(fmul.outputs["Value"], vol.inputs["Density"])
fl.new(vol.outputs["Volume"], fn["Material Output"].inputs["Volume"])
fog.data.materials.append(fm)

# ---------------------------------------------------------------- camera
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.location = (2.6, -6.5, 1.35) if REAL else (4.5, -8.5, 3.2)
cam.data.lens = 26 if REAL else 30
col.objects.link(cam)
target = bpy.data.objects.new("target", None)
target.location = (0.2, 14, 2.6) if REAL else (0.4, 13, 2.2)
col.objects.link(target)
tr = cam.constraints.new("TRACK_TO")
tr.target = target
tr.track_axis = "TRACK_NEGATIVE_Z"
tr.up_axis = "UP_Y"
cam.data.dof.use_dof = REAL
cam.data.dof.focus_distance = 16.5
cam.data.dof.aperture_fstop = 2.8
sc.camera = cam

# ---------------------------------------------------------------- real zombies
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, LAST
MH = os.path.join(HERE, "..", "mh_data")
MOCAP = os.path.join(HERE, "..", "mocap")
# x, y, clip, skip (frames), seed, hair, scale
ZSPEC = [
    (-0.4, 8.0, "104_41", 45, 1, False, 1.0),
    (2.2, 11.5, "120_22", 40, 2, True, 0.97),
    (-3.6, 12.0, "104_42", 60, 3, False, 1.03),
    (4.2, 7.0, "77_19", 30, 4, True, 0.99),
    (0.9, 15.5, "91_09", 200, 5, True, 0.95),
    (-2.0, 4.6, "104_41", 140, 6, True, 1.02),
    (5.8, 13.5, "120_22", 120, 7, False, 1.0),
    (-6.0, 9.0, "91_24", 150, 8, True, 0.98),
][:NZ]
cam_xy = Vector((2.6, -6.5))
for i, (x, y, clip, skip, seed, hair, k) in enumerate(ZSPEC):
    h = mh_human.load_human(MH, "cmu_mb", clothing=True, name="Zombie%d" % i)
    zmat.apply_zombie_look_v3(h, seed=seed, simulate=True, hair=hair)
    rig = h["rig"]
    retarget.retarget_bvh(rig, os.path.join(MOCAP, clip + ".bvh"), 1, LAST, src_offset=skip)
    # turn the whole walk so it heads toward the camera, then place it
    sc.frame_set(1)
    p0 = rig.pose.bones["Hips"].head.copy()
    sc.frame_set(LAST)
    p1 = rig.pose.bones["Hips"].head.copy()
    d = Vector((p1.x - p0.x, p1.y - p0.y))
    want = (cam_xy - Vector((x, y))).normalized()
    turn = 0.0 if d.length < 0.3 else math.atan2(want.y, want.x) - math.atan2(d.y, d.x)
    rig.rotation_euler = (0, 0, turn + random.uniform(-0.25, 0.25))
    rig.location = (x, y, 0.25)
    rig.scale = (k, k, k)
    print("ZOMBIE", i, clip, "walk %.2fm" % d.length)

# slow cinematic push-in
cam_start = Vector((2.6, -6.5, 1.35))
cam.location = cam_start
cam.keyframe_insert("location", frame=1)
cam.location = cam_start + Vector((-0.6, 2.4, 0.15))
cam.keyframe_insert("location", frame=LAST)
cam.data.dof.focus_object = None

# ---------------------------------------------------------------- render
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = W, H
r.filepath = OUT
r.image_settings.file_format = "PNG"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.volume_step_rate = 2.0
sc.cycles.max_bounces = 6
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 2
sc.cycles.transmission_bounces = 2
sc.cycles.volume_bounces = 1
sc.view_settings.view_transform = "AgX" if REAL else "Standard"
sc.view_settings.look = "AgX - Punchy" if REAL else "None"
sc.view_settings.exposure = 0.95 if REAL else 0.0

if not REAL:  # cartoon outlines
    r.use_freestyle = True
    r.line_thickness = 1.6
    fs = bpy.context.view_layer.freestyle_settings
    ls = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("lines")
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("ink")
    ls.linestyle.color = (0.05, 0.02, 0.1)
    ls.linestyle.thickness = 1.6

try:
    tree = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tn, tl = tree.nodes, tree.links
    rl = tn.new("CompositorNodeRLayers")
    gl = tn.new("CompositorNodeGlare")
    for k, v in (("Type", "Bloom"), ("Quality", "High")):
        try:
            gl.inputs[k].default_value = v
        except Exception:
            pass
    for k, v in (("Threshold", 0.8), ("Strength", 0.6 if REAL else 0.4), ("Size", 0.7)):
        try:
            gl.inputs[k].default_value = v
        except Exception:
            pass
    out = tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    go = tn.new("NodeGroupOutput")
    tl.new(rl.outputs["Image"], gl.inputs["Image"])
    tl.new(gl.outputs["Image"], go.inputs[0])
    print("COMPOSITOR OK", [i.name for i in gl.inputs])
except Exception as e:
    print("COMPOSITOR SKIPPED", e)
import time
t0 = time.time()
for f in range(1, max(FRAMES) + 1):
    sc.frame_set(f)
    if f in FRAMES:
        r.filepath = "%s%03d.png" % (OUT, f)
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print("FRAME %d rendered in %.1fs" % (f, time.time() - t1))
print("DONE total %.1fs" % (time.time() - t0))
