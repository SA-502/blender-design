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
    vor.inputs["Scale"].default_value = 22
    vor.inputs["Randomness"].default_value = 1.0
    warp = nd.new("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 9
    warp.inputs["Detail"].default_value = 4
    lk.new(tc.outputs["Object"], warp.inputs["Vector"])
    wmix = nd.new("ShaderNodeMix")
    wmix.data_type = "VECTOR"
    wmix.inputs["Factor"].default_value = 0.35
    lk.new(tc.outputs["Object"], wmix.inputs[4])
    lk.new(warp.outputs["Color"], wmix.inputs[5])
    lk.new(wmix.outputs[1], vor.inputs["Vector"])
    vmask = nd.new("ShaderNodeTexNoise")  # veins only show in some areas
    vmask.inputs["Scale"].default_value = 3
    lk.new(tc.outputs["Object"], vmask.inputs["Vector"])
    vr = nd.new("ShaderNodeMapRange")
    vr.inputs["From Min"].default_value = 0.0
    vr.inputs["From Max"].default_value = 0.012
    vr.inputs["To Min"].default_value = 0.35
    vr.inputs["To Max"].default_value = 0.0
    lk.new(vor.outputs["Distance"], vr.inputs["Value"])
    mix = nd.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    vm = nd.new("ShaderNodeMath")
    vm.operation = "MULTIPLY"
    vmr = nd.new("ShaderNodeMapRange")
    vmr.inputs["From Min"].default_value = 0.45
    vmr.inputs["From Max"].default_value = 0.65
    lk.new(vmask.outputs["Fac"], vmr.inputs["Value"])
    lk.new(vr.outputs[0], vm.inputs[0])
    lk.new(vmr.outputs[0], vm.inputs[1])
    lk.new(vm.outputs[0], mix.inputs["Factor"])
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
    p.inputs["Base Color"].default_value = (0.78, 0.8, 0.72, 1)
    p.inputs["Roughness"].default_value = 0.03
    p.inputs["Coat Weight"].default_value = 1.0
    p.inputs["Subsurface Weight"].default_value = 0.4
    p.inputs["Emission Color"].default_value = (0.7, 0.9, 0.6, 1)
    p.inputs["Emission Strength"].default_value = 0.6
    return m


def apply_zombie_look(h, seed=0, cloth_color=None, simulate=True):
    rnd = random.Random(seed)
    body, rig = h["body"], h["rig"]
    body.data.materials.clear()
    body.data.materials.append(_skin(seed))
    if "tights" in h:
        make_clothes(h, rnd, seed, cloth_color, simulate=simulate)
    # dead eyeballs parented to the head bone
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


def cloth_uv(ob, layer="clothUV"):
    """Fresh UV layout for a garment (Smart UV Project): even texel size, no tiny islands."""
    me = ob.data
    uv = me.uv_layers.get(layer) or me.uv_layers.new(name=layer)
    me.uv_layers.active = uv
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.01, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = me.uv_layers[layer]  # the edit-mode round trip invalidates the old reference
    # remember how many metres one UV unit covers, so the plaid keeps its real size
    area3d = sum(p.area for p in me.polygons)
    area_uv = 0.0
    for poly in me.polygons:
        pts = [uv.data[i].uv for i in poly.loop_indices]
        a = 0.0
        for k in range(len(pts)):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % len(pts)]
            a += x1 * y2 - x2 * y1
        area_uv += abs(a) / 2
    ob["uv_metres"] = (area3d / max(area_uv, 1e-9)) ** 0.5


