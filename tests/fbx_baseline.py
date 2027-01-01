"""Generate and compare ACT FBX regression baselines.

Run with Blender 4.5 LTS (or another explicitly chosen reference version):

    blender --background --factory-startup --python-exit-code 1 \
        --python tests/fbx_baseline.py -- \
        --output tests/baselines/fbx/2027.1

To generate a second copy and compare semantic re-import snapshots:

    blender --background --factory-startup --python-exit-code 1 \
        --python tests/fbx_baseline.py -- \
        --output /path/to/new-baseline \
        --compare tests/baselines/fbx/2027.1

FBX hashes and sizes are recorded for traceability, but comparisons deliberately
ignore them. Exporter metadata can change without changing the imported asset.
"""

import argparse
import difflib
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import traceback
from datetime import datetime, timezone

import bpy


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REFERENCE_VERSION = "2027.1"
ROUND_DIGITS = 6

BASE_SETTINGS = {
    "export_mode": "PARENT",
    "export_format": "FBX",
    "export_target_engine": "UNITY",
    "apply_rot": True,
    "apply_rot_rotated": True,
    "apply_scale": True,
    "apply_loc": True,
    "use_collection_instance_offset": False,
    "export_combine_meshes": False,
    "set_custom_fbx_name": False,
    "custom_fbx_name": "",
    "delete_mats_before_export": False,
    "triangulate_before_export": False,
    "custom_export_path": True,
    "export_custom_options": False,
    "export_loose_edges": False,
    "export_tangent_space": False,
    "export_smoothing": "OFF",
    "export_custom_props": True,
    "export_only_deform_bones": False,
    "export_add_leaf_bones": False,
    "export_vc_color_space": "LINEAR",
    "use_custom_export_scale": False,
    "custom_export_scale_value": 1.0,
    "use_custom_export_axes": False,
    "custom_export_forward_axis": "-Z",
    "custom_export_up_axis": "Y",
}

CASES = [
    ("all_unity_default", "static", {"export_mode": "ALL"}),
    ("all_unreal_default", "static", {"export_mode": "ALL", "export_target_engine": "UNREAL"}),
    ("all_unity_pre_rotated", "static", {
        "export_mode": "ALL",
        "export_target_engine": "UNITY_PRE_ROTATED",
    }),
    ("all_unity_combined_named", "static", {
        "export_mode": "ALL",
        "export_combine_meshes": True,
        "set_custom_fbx_name": True,
        "custom_fbx_name": "Combined Asset",
    }),
    ("individual_unity", "static", {"export_mode": "INDIVIDUAL"}),
    ("individual_unreal_no_transforms", "static", {
        "export_mode": "INDIVIDUAL",
        "export_target_engine": "UNREAL",
        "apply_rot": False,
        "apply_scale": False,
        "apply_loc": False,
    }),
    ("parent_hierarchy_unity", "hierarchy", {"export_mode": "PARENT"}),
    ("parent_hierarchy_unreal_keep_location", "hierarchy", {
        "export_mode": "PARENT",
        "export_target_engine": "UNREAL",
        "apply_loc": False,
    }),
    ("parent_hierarchy_combined", "hierarchy", {
        "export_mode": "PARENT",
        "export_combine_meshes": True,
    }),
    ("collection_separate", "collections", {"export_mode": "COLLECTION"}),
    ("collection_combined", "collections", {
        "export_mode": "COLLECTION",
        "export_combine_meshes": True,
    }),
    ("collection_instance_offset", "collections", {
        "export_mode": "COLLECTION",
        "use_collection_instance_offset": True,
    }),
    ("collection_combined_offset", "collections", {
        "export_mode": "COLLECTION",
        "export_combine_meshes": True,
        "use_collection_instance_offset": True,
    }),
    ("custom_scale_axes", "static", {
        "export_mode": "ALL",
        "export_custom_options": True,
        "use_custom_export_scale": True,
        "custom_export_scale_value": 2.0,
        "use_custom_export_axes": True,
        "custom_export_forward_axis": "X",
        "custom_export_up_axis": "Z",
    }),
    ("modifiers_triangulated", "modifiers", {
        "export_mode": "ALL",
        "triangulate_before_export": True,
    }),
    ("modifiers_delete_materials", "modifiers", {
        "export_mode": "ALL",
        "delete_mats_before_export": True,
    }),
    ("shape_keys", "shape_keys", {"export_mode": "ALL"}),
    ("character_single_action", "character", {"export_mode": "ALL"}),
    ("character_nla", "character_nla", {"export_mode": "ALL"}),
    ("character_unreal", "character", {
        "export_mode": "ALL",
        "export_target_engine": "UNREAL",
    }),
]


