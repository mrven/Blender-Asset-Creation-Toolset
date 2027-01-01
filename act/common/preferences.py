import bpy
from bpy.props import (
	StringProperty,
	BoolProperty,
	EnumProperty,
	FloatProperty,
	IntProperty)

from . import utils
from . import config_json
from .constants import *

PANELS_TO_UPDATE = {
	"VIEW3D_PT_act_support_panel": "view3d_support_panel_category",
	"UV_PT_act_support_panel": "uv_support_panel_category",
	"VIEW3D_PT_act_origin_tools_panel": "origin_panel_category",
	"VIEW3D_PT_act_rename_tools_panel": "rename_panel_category",
    "VIEW3D_PT_act_uv_tools_panel": "view3d_uv_panel_category",
    "UV_PT_act_material_uv_tools_panel": "uv_material_panel_category",
	"UV_PT_act_uv_mover_panel": "uv_uv_category",
    "VIEW3D_PT_act_import_export_tools_panel": "export_import_panel_category",
    "VIEW3D_PT_act_material_tools_panel": "material_panel_category",
    "VIEW3D_PT_act_other_tools_panel": "other_panel_category",
	"VIEW3D_PT_act_geometry_tools_panel": "geometry_panel_category",
}

package_name = utils.get_package_name()

def update_panel_categories(_, context):
	prefs = context.preferences.addons[package_name].preferences

	for panel_name, pref_attr in PANELS_TO_UPDATE.items():
		panel_cls = getattr(bpy.types, panel_name)
		category = getattr(prefs, pref_attr, None)

		if not category:
			continue

		try:
			bpy.utils.unregister_class(panel_cls)
		except RuntimeError:
			pass

		panel_cls.bl_category = category
		bpy.utils.register_class(panel_cls)

		if config_json.saving_enabled:
			config_json.save_addon_prefs()


def update_save_config(_, __):
	if config_json.saving_enabled:
		config_json.save_addon_prefs()


class ACTAddonPreferences(bpy.types.AddonPreferences):
	bl_idname = package_name

# region Panels
	view3d_support_enable: BoolProperty(
		name="ACT Support (3D View)",
		description="Show/Hide Support (3D View) UI Panel",
		default=True,
		update=update_save_config)

	uv_support_enable: BoolProperty(
		name="ACT Support (UV Editor)",
		description="Show/Hide Support (UV Editor) UI Panel",
		default=True,
		update=update_save_config)

	export_import_enable: BoolProperty(
		name="Import/Export Tools",
		description="Show/Hide Import/Export Tools UI Panel",
		default=True,
		update=update_save_config)

	material_enable: BoolProperty(
		name="Material/Texture Tools (3D View)",
		description="Show/Hide Material/Texture Tools (3D View) UI Panel",
		default=True,
		update=update_save_config)

	origin_enable: BoolProperty(
		name="Origin Tools",
		description="Show/Hide Origin Tools UI Panel",
		default=True,
		update=update_save_config)

	other_enable: BoolProperty(
		name="Other Tools",
		description="Show/Hide Other Tools UI Panel",
		default=True,
		update=update_save_config)

	geometry_enable: BoolProperty(
		name="Geometry Tools",
		description="Show/Hide Geometry Tools UI Panel",
		default=True,
		update=update_save_config)

	uv_view3d_enable: BoolProperty(
		name="UV Tools (3D View)",
		description="Show/Hide UV Tools (3D View) UI Panel",
		default=True,
		update=update_save_config)

	uv_uv_enable: BoolProperty(
		name="UV Tools (UV Editor) Tools",
		description="Show/Hide UV Tools (UV Editor) UI Panel",
		default=True,
		update=update_save_config)

	renaming_enable: BoolProperty(
		name="Renaming Tools",
		description="Show/Hide Renaming Tools UI Panel",
		default=True,
		update=update_save_config)

	uv_material_enable: BoolProperty(
		name="Material/Texture Tools (Image Editor)",
		description="Show/Hide Material/Texture Tools (Image Editor) UI Panel",
		default=True,
		update=update_save_config)

	material_properties_enable: BoolProperty(
		name="Material (Properties) Tools",
		description="Show/Hide Export Material (Properties) UI Panel",
		default=True,
		update=update_save_config)