def _split_tights(h, z_cut_low, z_cut_high, name, keep):
    """Copy the tights helper and keep only faces whose centre passes `keep(centre)`."""
    import bmesh
    src = h["tights"]
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = name
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    kill = [f for f in bm.faces if not keep(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def make_clothes(h, rnd, seed, cloth_color=None, simulate=True):
    """Loose torn shirt + trousers that move as cloth over the animated body."""
    body = h["body"]
    eye_z = h["eye_l"].z
    hip_z = eye_z * 0.56
    shirt = _split_tights(h, 0, 0, "shirt", lambda c: c.z > hip_z - 0.02 and c.z < eye_z - 0.12
                          and abs(c.x) < 0.62)
    pants = _split_tights(h, 0, 0, "trousers", lambda c: c.z < hip_z + 0.06 and c.z > 0.07)
    bpy.data.objects.remove(h["tights"])
    del h["tights"]
    shirt_col = cloth_color or rnd.choice([(0.35, 0.08, 0.06), (0.22, 0.2, 0.16), (0.12, 0.16, 0.2)])
    pants_col = rnd.choice([(0.08, 0.1, 0.16), (0.14, 0.12, 0.09), (0.1, 0.1, 0.1)])
    col = bpy.context.scene.collection
    coll = body.modifiers.new("collide", "COLLISION")
    body.collision.thickness_outer = 0.004
    body.collision.cloth_friction = 8
    base = body.name
    shirt.name, pants.name = base + "_shirt", base + "_trousers"
    for ob, c, top in ((shirt, shirt_col, True), (pants, pants_col, False)):
        ob.data.materials.clear()
        ob.data.materials.append(_cloth(seed + (0 if top else 50), c))
        cloth_uv(ob)
        # pin band: collar/shoulders for the shirt, waistband for the trousers
        vg = ob.vertex_groups.new(name="pin")
        zs = [v.co.z for v in ob.data.vertices]
        zmax, zmin = max(zs), min(zs)
        xs = max(abs(v.co.x) for v in ob.data.vertices)
        for v in ob.data.vertices:
            # mostly held by the body (follows the arms), looser toward the hem and cuffs
            hem = max(0.0, min(1.0, (v.co.z - zmin) / (0.14 if top else 0.18)))
            w = 0.25 + 0.65 * hem
            if top:
                w = 1.0 if v.co.z > zmax - 0.06 else w
                cuff = max(0.0, min(1.0, (xs - abs(v.co.x)) / 0.1))
                w = min(w, 0.3 + 0.6 * cuff)
            else:
                w = 1.0 if v.co.z > zmax - 0.05 else w
            vg.add([v.index], w, "REPLACE")
        # loosen: push out along normals, more for the shirt
        disp = ob.modifiers.new("loose", "DISPLACE")
        disp.direction = "NORMAL"
        disp.mid_level = 0.0
        disp.strength = 0.018 if top else 0.012
        bpy.ops.object.select_all(action="DESELECT")
        if simulate:
            cl = ob.modifiers.new("cloth", "CLOTH")
            st = cl.settings
            st.quality = 6
            st.mass = 0.25
            st.tension_stiffness = st.compression_stiffness = 12
            st.bending_stiffness = 0.3
            st.air_damping = 1.0
            st.vertex_group_mass = "pin"
            st.pin_stiffness = 2.5
            cl.collision_settings.use_self_collision = False
            cl.collision_settings.distance_min = 0.004
            cl.point_cache.frame_start = 1
            cl.point_cache.frame_end = 1000
        sol = ob.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.003
        sol.offset = 1.0
        sub = ob.modifiers.new("smooth", "SUBSURF")
        sub.levels, sub.render_levels = 0, 1
        h["shirt" if top else "trousers"] = ob
    return h


def scalp_hair(h, seed=0, color=(0.05, 0.045, 0.04)):
    """Thin, patchy, greasy hair on the back and top of the head (particle hair)."""
    body = h["body"]
    eye = h["eye_l"]
    rnd = random.Random(seed)
    vg = body.vertex_groups.new(name="scalp")
    import mathutils
    for v in body.data.vertices:
        c = v.co
        top = c.z > eye.z + 0.035
        back = c.z > eye.z - 0.07 and c.y > eye.y + 0.07
        if (top or back) and abs(c.x) < 0.11:
            n = mathutils.noise.noise(c * 18 + mathutils.Vector((seed, 0, 0)))
            w = max(0.0, min(1.0, (n + 0.15) * 2.0))  # bald patches
            if w > 0:
                vg.add([v.index], w, "REPLACE")
    # build the settings first, then attach them, so the hair is grown with the final values
    st = bpy.data.particles.new("scalp_hair_%d" % seed)
    st.type = "HAIR"
    st.count = 6000
    st.hair_length = 0.09
    st.use_advanced_hair = True
    st.child_type = "INTERPOLATED"
    st.child_percent = 6
    st.rendered_child_count = 6
    st.clump_factor = 0.6
    st.roughness_1 = 0.02
    st.roughness_endpoint = 0.03
    st.root_radius = 0.6
    st.tip_radius = 0.1
    st.radius_scale = 0.012
    st.factor_random = 0.004  # random velocity: adds length, keep tiny
    st.effector_weights.gravity = 1.0
    st.hair_length = 0.09  # set last: other settings rescale it
    st.hair_step = 5
    ps = body.modifiers.new("hair", "PARTICLE_SYSTEM").particle_system
    old = ps.settings
    ps.settings = st
    if old and old.users == 0:
        bpy.data.particles.remove(old)
    ps.vertex_group_density = "scalp"
    m = bpy.data.materials.new("hair_%d" % seed)
    nd = m.node_tree.nodes
    nd.remove(nd["Principled BSDF"])
    hb = nd.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "COLOR"
    hb.inputs["Color"].default_value = (*color, 1)
    hb.inputs["Roughness"].default_value = 0.35
    m.node_tree.links.new(hb.outputs[0], nd["Material Output"].inputs["Surface"])
    body.data.materials.append(m)
    st.material = len(body.data.materials)
    return ps


def scalp_hair_gn(h, seed=0, color=(0.05, 0.045, 0.04), density=90000, length=0.075):
    """Hair strands grown with Geometry Nodes after the armature, so they follow the head.
    Each strand leaves the scalp along the normal and falls with gravity, with a little noise."""
    body = h["body"]
    eye = h["eye_l"]
    import mathutils
    vg = body.vertex_groups.get("scalp") or body.vertex_groups.new(name="scalp")
    for v in body.data.vertices:
        c = v.co
        top = c.z > eye.z + 0.035
        back = c.z > eye.z - 0.07 and c.y > eye.y + 0.07
        if (top or back) and abs(c.x) < 0.11:
            n = mathutils.noise.noise(c * 18 + mathutils.Vector((seed, 0, 0)))
            w = max(0.0, min(1.0, (n + 0.15) * 2.0))  # bald patches
            if w > 0:
                vg.add([v.index], w, "REPLACE")

    ng = bpy.data.node_groups.new("hair_%d" % seed, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    attr = N.new("GeometryNodeInputNamedAttribute")
    attr.data_type = "FLOAT"
    attr.inputs["Name"].default_value = "scalp"
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.inputs["Density"].default_value = density
    dist.inputs["Seed"].default_value = seed
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    # Random mode has no density factor: select scalp faces where the weight is high enough
    cmp = N.new("FunctionNodeCompare")
    cmp.data_type = "FLOAT"
    cmp.operation = "GREATER_THAN"
    [x for x in cmp.inputs if x.name == "B" and x.type == "VALUE"][0].default_value = 0.3
    L.new([x for x in attr.outputs if x.name == "Attribute"][0], [x for x in cmp.inputs if x.name == "A" and x.type == "VALUE"][0])
    L.new(cmp.outputs[0], dist.inputs["Selection"])
    # direction: a bit of normal, mostly gravity (and slightly backwards)
    vm_n = N.new("ShaderNodeVectorMath"); vm_n.operation = "SCALE"
    vm_n.inputs["Scale"].default_value = 0.45
    L.new(dist.outputs["Normal"], vm_n.inputs[0])
    vm_d = N.new("ShaderNodeVectorMath"); vm_d.operation = "ADD"
    vm_d.inputs[1].default_value = (0.0, 0.25, -1.0)
    L.new(vm_n.outputs[0], vm_d.inputs[0])
    align = N.new("FunctionNodeAlignRotationToVector")
    align.axis = "Z"
    L.new(vm_d.outputs[0], align.inputs["Vector"])
    line = N.new("GeometryNodeCurvePrimitiveLine")
    line.inputs["Start"].default_value = (0, 0, 0)
    line.inputs["End"].default_value = (0, 0, 1)
    res = N.new("GeometryNodeResampleCurve")
    res.inputs["Count"].default_value = 7
    L.new(line.outputs[0], res.inputs["Curve"])
    rlen = N.new("FunctionNodeRandomValue"); rlen.data_type = "FLOAT"
    [x for x in rlen.inputs if x.name == "Min" and x.type == "VALUE"][0].default_value = length * 0.4
    [x for x in rlen.inputs if x.name == "Max" and x.type == "VALUE"][0].default_value = length
    iop = N.new("GeometryNodeInstanceOnPoints")
    L.new(dist.outputs["Points"], iop.inputs["Points"])
    L.new(res.outputs[0], iop.inputs["Instance"])
    L.new(align.outputs[0], iop.inputs["Rotation"])
    L.new([x for x in rlen.outputs if x.type == "VALUE"][0], iop.inputs["Scale"])
    real = N.new("GeometryNodeRealizeInstances")
    L.new(iop.outputs[0], real.inputs[0])
    # waviness that grows toward the tips
    pos = N.new("GeometryNodeInputPosition")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60
    L.new(pos.outputs[0], nz.inputs["Vector"])
    cen = N.new("ShaderNodeVectorMath"); cen.operation = "SUBTRACT"
    cen.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(nz.outputs["Color"], cen.inputs[0])
    par = N.new("GeometryNodeSplineParameter")
    amt = N.new("ShaderNodeMath"); amt.operation = "MULTIPLY"
    amt.inputs[1].default_value = 0.012
    L.new(par.outputs["Factor"], amt.inputs[0])
    off = N.new("ShaderNodeVectorMath"); off.operation = "SCALE"
    L.new(cen.outputs[0], off.inputs[0])
    L.new(amt.outputs[0], off.inputs["Scale"])
    setp = N.new("GeometryNodeSetPosition")
    L.new(real.outputs[0], setp.inputs["Geometry"])
    L.new(off.outputs[0], setp.inputs["Offset"])
    rad = N.new("GeometryNodeSetCurveRadius")
    rad.inputs["Radius"].default_value = 0.00025
    L.new(setp.outputs[0], rad.inputs["Curve"])
    m = bpy.data.materials.new("hair_%d" % seed)
    nd = m.node_tree.nodes
    nd.remove(nd["Principled BSDF"])
    hb = nd.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "COLOR"
    hb.inputs["Color"].default_value = (*color, 1)
    hb.inputs["Roughness"].default_value = 0.35
    m.node_tree.links.new(hb.outputs[0], nd["Material Output"].inputs["Surface"])
    sm = N.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = m
    L.new(rad.outputs[0], sm.inputs["Geometry"])
    join = N.new("GeometryNodeJoinGeometry")
    L.new(gi.outputs[0], join.inputs[0])
    L.new(sm.outputs[0], join.inputs[0])
    L.new(join.outputs[0], go.inputs[0])
    mod = body.modifiers.new("hair", "NODES")
    mod.node_group = ng
    # keep the hair after the armature (and before subdivision, so the mesh stays light)
    while body.modifiers.find("hair") > body.modifiers.find("rig") + 1:
        bpy.ops.object.modifier_move_up({"object": body}, modifier="hair") if False else None
        break
    return mod


# ---------------------------------------------------------------- v3: image textures (Gemini set)
import os as _os
TEX = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "textures", "realistic")


def add_rest_attr(ob):
    """Store undeformed positions so textures stay glued to the skin while it moves."""
    if "rest" in ob.data.attributes:
        return
    a = ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    for i, v in enumerate(ob.data.vertices):
        a.data[i].vector = v.co


def _img(nd, name, colorspace="sRGB"):
    img = bpy.data.images.load(_os.path.join(TEX, name), check_existing=True)
    img.colorspace_settings.name = colorspace
    t = nd.new("ShaderNodeTexImage")
    t.image = img
    return t


def _box_tex(nd, lk, name, tile, colorspace="sRGB"):
    """Image on the stored rest positions, projected from 3 sides (no UV seams)."""
    at = nd.new("ShaderNodeAttribute")
    at.attribute_name = "rest"
    mp = nd.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile, 1 / tile, 1 / tile)
    lk.new(at.outputs["Vector"], mp.inputs["Vector"])
    t = _img(nd, name, colorspace)
    t.projection = "BOX"
    t.projection_blend = 0.25
    lk.new(mp.outputs[0], t.inputs["Vector"])
    return t


def face_projection(h):
    """UV layer 'faceUV' that projects the front face photo onto the head (rest pose),
    plus a point attribute 'facemask' saying where the face photo should show."""
    body = h["body"]
    me = body.data
    el, er = h["eye_l"], h["eye_r"]
    cx = (el.x + er.x) / 2
    ez = (el.z + er.z) / 2
    ey = (el.y + er.y) / 2
    W = abs(el.x - er.x) * 1024 / 240.0          # image width in metres (eyes are 240 px apart)
    uv = me.uv_layers.get("faceUV") or me.uv_layers.new(name="faceUV")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x - cx) / W + 0.5, (co.z - ez) / W + 0.56)
    me.uv_layers.active_index = 0
    mask = me.attributes.new("facemask", "FLOAT", "POINT")
    for v in me.vertices:
        c, n = v.co, v.normal
        front = max(0.0, min(1.0, (-n.y - 0.15) / 0.35))           # faces the camera side
        dz = c.z - ez
        vert = max(0.0, min(1.0, (dz + 0.15) / 0.04)) * max(0.0, min(1.0, (0.13 - dz) / 0.05))
        side = max(0.0, min(1.0, (0.085 - abs(c.x - cx)) / 0.03))
        depth = 1.0 if c.y < ey + 0.06 else 0.0
        mask.data[v.index].value = front * vert * side * depth


