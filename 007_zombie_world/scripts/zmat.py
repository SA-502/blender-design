"""Zombie look for a MakeHuman body: rotting skin, glowing eyes, torn clothes (from the tights helper)."""
import random

import bpy


def _skin(seed):
    m = bpy.data.materials.new("zombie_skin_%d" % seed)
    nd, lk = m.node_tree.nodes, m.node_tree.links
    p = nd["Principled BSDF"]
    tc = nd.new("ShaderNodeTexCoord")
    # large blotches: pale grey-green with bruised purple and dried blood
    big = nd.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 6
    big.inputs["Detail"].default_value = 10
    big.noise_dimensions = "4D"
    big.inputs["W"].default_value = seed * 3.1
    lk.new(tc.outputs["Object"], big.inputs["Vector"])
    ramp = nd.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (0.17, 0.05, 0.05, 1)       # dried blood
    els[1].position, els[1].color = 0.7, (0.5, 0.52, 0.44, 1)        # pale dead skin
    e = els.new(0.45)
    e.color = (0.22, 0.2, 0.24, 1)                                   # bruise
    e = els.new(0.58)
    e.color = (0.34, 0.37, 0.27, 1)                                  # greenish decay
    lk.new(big.outputs["Fac"], ramp.inputs["Fac"])
    # fine veins via voronoi edges
    vor = nd.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 45
    lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    vr = nd.new("ShaderNodeMapRange")
    vr.inputs["From Min"].default_value = 0.0
    vr.inputs["From Max"].default_value = 0.04
    vr.inputs["To Min"].default_value = 0.55
    vr.inputs["To Max"].default_value = 0.0
    lk.new(vor.outputs["Distance"], vr.inputs["Value"])
    mix = nd.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    lk.new(vr.outputs[0], mix.inputs["Factor"])
    lk.new(ramp.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (0.25, 0.15, 0.25, 1)
    lk.new(mix.outputs[2], p.inputs["Base Color"])
    # wet/greasy patches
    rough = nd.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.3
    rough.inputs["To Max"].default_value = 0.75
    lk.new(big.outputs["Fac"], rough.inputs["Value"])
    lk.new(rough.outputs[0], p.inputs["Roughness"])
    p.inputs["Subsurface Weight"].default_value = 0.25
    p.inputs["Subsurface Radius"].default_value = (0.5, 0.2, 0.15)
    p.inputs["Subsurface Scale"].default_value = 0.008
    # skin pores + wrinkles
    fine = nd.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 220
    fine.inputs["Detail"].default_value = 6
    lk.new(tc.outputs["Object"], fine.inputs["Vector"])
    hmix = nd.new("ShaderNodeMath")
    hmix.operation = "ADD"
    lk.new(fine.outputs["Fac"], hmix.inputs[0])
    lk.new(vr.outputs[0], hmix.inputs[1])
    bp = nd.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.002
    lk.new(hmix.outputs[0], bp.inputs["Height"])
    lk.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def _cloth(seed, color):
    m = bpy.data.materials.new("torn_cloth_%d" % seed)
    nd, lk = m.node_tree.nodes, m.node_tree.links
    p = nd["Principled BSDF"]
    tc = nd.new("ShaderNodeTexCoord")
    weave = nd.new("ShaderNodeTexWave")
    weave.inputs["Scale"].default_value = 400
    lk.new(tc.outputs["UV"], weave.inputs["Vector"])
    dirt = nd.new("ShaderNodeTexNoise")
    dirt.inputs["Scale"].default_value = 8
    dirt.inputs["Detail"].default_value = 10
    dirt.noise_dimensions = "4D"
    dirt.inputs["W"].default_value = seed
    lk.new(tc.outputs["Object"], dirt.inputs["Vector"])
    dr = nd.new("ShaderNodeValToRGB")
    dr.color_ramp.elements[0].color = (0.04, 0.03, 0.02, 1)
    dr.color_ramp.elements[1].color = (*color, 1)
    lk.new(dirt.outputs["Fac"], dr.inputs["Fac"])
    lk.new(dr.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.95
    p.inputs["Sheen Weight"].default_value = 0.4
    # tears: holes where a second noise is low, ragged edges
    tear = nd.new("ShaderNodeTexNoise")
    tear.inputs["Scale"].default_value = 5
    tear.inputs["Detail"].default_value = 14
    tear.inputs["Roughness"].default_value = 0.75
    tear.noise_dimensions = "4D"
    tear.inputs["W"].default_value = seed * 7.7
    lk.new(tc.outputs["Object"], tear.inputs["Vector"])
    cut = nd.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.47
    lk.new(tear.outputs["Fac"], cut.inputs[0])
    lk.new(cut.outputs[0], p.inputs["Alpha"])
    bp = nd.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.2
    lk.new(weave.outputs["Fac"], bp.inputs["Height"])
    lk.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def _eye_mat():
    m = bpy.data.materials.get("zombie_eye")
    if m:
        return m
    m = bpy.data.materials.new("zombie_eye")
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.8, 0.85, 0.6, 1)
    p.inputs["Roughness"].default_value = 0.05
    p.inputs["Emission Color"].default_value = (0.55, 1.0, 0.3, 1)
    p.inputs["Emission Strength"].default_value = 6
    return m


def apply_zombie_look(h, seed=0, cloth_color=None):
    rnd = random.Random(seed)
    body, rig = h["body"], h["rig"]
    body.data.materials.clear()
    body.data.materials.append(_skin(seed))
    if "tights" in h:
        col = cloth_color or rnd.choice([(0.18, 0.16, 0.12), (0.1, 0.12, 0.16), (0.2, 0.08, 0.06),
                                         (0.15, 0.15, 0.15)])
        t = h["tights"]
        t.data.materials.clear()
        t.data.materials.append(_cloth(seed, col))
        sol = t.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.004
        sol.offset = 1.0
    # glowing eyeballs parented to the head bone
    for key in ("eye_l", "eye_r"):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0125, location=h[key], segments=16, ring_count=10)
        e = bpy.context.object
        e.data.materials.append(_eye_mat())
        mw = e.matrix_world.copy()
        e.parent, e.parent_type, e.parent_bone = rig, "BONE", "Head"
        bpy.context.view_layer.update()
        e.matrix_world = mw
    sub = body.modifiers.new("smooth", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
