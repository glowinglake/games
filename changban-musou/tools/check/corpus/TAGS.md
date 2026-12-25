# Corpus tags (Godot 4.8-stable GDScript). Ground truth: tools/check/data/src_ref/modules__gdscript__*.cpp
Marker syntax: a trailing comment on the line where Godot reports the problem:
`# EXPECT: error <tag>`, `# EXPECT: warning <tag>`, `# EXPECT: runtime <tag>` (runtime/ folder only: Godot loads the script, the failure comes at run time).
`# ALLOW: error` on a line tolerates extra errors there (Godot itself cascades). For files with tag `syntax`, `indent` or `cyclic-inheritance` all extra errors after the marked line are tolerated.
Several diagnostics of Godot may share one line (for example a second "cannot infer" error); the runner only requires the marked tag on the marked line.
Severity `error` = Godot refuses to load the script (parser/analyzer error, or a warning whose default level is ERROR: INFERENCE_ON_VARIANT, NATIVE_METHOD_OVERRIDE, GET_NODE_DEFAULT_WITHOUT_ONREADY, ONREADY_WITH_EXPORT).
Severity `warning` = only warnings whose default level is WARN in 4.8 (gdscript_warning.h `default_warning_levels`). IGNORE-by-default warnings (UNSAFE_*, UNTYPED_DECLARATION, INFERRED_DECLARATION, RETURN_VALUE_DISCARDED, MISSING_AWAIT) must NOT be reported.