# endregion
# region Panel Categories
	view3d_support_panel_category: StringProperty(
		description="Choose a name for the category of the Support (3D View) panel",
		default="ACT",
		update=update_panel_categories
	)

	uv_support_panel_category: StringProperty(
		description="Choose a name for the category of the Support (UV Editor) panel",
		default="ACT",
		update=update_panel_categories
	)

	export_import_panel_category: StringProperty(
		description="Choose a name for the category of the Export panel",
		default="ACT",
		update=update_panel_categories
	)

	material_panel_category: StringProperty(
		description="Choose a name for the category of the Material (3D View) panel",
		default="ACT",
		update=update_panel_categories
	)

	origin_panel_category: StringProperty(
		description="Choose a name for the category of the Origin panel",
		default="ACT",
		update=update_panel_categories
	)

	other_panel_category: StringProperty(
		description="Choose a name for the category of the Other panel",
		default="ACT",
		update=update_panel_categories
	)

	geometry_panel_category: StringProperty(
		description="Choose a name for the category of the Geometry panel",
		default="ACT",
		update=update_panel_categories
	)

	rename_panel_category: StringProperty(
		description="Choose a name for the category of the Rename panel",
		default="ACT",
		update=update_panel_categories
	)

	uv_uv_category: StringProperty(
		description="Choose a name for the category of the UV (UV Editor) panel",
		default="ACT",
		update=update_panel_categories
	)

	view3d_uv_panel_category: StringProperty(
		description="Choose a name for the category of the UV (3D View) panel",
		default="ACT",
		update=update_panel_categories
	)

	uv_material_panel_category: StringProperty(
		description="Choose a name for the category of the Material (Image Editor) panel",
		default="ACT",
		update=update_panel_categories
	)
# endregion
# region Common Settings
	show_export_axis_tooltip: BoolProperty(
		name="",
		description="Show/Hide Export Axes Conversion Tooltip for UE/Unity",
		default=True,
		update=update_save_config)
