"""Named export steps and their registry.

The implementations intentionally preserve the legacy ACT operation order.
Behavioral changes belong in separate issues after the pipeline migration.
"""

import math

import bpy

from ..common import utils as common_utils
from . import utils
from .pipeline import ExportPipeline, ExportStep
from .presets import default_preset


def export_named(context, prefilter_name):
	"""Sanitize a legacy export name and invoke the selected format exporter."""
	name = common_utils.prefilter_export_name(prefilter_name)
	if name != prefilter_name:
		context.incorrect_names.append(prefilter_name)
	return utils.export_model(context.request.path, name, settings=context.settings)


def select_children_recursive(obj, extend=True):
	"""Select descendants without select_grouped's context-dependent poll."""
	if not extend:
		bpy.ops.object.select_all(action="DESELECT")
	for child in obj.children_recursive:
		child.select_set(True)


class ExpandParentSelectionStep(ExportStep):
	"""Include supported descendants before preparing a parent hierarchy."""

	step_id = "expand_parent_selection"
	label = "Include parent hierarchy"

	def execute(self, context):
		roots = list(context.selected_objects)
		if context.settings.export_full_hierarchy:
			roots = []
			seen_roots = set()
			for obj in context.selected_objects:
				root = obj
				while root.parent is not None:
					root = root.parent
				if root not in seen_roots:
					roots.append(root)
					seen_roots.add(root)

		seen = set()
		ordered_objects = []
		for root in roots:
			for obj in (root, *root.children_recursive):
				if obj in seen or obj.type not in {"MESH", "EMPTY", "ARMATURE", "CURVE", "FONT"}:
					continue
				obj.select_set(True)
				seen.add(obj)
				ordered_objects.append(obj)
		context.selected_objects = ordered_objects


class PrepareObjectsStep(ExportStep):
	"""Make data export-safe, prepare modifiers and apply engine transforms."""

	step_id = "prepare_objects"
	label = "Prepare objects and transforms"

	def execute(self, context):
		act = context.settings
		blender_context = context.blender_context
		current_selected_obj = context.selected_objects

		allow_multi_users = (
			act.export_format == "FBX"
			and act.export_target_engine == "UNITY"
			and not act.export_combine_meshes
			and act.export_mode != "INDIVIDUAL"
		)
		if not allow_multi_users:
			bpy.ops.object.make_single_user(type="SELECTED_OBJECTS", object=True, obdata=True)

		bpy.ops.object.select_all(action="DESELECT")

		# Data preparation and transforms deliberately stay per object. Splitting
		# them into two global loops would change modifier/transform behavior.
		for obj in current_selected_obj:
			obj.select_set(True)
			blender_context.view_layer.objects.active = obj

			if obj.type == "EMPTY":
				continue

			self._prepare_data(obj, act)
			self._apply_transforms(obj, act, blender_context)
			obj.select_set(False)

	def _prepare_data(self, obj, act):
		if act.delete_mats_before_export and obj.type == "MESH" and obj.data.materials:
			obj.data.materials.clear()

		if act.triangulate_before_export and obj.type in {"MESH", "CURVE", "FONT"}:
			bpy.ops.object.modifier_add(type="TRIANGULATE")

		for modifier in reversed(obj.modifiers):
			if not (modifier.show_viewport and modifier.show_render):
				obj.modifiers.remove(modifier)

		if obj.type == "MESH" and obj.data.shape_keys:
			# Mesh conversion discards shape keys, and Blender cannot apply
			# modifiers to meshes with shape keys. Leave both for the exporter.
			return
		if obj.type == "MESH" and obj.data.users < 2:
			for modifier in obj.modifiers:
				if modifier.type == "ARMATURE":
					continue
				try:
					bpy.ops.object.modifier_apply(modifier=modifier.name)
				except Exception as err:
					print(f"Can't apply modifier: {modifier.name} on {obj.name}", err)
					bpy.ops.object.modifier_remove(modifier=modifier.name)
		else:
			bpy.ops.object.convert(target="MESH")

	def _apply_transforms(self, obj, act, context):
		if (act.export_format == "FBX" and act.export_target_engine == "UNITY") or act.export_format == "GLTF":
			if not (obj.type == "MESH" and obj.data.users > 1):
				bpy.ops.object.transform_apply(location=False, rotation=act.apply_rot, scale=act.apply_scale)
			return

		bpy.ops.object.transform_apply(location=False, rotation=False, scale=act.apply_scale)
		if not act.apply_rot:
			return

		# Rotation Fix. Rotate X -90, Apply, Rotate X 90.
		context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"
		if obj.parent is not None:
			return

		child_rotated = False
		select_children_recursive(obj)
		for selected in context.selected_objects:
			if abs(selected.rotation_euler.x) + abs(selected.rotation_euler.y) + abs(selected.rotation_euler.z) > 0.017:
				child_rotated = True

		bpy.ops.object.select_all(action="DESELECT")
		obj.select_set(True)
		rotate_params = dict(
			value=(math.pi * -90 / 180), orient_axis="X",
			orient_matrix=((1, 0, 0), (0, 1, 0), (0, 0, 1)),
			orient_type="GLOBAL", constraint_axis=(True, False, False),
			orient_matrix_type="GLOBAL", mirror=False, use_proportional_edit=False,
		)

		if act.export_format == "FBX" and (
			act.apply_rot_rotated
			or (not act.apply_rot_rotated and not child_rotated)
			or act.export_mode != "PARENT"
		):
			bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
			bpy.ops.transform.rotate(**rotate_params)
			select_children_recursive(obj)
			bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
			bpy.ops.object.select_all(action="DESELECT")
			obj.select_set(True)
			rotate_params["value"] = (math.pi * 90 / 180)
			bpy.ops.transform.rotate(**rotate_params)