## Errors
syntax | error | Parser/tokenizer messages: `Expected ":" after "if" condition, found "Newline" instead.`, `Expected closing ")" after call arguments.`, `Invalid escape in string.`, `Expected statement, found "else" instead.`, `Unexpected "?" in source...`, `"yield" was removed in Godot 4...`, `The "onready"/"export" keyword was removed in Godot 4...`, `Nested typed collections are not supported.`, `Cannot have mandatory parameters after optional parameters.`, `Signal parameters cannot have a default value.`, `Expected type specifier after "is".`, `Expected return type or "void" after "->".`, `Expected initializer after constant name.`, `Assignment is not allowed inside an expression.`
indent | error | `Mixed use of tabs and spaces for indentation.`, `Used space character for indentation instead of tab as used before in the file.`, `Unindent doesn't match the previous indentation level.`
loop-control | error | `Cannot use "break" outside of a loop.` / `Cannot use "continue" outside of a loop.`
undefined-identifier | error | `Identifier "%s" not declared in the current scope.` (also: use before declaration, out of scope)
unknown-function | error | `Function "%s()" not found in base self.` / `Static function "%s()" not found in base "%s".` (calls on `self`/implicit self and on user class metatypes)
unknown-member | error | `Function "%s()" not found in base %s.` / `Cannot find member "%s" in base "%s".` ONLY for builtin-typed values (Vector3, Array, String, ...), builtin metatypes (`Vector3.FOO`) and user class metatypes (`Inner.B`). NOT for typed native/script object vars (see runtime/).
unknown-type | error | `Could not find type "%s" in the current scope.`, `Could not find base class "%s".`
bad-path | error | `Preload file "%s" does not exist.`, `Preloaded path must be a constant string.`, `Could not resolve super class path "%s".`
enum-misuse | error | `Cannot find member "%s" in base "%s".` (enum), `Enum values must be integers.`, `Enum values must be constant.`, `Cannot use another enum element before it was declared.`
dup-decl | error | `%s "%s" has the same name as a previously declared %s.`, `There is already a variable named "%s" declared in this scope.`, `Parameter with name "%s" was already declared for this function.`, `Name "%s" was already in this enum`, `"class_name" can only be used once.`
dup-key | error | `Key "%s" was already used in this dictionary (at line %d).`
class-name-clash | error | `Class "%s" hides a native class.` / `hides a built-in type.` / `hides a global script class.`
member-redefined | error | `Member "%s" redefined (original in native class '%s')`, `The member "%s" shadows a native class.`, `The member "%s" already exists in parent class %s.`
arg-count | error | `Too few arguments for "%s()" call. Expected at least %d but received %d.` / `Too many arguments ... Expected at most %d ...` / constructor variants / `Invalid call for "range()" function. Expected at least 1 argument, none given.`
arg-type | error | `Invalid argument for "%s()" function: argument %d should be "%s" but is "%s".`, `Cannot pass a value of type "%s" as "%s".`, `No constructor of "%s" matches the signature "%s".`, `Invalid argument for "%s()" constructor...`
assign-type | error | `Cannot assign a value of type %s to variable "%s" with specified type %s.`, `Cannot assign a value of type "%s" as "%s".`, `Value of type "%s" cannot be assigned to a variable of type "%s".`
typed-array | error | `Cannot include a value of type "%s" as "%s".` / `Cannot have an element of type "%s" in an array of type "Array[%s]".`
typed-dict | error | `Cannot include a value ...` / `Cannot have a key/value of type ... in a dictionary of type ...` / `Invalid index type "int" for a base of type "Dictionary[String, int]".`
infer-variant | error | INFERENCE_ON_VARIANT: `The variable type is being inferred from a Variant value, so it will be typed as Variant. (Warning treated as error.)`; also `Cannot infer the type of "%s" variable because the value doesn't have a set type.` / `...because the value is "null".`
return-type | error | `Cannot return value of type "%s" because the function return type is "%s".`, `Cannot return a value of type "%s" as "%s".`, `Constructor cannot have an explicit return type.`
void-return-value | error | `A void function cannot return a value.`, `Constructor cannot return a value.`
void-value-use | error | `Cannot get return value of call to "%s()" because it returns "void".`
missing-return | error | `Not all code paths return a value.` (reported on the function's return type, i.e. the `func` line). `while true:` does NOT count as a return.
override-sig | error | `The function signature doesn't match the parent. Parent signature is "%s".` (TOOLS_ENABLED builds: editor)
native-clash | error | NATIVE_METHOD_OVERRIDE as error: `The method "%s()" overrides a method from native class "%s". This won't be called by the engine and may not work as expected. (Warning treated as error.)`
static-instance | error | `Cannot access non-static variable "%s" from the static function "%s()".`, `Cannot call non-static function ...`, `Cannot use "self" inside a static function.`, `Cannot use shorthand "get_node()" notation ("$") in a static function.`, `Cannot call non-static function "%s()" on the class "%s" directly. Make an instance instead.`
get-node-misuse | error | `Cannot use shorthand "get_node()" notation ("$") on a class that isn't a node.`
get-node-default-without-onready | error | GET_NODE_DEFAULT_WITHOUT_ONREADY as error: `The default value uses "$" which won't return nodes in the scene tree before "_ready()" is called. Use the "@onready" annotation to solve this. (Warning treated as error.)`
onready-with-export | error | ONREADY_WITH_EXPORT as error: `"@onready" will set the default value after "@export" takes effect and will override it. (Warning treated as error.)`
const-expr | error | `Assigned value for constant "%s" isn't a constant expression.`
const-assign | error | `Cannot assign a new value to a constant.`
readonly-prop | error | `Cannot assign a new value to a read-only property.`
operator | error | `Invalid operands "%s" and "%s" for "%s" operator.`, `Invalid operands to operator %s, %s and %s.`, `Invalid operand of type "%s" for unary operator "%s".`, `Invalid operands "%s" and "%s" for assignment operator.`, `Division by zero error in operator '/'.`
subscript | error | `Cannot use subscript operator on a base of type "%s".`, `Invalid index type "%s" for a base of type "%s".`, `Cannot get index "%s" from "%s".`
not-callable | error | `Member "%s" is not a function.`, `Name "%s" called as a function but is a "%s".`, `Name "%s" is a Callable. You can call it with "%s.call()" instead.`
cast | error | `Invalid cast. Cannot convert from "%s" to "%s".`
type-test | error | `Expression is of type "%s" so it can't be of type "%s".`
iterate | error | `Unable to iterate on value of type "%s".`, `Unable to iterate on value of type "%s" with variable of type "%s".`
await-misuse | error | `Function "%s()" is a coroutine, so it must be called with "await".`
self-free | error | `Calling "self.free()" can lead to bugs and crashes. Consider using "queue_free()" instead.`
abstract-new | error | `Cannot construct native class "%s" because it is an engine singleton.`, `Native class "%s" cannot be constructed as it is abstract.`, `Invalid constructor "Object()", use "Object.new()" instead.`
annotation-misuse | error | `"@onready" can only be used in classes that inherit "Node".`, `Annotation "%s" cannot be applied to a static variable / a constant.`, `Unrecognized annotation: "%s".`, `"@tool" annotation can only be used once.`, `Annotation "%s" requires at least %d arguments, but %d were given.`, `Invalid warning name: "%s".`, `Invalid argument for annotation "%s": argument %d should be "%s" but is "%s".`
export-type | error | `Export type can only be built-in, a resource, a node, or an enum.`, `Cannot use simple "@export" annotation with variable without type or initializer, since type can't be inferred.`, `Annotation "@export_range" requires a variable of type "int" or "float"...`
match-pattern | error | `Cannot use a variable bind with multiple patterns.`, `Expression in match pattern must be a constant expression, an identifier, or an attribute access ("A.B").`
lambda | error | `Standalone lambdas cannot be accessed. Consider assigning it to a variable.`
cyclic-inheritance | error | `Cyclic inheritance.` (reported on the `class A extends B:` line of the first class resolved)
property-accessor | error | `Setter "%s" not found.` / `Getter "%s" not found.`
super-misuse | error | `Cannot call the parent class' virtual function "%s()" because it hasn't been defined.` (e.g. `super._ready()` on a Node)
builtin-as-value | error | `Builtin type cannot be used as a name on its own.`

## Warnings (default level WARN)
shadow | warning | SHADOWED_VARIABLE / SHADOWED_VARIABLE_BASE_CLASS / SHADOWED_GLOBAL_IDENTIFIER (`The local variable "x" is shadowing an already-declared ...`)
unused-var | warning | UNUSED_VARIABLE
unused-param | warning | UNUSED_PARAMETER
unused-signal | warning | UNUSED_SIGNAL
unused-local-constant | warning | UNUSED_LOCAL_CONSTANT
integer-division | warning | INTEGER_DIVISION
narrowing | warning | NARROWING_CONVERSION
unreachable | warning | UNREACHABLE_CODE
unreachable-pattern | warning | UNREACHABLE_PATTERN
standalone-expression | warning | STANDALONE_EXPRESSION
standalone-ternary | warning | STANDALONE_TERNARY
incompatible-ternary | warning | INCOMPATIBLE_TERNARY
assert-always-true | warning | ASSERT_ALWAYS_TRUE
assert-always-false | warning | ASSERT_ALWAYS_FALSE
int-as-enum-without-cast | warning | INT_AS_ENUM_WITHOUT_CAST
enum-variable-without-default | warning | ENUM_VARIABLE_WITHOUT_DEFAULT
static-called-on-instance | warning | STATIC_CALLED_ON_INSTANCE
redundant-await | warning | REDUNDANT_AWAIT
redundant-static-unload | warning | REDUNDANT_STATIC_UNLOAD
empty-file | warning | EMPTY_FILE
unassigned-variable-op-assign | warning | UNASSIGNED_VARIABLE_OP_ASSIGN

## Runtime-only (corpus/runtime/): the analyzer accepts them; Godot raises at run time
unknown-member | runtime | method/property of a typed native/script object var or of `self` that does not exist (analyzer only has the IGNORE-by-default UNSAFE_METHOD_ACCESS / UNSAFE_PROPERTY_ACCESS)
return-type | runtime | bare `return` in a `-> int` function (the analyzer treats null as convertible)
unknown-signal | runtime | `emit_signal("no_such_signal")` with a literal
typed-array | runtime | appending/converting a wrong-typed value into `Array[T]` when the source is untyped
operator | runtime | Variant + Variant of incompatible types
null-call | runtime | method call on a `null` value

## Facts worth knowing (all read from the 4.8 source)
- Constants: `can_convert_strict` allows int<->float<->bool, String<->StringName<->NodePath, Vector2<->Vector2i (same for 3/4, Rect2, Transform), Color <- String/int, Array<->Packed*Array. `x -> null` target is always accepted; `null -> builtin` is only an error for a CONSTANT null literal (`var x: int = null`, `return null`).
- A float literal/constant into an int slot only warns (NARROWING_CONVERSION). An int into an enum variable warns (INT_AS_ENUM_WITHOUT_CAST).
- `x as T` is parsed with PREC_CAST, weaker than `+`: `a + b as int` is `(a + b) as int`.
- Typed collection element types cannot be nested (`Array[Array[int]]`, `Dictionary[String, Array[int]]`): parse error.
- Calling a coroutine without `await` as a statement is only MISSING_AWAIT (ignored by default); using its value is an error.
- Signal declaration arity is never checked at analysis time (`emit`, `connect`).
- ONREADY_WITH_CAST exists in gdscript_warning.h but 4.8 never emits it: `@onready var x := $N as Node3D` is clean.
- Override signature check (`override-sig`) needs TOOLS_ENABLED (the editor build the user runs).
