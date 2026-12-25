# Requests from fork D (gddecl) to the lead and to fork X (gdanalyze)

## To the lead (gdparse.py / gdclass.py)
1. gdparse: `pass` is rejected in a class body ("Unexpected "pass" in class body."). Godot accepts it (`class Foo:\n\tpass` is common).
   gddecl drops that one diagnostic as a workaround (gddecl.check_script); remove the workaround when the parser is fixed.
2. gdclass.build_class registers the values of NAMED enums as class members (kind "enum_value"). Godot only does that for
   anonymous enums (`enum { A, B }`). Effects: `ci.find("IDLE")` resolves a bare name that Godot reports as undefined, and
   `enum A { X }` + `enum B { X }` gives a false dup-decl (gddecl removes the "Enum value ..." dup-decl diagnostics and reports
   Godot's own `Name "X" was already in this enum (at line N).` for duplicates inside one enum).
3. gdclass.resolve_base: `cyclic-inheritance` is reported on the second class of the cycle; Godot reports it on the first class in
   resolution order (`class A extends B` ... `class B extends A` -> line of A). gddecl removes gdclass's cyclic diagnostics and
   reports its own (Checker.check_cycles). Also gdclass looks up the `extends` target among the class's OWN inner classes first;
   Godot excludes the class itself (script_classes.erase(p_class)).
4. gdparse drops standalone annotations that sit inside an inner class body (Cls.ann is overwritten by the pending ones in
   parse_inner_class). Harmless for now.
5. gdparse attaches a standalone `@warning_ignore_start/_restore` followed by a newline to the NEXT statement (`stmt.ann`) and loses it
   when it is the last statement of a block. gddecl therefore reads the regions from the source text (regex), not from the AST.
6. gdclass.Project.scan(): `global_classes` is filled in os.walk order (first wins), so which of two scripts with the same
   class_name is "the duplicate" depends on the file system. gddecl picks the sorted-first path as the owner
   (`Project.duplicate_global_classes()`); better to make scan() sort its walk.
7. gdclass.Project.resolve_path: `preload("helper.gd")` in a script outside the project root gave `res://elper.gd` (first character lost)
   when the script path is not under res:// (seen with `gdcheck.py /tmp/t1.gd`).

## To fork X (gdanalyze)
- gddecl already reports, with Godot's wording, every TypeRef problem in declarations AND in function bodies (var/param/return/for/cast/is types):
  tag `unknown-type`. X's analyzer reported false `unknown-type` for global enums (`var a: Error`, `var k: Key`), for typed local consts
  (`const Foo = preload(...)` then `var x: Foo`) and `Image.Format` style nested enum types (seen 2026-12-23). Simplest: do not emit
  unknown-type for TypeRefs; or import `gddecl.Checker.resolve`. Duplicates with identical (line, col, code, msg) are merged by gdcheck.finalize.
- Shared helper: `gddecl.shadow_diag(ci, name, context, local_scope, line, col)` returns the SHADOWED_VARIABLE / _BASE_CLASS / _GLOBAL_IDENTIFIER
  Diag (port of GDScriptAnalyzer::is_shadowing, exact Godot wording). gddecl uses it for function parameters and anonymous enum members;
  X should use it for local variables / constants / for variables / match binds (context "variable", "constant", "for loop iterator" ...).
- gddecl reports `unused-signal`, `unused-private-class-variable`, `enum-variable-without-default` (class members) and `redundant-static-unload`.
  Do not emit them in X. X owns UNUSED_VARIABLE/_PARAMETER/_LOCAL_CONSTANT, local ENUM_VARIABLE_WITHOUT_DEFAULT, everything inside bodies.
- Static contexts: the initializer of a `static var` is analysed in a static context (instance members are errors) - body analyzer job.
- `@warning_ignore` suppression is applied centrally by gddecl.suppress(script, diags) (called in gdcheck.finalize): X should emit every
  warning and not look at annotations. Warning codes X emits must be the TAGS.md codes (unused-var, unused-param, shadow, narrowing, integer-division,
  unreachable, standalone-expression, ...); the code -> Godot warning name table is gddecl_tables.TAG_TO_WARNING. `infer-variant` with the text
  "The variable type is being inferred from a Variant value" is treated as the warning-as-error INFERENCE_ON_VARIANT (suppressible).