class ExportAllStep(ExportStep):
	step_id = "export_all"
	label = "Export selection as one file"

	def execute(self, context):
		act = context.settings
		blender_context = context.blender_context
		current_selected_obj = context.selected_objects

		for obj in current_selected_obj:
			obj.select_set(True)

		if act.export_combine_meshes:
			if context.request.start_active_obj.type == "MESH":
				blender_context.view_layer.objects.active = context.request.start_active_obj
				bpy.ops.object.join()
			else:
				current_active = blender_context.view_layer.objects.active
				for obj in current_selected_obj:
					if obj.type == "MESH":
						blender_context.view_layer.objects.active = obj
				bpy.ops.object.join()
				blender_context.view_layer.objects.active = current_active
			context.selected_objects = list(blender_context.selected_objects)
			current_selected_obj = context.selected_objects

		prefilter_name = act.custom_fbx_name if act.set_custom_fbx_name else context.request.active_name
		export_named(context, prefilter_name)


class ExportParentStep(ExportStep):
	step_id = "export_parent"
	label = "Export by parent or individual object"

	def execute(self, context):
		act = context.settings
		blender_context = context.blender_context
		current_selected_obj = context.selected_objects

		for obj in current_selected_obj:
			obj.select_set(True)

		if act.export_mode == "INDIVIDUAL":
			bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")

		bpy.ops.object.select_all(action="DESELECT")
		for obj in current_selected_obj:
			if not obj.parent:
				obj.select_set(True)

		context.selected_objects = list(blender_context.selected_objects)
		current_selected_obj = context.selected_objects

		for obj in current_selected_obj:
			bpy.ops.object.select_all(action="DESELECT")
			blender_context.view_layer.objects.active = obj
			obj.select_set(True)

			if act.export_combine_meshes:
				self._combine_hierarchy(obj, blender_context)

			current_parent = blender_context.view_layer.objects.active
			bpy.ops.object.select_all(action="DESELECT")
			current_parent.select_set(True)
			blender_context.view_layer.objects.active = current_parent

			object_loc = obj.location.copy()
			if act.apply_loc:
				obj.location = (0, 0, 0)

			prefilter_name = current_parent.name
			select_children_recursive(obj)
			export_named(context, prefilter_name)
			if act.apply_loc:
				obj.location = object_loc

	def _combine_hierarchy(self, obj, context):
		if obj.type == "MESH":
			select_children_recursive(obj)
			bpy.ops.object.join()
			selected_objects_for_cleanup = context.selected_objects
			for selected in selected_objects_for_cleanup:
				if selected.type == "EMPTY" and len(selected.children) == 0:
					bpy.data.objects.remove(selected, do_unlink=True)
			return

		current_active = context.view_layer.objects.active
		parent_loc = current_active.location.copy()
		parent_name = current_active.name
		select_children_recursive(obj, extend=False)
		group_selected_objects = context.selected_objects
		for selected in group_selected_objects:
			if selected.type == "MESH":
				context.view_layer.objects.active = selected
		bpy.ops.object.join()
		context.view_layer.objects.active.name = parent_name + "_Mesh"

		current_active.select_set(True)
		context.view_layer.objects.active = current_active
		bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)

		selected_objects_for_cleanup = context.selected_objects
		context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"
		context.scene.cursor.location = parent_loc
		bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
		for selected in selected_objects_for_cleanup:
			if selected.type == "EMPTY" and len(selected.children) == 0:
				bpy.data.objects.remove(selected, do_unlink=True)
		context.view_layer.objects.active = current_active


