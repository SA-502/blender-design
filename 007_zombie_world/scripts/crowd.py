"""Zombie crowds: build a few full 'actors', then clone them cheaply with time offsets.

make_actor(name, clip, skip, seed, frames, hair, simulate) -> actor dict
    full MakeHuman zombie with Gemini look and a baked mocap action (root motion included).
clone_actor(actor, name, location, heading, time_offset, scale) -> rig of the clone
    the clone shares meshes, materials and the action; it gets its own rig object and an
    NLA strip shifted by `time_offset`, so every clone is at a different moment of the walk.
"""
import math
import os

import bpy
from mathutils import Vector

import mh_human
import retarget
import zmat

HERE = os.path.dirname(os.path.abspath(__file__))
MH = os.path.join(HERE, "..", "mh_data")
MOCAP = os.path.join(HERE, "..", "mocap")


def make_actor(name, clip, skip, seed, frames, hair=False, simulate=False):
    h = mh_human.load_human(MH, "cmu_mb", clothing=True, name=name)
    zmat.apply_zombie_look_v3(h, seed=seed, simulate=simulate, hair=hair)
    rig = h["rig"]
    retarget.retarget_bvh(rig, os.path.join(MOCAP, clip + ".bvh"), 1, frames, src_offset=skip)
    sc = bpy.context.scene
    sc.frame_set(1)
    p0 = rig.pose.bones["Hips"].head.copy()
    sc.frame_set(frames)
    p1 = rig.pose.bones["Hips"].head.copy()
    h["walk_dir"] = math.atan2(p1.y - p0.y, p1.x - p0.x) if (p1 - p0).length > 0.3 else None
    h["action"] = rig.animation_data.action
    h["frames"] = frames
    h["parts"] = [o for o in bpy.data.objects if o.parent == rig]
    return h


def face_actor(rig, walk_dir, location, toward):
    """Rotate a rig so its walk heads to `toward` (x, y), and put it at `location`."""
    want = math.atan2(toward[1] - location[1], toward[0] - location[0])
    turn = 0.0 if walk_dir is None else want - walk_dir
    rig.rotation_euler = (0, 0, turn)
    rig.location = (location[0], location[1], location[2] if len(location) > 2 else 0.25)


def clone_actor(actor, name, location, toward, time_offset=0, scale=1.0, far=False):
    """far=True: no subdivision and no hair (saves memory for the back of the horde)."""
    src_rig = actor["rig"]
    rig = src_rig.copy()
    rig.name = name + "_rig"
    rig.animation_data_clear()
    bpy.context.scene.collection.objects.link(rig)
    ad = rig.animation_data_create()
    track = ad.nla_tracks.new()
    strip = track.strips.new(actor["action"].name, 1 + time_offset, actor["action"])
    strip.extrapolation = "HOLD"
    for part in actor["parts"]:
        p = part.copy()  # shares mesh data and materials
        p.name = name + "_" + part.name.split("_", 1)[-1]
        bpy.context.scene.collection.objects.link(p)
        p.parent = rig
        for m in list(p.modifiers):
            if m.type == "ARMATURE":
                m.object = rig
            elif m.type in ("CLOTH", "COLLISION"):
                p.modifiers.remove(m)  # crowd clones: clothes ride the body (no simulation)
            elif far and m.type in ("SUBSURF", "NODES"):
                p.modifiers.remove(m)
    face_actor(rig, actor["walk_dir"], location, toward)
    rig.scale = (scale, scale, scale)
    return rig
