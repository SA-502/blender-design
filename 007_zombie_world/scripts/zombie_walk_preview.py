"""Preview: realistic MakeHuman zombie walking with real CMU zombie mocap.

    python3 -I test_mh_zombie.py <bvh> <out prefix> [frames] [width] [samples]
Works with plain `bpy` (pip) or inside Blender (`blender -b -P ... -- args`).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import mh_human  # noqa: E402
import retarget  # noqa: E402
import zmat  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
BVH = args[0] if args else os.path.join(HERE, "..", "mocap", "104_41.bvh")
OUT = args[1] if len(args) > 1 else "/tmp/mhz_"
FRAMES = [int(x) for x in (args[2] if len(args) > 2 else "1,9,17,25,33,41").split(",")]
W = int(args[3]) if len(args) > 3 else 300
SAMPLES = int(args[4]) if len(args) > 4 else 16
CLOSE = len(args) > 5 and "close" in args[5]
NOSIM = len(args) > 5 and "nosim" in args[5]
NOHAIR = len(args) > 5 and "nohair" in args[5]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
h = mh_human.load_human(os.path.join(HERE, "..", "mh_data"), "cmu_mb", clothing=True, name="Z1")
rig, body = h["rig"], h["body"]
# before the motion: eyes and texture projections use the rest pose
zmat.apply_zombie_look_v3(h, seed=1, simulate=not NOSIM, hair=not NOHAIR)
n = retarget.retarget_bvh(rig, BVH, 1, max(FRAMES) + 1)
print("RETARGET", n, "bones")

bpy.ops.mesh.primitive_plane_add(size=60)
g = bpy.context.object
gm = bpy.data.materials.new("ground")
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.18, 0.18, 1)
g.data.materials.append(gm)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
sc.collection.objects.link(sun)
w = bpy.data.worlds.new("w")
sc.world = w
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.28, 0.33, 1)

follow = bpy.data.objects.new("follow", None)
sc.collection.objects.link(follow)
cl = follow.constraints.new("COPY_LOCATION")
cl.target, cl.subtarget, cl.use_z = rig, "Hips", False
aim = bpy.data.objects.new("aim", None)
sc.collection.objects.link(aim)
aim.parent, aim.location = follow, (0, 0, 1.45 if CLOSE else 1.0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 50 if CLOSE else 40
sc.collection.objects.link(cam)
cam.parent, cam.location = follow, ((1.1, -1.6, 1.6) if CLOSE else (4.4, -3.4, 1.4))
tr = cam.constraints.new("TRACK_TO")
tr.target, tr.track_axis, tr.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
sc.camera = cam

sc.render.engine = "CYCLES"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = W, int(W * 1.2)
sc.view_settings.view_transform = "AgX"
# cloth must be simulated frame by frame from the start
for f in range(1, max(FRAMES) + 1):
    sc.frame_set(f)
for f in FRAMES:
    sc.frame_set(f)
    sc.render.filepath = "%s%03d.png" % (OUT, f)
    bpy.ops.render.render(write_still=True)
print("DONE")
