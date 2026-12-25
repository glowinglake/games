"""Static tables of the declaration checker: annotation registry, warning names, tag -> warning-name mapping.

Everything here is data copied from the Godot 4.8 source in tools/check/data/src_ref (gdscript_parser.cpp
`GDScriptParser::GDScriptParser()` annotation table, gdscript_warning.h/.cpp).
"""

# annotation target kinds (GDScriptParser::AnnotationInfo::TargetKind)
NONE = 0
SCRIPT = 1
CLASS = 2
VARIABLE = 4
CONSTANT = 8
SIGNAL = 16
FUNCTION = 32
STATEMENT = 64
STANDALONE = 128
CLASS_LEVEL = CLASS | VARIABLE | CONSTANT | SIGNAL | FUNCTION

# name -> (targets, argument types, number of default arguments, vararg)
# argument types: "S" String, "F" float, "I" int
ANNOTATIONS = {
    "tool": (SCRIPT, "", 0, False),
    "icon": (SCRIPT, "S", 0, False),
    "static_unload": (SCRIPT, "", 0, False),
    "abstract": (SCRIPT | CLASS | FUNCTION, "", 0, False),
    "onready": (VARIABLE, "", 0, False),
    "export": (VARIABLE, "", 0, False),
    "export_enum": (VARIABLE, "S", 0, True),
    "export_file": (VARIABLE, "S", 1, True),
    "export_file_path": (VARIABLE, "S", 1, True),
    "export_dir": (VARIABLE, "", 0, False),
    "export_global_file": (VARIABLE, "S", 1, True),
    "export_global_dir": (VARIABLE, "", 0, False),
    "export_multiline": (VARIABLE, "S", 1, True),
    "export_placeholder": (VARIABLE, "S", 0, False),
    "export_range": (VARIABLE, "FFFS", 2, True),
    "export_exp_easing": (VARIABLE, "S", 1, True),
    "export_color_no_alpha": (VARIABLE, "", 0, False),
    "export_node_path": (VARIABLE, "S", 1, True),
    "export_flags": (VARIABLE, "S", 0, True),
    "export_flags_2d_render": (VARIABLE, "", 0, False),
    "export_flags_2d_physics": (VARIABLE, "", 0, False),
    "export_flags_2d_navigation": (VARIABLE, "", 0, False),
    "export_flags_3d_render": (VARIABLE, "", 0, False),
    "export_flags_3d_physics": (VARIABLE, "", 0, False),
    "export_flags_3d_navigation": (VARIABLE, "", 0, False),
    "export_flags_avoidance": (VARIABLE, "", 0, False),
    "export_storage": (VARIABLE, "", 0, False),
    "export_custom": (VARIABLE, "ISI", 1, False),
    "export_tool_button": (VARIABLE, "SS", 1, False),
    "export_category": (STANDALONE, "S", 0, False),
    "export_group": (STANDALONE, "SS", 1, False),
    "export_subgroup": (STANDALONE, "SS", 1, False),
    "warning_ignore": (CLASS_LEVEL | STATEMENT, "S", 0, True),
    "warning_ignore_start": (STANDALONE, "S", 0, True),
    "warning_ignore_restore": (STANDALONE, "S", 0, True),
    "rpc": (FUNCTION, "SSSI", 4, False),
}

EXPORT_NAMES = {n for n in ANNOTATIONS if n.startswith("export") and n not in ("export_category", "export_group", "export_subgroup")}

# `@export_xxx` -> expected builtin type name of the variable (Variant::Type t_type of the template), None = no check
EXPORT_TYPE = {
    "export": None, "export_enum": None, "export_file": "String", "export_file_path": "String", "export_dir": "String",
    "export_global_file": "String", "export_global_dir": "String", "export_multiline": None, "export_placeholder": "String",
    "export_range": "float", "export_exp_easing": "float", "export_color_no_alpha": "Color", "export_node_path": "NodePath",
    "export_flags": "int", "export_flags_2d_render": "int", "export_flags_2d_physics": "int", "export_flags_2d_navigation": "int",
    "export_flags_3d_render": "int", "export_flags_3d_physics": "int", "export_flags_3d_navigation": "int",
    "export_flags_avoidance": "int",
}

# packed array element types for the "requires a variable of type ..." message (_get_annotation_error_string)
PACKED_OF = {
    "int": ("PackedByteArray", "PackedInt32Array", "PackedInt64Array"),
    "float": ("PackedFloat32Array", "PackedFloat64Array"),
    "String": ("PackedStringArray",),
    "Vector2": ("PackedVector2Array",),
    "Vector3": ("PackedVector3Array",),
    "Color": ("PackedColorArray",),
    "Vector4": ("PackedVector4Array",),
}
PACKED_ELEM = {
    "PackedByteArray": "int", "PackedInt32Array": "int", "PackedInt64Array": "int", "PackedFloat32Array": "float",
    "PackedFloat64Array": "float", "PackedStringArray": "String", "PackedVector2Array": "Vector2",
    "PackedVector3Array": "Vector3", "PackedColorArray": "Color", "PackedVector4Array": "Vector4",
}