def clean(value):
    """Convert Blender/RNA values into deterministic JSON-compatible values."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float in snapshot: {value}")
        result = round(value, ROUND_DIGITS)
        return 0.0 if result == -0.0 else result
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in sorted(value.items())}
    if hasattr(value, "to_list"):
        return clean(value.to_list())
    if hasattr(value, "__iter__"):
        return [clean(item) for item in value]
    return str(value)


def matrix_values(matrix):
    return [[clean(value) for value in row] for row in matrix]


def vector_values(vector):
    return [clean(value) for value in vector]


def custom_properties(data):
    result = {}
    for key in sorted(data.keys()):
        try:
            result[key] = clean(data[key])
        except (TypeError, ValueError) as exc:
            result[key] = f"<unreadable: {exc}>"
    return result


def action_fcurves(action):
    """Support both legacy actions and Blender 4.4+ layered actions."""
    legacy = getattr(action, "fcurves", None)
    if legacy is not None:
        curves = list(legacy)
        if curves:
            return curves

    curves = []
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for channelbag in getattr(strip, "channelbags", []):
                curves.extend(channelbag.fcurves)
    return curves


def action_snapshot(action):
    curves = []
    for curve in action_fcurves(action):
        curves.append({
            "data_path": curve.data_path,
            "array_index": curve.array_index,
            "group": curve.group.name if curve.group else None,
            "mute": curve.mute,
            "keys": [{
                "co": vector_values(key.co),
                "handle_left": vector_values(key.handle_left),
                "handle_right": vector_values(key.handle_right),
                "interpolation": key.interpolation,
            } for key in curve.keyframe_points],
        })
    curves.sort(key=lambda curve: (
        curve["data_path"], curve["array_index"], curve["group"] or "",
        json.dumps(curve["keys"], sort_keys=True),
    ))

    slots = []
    for slot in getattr(action, "slots", []):
        slots.append({
            "identifier": slot.identifier,
            "target_id_type": getattr(slot, "target_id_type", None),
        })

    return {
        "name": action.name,
        "frame_range": vector_values(action.frame_range),
        "use_fake_user": action.use_fake_user,
        "slots": sorted(slots, key=lambda slot: slot["identifier"]),
        "fcurves": curves,
    }


def animation_snapshot(obj):
    data = obj.animation_data
    if data is None:
        return None

    action = data.action
    result = {
        "action": action.name if action else None,
        "action_slot": getattr(data.action_slot, "identifier", None)
        if getattr(data, "action_slot", None) else None,
        "nla_tracks": [],
    }
    for track in data.nla_tracks:
        strips = []
        for strip in track.strips:
            strips.append({
                "name": strip.name,
                "action": strip.action.name if strip.action else None,
                "frame_start": clean(strip.frame_start),
                "frame_end": clean(strip.frame_end),
                "action_frame_start": clean(strip.action_frame_start),
                "action_frame_end": clean(strip.action_frame_end),
                "scale": clean(strip.scale),
                "repeat": clean(strip.repeat),
                "blend_type": strip.blend_type,
                "extrapolation": strip.extrapolation,
                "mute": strip.mute,
            })
        result["nla_tracks"].append({
            "name": track.name,
            "mute": track.mute,
            "solo": track.is_solo,
            "strips": sorted(strips, key=lambda strip: (strip["name"], strip["frame_start"])),
        })
    result["nla_tracks"].sort(key=lambda track: track["name"])
    return result


def mesh_snapshot(obj):
    mesh = obj.data
    polygons = [{
        "vertices": list(polygon.vertices),
        "material_index": polygon.material_index,
        "use_smooth": polygon.use_smooth,
    } for polygon in mesh.polygons]

    uv_layers = []
    for layer in mesh.uv_layers:
        uv_layers.append({
            "name": layer.name,
            "active_render": layer.active_render,
            "loops": [vector_values(item.uv) for item in layer.data],
        })
    uv_layers.sort(key=lambda layer: layer["name"])

    custom_normals = None
    if getattr(mesh, "has_custom_normals", False) and hasattr(mesh, "corner_normals"):
        custom_normals = [vector_values(normal.vector) for normal in mesh.corner_normals]

    shape_keys = None
    if mesh.shape_keys:
        shape_keys = {
            "use_relative": mesh.shape_keys.use_relative,
            "keys": [{
                "name": key.name,
                "value": clean(key.value),
                "interpolation": key.interpolation,
                "relative_key": key.relative_key.name if key.relative_key else None,
                "coordinates": [vector_values(point.co) for point in key.data],
            } for key in mesh.shape_keys.key_blocks],
        }

    group_names = {group.index: group.name for group in obj.vertex_groups}
    weights = []
    for vertex in mesh.vertices:
        weights.append(sorted([{
            "group": group_names.get(group.group, str(group.group)),
            "weight": clean(group.weight),
        } for group in vertex.groups], key=lambda group: group["group"]))

    return {
        "data_name": mesh.name,
        "vertices": [vector_values(vertex.co) for vertex in mesh.vertices],
        "polygons": polygons,
        "loops": [loop.vertex_index for loop in mesh.loops],
        "materials": [material.name if material else None for material in mesh.materials],
        "uv_layers": uv_layers,
        "custom_normals": custom_normals,
        "vertex_weights": weights,
        "shape_keys": shape_keys,
        "custom_properties": custom_properties(mesh),
    }


def armature_snapshot(obj):
    bones = []
    for bone in obj.data.bones:
        bones.append({
            "name": bone.name,
            "parent": bone.parent.name if bone.parent else None,
            "head": vector_values(bone.head_local),
            "tail": vector_values(bone.tail_local),
            "matrix_local": matrix_values(bone.matrix_local),
            "use_deform": bone.use_deform,
        })
    bones.sort(key=lambda bone: bone["name"])

    pose_bones = []
    for bone in obj.pose.bones:
        pose_bones.append({
            "name": bone.name,
            "matrix": matrix_values(bone.matrix),
            "location": vector_values(bone.location),
            "rotation_euler": vector_values(bone.rotation_euler),
            "scale": vector_values(bone.scale),
        })
    pose_bones.sort(key=lambda bone: bone["name"])
    return {"bones": bones, "pose_bones": pose_bones}


def modifier_snapshot(obj):
    result = []
    for modifier in obj.modifiers:
        item = {
            "name": modifier.name,
            "type": modifier.type,
            "show_viewport": modifier.show_viewport,
            "show_render": modifier.show_render,
        }
        if modifier.type == "ARMATURE":
            item.update({
                "object": modifier.object.name if modifier.object else None,
                "use_deform_preserve_volume": modifier.use_deform_preserve_volume,
            })
        result.append(item)
    return result


def object_snapshot(obj):
    result = {
        "name": obj.name,
        "type": obj.type,
        "parent": obj.parent.name if obj.parent else None,
        "parent_type": obj.parent_type,
        "parent_bone": obj.parent_bone,
        "matrix_world": matrix_values(obj.matrix_world),
        "matrix_local": matrix_values(obj.matrix_local),
        "matrix_parent_inverse": matrix_values(obj.matrix_parent_inverse),
        "custom_properties": custom_properties(obj),
        "modifiers": modifier_snapshot(obj),
        "animation": animation_snapshot(obj),
    }
    if obj.type == "MESH":
        result["mesh"] = mesh_snapshot(obj)
    elif obj.type == "ARMATURE":
        result["armature"] = armature_snapshot(obj)
    return result


def scene_snapshot():
    bpy.context.view_layer.update()
    scene = bpy.context.scene
    return {
        "frame": scene.frame_current,
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "fps": scene.render.fps,
        "objects": [object_snapshot(obj) for obj in sorted(scene.objects, key=lambda obj: obj.name)],
        "actions": [action_snapshot(action) for action in sorted(bpy.data.actions, key=lambda action: action.name)],
    }


def make_material(name, color):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    return material


def make_mesh(name, collection, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1)):
    vertices = [
        (-0.5, -0.5, -0.5), (0.5, -0.5, -0.5),
        (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5),
        (-0.5, -0.5, 0.5), (0.5, -0.5, 0.5),
        (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    mesh = bpy.data.meshes.new(name + "_Geometry")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    face_uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for polygon in mesh.polygons:
        for index, loop_index in enumerate(polygon.loop_indices):
            uv_layer.data[loop_index].uv = face_uvs[index]

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    obj["asset_role"] = "baseline"
    obj["lod"] = 0
    obj["enabled"] = True
    mesh["geometry_note"] = "ACT FBX baseline"
    return obj


def select_objects(objects, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active or objects[0]
    bpy.context.view_layer.update()


def fixture_static():
    collection = bpy.context.scene.collection
    body = make_mesh(
        "Body", collection, location=(1.5, -2.0, 0.75),
        rotation=tuple(math.radians(value) for value in (10, 20, 30)),
        scale=(1.5, 0.75, 2.0),
    )
    detail = make_mesh(
        "Detail", collection, location=(-2.0, 1.0, 1.25),
        rotation=tuple(math.radians(value) for value in (-15, 5, 45)),
        scale=(0.5, 1.25, 0.75),
    )
    body.data.materials.append(make_material("BodyMaterial", (0.8, 0.15, 0.1)))
    body.data.materials.append(make_material("AccentMaterial", (0.05, 0.2, 0.8)))
    body.data.polygons[0].material_index = 1
    detail.data.materials.append(make_material("DetailMaterial", (0.1, 0.7, 0.25)))
    select_objects([body, detail], body)
    return [body, detail]


def fixture_hierarchy():
    collection = bpy.context.scene.collection
    root = bpy.data.objects.new("AssetRoot", None)
    pivot = bpy.data.objects.new("Pivot", None)
    collection.objects.link(root)
    collection.objects.link(pivot)
    root.empty_display_type = "PLAIN_AXES"
    pivot.empty_display_type = "PLAIN_AXES"
    root.location = (2.0, 3.0, 1.0)
    root.rotation_euler = tuple(math.radians(value) for value in (0, 0, 20))
    root["asset_role"] = "root"
    pivot.parent = root
    pivot.location = (0.5, -0.25, 1.0)
    pivot.rotation_euler = tuple(math.radians(value) for value in (10, 0, 0))

    body = make_mesh("Body", collection, location=(0.25, 0.5, 0.75),
                     rotation=(0.1, 0.2, 0.3), scale=(1.5, 0.75, 1.0))
    detail = make_mesh("Detail", collection, location=(-0.5, 0.25, 1.5),
                       rotation=(-0.1, 0.15, -0.2), scale=(0.5, 0.5, 1.25))
    body.parent = pivot
    detail.parent = body
    body.data.materials.append(make_material("HierarchyMaterial", (0.6, 0.3, 0.1)))
    detail.data.materials.append(make_material("HierarchyAccent", (0.2, 0.4, 0.8)))
    objects = [root, pivot, body, detail]
    select_objects(objects, root)
    return objects


def fixture_collections():
    col_a = bpy.data.collections.new("ColA")
    col_b = bpy.data.collections.new("ColB")
    bpy.context.scene.collection.children.link(col_a)
    bpy.context.scene.collection.children.link(col_b)
    col_a.instance_offset = (10, 0, 0)
    col_b.instance_offset = (0, 20, 0)
    obj_a = make_mesh("ObjA", col_a, (12, 2, 0), scale=(1.0, 2.0, 1.0))
    obj_a2 = make_mesh("ObjA2", col_a, (15, 2, 0), rotation=(0.1, 0.0, 0.2))
    obj_b = make_mesh("ObjB", col_b, (0, 25, 0), scale=(2.0, 1.0, 0.5))
    for obj in (obj_a, obj_a2, obj_b):
        obj.data.materials.append(make_material(obj.name + "Material", (0.4, 0.5, 0.6)))
    objects = [obj_a, obj_a2, obj_b]
    select_objects(objects, obj_a)
    return objects


def fixture_modifiers():
    objects = fixture_static()
    bevel = objects[0].modifiers.new("BaselineBevel", "BEVEL")
    bevel.width = 0.12
    bevel.segments = 2
    subdivision = objects[1].modifiers.new("BaselineSubdivision", "SUBSURF")
    subdivision.levels = 1
    subdivision.render_levels = 1
    return objects


def fixture_shape_keys():
    obj = make_mesh("MorphAsset", bpy.context.scene.collection)
    obj.data.materials.append(make_material("MorphMaterial", (0.7, 0.4, 0.2)))
    obj.shape_key_add(name="Basis")
    smile = obj.shape_key_add(name="Smile")
    smile.data[4].co.x -= 0.35
    smile.data[5].co.x += 0.35
    smile.data[6].co.z += 0.25
    smile.data[7].co.z += 0.25
    smile.value = 0.35
    select_objects([obj], obj)
    return [obj]


def activate_action(rig, action):
    rig.animation_data.action = action
    slots = getattr(action, "slots", [])
    if slots and hasattr(rig.animation_data, "action_slot"):
        object_slots = [slot for slot in slots if getattr(slot, "target_id_type", "OBJECT") == "OBJECT"]
        if object_slots:
            rig.animation_data.action_slot = object_slots[0]


def make_action(rig, name, axis, angle):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    activate_action(rig, action)
    bone = rig.pose.bones["Tip"]
    bone.rotation_mode = "XYZ"
    for frame, value in ((1, 0.0), (30, angle)):
        bone.rotation_euler = (0.0, 0.0, 0.0)
        bone.rotation_euler[axis] = value
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group="Tip")
    return action


def fixture_character(with_nla=False):
    collection = bpy.context.scene.collection
    armature = bpy.data.armatures.new("CharacterRig")
    rig = bpy.data.objects.new("CharacterRig", armature)
    collection.objects.link(rig)
    rig.show_in_front = True
    rig["asset_role"] = "character"
    select_objects([rig], rig)
    bpy.ops.object.mode_set(mode="EDIT")
    root = armature.edit_bones.new("Root")
    root.head = (0, 0, 0)
    root.tail = (0, 0, 1)
    tip = armature.edit_bones.new("Tip")
    tip.head = (0, 0, 1)
    tip.tail = (0, 0, 2)
    tip.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")

    mesh = bpy.data.meshes.new("Character_Geometry")
    vertices = []
    for z in (0.0, 1.0, 2.0):
        vertices.extend([
            (-0.4, -0.3, z), (0.4, -0.3, z),
            (0.4, 0.3, z), (-0.4, 0.3, z),
        ])
    faces = [(0, 3, 2, 1), (8, 9, 10, 11)]
    for ring in range(2):
        lower = ring * 4
        upper = lower + 4
        for side in range(4):
            next_side = (side + 1) % 4
            faces.append((lower + side, lower + next_side, upper + next_side, upper + side))
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    body = bpy.data.objects.new("Character", mesh)
    collection.objects.link(body)
    body.parent = rig
    body.data.materials.append(make_material("CharacterMaterial", (0.5, 0.25, 0.6)))
    root_group = body.vertex_groups.new(name="Root")
    tip_group = body.vertex_groups.new(name="Tip")
    for index in range(4):
        root_group.add([index], 1.0, "REPLACE")
        tip_group.add([index + 8], 1.0, "REPLACE")
        root_group.add([index + 4], 0.5, "REPLACE")
        tip_group.add([index + 4], 0.5, "REPLACE")
    modifier = body.modifiers.new("CharacterArmature", "ARMATURE")
    modifier.object = rig

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 30
    scene.render.fps = 24
    rig.animation_data_create()
    idle = make_action(rig, "Idle", 2, math.radians(35))
    if with_nla:
        wave = make_action(rig, "Wave", 1, math.radians(50))
        rig.animation_data.action = None
        track = rig.animation_data.nla_tracks.new()
        track.name = "WaveTrack"
        track.strips.new("Wave", 1, wave)
    activate_action(rig, idle)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    select_objects([rig, body], rig)
    return [rig, body]


FIXTURES = {
    "static": fixture_static,
    "hierarchy": fixture_hierarchy,
    "collections": fixture_collections,
    "modifiers": fixture_modifiers,
    "shape_keys": fixture_shape_keys,
    "character": fixture_character,
    "character_nla": lambda: fixture_character(with_nla=True),
}


def reset_scene(enable_addon=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if enable_addon:
        bpy.ops.preferences.addon_enable(module="act")


def apply_settings(settings, export_dir):
    act = bpy.context.scene.act
    for key, value in settings.items():
        if key == "export_path":
            continue
        setattr(act, key, value)
    act.custom_export_path = True
    act.export_path = str(export_dir)


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def import_snapshot(path):
    reset_scene()
    suffix = path.suffix.lower()
    if suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif suffix == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(path))
        else:
            bpy.ops.import_scene.obj(filepath=str(path))
    elif suffix in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        raise ValueError(f"Unsupported baseline import format: {path}")
    return scene_snapshot()


def case_settings(overrides):
    settings = dict(BASE_SETTINGS)
    settings.update(overrides)
    return settings


def run_case(case_id, fixture_name, overrides, output_root):
    case_dir = output_root / case_id
    case_dir.mkdir(parents=True)
    settings = case_settings(overrides)
    result = {
        "case_id": case_id,
        "scene": fixture_name,
        "settings": settings,
        "status": "ok",
        "files": [],
    }

    try:
        reset_scene(enable_addon=True)
        FIXTURES[fixture_name]()
        result["source_snapshot"] = scene_snapshot()
        apply_settings(settings, case_dir)
        operator_result = bpy.ops.object.act_export()
        if "FINISHED" not in operator_result:
            raise RuntimeError(f"ACT export returned {operator_result}")
    except Exception:
        result["status"] = "error"
        result["error"] = traceback.format_exc()
    else:
        extension = {"FBX": ".fbx", "OBJ": ".obj", "GLTF": ".glb"}[settings["export_format"]]
        exported_files = sorted(case_dir.glob("*" + extension), key=lambda path: path.name)
        if not exported_files:
            result["status"] = "error"
            result["error"] = f"Export finished without producing {extension} files"
        for path in exported_files:
            file_result = {
                "path": path.name,
                "sha256": file_hash(path),
                "size": path.stat().st_size,
                "status": "ok",
                "auxiliary_files": [],
            }
            if path.suffix.lower() == ".obj":
                material_path = path.with_suffix(".mtl")
                if material_path.is_file():
                    file_result["auxiliary_files"].append({
                        "path": material_path.name,
                        "sha256": file_hash(material_path),
                        "size": material_path.stat().st_size,
                        "text": material_path.read_text(encoding="utf-8"),
                    })
            try:
                file_result["snapshot"] = import_snapshot(path)
            except Exception:
                file_result["status"] = "error"
                file_result["error"] = traceback.format_exc()
                result["status"] = "error"
            result["files"].append(file_result)

    case_json = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    (case_dir / "case.json").write_text(case_json, encoding="utf-8")
    print(
        f"CASE {case_id}: {result['status']} "
        f"({len(result['files'])} {settings['export_format']})",
        flush=True,
    )
    return result


def git_value(*args):
    try:
        return subprocess.check_output(
            ["git", *args], cwd=str(ROOT), text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def source_metadata():
    export_files = [
        ROOT / "act" / "import_export" / "operators.py",
        ROOT / "act" / "import_export" / "pipeline.py",
        ROOT / "act" / "import_export" / "presets.py",
        ROOT / "act" / "import_export" / "steps.py",
        ROOT / "act" / "import_export" / "utils.py",
        ROOT / "act" / "common" / "props.py",
    ]
    return {
        "reference_version": REFERENCE_VERSION,
        "source_commit": git_value("rev-parse", "HEAD"),
        "source_branch": git_value("branch", "--show-current"),
        "export_source_sha256": {
            str(path.relative_to(ROOT)): file_hash(path) for path in export_files
        },
    }


def without_custom_properties(value):
    if isinstance(value, dict):
        return {
            key: without_custom_properties(item)
            for key, item in value.items() if key != "custom_properties"
        }
    if isinstance(value, list):
        return [without_custom_properties(item) for item in value]
    return value


def semantic_case(case):
    files = []
    for item in case["files"]:
        snapshot = item.get("snapshot")
        # ACT 2027.2 aligns the default with Blender and excludes custom props
        # unless Custom Export Options are enabled. Dedicated tests cover both
        # paths, so older baselines compare only the unaffected asset data.
        if not case["settings"].get("export_custom_options", False):
            snapshot = without_custom_properties(snapshot)
        files.append({
            "path": item["path"],
            "status": item["status"],
            "snapshot": snapshot,
            "auxiliary_files": [{
                "path": auxiliary["path"],
                "text": auxiliary.get("text"),
            } for auxiliary in item.get("auxiliary_files", [])],
        })
    return {
        "case_id": case["case_id"],
        "scene": case["scene"],
        "settings": case["settings"],
        "status": case["status"],
        "source_snapshot": case.get("source_snapshot"),
        "files": files,
    }


def load_cases(root):
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing baseline manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {
        item["case_id"]: json.loads((root / item["case_id"] / "case.json").read_text(encoding="utf-8"))
        for item in manifest["cases"]
    }


def compare_baselines(actual_root, reference_root):
    actual = load_cases(actual_root)
    reference = load_cases(reference_root)
    if set(actual) != set(reference):
        raise AssertionError(
            f"Case sets differ: actual={sorted(actual)}, reference={sorted(reference)}"
        )

    differences = []
    for case_id in sorted(actual):
        actual_json = json.dumps(semantic_case(actual[case_id]), indent=2, sort_keys=True)
        reference_json = json.dumps(semantic_case(reference[case_id]), indent=2, sort_keys=True)
        if actual_json != reference_json:
            diff = "\n".join(difflib.unified_diff(
                reference_json.splitlines(), actual_json.splitlines(),
                fromfile=f"reference/{case_id}", tofile=f"actual/{case_id}", n=3,
            ))
            differences.append(diff)
    if differences:
        report = "\n\n".join(differences)
        raise AssertionError("Semantic FBX differences found:\n" + report)
    print(f"COMPARE OK: {len(actual)} cases match {reference_root}", flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compare", type=Path, help="Existing baseline for semantic comparison")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly replace a non-empty output directory")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    output = args.output.expanduser().resolve()
    reference = args.compare.expanduser().resolve() if args.compare else None
    if output.exists() and any(output.iterdir()):
        if not args.overwrite:
            raise FileExistsError(f"Refusing to overwrite non-empty baseline: {output}")
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    started = datetime.now(timezone.utc)
    cases = [run_case(case_id, fixture, overrides, output) for case_id, fixture, overrides in CASES]
    manifest = {
        "format_version": 1,
        "reference_version": REFERENCE_VERSION,
        "created_utc": started.isoformat(),
        "blender": {
            "version": bpy.app.version_string,
            "build_hash": bpy.app.build_hash.decode("ascii") if isinstance(bpy.app.build_hash, bytes) else bpy.app.build_hash,
            "platform": platform.platform(),
        },
        "source": source_metadata(),
        "comparison": "case.json semantic snapshots; FBX sha256 and size are informational only",
        "case_count": len(cases),
        "file_count": sum(len(case["files"]) for case in cases),
        "status": "ok" if all(case["status"] == "ok" for case in cases) else "error",
        "cases": [{
            "case_id": case["case_id"],
            "path": case["case_id"] + "/case.json",
            "status": case["status"],
            "file_count": len(case["files"]),
        } for case in cases],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"BASELINE {manifest['status']}: {manifest['case_count']} cases, "
        f"{manifest['file_count']} FBX files at {output}",
        flush=True,
    )
    if reference:
        compare_baselines(output, reference)
    if manifest["status"] != "ok":
        raise RuntimeError("One or more baseline cases failed; inspect case.json tracebacks")


if __name__ == "__main__":
    main()
