import bpy
import os
import subprocess
import sys
import traceback
from datetime import datetime

from ..common import utils as common_utils
from .pipeline import ExportContext, ExportRequest, ExportSettings
from . import steps


# FBX/OBJ/GLTF export
class ACTExport(bpy.types.Operator):
	"""Export FBXs/OBJs/GLTFs to Unity/UE/Godot"""
	bl_idname = "object.act_export"
	bl_label = "Export FBXs/OBJs/GLTFs"
	bl_options = {"REGISTER", "UNDO"}

	def execute(self, context):
		start_time = datetime.now()
		act = context.scene.act
		act.export_dir = ""
		incorrect_names = []

		# Prepare for export
		# Save selected objects and active object
		start_active_obj = context.active_object
		current_selected_obj = context.selected_objects
		name = context.active_object.name

		# Check custom name
		if act.export_mode == "ALL" and act.set_custom_fbx_name and not act.custom_fbx_name:
			common_utils.show_message_box("Custom Name can't be empty", "Saving Error", "ERROR")
			return {"CANCELLED"}

		if not bpy.data.filepath and not act.custom_export_path:
			common_utils.show_message_box("Blend file is not saved. Try use Custom Export Path",
								   "Saving Error", "ERROR")
			return {"CANCELLED"}

		if act.custom_export_path:
			if not act.export_path:
				common_utils.show_message_box("Export Path can't be empty", "Saving Error", "ERROR")
				return {"CANCELLED"}

			export_path = os.path.realpath(bpy.path.abspath(act.export_path))

			if not os.path.exists(export_path):
				common_utils.show_message_box("Directory for export not exist", "Saving Error", "ERROR")
				return {"CANCELLED"}

			path = export_path + os.sep
		else:
			path = bpy.path.abspath(f"//{act.export_format}s/")

		os.makedirs(path, exist_ok=True)

		# Filtering selected objects. Exclude all not meshes, empties, armatures, curves and text
		for x in current_selected_obj:
			if x.type not in {"MESH", "EMPTY", "ARMATURE", "CURVE", "FONT"}:
				x.select_set(False)
		current_selected_obj = context.selected_objects

		bpy.ops.ed.undo_push(message="FBX Bridge Export Prepare")

		use_offset = act.export_mode == "COLLECTION" and act.use_collection_instance_offset
		try:
			self.prepare_and_export(context, act, current_selected_obj, start_active_obj, path, name, incorrect_names)
		except Exception as err:
			if not use_offset:
				raise
			# Keep the original traceback for diagnostics before undoing the scene.
			traceback.print_exc()
			# Restore the original scene using ACT's existing undo mechanism.
			bpy.ops.ed.undo_push(message="")
			bpy.ops.ed.undo()
			self.report({"ERROR"}, f"Collection export failed: {err}")
			return {"CANCELLED"}

		# Show message about incorrect names
		if len(incorrect_names) > 0:
			common_utils.show_message_box(
				"Object(s) has invalid characters in name. Some chars in export name have been replaced",
				"Incorrect Export Names")

		bpy.ops.ed.undo_push(message="")
		bpy.ops.ed.undo()
		bpy.ops.ed.undo_push(message="ACT Export")

		context.scene.act.export_dir = path

		common_utils.print_execution_time("FBX/OBJ/GLTF Export", start_time)
		return {"FINISHED"}

	def prepare_and_export(self, context, act, current_selected_obj, start_active_obj, path, name, incorrect_names):
		"""Build and run the preset equivalent to the current legacy settings."""
		request = ExportRequest(
			settings=ExportSettings.from_act(act),
			path=path,
			start_active_obj=start_active_obj,
			selected_objects=tuple(current_selected_obj),
			active_name=name,
		)
		export_context = ExportContext(
			blender_context=context,
			request=request,
			incorrect_names=incorrect_names,
		)
		steps.create_default_pipeline(request.settings).run(export_context)


# Open Export Directory
class OpenExportDir(bpy.types.Operator):
	"""Open Export Directory in OS"""
	bl_idname = "object.act_open_export_dir"
	bl_label = "Open Export Directory in OS"
	bl_options = {"REGISTER", "UNDO"}

	def execute(self, context):
		start_active_obj = context.active_object
		act = context.scene.act

		if not os.path.exists(os.path.realpath(bpy.path.abspath(act.export_dir))):
			act.export_dir = ""
			common_utils.show_message_box("Export Directory not exist", "Wrong Path", "ERROR")
			return {"CANCELLED"}

		if len(act.export_dir) > 0:
			try:
				if sys.platform.startswith("win"):
					os.startfile(act.export_dir)
				elif sys.platform.startswith("linux"):
					subprocess.Popen(["xdg-open", act.export_dir])
				elif sys.platform.startswith("darwin"):  # macOS
					subprocess.Popen(["open", act.export_dir])
			except Exception as e:
				print(f"Can't open folder: {e}")
		else:
			common_utils.show_message_box("Export FBX's before", "Info", "ERROR")
			return {"CANCELLED"}
		return {"FINISHED"}


classes = (
	ACTExport,
	OpenExportDir,
)


def register():
	for cls in classes:
		bpy.utils.register_class(cls)


def unregister():
	for cls in reversed(classes):
		bpy.utils.unregister_class(cls)