class ExportCollectionStep(ExportStep):
	step_id = "export_collection"
	label = "Export by collection"

	def execute(self, context):
		act = context.settings
		blender_context = context.blender_context
		used_collections = {}
		obj_col_dict = {}
		blender_context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"

		for obj in context.selected_objects:
			collection = obj.users_collection[0]
			used_collections.setdefault(collection.name, collection)
			obj_col_dict[obj] = collection.name

		for collection_name, collection in used_collections.items():
			origin_loc = collection.instance_offset.copy() if act.use_collection_instance_offset else (0.0, 0.0, 0.0)
			bpy.ops.object.select_all(action="DESELECT")
			set_active_mesh = False
			for obj, col_name in obj_col_dict.items():
				if col_name != collection_name:
					continue
				obj.select_set(True)
				if obj.type == "MESH" and not set_active_mesh:
					blender_context.view_layer.objects.active = obj
					if act.export_combine_meshes:
						obj.name = collection_name
					set_active_mesh = True

			if act.export_combine_meshes and set_active_mesh:
				self._combine_collection(collection_name, origin_loc, blender_context, act)

			if act.use_collection_instance_offset and origin_loc.length_squared:
				name = common_utils.prefilter_export_name(collection_name)
				if name != collection_name:
					context.incorrect_names.append(collection_name)
				utils.export_model_with_offset(
					blender_context, context.request.path, name, origin_loc, settings=context.settings,
				)
			else:
				result = export_named(context, collection_name)
				if act.use_collection_instance_offset and "FINISHED" not in result:
					raise RuntimeError(f"Exporter cancelled for {common_utils.prefilter_export_name(collection_name)}")

		bpy.ops.object.select_all(action="DESELECT")

	def _combine_collection(self, collection_name, origin_loc, context, act):
		bpy.ops.object.join()
		context.scene.cursor.location = origin_loc
		if act.use_collection_instance_offset and origin_loc.length_squared:
			# Do not change the origins of selected empties or armatures.
			joined_mesh = context.view_layer.objects.active
			other_objects = [obj for obj in context.selected_objects if obj != joined_mesh]
			for obj in other_objects:
				obj.select_set(False)
			try:
				result = bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
				context.view_layer.update()
				if "FINISHED" not in result or (joined_mesh.matrix_world.translation - origin_loc).length > 1e-4:
					raise RuntimeError(f"Cannot set combined mesh origin for {collection_name}")
			finally:
				for obj in other_objects:
					obj.select_set(True)
		else:
			bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")

		selected_objects_for_cleanup = context.selected_objects
		for obj in selected_objects_for_cleanup:
			if obj.type == "EMPTY" and len(obj.children) == 0:
				bpy.data.objects.remove(obj, do_unlink=True)


STEP_REGISTRY = {
	step.step_id: step
	for step in (ExpandParentSelectionStep, PrepareObjectsStep, ExportAllStep, ExportParentStep, ExportCollectionStep)
}


def create_pipeline(preset):
	"""Instantiate a pipeline from a preset using only registered step IDs."""
	try:
		steps = [STEP_REGISTRY[step_id]() for step_id in preset.steps]
	except KeyError as exc:
		raise ValueError(f"Unknown export pipeline step: {exc.args[0]}") from exc
	return ExportPipeline(preset, steps)


def create_default_pipeline(settings):
	return create_pipeline(default_preset(settings))