# endregion
# region Defaults
	# Export
	export_mode: EnumProperty(name="", items=EXPORT_MODE_ITEMS, update=update_save_config)
	export_format: EnumProperty(name="", items=EXPORT_FORMAT_ITEMS, update=update_save_config)
	obj_separate_by_materials: BoolProperty(name="", default=True, update=update_save_config)
	obj_export_smooth_groups: BoolProperty(name="", default=True, update=update_save_config)
	gltf_export_image_format: EnumProperty(name="", items=GLTF_IMAGE_FORMAT_ITEMS, update=update_save_config)
	gltf_export_attributes: BoolProperty(name="", update=update_save_config)
	apply_rot: BoolProperty(name="", default=True, update=update_save_config)
	apply_rot_rotated: BoolProperty(name="", default=True, update=update_save_config)
	apply_scale: BoolProperty(name="", default=True, update=update_save_config)
	apply_loc: BoolProperty(name="", default=True, update=update_save_config)
	use_collection_instance_offset: BoolProperty(name="Use Collection Instance Offset", description="Export each collection relative to its Instance Offset instead of the world origin", default=False, update=update_save_config)
	export_full_hierarchy: BoolProperty(name="Export Full Hierarchy", description="When any hierarchy member is selected, export from its top-level parent and include the complete hierarchy", default=False, update=update_save_config)
	set_custom_fbx_name: BoolProperty(name="", update=update_save_config)
	custom_fbx_name: StringProperty(name="", update=update_save_config)
	delete_mats_before_export: BoolProperty(name="", update=update_save_config)
	triangulate_before_export: BoolProperty(name="", update=update_save_config)
	custom_export_path: BoolProperty(name="", update=update_save_config)
	export_path: StringProperty(name="", subtype="DIR_PATH", update=update_save_config)
	export_target_engine: EnumProperty(name="", items=EXPORT_TARGET_ENGINE_ITEMS, update=update_save_config)
	# Custom Export Options props
	export_custom_options: BoolProperty(name="", update=update_save_config)
	export_loose_edges: BoolProperty(name="", update=update_save_config)
	export_tangent_space: BoolProperty(name="", update=update_save_config)
	export_smoothing: EnumProperty(name="", items=EXPORT_SMOOTHING_ITEMS, update=update_save_config)
	export_custom_props: BoolProperty(name="", default=True, update=update_save_config)
	export_all_actions: BoolProperty(name="All Actions", description="Export all compatible actions; disable to export only the active action", default=True, update=update_save_config)
	export_nla_strips: BoolProperty(name="NLA Strips", description="Export each NLA strip as a separate animation", default=True, update=update_save_config)
	export_force_start_end_keying: BoolProperty(name="Force Start/End Keying", description="Force keyframes at the start and end of the exported animation range", default=True, update=update_save_config)
	export_combine_meshes: BoolProperty(name="", update=update_save_config)
	export_only_deform_bones: BoolProperty(name="", update=update_save_config)
	export_add_leaf_bones: BoolProperty(name="", update=update_save_config)
	export_vc_color_space: EnumProperty(name="", items=EXPORT_VC_COLOR_SPACE_ITEMS, update=update_save_config)
	use_custom_export_scale: BoolProperty(name="", update=update_save_config)
	custom_export_scale_value: FloatProperty(name="", default=1.00, min=0.00001, max=9999, step=1, update=update_save_config)
	use_custom_export_axes: BoolProperty(name="", update=update_save_config)
	custom_export_forward_axis: EnumProperty(name="", default="-Z", items=EXPORT_AXIS_ITEMS, update=update_save_config)
	custom_export_up_axis: EnumProperty(name="", default="Y", items=EXPORT_AXIS_ITEMS, update=update_save_config)
	# Origin
	align_geom_to_orig: BoolProperty(name="", update=update_save_config)
	align_co: FloatProperty(name="", min=-9999, max=9999, step=50, update=update_save_config)
	# Rename
	delete_prev_nums: BoolProperty(name="", default=True, update=update_save_config)
	nums_method: EnumProperty(name="", items=NUMBERING_METHOD_ITEMS, update=update_save_config)
	nums_format: EnumProperty(name="", items=NUMBERING_FORMAT_ITEMS, update=update_save_config)
	lod_level: IntProperty(name="", min=0, max=9, update=update_save_config)
	# UV
	uv_move_factor: EnumProperty(name="", items=UV_MOVE_FACTOR_ITEMS, default="3", update=update_save_config)
	uv_index_rename: IntProperty(name="", min=0, max=10, update=update_save_config)
	uv_name_rename: StringProperty(name="", update=update_save_config)
	uv_name_add: StringProperty(name="", update=update_save_config)
	uv_packing_mode: EnumProperty(name="", items=UV_PACKING_ITEMS, update=update_save_config)
	uv_packing_smart_angle: FloatProperty(name="", default=66, min=0, max=89, step=1, update=update_save_config)
	uv_packing_smart_margin: FloatProperty(name="", min=0, max=1, step=1, update=update_save_config)
	uv_packing_lightmap_quality: IntProperty(name="", default=32, min=1, max=48, step=1, update=update_save_config)
	uv_packing_lightmap_margin: FloatProperty(name="", default=0.3, min=0, max=1, step=1, update=update_save_config)
	# Material
	palette_custom_save_path: BoolProperty(name="", update=update_save_config)
	palette_pbr_workflow: BoolProperty(name="", update=update_save_config)
	palette_save_path: StringProperty(name="", subtype="DIR_PATH", update=update_save_config)
	# Other
	normals_inside: BoolProperty(name="", update=update_save_config)
	calc_normals_en: BoolProperty(name="", update=update_save_config)
	merge_bones_method: EnumProperty(name="", items=MERGE_BONES_METHOD_ITEMS, update=update_save_config)
	col_to_obj_name_method: EnumProperty(name="", items=COL_TO_OBJ_NAME_METHOD_ITEMS, update=update_save_config)
	col_name_position: EnumProperty(name="", items=COL_NAME_POSITION_ITEMS, update=update_save_config)
	col_name_type_style: EnumProperty(name="", items=COL_NAME_STYLE_ITEMS, update=update_save_config)
	delete_empty_meshes: BoolProperty(name="", default=True, update=update_save_config)
# endregion
# region Show/Hide Preferences Groups
	show_panels_prefs: BoolProperty(name="", default=False, update=update_save_config)
	show_default_export: BoolProperty(name="", default=False, update=update_save_config)
	show_default_origin: BoolProperty(name="", default=False, update=update_save_config)
	show_default_rename: BoolProperty(name="", default=False, update=update_save_config)
	show_default_uv: BoolProperty(name="", default=False, update=update_save_config)
	show_default_material: BoolProperty(name="", default=False, update=update_save_config)
	show_default_other: BoolProperty(name="", default=False, update=update_save_config)