# Godot warning names (GDScriptWarning::Code order), lower-case as used by @warning_ignore("...")
WARNING_NAMES = [
    "unassigned_variable", "unassigned_variable_op_assign", "unused_variable", "unused_local_constant",
    "unused_private_class_variable", "unused_parameter", "unused_signal", "shadowed_variable",
    "shadowed_variable_base_class", "shadowed_global_identifier", "unreachable_code", "unreachable_pattern",
    "standalone_expression", "standalone_ternary", "incompatible_ternary", "untyped_declaration", "inferred_declaration",
    "unsafe_property_access", "unsafe_method_access", "unsafe_cast", "unsafe_call_argument", "unsafe_void_return",
    "return_value_discarded", "static_called_on_instance", "missing_tool", "redundant_static_unload", "redundant_await",
    "missing_await", "assert_always_true", "assert_always_false", "integer_division", "narrowing_conversion",
    "int_as_enum_without_cast", "int_as_enum_without_match", "enum_variable_without_default", "empty_file",
    "deprecated_keyword", "confusable_identifier", "confusable_local_declaration", "confusable_local_usage",
    "confusable_capture_reassignment", "confusable_temporary_modification", "inference_on_variant",
    "native_method_override", "get_node_default_without_onready", "onready_with_export", "onready_with_cast",
    "property_used_as_function", "constant_used_as_function", "function_used_as_property",
]
WARNING_SET = set(WARNING_NAMES)

# default level: 0 ignore, 1 warn, 2 error (gdscript_warning.h default_warning_levels)
DEFAULT_LEVEL = {n: 1 for n in WARNING_NAMES}
for _n in ("untyped_declaration", "inferred_declaration", "unsafe_property_access", "unsafe_method_access", "unsafe_cast",
           "unsafe_call_argument", "return_value_discarded", "missing_await"):
    DEFAULT_LEVEL[_n] = 0
for _n in ("inference_on_variant", "native_method_override", "get_node_default_without_onready", "onready_with_export"):
    DEFAULT_LEVEL[_n] = 2

# our diagnostic code -> Godot warning name(s). A code with several names is resolved by the message text (see warning_names).
TAG_TO_WARNING = {
    "unused-var": ("unused_variable",),
    "unused-local-constant": ("unused_local_constant",),
    "unused-private-class-variable": ("unused_private_class_variable",),
    "unused-param": ("unused_parameter",),
    "unused-signal": ("unused_signal",),
    "shadow": ("shadowed_variable", "shadowed_variable_base_class", "shadowed_global_identifier"),
    "unreachable": ("unreachable_code",),
    "unreachable-pattern": ("unreachable_pattern",),
    "standalone-expression": ("standalone_expression",),
    "standalone-ternary": ("standalone_ternary",),
    "incompatible-ternary": ("incompatible_ternary",),
    "static-called-on-instance": ("static_called_on_instance",),
    "missing-tool": ("missing_tool",),
    "redundant-static-unload": ("redundant_static_unload",),
    "redundant-await": ("redundant_await",),
    "missing-await": ("missing_await",),
    "assert-always-true": ("assert_always_true",),
    "assert-always-false": ("assert_always_false",),
    "integer-division": ("integer_division",),
    "narrowing": ("narrowing_conversion",),
    "int-as-enum-without-cast": ("int_as_enum_without_cast",),
    "int-as-enum-without-match": ("int_as_enum_without_match",),
    "enum-variable-without-default": ("enum_variable_without_default",),
    "empty-file": ("empty_file",),
    "unassigned-variable": ("unassigned_variable",),
    "unassigned-variable-op-assign": ("unassigned_variable_op_assign",),
    "unsafe-void-return": ("unsafe_void_return",),
    "native-clash": ("native_method_override",),
    "get-node-default-without-onready": ("get_node_default_without_onready",),
    "onready-with-export": ("onready_with_export",),
    "infer-variant": ("inference_on_variant",),
    "confusable-identifier": ("confusable_identifier",),
    "confusable-local-declaration": ("confusable_local_declaration",),
    "confusable-local-usage": ("confusable_local_usage",),
    "confusable-capture-reassignment": ("confusable_capture_reassignment",),
    "confusable-temporary-modification": ("confusable_temporary_modification",),
    "deprecated-keyword": ("deprecated_keyword",),
    "onready-with-cast": ("onready_with_cast",),
}
# error-severity diagnostics that are Godot warnings at level ERROR (they may be suppressed like warnings)
WARNING_AS_ERROR_CODES = {"native-clash", "get-node-default-without-onready", "onready-with-export", "infer-variant"}


def warning_names(d):
    """Godot warning names that a diagnostic `d` (gdast.Diag) belongs to; [] when it is not a Godot warning."""
    names = TAG_TO_WARNING.get(d.code)
    if names is None:
        # also accept a code that already is a Godot warning name with dashes
        n = d.code.replace("-", "_")
        return [n] if n in WARNING_SET and d.severity == "warning" else []
    if d.code == "infer-variant" and d.severity == "error":
        # only INFERENCE_ON_VARIANT is a warning-as-error; the "Cannot infer the type" errors are real errors
        return list(names) if "is being inferred from a Variant" in d.msg else []
    if d.code == "shadow":
        m = d.msg
        if "has the same name as a" in m:
            return ["shadowed_global_identifier"]
        if "in the base class" in m:
            return ["shadowed_variable_base_class"]
        return ["shadowed_variable"]
    return list(names)
