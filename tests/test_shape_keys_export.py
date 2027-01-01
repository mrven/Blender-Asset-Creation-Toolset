"""Regression tests for preserving shape keys during ACT export (issue #52).

Run with Blender, for example:
	blender --background --factory-startup --python-exit-code 1 \
		--python tests/test_shape_keys_export.py

The exporter is replaced with a capture stub to inspect the temporary meshes
at the exact moment ACT calls the exporter. The scene is restored afterwards.
"""

import importlib
import os
import shutil
import sys
import tempfile

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

OUT = tempfile.mkdtemp(prefix="act_shape_keys_test_")
CAPTURE = {}
FAILURES = []
PASSED = 0
TOTAL = 0


def fake_export(path, name, **_):
	CAPTURE[name] = [{
		"name": obj.name,
		"keys": [key.name for key in obj.data.shape_keys.key_blocks] if obj.data.shape_keys else [],
		"modifiers": [modifier.type for modifier in obj.modifiers],
		"data": obj.data.as_pointer(),
		"users": obj.data.users,
	} for obj in bpy.context.selected_objects if obj.type == "MESH"]
	return {"FINISHED"}


def check(case, condition, detail=""):
	global PASSED, TOTAL
	TOTAL += 1
	if condition:
		PASSED += 1
		print(f"PASS {case}", flush=True)
	else:
		FAILURES.append(f"{case}: {detail}")
		print(f"FAIL {case}: {detail}", flush=True)


def reset_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)
	bpy.ops.preferences.addon_enable(module="act")
	utils = importlib.import_module("act.import_export.utils")
	utils.export_model = fake_export
	CAPTURE.clear()


def make_mesh(name, collection, mesh=None):
	if mesh is None:
		mesh = bpy.data.meshes.new(name + "_data")
		mesh.from_pydata(
			[(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)],
			[],
			[(0, 1, 2, 3)],
		)
	obj = bpy.data.objects.new(name, mesh)
	collection.objects.link(obj)
	return obj


def add_shape_keys(obj):
	obj.shape_key_add(name="Basis")
	key = obj.shape_key_add(name="Smile")
	key.data[0].co.x += 0.5


def run_export():
	act = bpy.context.scene.act
	act.export_mode = "COLLECTION"
	act.export_format = "FBX"
	act.export_target_engine = "UNITY"
	act.export_combine_meshes = False
	act.triangulate_before_export = True
	act.apply_rot = False
	act.apply_scale = False
	act.custom_export_path = True
	act.export_path = OUT
	return bpy.ops.object.act_export()


def select_only(objects):
	bpy.ops.object.select_all(action="DESELECT")
	for obj in objects:
		obj.select_set(True)
	bpy.context.view_layer.objects.active = objects[0]


def case_single_user():
	try:
		reset_scene()
		collection = bpy.data.collections.new("Single")
		bpy.context.scene.collection.children.link(collection)
		obj = make_mesh("Character", collection)
		add_shape_keys(obj)
		select_only([obj])
		result = run_export()
		exported = CAPTURE["Single"][0]
		check("single-user shape keys reach exporter", exported["keys"] == ["Basis", "Smile"], repr(exported))
		check("shape-key modifiers are left for exporter", "TRIANGULATE" in exported["modifiers"], repr(exported))
		check("export finishes with shape keys", result == {"FINISHED"}, repr(result))
	except Exception as err:
		check("single-user shape keys export", False, f"{type(err).__name__}: {err}")


def case_shared_mesh():
	try:
		reset_scene()
		collection = bpy.data.collections.new("Shared")
		bpy.context.scene.collection.children.link(collection)
		first = make_mesh("Character_A", collection)
		second = make_mesh("Character_B", collection, first.data)
		add_shape_keys(first)
		select_only([first, second])
		result = run_export()
		exported = CAPTURE["Shared"]
		check("shared shape keys reach exporter",
			  len(exported) == 2 and all(obj["keys"] == ["Basis", "Smile"] for obj in exported), repr(exported))
		check("shared mesh stays shared for exporter",
			  len(exported) == 2 and exported[0]["data"] == exported[1]["data"], repr(exported))
		check("shared shape-key modifiers are left for exporter",
			  len(exported) == 2 and all("TRIANGULATE" in obj["modifiers"] for obj in exported), repr(exported))
		check("shared shape keys export finishes", result == {"FINISHED"}, repr(result))
		# Undo can replace RNA wrappers, so fetch the restored objects by name.
		first = bpy.data.objects["Character_A"]
		second = bpy.data.objects["Character_B"]
		check("original shared mesh and keys are restored",
			  first.data == second.data and first.data.shape_keys is not None
			  and [key.name for key in first.data.shape_keys.key_blocks] == ["Basis", "Smile"])
	except Exception as err:
		check("shared shape keys export", False, f"{type(err).__name__}: {err}")


try:
	case_single_user()
	case_shared_mesh()
finally:
	shutil.rmtree(OUT, ignore_errors=True)

print(f"RESULT: {PASSED}/{TOTAL} checks passed in Blender {bpy.app.version_string}", flush=True)
if FAILURES:
	raise AssertionError("Failed checks:\n" + "\n".join(FAILURES))
