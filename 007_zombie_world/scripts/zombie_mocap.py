"""Realistic zombie test: MPFB human + real CMU zombie mocap.

Runs on the server workshop (Blender 5.3 + MPFB extension installed):
    blender -b -P zombie_mocap.py -- <bvh file> <out dir>

Steps
1. MPFB makes an older, gaunt man with the `cmu_mb` rig (bone names match CMU BVH).
2. The CMU BVH is imported and retargeted bone by bone in world space
   (rest-pose difference is cancelled per bone, hips root motion is kept).
3. A procedural rotting-skin material, a simple stage and a follow camera.
4. Renders a few frames to <out dir> and prints them as base64 lines
   ("IMG|frame|chunk|data") so they can be read back from the container log.
"""
import base64
import importlib
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
BVH = argv[0] if argv else os.path.join(HERE, "..", "mocap", "104_41.bvh")
OUT = argv[1] if len(argv) > 1 else "/out/lab"
FRAMES = (1, 17, 33, 49, 65, 81)
os.makedirs(OUT, exist_ok=True)


def mpfb(pkg, key):
    """MPFB lives under bl_ext.<repo>.mpfb; find it whatever the repo name is."""
    for name in list(sys.modules):
        if name.endswith(pkg):
            return getattr(importlib.import_module(name), key)
    raise RuntimeError("MPFB not loaded: " + pkg)


HumanService = mpfb("mpfb.services.humanservice", "HumanService")
HOP = mpfb("mpfb.entities.objectproperties", "HumanObjectProperties")
TargetService = mpfb("mpfb.services.targetservice", "TargetService")

sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc.render.fps = 24

# ------------------------------------------------------------------ human
human = HumanService.create_human()
for key, val in (("gender", 1.0), ("age", 0.75), ("weight", 0.25), ("muscle", 0.35), ("height", 0.55)):
    HOP.set_value(key, val, entity_reference=human)
TargetService.reapply_macro_details(human)
rig = HumanService.add_builtin_rig(human, "cmu_mb", import_weights=True)
print("HUMAN", human.name, len(human.data.vertices), "| RIG", rig.name, len(rig.data.bones))

# ------------------------------------------------------------------ mocap retarget
bpy.ops.import_anim.bvh(filepath=BVH, rotate_mode="NATIVE", axis_forward="-Z", axis_up="Y",
                        use_fps_scale=True, update_scene_fps=False, update_scene_duration=False)
src = bpy.context.object


def leg_length(obj):
    """Hip-to-ankle length in rest pose (BVH roots sit at z=0, so hips height is useless)."""
    b = obj.data.bones
    up = obj.matrix_world @ b["LeftUpLeg"].head_local
    ankle = obj.matrix_world @ b["LeftFoot"].head_local
    return (up - ankle).length


scale = leg_length(rig) / leg_length(src)
print("BVH SCALE", round(scale, 4))
src.scale = (scale, scale, scale)
bpy.context.view_layer.update()

names = [b.name for b in rig.data.bones if b.name in src.data.bones]


def depth(bone):
    d = 0
    while bone.parent:
        d, bone = d + 1, bone.parent
    return d


names.sort(key=lambda n: depth(rig.data.bones[n]))


def rest_rot(obj, name):
    return (obj.matrix_world @ obj.data.bones[name].matrix_local).to_3x3().normalized()


offset = {n: rest_rot(src, n).inverted() @ rest_rot(rig, n) for n in names}
rig_inv = rig.matrix_world.inverted()
f0, f1 = 1, max(FRAMES) + 15
sc.frame_start, sc.frame_end = f0, f1
origin = None
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    for n in names:
        sp, tp = src.pose.bones[n], rig.pose.bones[n]
        want = (src.matrix_world @ sp.matrix).to_3x3().normalized() @ offset[n]
        m = (rig_inv.to_3x3() @ want).to_4x4()
        if n == "Hips":
            p = src.matrix_world @ sp.head
            if origin is None:
                origin = Vector((p.x, p.y, 0))
            m.translation = rig_inv @ (p - origin)
        else:
            m.translation = tp.matrix.translation
        tp.matrix = m
        bpy.context.view_layer.update()
    for n in names:
        tp = rig.pose.bones[n]
        tp.keyframe_insert("rotation_quaternion" if tp.rotation_mode == "QUATERNION" else "rotation_euler", frame=f)
        if n == "Hips":
            tp.keyframe_insert("location", frame=f)
src.hide_render = src.hide_viewport = True
print("RETARGET OK", len(names), "bones,", f1 - f0 + 1, "frames")

# ------------------------------------------------------------------ rotting skin
mat = bpy.data.materials.new("zombie_skin")
mat.use_nodes = True
nd, lk = mat.node_tree.nodes, mat.node_tree.links
bsdf = nd["Principled BSDF"]
coord = nd.new("ShaderNodeTexCoord")
noise = nd.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 25
noise.inputs["Detail"].default_value = 12
lk.new(coord.outputs["Object"], noise.inputs["Vector"])
ramp = nd.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.12, 0.13, 0.09, 1)
ramp.color_ramp.elements[1].color = (0.45, 0.46, 0.38, 1)
ramp.color_ramp.elements.new(0.3).color = (0.25, 0.06, 0.05, 1)
lk.new(noise.outputs["Fac"], ramp.inputs["Fac"])
lk.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.55
bsdf.inputs["Subsurface Weight"].default_value = 0.2
bsdf.inputs["Subsurface Scale"].default_value = 0.01
bump = nd.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.3
lk.new(noise.outputs["Fac"], bump.inputs["Height"])
lk.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
human.data.materials.clear()
human.data.materials.append(mat)
sub = human.modifiers.new("smooth", "SUBSURF")
sub.levels, sub.render_levels = 0, 1

# ------------------------------------------------------------------ stage + follow camera
bpy.ops.mesh.primitive_plane_add(size=40)
ground = bpy.context.object
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
ground.data.materials.append(gm)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
sc.collection.objects.link(sun)
world = bpy.data.worlds.new("world")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.28, 0.33, 1)

follow = bpy.data.objects.new("follow", None)
sc.collection.objects.link(follow)
cl = follow.constraints.new("COPY_LOCATION")
cl.target, cl.subtarget, cl.use_z = rig, "Hips", False
aim = bpy.data.objects.new("aim", None)
sc.collection.objects.link(aim)
aim.parent, aim.location = follow, (0, 0, 1.0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 35
sc.collection.objects.link(cam)
cam.parent, cam.location = follow, (4.2, -2.6, 1.3)
tr = cam.constraints.new("TRACK_TO")
tr.target, tr.track_axis, tr.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
sc.camera = cam

sc.render.engine = "CYCLES"
sc.cycles.samples = 16
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 300, 360
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 70
for f in FRAMES:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(OUT, "zm_%03d.jpg" % f)
    bpy.ops.render.render(write_still=True)
    data = base64.b64encode(open(sc.render.filepath, "rb").read()).decode()
    for i in range(0, len(data), 3000):
        print("IMG|%03d|%d|%s" % (f, i // 3000, data[i:i + 3000]))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "zombie_mocap.blend"))
print("PYDONE")
