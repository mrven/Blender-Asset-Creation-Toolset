"""Regression tests for safe bone suffix renaming (#56)."""

from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print("PASS " + message, flush=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="act")


def create_rig(name, bone_names, selected_names):
    armature = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, armature)
    bpy.context.scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name in bone_names:
        bone = armature.edit_bones.new(bone_name)
        bone.head = (0, 0, len(armature.edit_bones) - 1)
        bone.tail = (0, 0, len(armature.edit_bones))
        selected = bone_name in selected_names
        bone.select = selected
        bone.select_head = selected
        bone.select_tail = selected
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def enter_edit(rigs, selected_names):
    bpy.ops.object.select_all(action="DESELECT")
    for rig in rigs:
        rig.select_set(True)
    bpy.context.view_layer.objects.active = rigs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    for rig in rigs:
        for bone in rig.data.edit_bones:
            selected = bone.name in selected_names
            bone.select = selected
            bone.select_head = selected
            bone.select_tail = selected


reset_scene()
rig = create_rig("SimpleRig", ["Root", "FingerA", "FingerB"], {"FingerA", "FingerB"})
enter_edit([rig], {"FingerA", "FingerB"})
result = bpy.ops.object.act_rename_bones(Value=".L")
check("FINISHED" in result, "Suffix operator finishes in armature edit mode")
check(set(rig.data.edit_bones.keys()) == {"Root", "FingerA.L", "FingerB.L"},
      "Only selected bones receive the suffix")

bpy.ops.object.act_rename_bones(Value=".R")
check(set(rig.data.edit_bones.keys()) == {"Root", "FingerA.L.R", "FingerB.L.R"},
      "Repeated suffix renaming uses current bone names")

reset_scene()
rig = create_rig("CollisionRig", ["Thumb", "Thumb.L"], {"Thumb", "Thumb.L"})
enter_edit([rig], {"Thumb", "Thumb.L"})
bpy.ops.object.act_rename_bones(Value=".L")
check(set(rig.data.edit_bones.keys()) == {"Thumb.L.001", "Thumb.L.L"},
      "Name collisions keep Blender's deterministic suffix behavior")

reset_scene()
rig_a = create_rig("RigA", ["RootA"], {"RootA"})
rig_b = create_rig("RigB", ["RootB"], {"RootB"})
enter_edit([rig_a, rig_b], {"RootA", "RootB"})
bpy.ops.object.act_rename_bones(Value=".R")
check(set(rig_a.data.edit_bones.keys()) == {"RootA.R"},
      "Active rig is renamed in multi-object edit mode")
check(set(rig_b.data.edit_bones.keys()) == {"RootB.R"},
      "Other selected rig is renamed in multi-object edit mode")

print("RESULT: bone suffix renaming tests passed in " + bpy.app.version_string, flush=True)