def skin_v3(h, seed=0):
    m = bpy.data.materials.new("zombie_skin_v3_%d" % seed)
    nd, lk = m.node_tree.nodes, m.node_tree.links
    p = nd["Principled BSDF"]
    skin = _box_tex(nd, lk, "zombie_skin.jpg", 0.22)
    # face photo through the projected UVs
    uvn = nd.new("ShaderNodeUVMap")
    uvn.uv_map = "faceUV"
    face = _img(nd, "zombie_face_front.jpg")
    face.extension = "EXTEND"
    lk.new(uvn.outputs["UV"], face.inputs["Vector"])
    fm = nd.new("ShaderNodeAttribute")
    fm.attribute_name = "facemask"
    mix = nd.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    lk.new(fm.outputs["Fac"], mix.inputs["Factor"])
    lk.new(skin.outputs["Color"], mix.inputs[6])
    lk.new(face.outputs["Color"], mix.inputs[7])
    # slight per-zombie tint variation
    hsv = nd.new("ShaderNodeHueSaturation")
    rnd = random.Random(seed)
    hsv.inputs["Hue"].default_value = 0.5 + rnd.uniform(-0.03, 0.03)
    hsv.inputs["Value"].default_value = rnd.uniform(0.8, 1.0)
    lk.new(mix.outputs[2], hsv.inputs["Color"])
    lk.new(hsv.outputs["Color"], p.inputs["Base Color"])
    # height from the picture's brightness -> wrinkles, veins and scabs
    bw = nd.new("ShaderNodeRGBToBW")
    lk.new(mix.outputs[2], bw.inputs["Color"])
    bp = nd.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.45
    bp.inputs["Distance"].default_value = 0.0015
    lk.new(bw.outputs["Val"], bp.inputs["Height"])
    lk.new(bp.outputs["Normal"], p.inputs["Normal"])
    rr = nd.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.75
    rr.inputs["To Max"].default_value = 0.35   # dark wet wounds are shinier
    lk.new(bw.outputs["Val"], rr.inputs["Value"])
    lk.new(rr.outputs[0], p.inputs["Roughness"])
    p.inputs["Subsurface Weight"].default_value = 0.2
    p.inputs["Subsurface Radius"].default_value = (0.5, 0.2, 0.15)
    p.inputs["Subsurface Scale"].default_value = 0.006
    return m


