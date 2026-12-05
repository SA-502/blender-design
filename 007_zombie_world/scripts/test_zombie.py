import sys, math
sys.path.insert(0, "/home/claude/scripts")
import bpy
import zombie_rig as Z

STYLE = sys.argv[1] if len(sys.argv) > 1 else "realistic"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/home/claude/out/zt_"
FRAMES = [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "1,7,13,19,25,31").split(",")]
VIEW = sys.argv[4] if len(sys.argv) > 4 else "side"

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24


def zombie_mat(cartoon):
    m = bpy.data.materials.new("zbody")
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    p = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs["Vector"])
    # clothing band: trousers + shirt between knees and shoulders, torn by noise
    band = n.new("ShaderNodeMapRange")
    band.interpolation_type = "SMOOTHSTEP"
    band.inputs["From Min"].default_value = 0.42
    band.inputs["From Max"].default_value = 0.46
    l.new(sep.outputs["Z"], band.inputs["Value"])
    top = n.new("ShaderNodeMapRange")
    top.interpolation_type = "SMOOTHSTEP"
    top.inputs["From Min"].default_value = 1.47
    top.inputs["From Max"].default_value = 1.43
    l.new(sep.outputs["Z"], top.inputs["Value"])
    armmask = n.new("ShaderNodeMath"); armmask.operation = "ABSOLUTE"
    l.new(sep.outputs["X"], armmask.inputs[0])
    sleeve = n.new("ShaderNodeMapRange")
    sleeve.inputs["From Min"].default_value = 0.34
    sleeve.inputs["From Max"].default_value = 0.3
    l.new(armmask.outputs[0], sleeve.inputs["Value"])
    m1 = n.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    l.new(band.outputs[0], m1.inputs[0]); l.new(top.outputs[0], m1.inputs[1])
    m2 = n.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
    l.new(m1.outputs[0], m2.inputs[0]); l.new(sleeve.outputs[0], m2.inputs[1])
    tear = n.new("ShaderNodeTexNoise"); tear.inputs["Scale"].default_value = 9; tear.inputs["Detail"].default_value = 6
    l.new(tc.outputs["Object"], tear.inputs["Vector"])
    tr = n.new("ShaderNodeMapRange")
    tr.inputs["From Min"].default_value = 0.36 if not cartoon else 0.2
    tr.inputs["From Max"].default_value = 0.4 if not cartoon else 0.22
    l.new(tear.outputs["Fac"], tr.inputs["Value"])
    cloth_mask = n.new("ShaderNodeMath"); cloth_mask.operation = "MULTIPLY"
    l.new(m2.outputs[0], cloth_mask.inputs[0]); l.new(tr.outputs[0], cloth_mask.inputs[1])
    # skin: mottled, bruised
    sk = n.new("ShaderNodeTexNoise"); sk.inputs["Scale"].default_value = 18; sk.inputs["Detail"].default_value = 10
    l.new(tc.outputs["Object"], sk.inputs["Vector"])
    skr = n.new("ShaderNodeValToRGB")
    cl = n.new("ShaderNodeTexNoise"); cl.inputs["Scale"].default_value = 40; cl.inputs["Detail"].default_value = 8
    l.new(tc.outputs["Object"], cl.inputs["Vector"])
    clr = n.new("ShaderNodeValToRGB")
    if cartoon:
        skr.color_ramp.elements[0].color = (0.25, 0.7, 0.2, 1)
        skr.color_ramp.elements[1].color = (0.4, 0.85, 0.3, 1)
        clr.color_ramp.elements[0].color = (0.2, 0.25, 0.75, 1)
        clr.color_ramp.elements[1].color = (0.3, 0.35, 0.85, 1)
    else:
        skr.color_ramp.elements[0].color = (0.16, 0.17, 0.12, 1)
        skr.color_ramp.elements[1].color = (0.42, 0.42, 0.33, 1)
        e = skr.color_ramp.elements.new(0.25); e.color = (0.2, 0.05, 0.04, 1)  # bruises / blood
        clr.color_ramp.elements[0].color = (0.03, 0.03, 0.035, 1)
        clr.color_ramp.elements[1].color = (0.14, 0.11, 0.08, 1)
    l.new(sk.outputs["Fac"], skr.inputs["Fac"])
    l.new(cl.outputs["Fac"], clr.inputs["Fac"])
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"
    l.new(cloth_mask.outputs[0], mix.inputs["Factor"])
    l.new(skr.outputs["Color"], mix.inputs[6]); l.new(clr.outputs["Color"], mix.inputs[7])
    l.new(mix.outputs[2], p.inputs["Base Color"])
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.45 if not cartoon else 0.7
    rough.inputs["To Max"].default_value = 0.95
    l.new(cloth_mask.outputs[0], rough.inputs["Value"])
    l.new(rough.outputs[0], p.inputs["Roughness"])
    if not cartoon:
        p.inputs["Subsurface Weight"].default_value = 0.15
        p.inputs["Subsurface Radius"].default_value = (0.4, 0.15, 0.1)
        p.inputs["Subsurface Scale"].default_value = 0.02
        bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35
        l.new(cl.outputs["Fac"], bp.inputs["Height"]); l.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def eye_mat(cartoon):
    m = bpy.data.materials.new("zeye")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    if cartoon:
        p.inputs["Base Color"].default_value = (1, 1, 0.85, 1)
        p.inputs["Emission Color"].default_value = (1, 1, 0.6, 1)
        p.inputs["Emission Strength"].default_value = 1.5
    else:
        p.inputs["Base Color"].default_value = (0, 0, 0, 1)
        p.inputs["Emission Color"].default_value = (0.6, 1.0, 0.35, 1)
        p.inputs["Emission Strength"].default_value = 20
    return m


cart = STYLE == "cartoon"
mats = {"body": zombie_mat(cart), "eye": eye_mat(cart)}
rig, body, missing = Z.build_zombie("Z1", STYLE, seed=3, materials=mats)
print("UNWEIGHTED VERTS", missing, "verts", len(body.data.vertices))
Z.animate_walk(rig, 1, 72, (0, 0), 0.0, seed=3, speed=0.4, limp=0.6)

bpy.ops.mesh.primitive_plane_add(size=30)
g = bpy.context.object
gm = bpy.data.materials.new("g"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.25, 0.25, 1)
g.data.materials.append(gm)
key = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN"))
key.data.energy = 3.5
key.rotation_euler = (math.radians(55), 0, math.radians(-40))
sc.collection.objects.link(key)
w = bpy.data.worlds.new("w"); sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.28, 0.33, 1)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 80
sc.collection.objects.link(cam)
tgt = bpy.data.objects.new("t", None)
sc.collection.objects.link(tgt)
tgt.parent = rig
tgt.location = (0, 0, 1.0)
if VIEW == "side":
    cam.location = (5.5, -1.0, 1.2)
else:
    cam.location = (1.8, -4.8, 1.5)
c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
cam.parent = rig  # follow the walker
cam.matrix_parent_inverse = rig.matrix_world.inverted()
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.samples = 12
sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = 360
sc.view_settings.view_transform = "AgX"
for f in FRAMES:
    sc.frame_set(f)
    sc.render.filepath = f"{OUT}{VIEW}_{f:03d}.png"
    bpy.ops.render.render(write_still=True)
print("DONE")
