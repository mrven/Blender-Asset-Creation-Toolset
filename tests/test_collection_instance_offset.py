"""Headless regression tests for Collection Instance Offset export (PR #57).

Run with Blender, for example:
	blender --background --factory-startup --python-exit-code 1 \
		--python tests/test_collection_instance_offset.py

The real FBX/OBJ/glTF exporters are replaced with a capture stub, so these
tests check ACT's world-space offset logic itself and do not depend on
exporter axis conventions or file I/O. Works with both package layouts:
act_2025_2_1/ (PR branch) and act/ (2027.1+).
"""

import importlib
import math
import os
import shutil
import sys
import tempfile

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = "act" if os.path.isdir(os.path.join(ROOT, "act")) else "act_2025_2_1"
if ROOT not in sys.path:
	sys.path.insert(0, ROOT)

OUT = tempfile.mkdtemp(prefix="act_offset_test_")
CAPTURE = {}
EXPORT_RESULT = {"FINISHED"}
FAILURES = []
PASSED = 0
TOTAL = 0


def fake_export(path, name, **_):
	objects = []
	for obj in bpy.context.selected_objects:
		world_x = []
		if obj.type == "MESH":
			world_x = [(obj.matrix_world @ v.co).x for v in obj.data.vertices]
		objects.append({
			"name": obj.name,
			"loc": tuple(obj.matrix_world.translation),
			"world_x": world_x,
		})
	CAPTURE[name] = objects
	return EXPORT_RESULT.copy()


def enable_addon():
	bpy.ops.preferences.addon_enable(module=PACKAGE)
	utils = importlib.import_module(PACKAGE + ".import_export.utils")
	utils.export_model = fake_export


def reset_scene():
	bpy.ops.wm.read_factory_settings(use_empty=True)
	enable_addon()
	CAPTURE.clear()


def make_mesh(name, location, collection):
	mesh = bpy.data.meshes.new(name + "_data")
	mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1), (1, 2), (2, 0)], [(0, 1, 2)])
	obj = bpy.data.objects.new(name, mesh)
	collection.objects.link(obj)
	obj.location = location
	return obj


def run_export(fmt="FBX", target="UNITY", combine=False, use_offset=False, apply_rot=True):
	act = bpy.context.scene.act
	act.export_mode = "COLLECTION"
	act.export_format = fmt
	act.export_target_engine = target
	act.export_combine_meshes = combine
	act.use_collection_instance_offset = use_offset
	act.custom_export_path = True
	act.export_path = OUT
	act.apply_rot = apply_rot
	return bpy.ops.object.act_export()


def assert_vec(actual, expected, label, tol=1e-4):
	if len(actual) != 3 or any(not math.isclose(a, e, abs_tol=tol) for a, e in zip(actual, expected)):
		raise AssertionError(f"{label}: expected {tuple(expected)}, got {actual}")


def check(case, condition, detail=""):
	global PASSED, TOTAL
	TOTAL += 1
	if condition:
		PASSED += 1
		print(f"PASS {case}", flush=True)
	else:
		FAILURES.append(f"{case}: {detail}")
		print(f"FAIL {case}: {detail}", flush=True)


