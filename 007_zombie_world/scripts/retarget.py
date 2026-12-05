"""Bake a BVH (CMU) motion onto a rig with the same bone names (MakeHuman cmu_mb rig).

retarget_bvh(rig, bvh_path, f0, f1, keep_root_xy=False) -> number of bones baked

Per bone, the rest-pose difference between source and target is cancelled in world space,
so differing bone rolls/orientations do not matter. Hips get root motion (scaled by leg length).
"""
import bpy
from mathutils import Vector


def _leg_length(obj):
    b = obj.data.bones
    return ((obj.matrix_world @ b["LeftUpLeg"].head_local) - (obj.matrix_world @ b["LeftFoot"].head_local)).length


def _depth(bone):
    d = 0
    while bone.parent:
        d, bone = d + 1, bone.parent
    return d


def retarget_bvh(rig, bvh_path, f0, f1, keep_root_xy=False):
    sc = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_anim.bvh(filepath=bvh_path, rotate_mode="NATIVE", axis_forward="-Z", axis_up="Y",
                            use_fps_scale=True, update_scene_fps=False, update_scene_duration=False)
    src = bpy.context.object
    k = _leg_length(rig) / _leg_length(src)
    src.scale = (k, k, k)
    bpy.context.view_layer.update()

    names = [b.name for b in rig.data.bones if b.name in src.data.bones]
    names.sort(key=lambda n: _depth(rig.data.bones[n]))

    def rest_rot(o, n):
        return (o.matrix_world @ o.data.bones[n].matrix_local).to_3x3().normalized()

    def rest_dir(o, n):
        b = o.data.bones[n]
        return ((o.matrix_world @ b.tail_local) - (o.matrix_world @ b.head_local)).normalized()

    # T-pose (BVH) vs A-pose (MakeHuman): first turn each target rest bone so it points the
    # same way as the source rest bone, then cancel the remaining roll difference.
    off = {}
    for n in names:
        align = rest_dir(rig, n).rotation_difference(rest_dir(src, n)).to_matrix()
        off[n] = rest_rot(src, n).inverted() @ (align @ rest_rot(rig, n))
    inv = rig.matrix_world.inverted()
    origin = None
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        for n in names:
            sp, tp = src.pose.bones[n], rig.pose.bones[n]
            want = (src.matrix_world @ sp.matrix).to_3x3().normalized() @ off[n]
            m = (inv.to_3x3() @ want).to_4x4()
            if n == "Hips":
                p = src.matrix_world @ sp.head
                if origin is None:
                    origin = Vector((p.x, p.y, 0))
                if not keep_root_xy:
                    p = p - origin
                m.translation = inv @ p
            else:
                m.translation = tp.matrix.translation
            tp.matrix = m
            bpy.context.view_layer.update()
        for n in names:
            tp = rig.pose.bones[n]
            tp.keyframe_insert("rotation_quaternion", frame=f)
            if n == "Hips":
                tp.keyframe_insert("location", frame=f)
    # quality check: angle between source and target bone directions on the last frame
    worst = 0.0
    for n in names:
        if src.data.bones[n].length < 1e-4:
            continue
        a = (src.matrix_world @ src.pose.bones[n].tail) - (src.matrix_world @ src.pose.bones[n].head)
        b = (rig.matrix_world @ rig.pose.bones[n].tail) - (rig.matrix_world @ rig.pose.bones[n].head)
        if a.length > 1e-5 and b.length > 1e-5:
            worst = max(worst, a.angle(b))
    print("RETARGET max bone direction error (deg): %.1f" % (worst * 57.2958))
    bpy.data.objects.remove(src)
    return len(names)