def cloth_v3(name, image, tile, seed, uv_metres=None):
    m = bpy.data.materials.new(name)
    nd, lk = m.node_tree.nodes, m.node_tree.links
    p = nd["Principled BSDF"]
    if uv_metres:
        # garment UV (cloth_uv): one tile every `tile` metres, no projection seams
        uvn = nd.new("ShaderNodeUVMap")
        uvn.uv_map = "clothUV"
        mp = nd.new("ShaderNodeMapping")
        k = uv_metres / tile
        mp.inputs["Scale"].default_value = (k, k, k)
        lk.new(uvn.outputs["UV"], mp.inputs["Vector"])
        t = _img(nd, image)
        lk.new(mp.outputs[0], t.inputs["Vector"])
    else:
        t = _box_tex(nd, lk, image, tile)
        t.projection_blend = 0.08  # sharper switch between sides: less smeared plaid
    # per-zombie colour: same fabric, different dye (red/green/blue/grey plaid, faded denim...)
    rnd = random.Random(seed)
    hsv = nd.new("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = rnd.choice([0.5, 0.5, 0.33, 0.62, 0.8, 0.45])
    hsv.inputs["Saturation"].default_value = rnd.uniform(0.35, 1.0)
    hsv.inputs["Value"].default_value = rnd.uniform(0.55, 1.0)
    lk.new(t.outputs["Color"], hsv.inputs["Color"])
    lk.new(hsv.outputs["Color"], p.inputs["Base Color"])
    bw = nd.new("ShaderNodeRGBToBW")
    lk.new(t.outputs["Color"], bw.inputs["Color"])
    bp = nd.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.5
    bp.inputs["Distance"].default_value = 0.001
    lk.new(bw.outputs["Val"], bp.inputs["Height"])
    lk.new(bp.outputs["Normal"], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = 0.92
    p.inputs["Sheen Weight"].default_value = 0.5
    # ragged holes
    at = nd.new("ShaderNodeAttribute")
    at.attribute_name = "rest"
    tear = nd.new("ShaderNodeTexNoise")
    tear.noise_dimensions = "4D"
    tear.inputs["W"].default_value = seed * 7.7
    tear.inputs["Scale"].default_value = 7
    tear.inputs["Detail"].default_value = 15
    tear.inputs["Roughness"].default_value = 0.75
    lk.new(at.outputs["Vector"], tear.inputs["Vector"])
    cut = nd.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.36
    lk.new(tear.outputs["Fac"], cut.inputs[0])
    lk.new(cut.outputs[0], p.inputs["Alpha"])
    return m


def apply_zombie_look_v3(h, seed=0, simulate=True, hair=True):
    """Gemini textures: photo skin + projected face, flannel shirt, denim trousers, hair."""
    rnd = random.Random(seed)
    body = h["body"]
    add_rest_attr(body)
    face_projection(h)
    body.data.materials.clear()
    body.data.materials.append(skin_v3(h, seed))
    if "tights" in h:
        add_rest_attr(h["tights"])
        make_clothes(h, rnd, seed, simulate=simulate)
        h["shirt"].data.materials.clear()
        h["shirt"].data.materials.append(cloth_v3("flannel_%d" % seed, "flannel.jpg", 0.32, seed, h["shirt"]["uv_metres"]))
        h["trousers"].data.materials.clear()
        h["trousers"].data.materials.append(cloth_v3("denim_%d" % seed, "denim.jpg", 0.3, seed + 50, h["trousers"]["uv_metres"]))
    for key in ("eye_l", "eye_r"):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0125, location=h[key], segments=16, ring_count=10)
        e = bpy.context.object
        e.data.materials.append(_eye_mat())
        mw = e.matrix_world.copy()
        e.parent, e.parent_type, e.parent_bone = rig_of(h), "BONE", "Head"
        bpy.context.view_layer.update()
        e.matrix_world = mw
    if hair:
        scalp_hair_gn(h, seed=seed)
    sub = body.modifiers.new("smooth", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1


def rig_of(h):
    return h["rig"]