# endregion

	def draw(self, _):
		layout = self.layout
		box = layout.box()
		row = box.row(align=True)
		row.prop(self, "show_panels_prefs", icon = "TRIA_DOWN" if self.show_panels_prefs else "TRIA_RIGHT")
		row.label(text="  Visibility and Category for Panels")
		if self.show_panels_prefs:
			row = box.row(align=True)
			row.prop(self, "view3d_support_enable")
			if self.view3d_support_enable:
				row.prop(self, "view3d_support_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "uv_support_enable")
			if self.uv_support_enable:
				row.prop(self, "uv_support_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "origin_enable")
			if self.origin_enable:
				row.prop(self, "origin_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "renaming_enable")
			if self.renaming_enable:
				row.prop(self, "rename_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "uv_view3d_enable")
			if self.uv_view3d_enable:
				row.prop(self, "view3d_uv_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "uv_uv_enable")
			if self.uv_uv_enable:
				row.prop(self, "uv_uv_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "export_import_enable")
			if self.export_import_enable:
				row.prop(self, "export_import_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "material_enable")
			if self.material_enable:
				row.prop(self, "material_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "uv_material_enable")
			if self.uv_material_enable:
				row.prop(self, "uv_material_panel_category", text="Panel")

			row = box.row()
			row.prop(self, "material_properties_enable")

			row = box.row(align=True)
			row.prop(self, "other_enable")
			if self.other_enable:
				row.prop(self, "other_panel_category", text="Panel")

			row = box.row(align=True)
			row.prop(self, "geometry_enable")
			if self.geometry_enable:
				row.prop(self, "geometry_panel_category", text="Panel")

		box = layout.box()
		row = box.row()
		row.label(text="Common Settings:")
		row = box.row(align=True)
		row.label(text="Show Export Axes for UE/Unity Tooltip")
		row.prop(self, "show_export_axis_tooltip")

		box = layout.box()
		row = box.row()
		row.label(text='Default Settings:')
		row = box.row(align=True)
		row.prop(self, "show_default_export", icon="TRIA_DOWN" if self.show_default_export else "TRIA_RIGHT")
		row.label(text="  Export Tools")
		if self.show_default_export:
			row = box.row(align=True)
			row.label(text="Export Mode")
			row.prop(self, "export_mode")
			row = box.row(align=True)
			row.label(text="File Format")
			row.prop(self, "export_format")
			if self.export_format == "FBX":
				row = box.row(align=True)
				row.label(text="Target Engine")
				row.prop(self, "export_target_engine")
			if self.export_mode == "PARENT":
				row = box.row(align=True)
				row.prop(self, "export_full_hierarchy")
			if self.export_mode == "COLLECTION":
				row = box.row(align=True)
				row.prop(self, "use_collection_instance_offset")
			if not (self.export_format == "OBJ" and self.export_mode in {"ALL", "COLLECTION"}):
				row = box.row(align=True)
				row.label(text="Apply")
				if self.export_format in {"FBX", "GLTF"}:
					if self.apply_rot:
						row.prop(self, "apply_rot", text="Rotation", icon="CHECKBOX_HLT")
					else:
						row.prop(self, "apply_rot", text="Rotation", icon="CHECKBOX_DEHLT")
					if self.apply_scale:
						row.prop(self, "apply_scale", text="Scale", icon="CHECKBOX_HLT")
					else:
						row.prop(self, "apply_scale", text="Scale", icon="CHECKBOX_DEHLT")
				if self.export_mode in {"INDIVIDUAL", "PARENT"}:
					if self.apply_loc:
						row.prop(self, "apply_loc", text="Location", icon="CHECKBOX_HLT")
					else:
						row.prop(self, "apply_loc", text="Location", icon="CHECKBOX_DEHLT")
				if self.export_format == "FBX":
					if self.apply_rot and self.export_mode == "PARENT" and self.export_target_engine != "UNITY":
						row = box.row(align=True)
						row.label(text="Apply for Rotated Objects")
						row.prop(self, "apply_rot_rotated")
				row = box.row(align=True)
				row.label(text="Delete All Materials")
				row.prop(self, "delete_mats_before_export")
				if self.export_mode != "INDIVIDUAL":
					row = box.row(align=True)
					row.label(text="Combine All Meshes")
					row.prop(self, "export_combine_meshes")
				row = box.row(align=True)
				row.label(text="Triangulate Meshes")
				row.prop(self, "triangulate_before_export")
				if self.export_mode == "ALL":
					local_box = box.box()
					row = local_box.row(align=True)
					row.label(text="Custom Name for File")
					row.prop(self, "set_custom_fbx_name")
					if self.set_custom_fbx_name:
						row = local_box.row(align=True)
						row.label(text="    File Name")
						row.prop(self, "custom_fbx_name")
				# Custom Export Options
				local_box = box.box()
				row = local_box.row(align=True)
				row.label(text="Custom Export Options")
				row.prop(self, "export_custom_options")
				if self.export_custom_options:
					if self.export_format == "FBX":
						row = local_box.row(align=True)
						row.label(text="    Smoothing")
						row.prop(self, "export_smoothing")
						row = local_box.row(align=True)
						row.label(text="    Loose Edges")
						row.prop(self, "export_loose_edges")
						row = local_box.row(align=True)
						row.label(text="    Tangent Space")
						row.prop(self, "export_tangent_space")
						row = local_box.row(align=True)
						row.label(text="    Only Deform Bones")
						row.prop(self, "export_only_deform_bones")
						row = local_box.row(align=True)
						row.label(text="    Add Leaf Bones")
						row.prop(self, "export_add_leaf_bones")
						row = local_box.row(align=True)
						row.label(text="    VC color space")
						row.prop(self, "export_vc_color_space", expand=False)
						row = local_box.row(align=True)
						row.label(text="    Custom Properties")
						row.prop(self, "export_custom_props")
						row = local_box.row(align=True)
						row.label(text="    All Actions")
						row.prop(self, "export_all_actions")
						row = local_box.row(align=True)
						row.label(text="    NLA Strips")
						row.prop(self, "export_nla_strips")
						row = local_box.row(align=True)
						row.label(text="    Force Start/End Keying")
						row.prop(self, "export_force_start_end_keying")
					if self.export_format == "OBJ":
						row = local_box.row(align=True)
						row.label(text="    Separate By Mats")
						row.prop(self, "obj_separate_by_materials")
						row = local_box.row(align=True)
						row.label(text="    Smooth Groups")
						row.prop(self, "obj_export_smooth_groups")
					if self.export_format in {"FBX", "OBJ"}:
						row = local_box.row(align=True)
						row.label(text="    Use Custom Scale")
						row.prop(self, "use_custom_export_scale")
						if self.use_custom_export_scale:
							row = local_box.row(align=True)
							row.label(text="      Scale")
							row.prop(self, "custom_export_scale_value")
						row = local_box.row(align=True)
						row.label(text="    Use Custom Axes")
						row.prop(self, "use_custom_export_axes")
						if self.use_custom_export_axes:
							row = local_box.row(align=True)
							row.label(text="      Forward")
							row.prop(self, "custom_export_forward_axis", expand=False)
							row = local_box.row(align=True)
							row.label(text="      Up")
							row.prop(self, "custom_export_up_axis", expand=False)
					if self.export_format == "GLTF":
						row = local_box.row(align=True)
						row.label(text="    Pack Images")
						row.prop(self, "gltf_export_image_format")

						row = local_box.row(align=True)
						row.label(text="    Deform Bones Only")
						row.prop(self, "export_only_deform_bones")

						row = local_box.row(align=True)
						row.label(text="    Custom Properties")
						row.prop(self, "export_custom_props")

						row = local_box.row(align=True)
						row.label(text="    Tangents")
						row.prop(self, "export_tangent_space")

						row = local_box.row(align=True)
						row.label(text="    Attributes")
						row.prop(self, "gltf_export_attributes")
				# Custom Export Path
				local_box = box.box()
				row = local_box.row(align=True)
				row.label(text="Custom Export Path")
				row.prop(self, "custom_export_path")
				if self.custom_export_path:
					row = local_box.row(align=True)
					row.label(text="    Export Path")
					row.prop(self, "export_path")

		row = box.row(align=True)
		row.prop(self, "show_default_origin", icon="TRIA_DOWN" if self.show_default_origin else "TRIA_RIGHT")
		row.label(text="  Origin Tools")
		if self.show_default_origin:
			row = box.row(align=True)
			row.label(text="Geometry To Origin")
			row.prop(self, "align_geom_to_orig")
			row = box.row(align=True)
			row.label(text="Coordinate")
			row.prop(self, "align_co")

		row = box.row(align=True)
		row.prop(self, "show_default_rename", icon="TRIA_DOWN" if self.show_default_rename else "TRIA_RIGHT")
		row.label(text="  Renaming Tools")
		if self.show_default_rename:
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Method")
			row.prop(self, "nums_method", expand=False)
			row = local_box.row(align=True)
			row.label(text="Format")
			row.prop(self, "nums_format", expand=False)
			row = local_box.row(align=True)
			row.label(text="Delete Previous Nums")
			row.prop(self, "delete_prev_nums")
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="LOD Level")
			row.prop(self, "lod_level")

		row = box.row(align=True)
		row.prop(self, "show_default_uv", icon="TRIA_DOWN" if self.show_default_uv else "TRIA_RIGHT")
		row.label(text="  UV Tools")
		if self.show_default_uv:
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="UV ID")
			row.prop(self, "uv_index_rename")
			row = local_box.row(align=True)
			row.label(text="Rename UV Name")
			row.prop(self, "uv_name_rename")
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Add UV Name")
			row.prop(self, "uv_name_add")
			row = local_box.row(align=True)
			row.label(text="Packing")
			row.prop(self, "uv_packing_mode")
			if self.uv_packing_mode == "SMART":
				row = local_box.row(align=True)
				row.label(text="    Angle")
				row.prop(self, "uv_packing_smart_angle")
				row = local_box.row(align=True)
				row.label(text="    Margin")
				row.prop(self, "uv_packing_smart_margin")
			if self.uv_packing_mode == "LIGHTMAP":
				row = local_box.row(align=True)
				row.label(text="    Quality")
				row.prop(self, "uv_packing_lightmap_quality")
				row = local_box.row(align=True)
				row.label(text="    Margin")
				row.prop(self, "uv_packing_lightmap_margin")
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="UV Mover Step       1/")
			row.prop(self, "uv_move_factor")

		row = box.row(align=True)
		row.prop(self, "show_default_material", icon="TRIA_DOWN" if self.show_default_material else "TRIA_RIGHT")
		row.label(text="  Material/Texture Tools")
		if self.show_default_material:
			row = box.row(align=True)
			row.label(text="PBR Workflow")
			row.prop(self, "palette_pbr_workflow")
			row = box.row(align=True)
			row.label(text="Custom Save Path")
			row.prop(self, "palette_custom_save_path")
			if self.palette_custom_save_path:
				row = box.row(align=True)
				row.label(text="    Save Path")
				row.prop(self, "palette_save_path")

		row = box.row(align=True)
		row.prop(self, "show_default_other", icon="TRIA_DOWN" if self.show_default_other else "TRIA_RIGHT")
		row.label(text="  Other Tools")
		if self.show_default_other:
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Merge Bones Method")
			row.prop(self, "merge_bones_method")
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Collection to Name Method")
			row.prop(self, "col_to_obj_name_method")
			if self.col_to_obj_name_method == "ADD":
				row = local_box.row(align=True)
				row.label(text="    Place")
				row.prop(self, "col_name_position", expand=False)
			else:
				row = local_box.row(align=True)
				row.label(text="    Style of Type")
				row.prop(self, "col_name_type_style", expand=False)
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Recalculate Normals")
			row.prop(self, "calc_normals_en")
			if self.calc_normals_en:
				row = local_box.row(align=True)
				row.label(text="    Inside")
				row.prop(self, "normals_inside")
			local_box = box.box()
			row = local_box.row(align=True)
			row.label(text="Cleanup: Delete empty meshes")
			row.prop(self, "delete_empty_meshes")

		box.separator(factor=0.5)
		row = box.row()
		row.operator(ApplyDefaultsToProps.bl_idname, icon='PRESET')

		layout.separator(factor=0.5)
		row = layout.row()
		row.operator(ResetPreferences.bl_idname, icon='FILE_REFRESH')


class ResetPreferences(bpy.types.Operator):
	"""Reset all preferences to default values"""
	bl_idname = "object.act_reset_preferences"
	bl_label = "Reset Preferences"

	def execute(self, _):
		success = config_json.apply_defaults_from_file()

		if success:
			self.report({'INFO'}, "Preferences was successfully reset")
		else:
			self.report({'ERROR'}, "Failed to reset preferences")
		return {'FINISHED'}


class ApplyDefaultsToProps(bpy.types.Operator):
	"""Apply current defaults from preferences to props"""
	bl_idname = "object.act_apply_defaults_to_props"
	bl_label = "Copy Default Settings To Current Session"

	def execute(self, _):
		config_json.copy_prefs_to_props(force=True)
		return {'FINISHED'}


classes = (
	ApplyDefaultsToProps,
	ResetPreferences,
	ACTAddonPreferences,
)


def register():
	for cls in classes:
		bpy.utils.register_class(cls)


def unregister():
	for cls in reversed(classes):
		bpy.utils.unregister_class(cls)