def case_positions(case, use_offset, expected, fmt="FBX", target="UNITY", combine=False, apply_rot=True):
	try:
		reset_scene()
		col = bpy.data.collections.new("ColA")
		bpy.context.scene.collection.children.link(col)
		col.instance_offset = (10.0, 0.0, 0.0)
		objs = [make_mesh(f"Obj_{i}", loc, col) for i, loc in enumerate([(12.0, 2.0, 0.0), (15.0, 2.0, 0.0)])]
		bpy.ops.object.select_all(action="DESELECT")
		for obj in objs:
			obj.select_set(True)
		bpy.context.view_layer.objects.active = objs[0]
		run_export(fmt=fmt, target=target, combine=combine, use_offset=use_offset, apply_rot=apply_rot)
		if combine:
			batch = CAPTURE["ColA"]
			check(case + " single joined mesh", len(batch) == 1, repr(batch))
			assert_vec(batch[0]["loc"], (0.0, 0.0, 0.0), case + " joined origin")
			xs = batch[0]["world_x"]
			expected_min = min(p[0] for p in expected.values())
			expected_max = max(p[0] for p in expected.values()) + 1.0
			check(case + " world vertex x range",
				  math.isclose(min(xs), expected_min, abs_tol=1e-4) and math.isclose(max(xs), expected_max, abs_tol=1e-4),
				  f"expected [{expected_min}, {expected_max}], got [{min(xs)}, {max(xs)}]")
		else:
			batch = {o["name"]: o["loc"] for o in CAPTURE["ColA"]}
			for (name, loc), (_, exp) in zip(sorted(batch.items()), sorted(expected.items())):
				assert_vec(loc, exp, f"{case} {name}")
			check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_hierarchy():
	case = "hierarchy offset keeps parent-child placement"
	try:
		reset_scene()
		col = bpy.data.collections.new("ColA")
		bpy.context.scene.collection.children.link(col)
		col.instance_offset = (10.0, 0.0, 0.0)
		root = make_mesh("Root", (12.0, 2.0, 0.0), col)
		child = make_mesh("Child", (15.0, 2.0, 0.0), col)
		bpy.context.view_layer.update()
		child.parent = root
		child.matrix_parent_inverse = root.matrix_world.inverted()
		bpy.ops.object.select_all(action="DESELECT")
		root.select_set(True)
		child.select_set(True)
		bpy.context.view_layer.objects.active = root
		run_export(use_offset=True)
		locs = {o["name"]: o["loc"] for o in CAPTURE["ColA"]}
		assert_vec(locs["Root"], (2.0, 2.0, 0.0), "root")
		assert_vec(locs["Child"], (5.0, 2.0, 0.0), "child")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_multiple_collections():
	case = "different offsets per collection"
	try:
		reset_scene()
		col_a = bpy.data.collections.new("ColA")
		col_b = bpy.data.collections.new("ColB")
		bpy.context.scene.collection.children.link(col_a)
		bpy.context.scene.collection.children.link(col_b)
		col_a.instance_offset = (10.0, 0.0, 0.0)
		col_b.instance_offset = (0.0, 20.0, 0.0)
		obj_a = make_mesh("ObjA", (12.0, 2.0, 0.0), col_a)
		obj_b = make_mesh("ObjB", (0.0, 25.0, 0.0), col_b)
		bpy.ops.object.select_all(action="DESELECT")
		obj_a.select_set(True)
		obj_b.select_set(True)
		bpy.context.view_layer.objects.active = obj_a
		run_export(use_offset=True)
		assert_vec(CAPTURE["ColA"][0]["loc"], (2.0, 2.0, 0.0), "ColA")
		assert_vec(CAPTURE["ColB"][0]["loc"], (0.0, 5.0, 0.0), "ColB")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_master_collection():
	case = "root Scene Collection does not break offset export"
	try:
		reset_scene()
		obj = make_mesh("RootObj", (12.0, 2.0, 0.0), bpy.context.scene.collection)
		bpy.ops.object.select_all(action="DESELECT")
		obj.select_set(True)
		bpy.context.view_layer.objects.active = obj
		run_export(use_offset=True)
		# Scene Collection has zero Instance Offset: positions stay unchanged.
		assert_vec(CAPTURE["Scene Collection"][0]["loc"], (12.0, 2.0, 0.0), "root object")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_zero_offset():
	case = "enabled option with zero offset keeps original positions"
	try:
		reset_scene()
		col = bpy.data.collections.new("ColA")
		bpy.context.scene.collection.children.link(col)
		obj = make_mesh("Obj", (12.0, 2.0, 0.0), col)
		bpy.ops.object.select_all(action="DESELECT")
		obj.select_set(True)
		bpy.context.view_layer.objects.active = obj
		run_export(use_offset=True)
		assert_vec(CAPTURE["ColA"][0]["loc"], (12.0, 2.0, 0.0), "object")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_scene_restored_after_success():
	case = "original scene is restored after offset export"
	try:
		reset_scene()
		col = bpy.data.collections.new("ColA")
		bpy.context.scene.collection.children.link(col)
		col.instance_offset = (10.0, 0.0, 0.0)
		obj = make_mesh("Obj", (12.0, 2.0, 0.0), col)
		bpy.ops.object.select_all(action="DESELECT")
		obj.select_set(True)
		bpy.context.view_layer.objects.active = obj
		run_export(use_offset=True)
		assert_vec(tuple(bpy.data.objects["Obj"].matrix_world.translation), (12.0, 2.0, 0.0), "restored object")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


def case_exporter_cancel():
	case = "cancelled exporter reports error and restores the scene"
	global EXPORT_RESULT
	EXPORT_RESULT = {"CANCELLED"}
	try:
		reset_scene()
		col = bpy.data.collections.new("ColA")
		bpy.context.scene.collection.children.link(col)
		col.instance_offset = (10.0, 0.0, 0.0)
		obj = make_mesh("Obj", (12.0, 2.0, 0.0), col)
		bpy.ops.object.select_all(action="DESELECT")
		obj.select_set(True)
		bpy.context.view_layer.objects.active = obj
		cancelled = False
		try:
			result = run_export(use_offset=True)
			cancelled = result == {"CANCELLED"}
		except RuntimeError:
			# Blender turns an ERROR report from a cancelled operator into RuntimeError.
			cancelled = True
		if not cancelled:
			raise AssertionError("export was not cancelled")
		assert_vec(tuple(bpy.data.objects["Obj"].matrix_world.translation), (12.0, 2.0, 0.0), "restored object")
		check(case, True)
	except Exception as err:
		check(case, False, f"{type(err).__name__}: {err}")


try:
	case_positions("offset disabled", False, {"Obj_0": (12.0, 2.0, 0.0), "Obj_1": (15.0, 2.0, 0.0)})
	case_positions("offset enabled", True, {"Obj_0": (2.0, 2.0, 0.0), "Obj_1": (5.0, 2.0, 0.0)})
	case_positions("combine offset disabled", False, {"min": (12.0,), "max": (15.0,)}, combine=True)
	case_positions("combine offset enabled", True, {"min": (2.0,), "max": (5.0,)}, combine=True)
	case_hierarchy()
	case_multiple_collections()
	case_master_collection()
	case_zero_offset()
	case_positions("gltf offset enabled", True, {"Obj_0": (2.0, 2.0, 0.0), "Obj_1": (5.0, 2.0, 0.0)}, fmt="GLTF")
	# apply_rot=False skips ACT's unrelated X-rotation preparation (its select_grouped
	# call fails in background Blender 5.2); OBJ axes are handled by the exporter itself.
	case_positions("obj offset enabled", True, {"Obj_0": (2.0, 2.0, 0.0), "Obj_1": (5.0, 2.0, 0.0)}, fmt="OBJ", apply_rot=False)
	case_scene_restored_after_success()
	case_exporter_cancel()
finally:
	shutil.rmtree(OUT, ignore_errors=True)

print(f"RESULT: {PASSED}/{TOTAL} checks passed in Blender {bpy.app.version_string}", flush=True)
if FAILURES:
	raise AssertionError("Failed checks:\n" + "\n".join(FAILURES))
