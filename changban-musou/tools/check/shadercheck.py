#!/usr/bin/env python3
"""shadercheck: static checker for Godot 4.8 .gdshader / .gdshaderinc files (no engine needed).

It is a port of the real compiler (servers/rendering/shader_language.cpp, shader_preprocessor.cpp, shader_types.cpp of
Godot 4.8-stable, see data/SOURCES.md). The tables come from data/shader_api.json (made by gen_shader_api.py).
Like the engine, it stops at the first error of a shader (one error per shader), and it reports the line the engine reports.

API
    check_file(path, project_root=None) -> list[Diag]       one shader (and the includes it uses)
    check_project(project_root) -> list[Diag]               every shader and include of a project (+ shader parameter names in scripts)
    check_scripts(project_root, uniforms=None) -> list[Diag] set_shader_parameter(...) names against the real uniforms
CLI
    python3 tools/check/shadercheck.py next/game|file.gdshader [--no-scripts] [--all-errors] [--json] [-q]
    (--all-errors: like the engine each shader stops at its first error, unless the error is inside a function body: then
     the checker skips that function and reports the first error of the next broken function too; later errors may be consequences.)
Diag: path, line (1 based), col (always 1), severity ('error' | 'warning'), code (short tag), msg.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
API_PATH = os.path.join(HERE, "data", "shader_api.json")

with open(API_PATH, encoding="utf-8") as _f:
    API = json.load(_f)

# ---------------------------------------------------------------------------------------------------------------------
# Data types (same order as the engine enum, the arithmetic below depends on that order)
# ---------------------------------------------------------------------------------------------------------------------
TYPE_NAMES = API["types"]
(T_VOID, T_BOOL, T_BVEC2, T_BVEC3, T_BVEC4, T_INT, T_IVEC2, T_IVEC3, T_IVEC4, T_UINT, T_UVEC2, T_UVEC3, T_UVEC4,
 T_FLOAT, T_VEC2, T_VEC3, T_VEC4, T_MAT2, T_MAT3, T_MAT4, T_SAMPLER2D, T_ISAMPLER2D, T_USAMPLER2D, T_SAMPLER2DARRAY,
 T_ISAMPLER2DARRAY, T_USAMPLER2DARRAY, T_SAMPLER3D, T_ISAMPLER3D, T_USAMPLER3D, T_SAMPLERCUBE, T_SAMPLERCUBEARRAY,
 T_SAMPLEREXT, T_STRUCT, T_MAX) = range(34)
TYPE_BY_NAME = {n: i for i, n in enumerate(TYPE_NAMES)}
assert TYPE_NAMES[T_SAMPLEREXT] == "samplerExternalOES" and TYPE_NAMES[T_STRUCT] == "struct"

_SCALAR = [T_VOID, T_BOOL, T_BOOL, T_BOOL, T_BOOL, T_INT, T_INT, T_INT, T_INT, T_UINT, T_UINT, T_UINT, T_UINT,
           T_FLOAT, T_FLOAT, T_FLOAT, T_FLOAT, T_FLOAT, T_FLOAT, T_FLOAT, T_FLOAT, T_INT, T_UINT, T_FLOAT, T_INT, T_UINT,
           T_FLOAT, T_INT, T_UINT, T_FLOAT, T_FLOAT, T_FLOAT, T_VOID]
_CARD = [0, 1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4, 1, 2, 3, 4, 4, 9, 16] + [1] * 13
assert len(_SCALAR) == T_MAX and len(_CARD) == T_MAX


def scalar_type(t):
    return _SCALAR[t]


def cardinality(t):
    return _CARD[t]


def is_sampler(t):
    return T_MAT4 < t < T_STRUCT


def type_name(t, struct_name=""):
    if t == T_STRUCT and struct_name:
        return struct_name
    return TYPE_NAMES[t]


PI_VALUES = {"PI": 3.14159265358979323846, "TAU": 6.28318530717958647692, "E": 2.71828182845904523536}


class Diag:
    __slots__ = ("path", "line", "col", "severity", "code", "msg")

    def __init__(self, path, line, severity, code, msg, col=1):
        self.path = path
        self.line = line
        self.col = col
        self.severity = severity
        self.code = code
        self.msg = msg

    def __repr__(self):
        return "Diag(%s:%s %s [%s] %s)" % (self.path, self.line, self.severity, self.code, self.msg)

    def __str__(self):
        return "%s:%s: %s [%s] %s" % (self.path, self.line, self.severity, self.code, self.msg)


class ShaderError(Exception):
    """The first error of a compile; carries the message the engine would print and a tag."""

    def __init__(self, msg, line, code=None):
        Exception.__init__(self, msg)
        self.msg = msg
        self.line = line
        self.code = code or classify(msg)


# Tag for a message: first matching rule wins.
_TAG_RULES = [
    (r"^Unknown identifier in expression", "undefined-identifier"),
    (r"^Invalid arguments to (unary )?operator|^Invalid argument to ternary|^Invalid base type for increment", "operator-types"),
    (r"^Invalid assignment of", "type-mismatch"),
    (r"^No matching function|^Invalid arguments for the built-in|^Too (few|many) arguments|^Invalid (number of )?arguments? (type )?when calling stage|^Expected integer constant within|Argument \d+ of function|^A constant value cannot be passed|cannot be passed for the|^Varying '.*' cannot be passed|^Built-in function .* only supported|^Built-in function .* is not supported", "function-args"),
    (r"^No matching constructor", "constructor"),
    (r"^Invalid member for|^Cannot combine symbols|^Expected an identifier as a member", "member"),
    (r"^Redefinition of 'render|^Redefinition of render mode|^Redefinition of stencil|^Invalid render mode|^Invalid stencil mode|^Duplicated render mode|^Duplicated stencil|^Expected an identifier for (render|stencil)", "render-mode"),
    (r"^Redefinition of '|^Redefinition of hint|^Redefinition of (filter|repeat)", "redefinition"),
    (r"hint|^Duplicated (filter|repeat|property usage)|^Source color|^Range hint|^Enum hint|source_color|instance_index|Can only specify|^Duplicated hint", "hint"),
    (r"^Assignment to uniform", "assign-uniform"),
    (r"^Constants cannot be modified|^Assignment to constant expression|^Assignment to function|^Swizzling assignment", "assign-readonly"),
    (r"^Varying|^Varyings|varying|Varyings", "varying"),
    (r"^Using 'return'|'return'|^Expected return|function cannot return|^Expected at least one 'return'", "return"),
    (r"discard", "discard"),
    (r"^'break'|^'continue'|is not allowed outside", "loop-control"),
    (r"^Recursion is not allowed", "recursion"),
    (r"cannot be used within the 'vertex' processor|processor function \(which", "stage-restricted"),
    (r"^Division by zero|^Modulo by zero", "division-by-zero"),
    (r"^Expected a boolean expression|^The middle expression is expected to have a boolean", "condition"),
    (r"^Expected constant expression|^Expected a constant expression|^Expected initialization of constant|^Expected constant expression for argument|^Expected constant expression after", "const-expr"),
    (r"array|Array|Index \[|^Unknown array size|^Only integer expressions are allowed for indexing|can't be indexed", "array"),
    (r"struct|Struct", "struct"),
    (r"precision", "precision"),
    (r"shader type|shader_type|Valid types are", "shader-type"),
    (r"^Function '.*' expects no arguments|^Function '.*' must be of 'void'|can't be called from source code", "main-function"),
    (r"^Global uniform", "global-uniform"),
    (r"include|Include|Macro|macro|directive|Unmatched|Cyclic|^Invalid path|Condition evaluation|^Missing condition|^Unknown directive|Invalid symbols placed|pragma|'##'", "preprocessor"),
    (r"^Expected a boolean expression|^Expected an integer|^Expected a '[^']+' (after|in)|^Expected a '|^Expected ','|^Expected an?|^Unexpected|^Invalid token|^Tokenizer|^Invalid \(|numeric constant|^EOF reached|^Void value|^Unexpected end", "syntax"),
]
_TAG_RULES = [(re.compile(p), t) for p, t in _TAG_RULES]


def classify(msg):
    for rx, tag in _TAG_RULES:
        if rx.search(msg):
            return tag
    return "syntax"


# ---------------------------------------------------------------------------------------------------------------------
# Preprocessor (servers/rendering/shader_preprocessor.cpp)
# ---------------------------------------------------------------------------------------------------------------------
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class PPError(Exception):
    def __init__(self, msg, path, line):
        Exception.__init__(self, msg)
        self.msg = msg
        self.path = path
        self.line = line


class Define:
    __slots__ = ("args", "body", "builtin")

    def __init__(self, body, args=None, builtin=False):
        self.body = body
        self.args = args
        self.builtin = builtin


def strip_comments(text, path):
    """ShaderPreprocessor::CommentRemover: drop // and /* */ comments, keep every newline. A '"' toggles 'inside a string'
    (no escapes, may span lines) and comments are not recognised inside strings, exactly as the engine does."""
    out = []
    i = 0
    n = len(text)
    line = 0
    strings_open = 0
    while i < n:
        c = text[i]
        i += 1
        if c == '"':
            strings_open = 1 if strings_open <= 0 else 0
            out.append(c)
        elif c == "/" and strings_open == 0:
            p = text[i] if i < n else ""
            if p == "/":
                while i < n:     # advance('\n')
                    ch = text[i]
                    i += 1
                    if ch == "\n":
                        line += 1
                        out.append("\n")
                        break
            elif p == "*":
                i += 1
                open_line = line
                closed = False
                while i < n:
                    ch = text[i]
                    i += 1
                    if ch == "\n":
                        line += 1
                        out.append("\n")
                    if ch == "*" and i < n and text[i] == "/":
                        i += 1
                        closed = True
                        break
                if not closed:
                    raise PPError("Block comment mismatch", path, open_line + 1)
            else:
                out.append(c)
        elif c == "*" and strings_open == 0:
            if i < n and text[i] == "/":
                raise PPError("Block comment mismatch", path, line + 1)
            out.append(c)
        elif c == "\n":
            line += 1
            out.append(c)
        else:
            out.append(c)
    return "".join(out)


class Preprocessor:
    def __init__(self, project_root, rendering_method="forward_plus"):
        self.root = project_root
        self.defines = {}
        self.included = set()
        self.stack = []
        self.out = []      # list of (text, path, line)
        self.includes = []  # absolute paths of every include (order of first appearance)
        self.depth = 0
        self.defines["CURRENT_RENDERER"] = Define({"forward_plus": "2", "mobile": "1"}.get(rendering_method, "0"), None, True)
        self.defines["RENDERER_COMPATIBILITY"] = Define("0", None, True)
        self.defines["RENDERER_MOBILE"] = Define("1", None, True)
        self.defines["RENDERER_FORWARD_PLUS"] = Define("2", None, True)

    # -- helpers --------------------------------------------------------------------------------------------------
    def resolve(self, inc, cur_path):
        if inc.startswith("res://"):
            return os.path.normpath(os.path.join(self.root, inc[6:]))
        if os.path.isabs(inc):
            return os.path.normpath(inc)
        return os.path.normpath(os.path.join(os.path.dirname(cur_path), inc))

    def run(self, path, text=None):
        if text is None:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        self.process(path, text)
        return self.out

    def process(self, path, text):
        text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        text = strip_comments(text, path)
        raw = text.split("\n")
        self.stack.append(path)
        cond = []   # [parent_active, taken, else_seen, active]
        i = 0
        active = True
        while i < len(raw):
            lineno = i + 1
            line = raw[i]
            stripped = line.lstrip()
            extra = 0
            if stripped.startswith("#"):
                # join continuation lines
                while line.rstrip().endswith("\\") and i + 1 + extra < len(raw):
                    line = line.rstrip()[:-1] + " " + raw[i + 1 + extra]
                    extra += 1
                stripped = line.lstrip()
                self.directive(stripped[1:].strip(), path, lineno, cond)
                active = all(c[3] for c in cond)
                for k in range(extra + 1):
                    self.out.append(("", path, lineno + k))
                i += extra + 1
                continue
            if active:
                # a '#' after other symbols is an error in the engine
                if "#" in line and not _in_string(line, line.index("#")):
                    raise PPError("Invalid symbols placed before directive.", path, lineno)
                self.out.append((self.expand(line, path, lineno) if self.defines and stripped else line, path, lineno))
            else:
                self.out.append(("", path, lineno))
            i += 1
        if cond:
            raise PPError("Unmatched conditional statement.", path, len(raw))
        self.stack.pop()

    # -- directives -----------------------------------------------------------------------------------------------
    def directive(self, body, path, line, cond):
        m = re.match(r"([A-Za-z_]+)\s*(.*)$", body)
        if not m:
            if not body:
                raise PPError("Unknown directive.", path, line)
            raise PPError("Unknown directive.", path, line)
        name, rest = m.group(1), m.group(2).strip()
        active = all(c[3] for c in cond)
        if name in ("if", "ifdef", "ifndef"):
            if not active:
                cond.append([False, True, False, False])  # skipped parent: never active
                return
            if name == "if":
                ok = self.eval_condition(rest, path, line)
            else:
                label = _IDENT.match(rest)
                if not label:
                    raise PPError("Invalid macro name.", path, line)
                if rest[label.end():].strip():
                    raise PPError("Invalid '%s' directive." % name, path, line)
                ok = (label.group(0) in self.defines) == (name == "ifdef")
            cond.append([True, ok, False, ok])
        elif name == "elif":
            if not cond or cond[-1][2]:
                raise PPError("Unmatched 'elif' directive.", path, line)
            c = cond[-1]
            if not c[0]:
                return
            if c[1]:
                c[3] = False
                return
            ok = self.eval_condition(rest, path, line)
            c[1] = ok
            c[3] = ok
        elif name == "else":
            if not cond or cond[-1][2]:
                raise PPError("Unmatched 'else' directive.", path, line)
            if rest:
                raise PPError("Invalid 'else' directive.", path, line)
            c = cond[-1]
            c[2] = True
            c[3] = c[0] and not c[1]
            c[1] = True
        elif name == "endif":
            if not cond:
                raise PPError("Unmatched 'endif' directive.", path, line)
            if rest:
                raise PPError("Invalid 'endif' directive.", path, line)
            cond.pop()
        elif not active:
            return
        elif name == "define":
            m2 = re.match(r"([A-Za-z_][A-Za-z0-9_]*)(\(([^)]*)\))?\s*(.*)$", rest)
            if not m2:
                raise PPError("Invalid macro name.", path, line)
            label, args, defbody = m2.group(1), m2.group(3), m2.group(4).strip()
            if label in self.defines:
                raise PPError("Macro redefinition.", path, line)
            arglist = None
            if m2.group(2) is not None:
                arglist = [a.strip() for a in args.split(",")] if args.strip() else []
                for a in arglist:
                    if not _IDENT.fullmatch(a):
                        raise PPError("Invalid argument name.", path, line)
            if defbody.startswith("##"):
                raise PPError("'##' must not appear at beginning of macro expansion.", path, line)
            if defbody.endswith("##"):
                raise PPError("'##' must not appear at end of macro expansion.", path, line)
            self.defines[label] = Define(defbody, arglist)
        elif name == "undef":
            label = _IDENT.fullmatch(rest)
            if not label:
                raise PPError("Invalid 'undef' directive.", path, line)
            d = self.defines.get(rest)
            if d is not None:
                if d.builtin:
                    raise PPError("Cannot use 'undef' on built-in define.", path, line)
                del self.defines[rest]
        elif name == "error":
            raise PPError(rest or " ", path, line)
        elif name == "pragma":
            if rest == "disable_preprocessor":
                return  # approximated: the rest of the file would be passed through untouched
            raise PPError("Invalid 'pragma' directive.", path, line)
        elif name == "include":
            m3 = re.match(r'"([^"]*)"\s*$', rest)
            if not m3 or not m3.group(1):
                raise PPError("Invalid path.", path, line)
            self.include(m3.group(1), path, line)
        else:
            raise PPError("Unknown directive.", path, line)

    def include(self, inc, path, line):
        full = self.resolve(inc, path)
        if not os.path.isfile(full):
            raise PPError("Shader include file does not exist: " + (inc if inc.startswith("res://") else "res://" + os.path.relpath(full, self.root)), path, line)
        if full in self.stack:
            raise PPError("Cyclic include found: " + inc, path, line)
        if full in self.included:
            return
        self.included.add(full)
        self.includes.append(full)
        self.depth += 1
        if self.depth > 25:
            raise PPError("Shader max include depth exceeded.", path, line)
        with open(full, encoding="utf-8", errors="replace") as f:
            text = f.read()
        self.process(full, text)
        self.depth -= 1

    # -- #if expression ------------------------------------------------------------------------------------------------
    def eval_condition(self, expr, path, line):
        if not expr:
            raise PPError("Missing condition.", path, line)

        def defined(m):
            name = m.group(1) or m.group(2)
            return "1" if name in self.defines else "0"
        expr = re.sub(r"\bdefined\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)|\bdefined\s+([A-Za-z_][A-Za-z0-9_]*)", defined, expr)
        if re.search(r"\bdefined\b", expr):
            raise PPError("Invalid macro name.", path, line)
        expr = self.expand(expr, path, line)
        e = expr.replace("&&", " and ").replace("||", " or ")
        e = re.sub(r"!(?!=)", " not ", e)
        e = re.sub(r"\btrue\b", "True", e)
        e = re.sub(r"\bfalse\b", "False", e)
        left = re.sub(r"\b(True|False|and|or|not)\b", "", e)
        if _IDENT.search(left):
            raise PPError("Condition evaluation error.", path, line)
        if not re.fullmatch(r"[0-9a-fA-FxX.\s()+\-*/%<>=!&|^~TrueFalsandotr]*", e):
            raise PPError("Condition evaluation error.", path, line)
        e = re.sub(r"(?<![0-9a-zA-Z.])(\d+)/(\d+)", r"\1//\2", e)
        try:
            val = eval(e, {"__builtins__": {}}, {})  # whitelist checked above
        except Exception:
            raise PPError("Condition evaluation error.", path, line)
        return bool(val)

    # -- macro expansion ------------------------------------------------------------------------------------------------
    def expand(self, text, path, line, depth=0):
        if not self.defines or "\"" in text and False:
            return text
        if depth > 32:
            raise PPError("Macro expansion limit exceeded.", path, line)
        out = []
        i = 0
        n = len(text)
        changed = False
        while i < n:
            c = text[i]
            if c == '"':
                j = text.find('"', i + 1)
                j = n - 1 if j < 0 else j
                out.append(text[i:j + 1])
                i = j + 1
                continue
            m = _IDENT.match(text, i) if (c.isalpha() or c == "_") else None
            if not m:
                # skip numbers wholesale (so 1e5, 0xFF are not split into identifiers)
                if c.isdigit():
                    j = i
                    while j < n and (text[j].isalnum() or text[j] in "._"):
                        j += 1
                    out.append(text[i:j])
                    i = j
                else:
                    out.append(c)
                    i += 1
                continue
            word = m.group(0)
            d = self.defines.get(word)
            if d is None:
                out.append(word)
                i = m.end()
                continue
            if d.args is None:
                out.append(self.expand(d.body, path, line, depth + 1) if d.body else "")
                i = m.end()
                changed = True
                continue
            # function-like macro
            j = m.end()
            while j < n and text[j] in " \t":
                j += 1
            if j >= n or text[j] != "(":
                out.append(word)
                i = m.end()
                continue
            args, j = self.parse_macro_args(text, j, path, line)
            if len(args) == 1 and args[0].strip() == "" and not d.args:
                args = []
            if len(args) != len(d.args):
                raise PPError("Invalid macro argument count.", path, line)
            body = d.body
            if d.args:
                amap = {a: self.expand(v.strip(), path, line, depth + 1) for a, v in zip(d.args, args)}
                body = _IDENT.sub(lambda mm: amap.get(mm.group(0), mm.group(0)), body)
            body = re.sub(r"\s*##\s*", "", body)
            out.append(self.expand(body, path, line, depth + 1))
            i = j
            changed = True
        return "".join(out)

    def parse_macro_args(self, text, j, path, line):
        depth = 0
        args = []
        cur = []
        n = len(text)
        k = j
        while k < n:
            c = text[k]
            if c == "(":
                depth += 1
                if depth > 1:
                    cur.append(c)
            elif c == ")":
                depth -= 1
                if depth == 0:
                    args.append("".join(cur))
                    return args, k + 1
                cur.append(c)
            elif c == "," and depth == 1:
                args.append("".join(cur))
                cur = []
            else:
                cur.append(c)
            k += 1
        raise PPError("Invalid macro argument list.", path, line)


def _in_string(line, idx):
    return line[:idx].count('"') % 2 == 1


# ---------------------------------------------------------------------------------------------------------------------
# Tokenizer (ShaderLanguage::_get_token)
# ---------------------------------------------------------------------------------------------------------------------
KEYWORDS = {}
for _k in API["keywords"]:
    KEYWORDS[_k["text"]] = _k
TYPE_TOKENS = {n: i for i, n in enumerate(TYPE_NAMES) if i < T_STRUCT}  # 'void' .. 'samplerExternalOES'
HINT_TOKENS = {k["text"] for k in API["keywords"] if k["token"].startswith(("HINT_", "FILTER_", "REPEAT_")) or k["token"] in ("HINT_NO_STORAGE", "HINT_NO_EDITOR")}
PRECISION_TOKENS = {"lowp", "mediump", "highp"}
INTERP_TOKENS = {"flat", "smooth"}
ARG_QUAL_TOKENS = {"in", "out", "inout"}


class Tok:
    """type: 'ident', 'int', 'uint', 'float', 'string', 'eof', 'error', keyword text, or operator text."""
    __slots__ = ("type", "text", "const", "line")

    def __init__(self, type_, text, const, line):
        self.type = type_
        self.text = text
        self.const = const
        self.line = line

    def __repr__(self):
        return "Tok(%s,%r)" % (self.type, self.text)


def _is_ident_char(c):
    return c.isalnum() and c.isascii() or c == "_"


_OPS3 = ("<<=", ">>=")
_OPS2 = ("==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "++", "--")
_OPS1 = "<>=!{}[](),;?:^~&|*+-%/."


def tokenize(lines):
    """lines: list of preprocessed line strings (1 based line numbers = index+1). Returns list of Tok (ends with eof)."""
    toks = []
    for ln, text in enumerate(lines, 1):
        i = 0
        n = len(text)
        while i < n:
            c = text[i]
            if c in " \t\r\n\f\v":
                i += 1
                continue
            nxt = text[i + 1] if i + 1 < n else ""
            if c == '"':
                j = i + 1
                content = []
                prev_bs = False
                err = None
                while True:
                    if j >= n:
                        err = "EOF reached before string termination." if ln == len(lines) else "Unexpected end of string."
                        break
                    ch = text[j]
                    if ch == '"':
                        if prev_bs:
                            content.append('"')
                            prev_bs = False
                        else:
                            break
                    elif ch == "\\":
                        if prev_bs:
                            content.append("\\")
                        prev_bs = not prev_bs
                    else:
                        if not prev_bs:
                            content.append(ch)
                        else:
                            err = "Only \\\" and \\\\ escape characters supported."
                            break
                    j += 1
                if err:
                    toks.append(Tok("error", err, None, ln))
                    i = n
                else:
                    toks.append(Tok("string", "".join(content), None, ln))
                    i = j + 1
                continue
            if c.isdigit() or (c == "." and nxt.isdigit()):
                tok, i = _number(text, i, ln)
                toks.append(tok)
                continue
            if c == "." :
                toks.append(Tok(".", ".", None, ln))
                i += 1
                continue
            if _is_ident_char(c):
                j = i
                while j < n and _is_ident_char(text[j]):
                    j += 1
                word = text[i:j]
                i = j
                if word in KEYWORDS:
                    toks.append(Tok(word, word, None, ln))
                else:
                    toks.append(Tok("ident", word.replace("dus_", "_"), None, ln))
                continue
            three = text[i:i + 3]
            two = text[i:i + 2]
            if three in _OPS3:
                toks.append(Tok(three, three, None, ln))
                i += 3
            elif two in _OPS2:
                toks.append(Tok(two, two, None, ln))
                i += 2
            elif c in _OPS1:
                toks.append(Tok(c, c, None, ln))
                i += 1
            elif c == "@":
                toks.append(Tok("error", "Invalid include enter/exit hint token (@@> and @@<)", None, ln))
                i = n
            else:
                msg = "Tokenizer: Unknown character #%d" % ord(c)
                if ord(c) > 32:
                    msg += ": '%s'" % c
                toks.append(Tok("error", msg, None, ln))
                i = n
    toks.append(Tok("eof", "", None, max(1, len(lines))))
    return toks


_RE_FLOAT = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_RE_INT = re.compile(r"[+-]?\d+$")
_RE_HEX = re.compile(r"0[xX][0-9a-fA-F]+$")


def _number(text, i, ln):
    """Port of the numeric constant scanner. Returns (Tok, next_index)."""
    n = len(text)
    hexa = period = exponent = float_suffix = uint_suffix = end_suffix = False
    case = "all"
    luts = {
        "all": set(".xefu-+"),
        "hexa_period": set("efu"),
        "exponent": set("f-+"),
        "sign_after_exp": set("f"),
        "none": set(),
    }
    s = []
    k = 0
    digit_after_exp = False
    while True:
        ch = text[i + k].lower() if i + k < n else "\0"
        error = False
        if ch.isdigit():
            if exponent:
                digit_after_exp = True
            if end_suffix:
                error = True
        else:
            if ord(ch) < 0x7F and ch in luts[case]:
                if ch == "x":
                    hexa = True
                    case = "hexa_period"
                elif ch == ".":
                    period = True
                    case = "hexa_period"
                elif ch == "e" and not hexa:
                    exponent = True
                    case = "exponent"
                elif ch == "f" and not hexa:
                    if not period and not exponent:
                        error = True
                    float_suffix = True
                    end_suffix = True
                    case = "none"
                elif ch == "u":
                    uint_suffix = True
                    end_suffix = True
                    case = "none"
                elif ch in "-+":
                    if exponent:
                        case = "sign_after_exp"
                    else:
                        break
            elif not hexa or ch not in "0123456789abcdef":
                if _is_ident_char(ch):
                    error = True
                else:
                    break
        if error:
            if hexa:
                return Tok("error", "Invalid (hexadecimal) numeric constant", None, ln), n
            if period or exponent or float_suffix:
                return Tok("error", "Invalid (float) numeric constant", None, ln), n
            if uint_suffix:
                return Tok("error", "Invalid (unsigned integer) numeric constant", None, ln), n
            return Tok("error", "Invalid (integer) numeric constant", None, ln), n
        s.append(ch)
        k += 1
    st = "".join(s)
    consumed = len(st)
    last = st[-1]

    def err(msg):
        return Tok("error", msg, None, ln), n
    if hexa:
        if uint_suffix:
            st = st[:-1]
        if len(st) > 10 or not _RE_HEX.match(st):
            return err("Invalid (hexadecimal) numeric constant")
        val = int(st, 16)
        return Tok("UINT_CONST" if uint_suffix else "INT_CONST", st, val, ln), i + consumed
    if period or exponent or float_suffix:
        if exponent and (not digit_after_exp or (not last.isdigit() and last != "f")):
            return err("Invalid (float) numeric constant")
        if period:
            if float_suffix:
                if last != "f":
                    return err("Invalid (float) numeric constant")
            elif last != "." and not last.isdigit():
                return err("Invalid (float) numeric constant")
        elif float_suffix and last != "f":
            return err("Invalid (float) numeric constant")
        if float_suffix:
            st = st[:-1]
        if not _RE_FLOAT.match(st):
            return err("Invalid (float) numeric constant")
        return Tok("FLOAT_CONST", st, float(st), ln), i + consumed
    if uint_suffix:
        st = st[:-1]
    if not _RE_INT.match(st):
        return err("Invalid (unsigned integer) numeric constant" if uint_suffix else "Invalid (integer) numeric constant")
    return Tok("UINT_CONST" if uint_suffix else "INT_CONST", st, int(st), ln), i + consumed


# ---------------------------------------------------------------------------------------------------------------------
# AST (only what the type checker needs). The tree mirrors the engine's, because the rules depend on the node kind.
# ---------------------------------------------------------------------------------------------------------------------
N_CONST, N_VAR, N_ARRAY, N_ARRAY_CONSTRUCT, N_OP, N_MEMBER, N_VARDECL, N_FLOW, N_BLOCK = range(9)


class Node:
    __slots__ = ("kind",)


class ConstNode(Node):
    __slots__ = ("dt", "values", "struct_name", "asize")

    def __init__(self, dt, values=None, struct_name="", asize=0):
        self.kind = N_CONST
        self.dt = dt
        self.values = values if values is not None else []
        self.struct_name = struct_name
        self.asize = asize

    def datatype(self): return self.dt
    def dtname(self): return self.struct_name
    def array_size(self): return self.asize
    def indexed(self): return False
    def vals(self): return self.values


class VarNode(Node):
    __slots__ = ("name", "dt", "is_const", "struct_name", "is_local", "rname")

    def __init__(self, name="", dt=T_VOID, is_const=False, struct_name="", is_local=False):
        self.kind = N_VAR
        self.name = name
        self.rname = name
        self.dt = dt
        self.is_const = is_const
        self.struct_name = struct_name
        self.is_local = is_local

    def datatype(self): return self.dt
    def dtname(self): return self.struct_name
    def array_size(self): return 0
    def indexed(self): return False
    def vals(self): return []


class ArrayNode(Node):
    __slots__ = ("name", "dt", "struct_name", "index_expr", "call_expr", "assign_expr", "is_const", "asize", "is_local")

    def __init__(self):
        self.kind = N_ARRAY
        self.name = ""
        self.dt = T_VOID
        self.struct_name = ""
        self.index_expr = None
        self.call_expr = None
        self.assign_expr = None
        self.is_const = False
        self.asize = 0
        self.is_local = False

    def datatype(self): return self.call_expr.datatype() if self.call_expr else self.dt
    def dtname(self): return self.call_expr.dtname() if self.call_expr else self.struct_name
    def array_size(self): return 0 if (self.index_expr or self.call_expr) else self.asize
    def indexed(self): return self.index_expr is not None
    def vals(self): return []


class ArrayConstructNode(Node):
    __slots__ = ("dt", "struct_name", "initializer")

    def __init__(self):
        self.kind = N_ARRAY_CONSTRUCT
        self.dt = T_VOID
        self.struct_name = ""
        self.initializer = []

    def datatype(self): return self.dt
    def dtname(self): return self.struct_name
    def array_size(self): return len(self.initializer)
    def indexed(self): return False
    def vals(self): return []


class OpNode(Node):
    __slots__ = ("op", "args", "ret", "ret_asize", "struct_name", "values")

    def __init__(self, op):
        self.kind = N_OP
        self.op = op
        self.args = []
        self.ret = T_VOID
        self.ret_asize = 0
        self.struct_name = ""
        self.values = []

    def datatype(self): return self.ret
    def dtname(self): return self.struct_name
    def array_size(self): return self.ret_asize
    def indexed(self): return self.op == "index"
    def vals(self): return self.values


class MemberNode(Node):
    __slots__ = ("basetype", "basetype_const", "base_struct_name", "dt", "asize", "struct_name", "name", "owner",
                 "index_expr", "assign_expr", "call_expr", "dup")

    def __init__(self):
        self.kind = N_MEMBER
        self.basetype = T_VOID
        self.basetype_const = False
        self.base_struct_name = ""
        self.dt = T_VOID
        self.asize = 0
        self.struct_name = ""
        self.name = ""
        self.owner = None
        self.index_expr = None
        self.assign_expr = None
        self.call_expr = None
        self.dup = False

    def datatype(self): return self.call_expr.datatype() if self.call_expr else self.dt
    def dtname(self): return self.call_expr.dtname() if self.call_expr else self.struct_name
    def array_size(self): return 0 if (self.index_expr or self.call_expr) else self.asize
    def indexed(self): return self.index_expr is not None or self.call_expr is not None
    def vals(self): return []


class OtherNode(Node):
    """Declarations / control flow (statements)."""
    __slots__ = ("flow_op", "blocks", "expressions")

    def __init__(self, kind, flow_op=None):
        self.kind = kind
        self.flow_op = flow_op
        self.blocks = []
        self.expressions = []

    def datatype(self): return T_VOID
    def dtname(self): return ""
    def array_size(self): return 0
    def indexed(self): return False
    def vals(self): return []


class Block(OtherNode):
    __slots__ = ("variables", "parent_block", "parent_function", "block_type", "block_tag", "statements", "use_op_eval",
                 "expected_type", "constants")

    def __init__(self, parent_block=None):
        OtherNode.__init__(self, N_BLOCK)
        self.variables = {}
        self.parent_block = parent_block
        self.parent_function = None
        self.block_type = "standard"
        self.block_tag = "global"
        self.statements = []
        self.use_op_eval = True
        self.expected_type = T_VOID
        self.constants = set()


class Arg:
    __slots__ = ("qualifier", "name", "type", "struct_name", "is_const", "array_size", "tex_argument_check", "tex_filter",
                 "tex_repeat", "tex_hint", "tex_builtin_check", "tex_builtin", "tex_connect")

    def __init__(self):
        self.qualifier = "in"
        self.name = ""
        self.type = T_VOID
        self.struct_name = ""
        self.is_const = False
        self.array_size = 0
        self.tex_argument_check = False
        self.tex_filter = None
        self.tex_repeat = None
        self.tex_hint = None
        self.tex_builtin_check = False
        self.tex_builtin = ""
        self.tex_connect = {}   # called function name -> set of argument indices that receive this argument


class Function:
    __slots__ = ("name", "rname", "return_type", "return_struct_name", "return_array_size", "arguments", "body",
                 "can_discard", "callable")

    def __init__(self):
        self.name = ""
        self.rname = ""
        self.return_type = T_VOID
        self.return_struct_name = ""
        self.return_array_size = 0
        self.arguments = []
        self.body = None
        self.can_discard = False
        self.callable = True


class Uniform:
    __slots__ = ("type", "array_size", "scope", "hint", "filter", "repeat", "use_color", "line", "name", "path", "has_default")

    def __init__(self):
        self.type = T_VOID
        self.array_size = 0
        self.scope = "local"
        self.hint = None
        self.filter = None
        self.repeat = None
        self.use_color = False
        self.line = 0
        self.name = ""
        self.path = ""
        self.has_default = False


class Varying:
    __slots__ = ("stage", "type", "interpolation", "array_size", "pos")

    def __init__(self):
        self.stage = "unknown"
        self.type = T_VOID
        self.interpolation = "default"
        self.array_size = 0
        self.pos = 0


class FuncInfo:
    __slots__ = ("built_ins", "stage_functions", "can_discard", "main_function")

    def __init__(self):
        self.built_ins = {}
        self.stage_functions = {}
        self.can_discard = False
        self.main_function = False

    def copy(self):
        f = FuncInfo()
        f.built_ins = dict(self.built_ins)
        f.stage_functions = dict(self.stage_functions)
        f.can_discard = self.can_discard
        f.main_function = self.main_function
        return f


class ExprInfo:
    __slots__ = ("expression", "tt_break", "is_last_expr")

    def __init__(self, expression, tt_break):
        self.expression = expression
        self.tt_break = tt_break
        self.is_last_expr = False


class CallInfo:
    __slots__ = ("name", "restricted", "calls")

    def __init__(self, name):
        self.name = name
        self.restricted = []   # (name, kind 'builtin'|'varying', pos)
        self.calls = []        # callee names


def load_function_infos(shader_type):
    """FuncInfo per function name for one shader type (including 'global' and 'constants')."""
    out = {}
    mode = API["modes"][shader_type]
    for fname, f in mode["functions"].items():
        fi = FuncInfo()
        for name, b in f["built_ins"].items():
            fi.built_ins[name] = (TYPE_BY_NAME[b["type"]], b["const"])
        for name, s in f["stage_functions"].items():
            fi.stage_functions[name] = ([(a[0], TYPE_BY_NAME[a[1]]) for a in s["arguments"]], TYPE_BY_NAME[s["return_type"]], s["skip_function"])
        fi.can_discard = f["can_discard"]
        fi.main_function = f["main_function"]
        out[fname] = fi
    return out


# builtin function table: name -> list of (ret, [args], tag, high_end) in table order
BUILTINS = {}
for _f in API["builtin_funcs"]:
    BUILTINS.setdefault(_f["name"], []).append(
        (TYPE_BY_NAME[_f["ret"]], [TYPE_BY_NAME[a] for a in _f["args"]], _f["tag"], _f["high_end"]))
GLOBAL_FUNC_SET = {f["name"] for f in API["builtin_funcs"] if f["tag"] == "global"}
OUT_ARGS = API["out_args"]
CONST_ARGS = API["const_args"]
FRAG_ONLY = set(API["frag_only"])
VEC_CONSTRUCTORS = set(API["vectorized_constructors"])


# ---------------------------------------------------------------------------------------------------------------------
# Operator typing (ShaderLanguage::_validate_operator) and constant evaluation
# ---------------------------------------------------------------------------------------------------------------------
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}


def _arr_arg(n):
    return (not n.indexed()) and n.array_size() > 0


def validate_operator(op):
    """Returns (valid, ret_type, ret_size, ret_struct_name)."""
    o = op.op
    a = op.args
    valid = False
    ret = T_VOID
    rsize = 0
    rstruct = ""
    if o in ("==", "!="):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        valid = a[0].datatype() == a[1].datatype()
        ret = T_BOOL
    elif o in ("<", "<=", ">", ">="):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        valid = na == nb and na in (T_UINT, T_INT, T_FLOAT)
        ret = T_BOOL
    elif o in ("&&", "||"):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        valid = na == nb and na == T_BOOL
        ret = T_BOOL
    elif o == "!":
        if _arr_arg(a[0]):
            return False, ret, rsize, rstruct
        valid = a[0].datatype() == T_BOOL
        ret = T_BOOL
    elif o in ("++", "--", "post++", "post--", "neg"):
        if _arr_arg(a[0]):
            return False, ret, rsize, rstruct
        na = a[0].datatype()
        valid = T_BVEC4 < na < T_MAT2
        ret = na
    elif o in ("+", "-", "*", "/"):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        if na > nb:
            na, nb = nb, na
        if na == nb:
            valid = T_BVEC4 < na <= T_MAT4
            ret = na
        else:
            pairs = {(T_INT, T_IVEC2): T_IVEC2, (T_INT, T_IVEC3): T_IVEC3, (T_INT, T_IVEC4): T_IVEC4,
                     (T_UINT, T_UVEC2): T_UVEC2, (T_UINT, T_UVEC3): T_UVEC3, (T_UINT, T_UVEC4): T_UVEC4,
                     (T_FLOAT, T_VEC2): T_VEC2, (T_FLOAT, T_VEC3): T_VEC3, (T_FLOAT, T_VEC4): T_VEC4,
                     (T_FLOAT, T_MAT2): T_MAT2, (T_FLOAT, T_MAT3): T_MAT3, (T_FLOAT, T_MAT4): T_MAT4}
            if (na, nb) in pairs:
                valid, ret = True, pairs[(na, nb)]
            elif o == "*" and (na, nb) in ((T_VEC2, T_MAT2), (T_VEC3, T_MAT3), (T_VEC4, T_MAT4)):
                valid, ret = True, na
    elif o in ("%", "%="):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        valid, ret = _int_vec_rule(na, nb)
    elif o in ("<<", ">>", "<<=", ">>="):
        if _arr_arg(a[0]) or _arr_arg(a[1]):
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        valid, ret = _int_vec_rule(na, nb)
    elif o == "=":
        sa = 0 if a[0].indexed() else a[0].array_size()
        sb = 0 if a[1].indexed() else a[1].array_size()
        if sa != sb:
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        if na == T_STRUCT or nb == T_STRUCT:
            valid = a[0].dtname() == a[1].dtname()
        else:
            valid = na == nb
        ret = na
        rsize = sa
    elif o in ("+=", "-=", "*=", "/="):
        sa = 0 if a[0].indexed() else a[0].array_size()
        sb = 0 if a[1].indexed() else a[1].array_size()
        if sa > 0 or sb > 0:
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        if na == nb:
            valid = T_BVEC4 < na <= T_MAT4
            ret = na
        else:
            pairs = {(T_IVEC2, T_INT): T_IVEC2, (T_IVEC3, T_INT): T_IVEC3, (T_IVEC4, T_INT): T_IVEC4,
                     (T_UVEC2, T_UINT): T_UVEC2, (T_UVEC3, T_UINT): T_UVEC3, (T_UVEC4, T_UINT): T_UVEC4,
                     (T_VEC2, T_FLOAT): T_VEC2, (T_VEC3, T_FLOAT): T_VEC3, (T_VEC4, T_FLOAT): T_VEC4,
                     (T_MAT2, T_FLOAT): T_MAT2, (T_MAT3, T_FLOAT): T_MAT3, (T_MAT4, T_FLOAT): T_MAT4}
            if (na, nb) in pairs:
                valid, ret = True, pairs[(na, nb)]
            elif o == "*=" and (na, nb) in ((T_VEC2, T_MAT2), (T_VEC3, T_MAT3), (T_VEC4, T_MAT4)):
                valid, ret = True, na
    elif o in ("&=", "|=", "^=", "&", "|", "^"):
        sa = 0 if a[0].indexed() else a[0].array_size()
        sb = 0 if a[1].indexed() else a[1].array_size()
        if sa > 0 or sb > 0:
            return False, ret, rsize, rstruct
        na, nb = a[0].datatype(), a[1].datatype()
        if na > nb and o in ("&", "|", "^"):
            na, nb = nb, na
        valid, ret = _int_vec_rule(na, nb)
    elif o == "~":
        if _arr_arg(a[0]):
            return False, ret, rsize, rstruct
        na = a[0].datatype()
        valid = T_INT <= na < T_FLOAT
        ret = na
    elif o == "?:":
        sa = 0 if a[1].indexed() else a[1].array_size()
        sb = 0 if a[2].indexed() else a[2].array_size()
        if sa != sb:
            return False, ret, rsize, rstruct
        na, nb, nc = a[0].datatype(), a[1].datatype(), a[2].datatype()
        same = False
        if nb == nc:
            same = True
            if nb == T_STRUCT:
                if a[1].dtname() != a[2].dtname():
                    return False, ret, rsize, rstruct
                rstruct = a[1].dtname()
        valid = na == T_BOOL and same and not is_sampler(nb)
        ret = nb
        rsize = sa
    else:
        raise AssertionError("unexpected operator " + o)
    if valid:
        if a[0].datatype() == T_STRUCT:
            return True, ret, rsize, rstruct
    return valid, ret, rsize, rstruct


def _int_vec_rule(na, nb):
    """The integer-only operators (%, shifts, bit ops): same signedness, vector with scalar or equal vectors."""
    if na == T_INT and nb == T_INT:
        return True, T_INT
    if na in (T_IVEC2, T_IVEC3, T_IVEC4) and nb in (T_INT, na):
        return True, na
    if na == T_UINT and nb == T_UINT:
        return True, T_UINT
    if na in (T_UVEC2, T_UVEC3, T_UVEC4) and nb in (T_UINT, na):
        return True, na
    return False, T_VOID


def _wrap_i32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def _wrap_u32(v):
    return v & 0xFFFFFFFF


def _eval_scalar(a, b, o, ret):
    """a, b: python numbers (bool/int/float); ret: result data type (decides int/uint/float behaviour)."""
    if o == "==": return a == b
    if o == "!=": return a != b
    if o == "<": return a < b
    if o == "<=": return a <= b
    if o == ">": return a > b
    if o == ">=": return a >= b
    if o == "&&": return bool(a) and bool(b)
    if o == "||": return bool(a) or bool(b)
    is_int = T_INT <= ret <= T_IVEC4
    is_uint = T_UINT <= ret <= T_UVEC4
    if o in ("+", "-", "*"):
        r = a + b if o == "+" else a - b if o == "-" else a * b
        return _wrap_i32(int(r)) if is_int else _wrap_u32(int(r)) if is_uint else float(r)
    if o == "/":
        if is_int or is_uint:
            if b == 0:
                raise ShaderError("Division by zero error.", 0, "division-by-zero")
            q = abs(int(a)) // abs(int(b))
            q = -q if (a < 0) != (b < 0) else q
            return _wrap_i32(q) if is_int else _wrap_u32(q)
        try:
            return a / b
        except ZeroDivisionError:
            return float("inf") if a > 0 else float("-inf") if a < 0 else float("nan")
    if o == "%":
        if b == 0:
            raise ShaderError("Modulo by zero error.", 0, "division-by-zero")
        r = abs(int(a)) % abs(int(b))
        r = -r if a < 0 else r
        return _wrap_i32(r) if is_int else _wrap_u32(r)
    if o == "<<":
        return _wrap_i32(int(a) << (int(b) & 31)) if is_int else _wrap_u32(int(a) << (int(b) & 31))
    if o == ">>":
        return _wrap_i32(int(a) >> (int(b) & 31)) if is_int else _wrap_u32(int(a) >> (int(b) & 31))
    if o == "&": return _wrap_i32(int(a) & int(b)) if is_int else _wrap_u32(int(a) & int(b))
    if o == "|": return _wrap_i32(int(a) | int(b)) if is_int else _wrap_u32(int(a) | int(b))
    if o == "^": return _wrap_i32(int(a) ^ int(b)) if is_int else _wrap_u32(int(a) ^ int(b))
    return a


def eval_operator(op):
    """Sets op.values for the operators the engine folds. Raises ShaderError for division by zero."""
    o = op.op
    if o in ("==", "!=", "<", "<=", ">", ">=", "&&", "||", "+", "-", "*", "/", "%", "<<", ">>", "&", "|", "^"):
        a, b = op.args[0], op.args[1]
        ta, tb = a.datatype(), b.datatype()
        if o == "*":
            x, y = (ta, tb) if ta <= tb else (tb, ta)
            if (x, y) in ((T_VEC2, T_MAT2), (T_VEC3, T_MAT3), (T_VEC4, T_MAT4)):
                op.values = []
                return
        va, vb = a.vals(), b.vals()
        ls, rs = cardinality(ta), cardinality(tb)
        if len(va) != ls or len(vb) != rs:
            op.values = []
            return
        rsz = cardinality(op.ret)
        vals = []
        try:
            for i in range(rsz):
                vals.append(_eval_scalar(va[min(i, ls - 1)], vb[min(i, rs - 1)], o, op.ret))
        except ShaderError as e:
            e.line = 0
            raise
        op.values = vals
    elif o in ("!", "neg", "~"):
        v = op.args[0].vals()
        if len(v) != cardinality(op.ret):
            op.values = []
            return
        out = []
        for x in v:
            if o == "!":
                out.append(not x)
            elif o == "neg":
                if T_INT <= op.ret <= T_IVEC4:
                    out.append(_wrap_i32(-int(x)))
                elif T_UINT <= op.ret <= T_UVEC4:
                    out.append(_wrap_u32(-int(x)))
                else:
                    out.append(-x)
            else:
                out.append(_wrap_i32(~int(x)) if T_INT <= op.ret <= T_IVEC4 else _wrap_u32(~int(x)))
        op.values = out


def convert_scalar(frm, to, value=None, have_value=False):
    """ShaderLanguage::convert_scalar. Returns (ok, converted_value)."""
    if frm == T_INT and to == T_FLOAT:
        return True, float(value) if have_value else None
    if frm == T_UINT and to == T_FLOAT:
        return True, float(value) if have_value else None
    if frm == T_INT and to == T_UINT:
        if have_value:
            if value < 0:
                return False, None
            return True, value
        return True, None
    if frm == T_UINT and to == T_INT:
        if have_value:
            if value > 0x7FFFFFFF:
                return False, None
            return True, value
        return True, None
    return False, None


def convert_boolean_scalar(frm, to, value=None, have_value=False):
    if frm != T_BOOL:
        return False, None
    if to == T_FLOAT:
        return True, (1.0 if value else 0.0) if have_value else None
    if to in (T_UINT, T_INT):
        return True, (1 if value else 0) if have_value else None
    return False, None


def convert_constant_like(node, to, in_constructor=False):
    """convert_constant / convert_operator: node is ConstNode or OpNode. Returns (ok, new_values|None)."""
    vals = node.vals()
    dt = node.datatype()
    if not vals:
        ok, _ = convert_scalar(dt, to)
        if ok:
            return True, None
        if in_constructor:
            ok, _ = convert_boolean_scalar(dt, to)
            return ok, None
        return False, None
    if dt == to:
        return True, list(vals)
    ok, v = convert_scalar(dt, to, vals[0], True)
    if ok:
        return True, [v]
    if in_constructor:
        ok, v = convert_boolean_scalar(dt, to, vals[0], True)
        if ok:
            return True, [v]
    return False, None


# ---------------------------------------------------------------------------------------------------------------------
# Parser + type checker (ShaderLanguage::_parse_shader and friends)
# ---------------------------------------------------------------------------------------------------------------------
_PUNCT_NAMES = {
    "(": "PARENTHESIS_OPEN", ")": "PARENTHESIS_CLOSE", "{": "CURLY_BRACKET_OPEN", "}": "CURLY_BRACKET_CLOSE",
    "[": "BRACKET_OPEN", "]": "BRACKET_CLOSE", ",": "COMMA", ";": "SEMICOLON", ":": "COLON", "?": "QUESTION", ".": "PERIOD",
    "==": "OP_EQUAL", "!=": "OP_NOT_EQUAL", "<": "OP_LESS", "<=": "OP_LESS_EQUAL", ">": "OP_GREATER", ">=": "OP_GREATER_EQUAL",
    "&&": "OP_AND", "||": "OP_OR", "!": "OP_NOT", "+": "OP_ADD", "-": "OP_SUB", "*": "OP_MUL", "/": "OP_DIV", "%": "OP_MOD",
    "<<": "OP_SHIFT_LEFT", ">>": "OP_SHIFT_RIGHT", "=": "OP_ASSIGN", "+=": "OP_ASSIGN_ADD", "-=": "OP_ASSIGN_SUB",
    "*=": "OP_ASSIGN_MUL", "/=": "OP_ASSIGN_DIV", "%=": "OP_ASSIGN_MOD", "<<=": "OP_ASSIGN_SHIFT_LEFT",
    ">>=": "OP_ASSIGN_SHIFT_RIGHT", "&=": "OP_ASSIGN_BIT_AND", "|=": "OP_ASSIGN_BIT_OR", "^=": "OP_ASSIGN_BIT_XOR",
    "&": "OP_BIT_AND", "|": "OP_BIT_OR", "^": "OP_BIT_XOR", "~": "OP_BIT_INVERT", "++": "OP_INCREMENT", "--": "OP_DECREMENT",
    "eof": "EOF",
}
_KW_TOKEN_NAMES = {k["text"]: k["token"] for k in API["keywords"]}


def token_text(tk):
    if tk.type == "ident":
        return "IDENTIFIER(%s)" % tk.text
    if tk.type in ("INT_CONST", "UINT_CONST", "FLOAT_CONST"):
        c = tk.const
        return "%s_CONSTANT(%s)" % ({"INT_CONST": "INT", "UINT_CONST": "UINT", "FLOAT_CONST": "FLOAT"}[tk.type],
                                    ("%g" % c) if tk.type == "FLOAT_CONST" else str(c))
    if tk.type == "string":
        return "STRING_CONSTANT"
    if tk.type == "error":
        return "ERROR(%s)" % tk.text
    if tk.type in _PUNCT_NAMES:
        return _PUNCT_NAMES[tk.type]
    return _KW_TOKEN_NAMES.get(tk.type, tk.type.upper())


OPERATOR_TOKENS = {"==", "!=", "<", "<=", ">", ">=", "&&", "||", "!", "+", "-", "*", "/", "%", "<<", ">>", "=", "+=", "-=", "*=",
                   "/=", "%=", "<<=", ">>=", "&=", "|=", "^=", "&", "|", "^", "~", "++", "--", "?", ":"}
ASSIGN_TOKENS = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^="}
PRIORITY = {"==": 8, "!=": 8, "<": 7, "<=": 7, ">": 7, ">=": 7, "&&": 12, "||": 14, "!": 3, "neg": 3, "+": 5, "-": 5,
            "*": 4, "/": 4, "%": 4, "<<": 6, ">>": 6, "&": 9, "|": 11, "^": 10, "~": 3, "++": 3, "--": 3, "?:": 15, ":": 15}
for _a in ASSIGN_TOKENS:
    PRIORITY[_a] = 16
UNARY_OPS = {"!", "neg", "~", "++", "--"}
TOKEN_TO_OP = {t: t for t in OPERATOR_TOKENS}
TOKEN_TO_OP["?"] = "?:"
SWIZZLE_SETS = (("r", "g", "b", "a"), ("x", "y", "z", "w"), ("s", "t", "p", "q"))


def is_datatype_tk(tt):
    return tt in TYPE_TOKENS


def is_variable_datatype_tk(tt):
    return tt in TYPE_TOKENS and TYPE_TOKENS[tt] <= T_MAT4


def is_nonvoid_datatype_tk(tt):
    return tt in TYPE_TOKENS and tt != "void"


class Shader:
    def __init__(self):
        self.uniforms = {}
        self.varyings = {}
        self.constants = {}   # name -> dict(type, struct_name, array_size, initializer)
        self.structs = {}     # name -> list of members (name, type, struct_name, array_size)
        self.functions = {}
        self.vfunctions = []
        self.render_modes = []
        self.stencil_modes = []
        self.stencil_reference = -1


class Parser:
    def __init__(self, toks, origin, shader_infos=None, is_include=False, global_uniforms=None,
                 rendering_method="forward_plus", file_hint=""):
        self.toks = toks
        self.pos = 0
        self.origin = origin
        self.is_shader_inc = is_include
        self.global_uniforms = global_uniforms
        self.rendering_method = rendering_method
        self.shader = Shader()
        self.shader_type = ""
        self.current_function = ""
        self.last_name = ""
        self.last_type = None
        self.completion_class = "global"
        self.is_const_decl = False
        self.calls_info = {}
        self.function_overload_count = {}
        self.stages = {}
        self.is_discard_supported = True
        self.is_supported_frag_only_funcs = True
        self.file_hint = file_hint
        self.warnings = []
        self.recover = False   # True: after an error inside a function body, skip that function and go on
        self.errors = []       # errors collected in recover mode (the first error of each broken function)

    # -- token plumbing ---------------------------------------------------------------------------------------------------
    @property
    def tk_line(self):
        return self.toks[min(self.pos, len(self.toks)) - 1].line if self.pos > 0 else 1

    def get_token(self):
        t = self.toks[min(self.pos, len(self.toks) - 1)]
        self.pos += 1   # like the engine, reading past the end keeps returning EOF
        if t.type == "error":
            self.err(t.text, "syntax")
        return t

    def peek(self):
        p = self.pos
        t = self.get_token()
        self.pos = p
        return t

    def err(self, msg, code=None, line=None):
        raise ShaderError(msg, self.tk_line if line is None else line, code)

    def err_expected(self, what, second=None):
        if second is None:
            self.err("Expected a '%s'." % what, "syntax")
        self.err("Expected a '%s' or '%s'." % (what, second), "syntax")

    def err_expected_after(self, what, after):
        self.err("Expected a '%s' after '%s'." % (what, after), "syntax")

    def err_redefinition(self, what):
        self.err("Redefinition of '%s'." % what, "redefinition")

    # -- identifier lookup (_find_identifier) -----------------------------------------------------------------------------
    def find_identifier(self, block, allow_reassign, finfo, ident):
        """Returns None or dict(type, itype, is_const, asize, struct_name, values)."""
        if self.is_shader_inc:
            for mode in API["shader_types"]:
                fis = self._all_infos.get(mode)
                if fis is None:
                    fis = self._all_infos[mode] = load_function_infos(mode)
                for key, fi in fis.items():
                    if (self.current_function == key or key in ("global", "constants")) and ident in fi.built_ins:
                        t, c = fi.built_ins[ident]
                        return dict(type=t, itype="builtin", is_const=c, asize=0, struct_name="", values=PI_VALUES.get(ident) and [PI_VALUES[ident]] or [])
        else:
            if ident in finfo.built_ins:
                t, c = finfo.built_ins[ident]
                return dict(type=t, itype="builtin", is_const=c, asize=0, struct_name="",
                            values=[PI_VALUES[ident]] if ident in PI_VALUES else [])
        if ident in finfo.stage_functions:
            return dict(type=finfo.stage_functions[ident][1], itype="function", is_const=True, asize=0, struct_name="", values=[])
        function = None
        b = block
        while b is not None:
            v = b.variables.get(ident)
            if v is not None:
                return dict(type=v["type"], itype="local", is_const=v["is_const"], asize=v["array_size"],
                            struct_name=v["struct_name"], values=v["values"])
            if b.parent_function is not None:
                function = b.parent_function
                break
            if allow_reassign:
                break
            b = b.parent_block
        if function is not None:
            for a in function.arguments:
                if a.name == ident:
                    return dict(type=a.type, itype="argument", is_const=a.is_const, asize=a.array_size,
                                struct_name=a.struct_name, values=[])
        sh = self.shader
        if ident in sh.varyings:
            v = sh.varyings[ident]
            return dict(type=v.type, itype="varying", is_const=False, asize=v.array_size, struct_name="", values=[])
        if ident in sh.uniforms:
            u = sh.uniforms[ident]
            return dict(type=u.type, itype="uniform", is_const=False, asize=u.array_size, struct_name="", values=[])
        if ident in sh.constants:
            c = sh.constants[ident]
            values = []
            if c["initializer"] is not None:
                values = self.node_values(block, finfo, c["initializer"])
            return dict(type=c["type"], itype="constant", is_const=True, asize=c["array_size"],
                        struct_name=c["struct_name"], values=values)
        for f in sh.vfunctions:
            if not f.callable:
                continue
            if f.name == ident:
                return dict(type=f.return_type, itype="function", is_const=False, asize=f.return_array_size, struct_name="", values=[])
        return None

    _all_infos = {}

    def node_values(self, block, finfo, node):
        if node.kind == N_VAR:
            r = self.find_identifier(block, False, finfo, node.name)
            return r["values"] if r else []
        return node.vals()

    # -- assignment validation ------------------------------------------------------------------------------------------
    def validate_varying_assign(self, name, v):
        if self.current_function not in ("vertex", "fragment"):
            return "Varying may not be assigned in the '%s' function." % self.current_function
        if v.stage == "unknown":
            if self.current_function == "vertex":
                if v.type < T_INT:
                    return "Varying with '%s' data type may only be assigned in the 'fragment' function." % TYPE_NAMES[v.type]
                v.stage = "vertex"
            elif self.current_function == "fragment":
                v.stage = "fragment"
        elif v.stage == "vertex":
            if self.current_function == "fragment":
                return "Varyings which assigned in 'vertex' function may not be reassigned in 'fragment' or 'light'."
        elif v.stage == "fragment":
            if self.current_function == "vertex":
                return "Varyings which assigned in 'fragment' function may not be reassigned in 'vertex' or 'light'."
        return None

    def validate_assign(self, node, finfo):
        """Returns None if the node can be assigned, else the engine's message."""
        if node.kind == N_OP:
            if node.op == "index":
                return self.validate_assign(node.args[0], finfo)
            if node.op in ASSIGN_OPS:
                return self.validate_assign(node.args[1], finfo)
            if node.op == "call":
                return "Assignment to function."
        elif node.kind == N_MEMBER:
            if node.dup:
                return "Swizzling assignment contains duplicates."
            return self.validate_assign(node.owner, finfo)
        elif node.kind == N_VAR:
            sh = self.shader
            if node.name in sh.uniforms:
                return "Assignment to uniform."
            if node.name in sh.constants or node.is_const:
                return "Constants cannot be modified."
            if node.name in sh.varyings:
                return self.validate_varying_assign(node.name, sh.varyings[node.name])
            b = finfo.built_ins.get(node.name)
            if not (b is not None and b[1]):
                return None
        elif node.kind == N_ARRAY:
            if node.name in self.shader.constants or node.is_const:
                return "Constants cannot be modified."
            return None
        return "Assignment to constant expression."

    def check_node_constness(self, node):
        if node.kind == N_OP:
            for i in range(1 if node.op == "call" else 0, len(node.args)):
                if not self.check_node_constness(node.args[i]):
                    return False
            return True
        if node.kind == N_CONST:
            return True
        if node.kind == N_VAR:
            return node.is_const
        if node.kind == N_ARRAY:
            return node.is_const
        return False

    # -- compare data types (_compare_datatypes) ------------------------------------------------------------------------
    def compare_datatypes(self, ta, na, sa, tb, nb, sb):
        ok = True
        if ta == T_STRUCT or tb == T_STRUCT:
            if na != nb:
                ok = False
        elif ta != tb:
            ok = False
        if sa != sb:
            ok = False
        if not ok:
            n1 = na if ta == T_STRUCT else TYPE_NAMES[ta]
            if sa > 0:
                n1 += "[%d]" % sa
            n2 = nb if tb == T_STRUCT else TYPE_NAMES[tb]
            if sb > 0:
                n2 += "[%d]" % sb
            self.err("Invalid assignment of '%s' to '%s'." % (n2, n1), "type-mismatch")
        return ok

    def compare_nodes(self, a, b):
        return self.compare_datatypes(a.datatype(), a.dtname(), a.array_size(), b.datatype(), b.dtname(), b.array_size())

    # -- function call validation -----------------------------------------------------------------------------------------
    def validate_function_call(self, block, finfo, func):
        """Port of _validate_function_call. Returns (ok, ret_type, ret_struct_name, is_custom)."""
        name = func.args[0].name
        rname = func.args[0].rname
        args = [a.datatype() for a in func.args[1:]]
        args2 = [a.dtname() for a in func.args[1:]]
        args3 = [a.array_size() for a in func.args[1:]]
        argcount = len(args)

        for fi in self.stages.values():
            if name in fi.stage_functions:
                sf_args, sf_ret, _skip = fi.stage_functions[name]
                if argcount != len(sf_args):
                    self.err("Invalid number of arguments when calling stage function '%s', which expects %d argument(s)." % (name, len(sf_args)), "function-args")
                for i in range(argcount):
                    if args[i] != sf_args[i][1]:
                        self.err("Invalid argument type when calling stage function '%s', type expected is '%s'." % (name, TYPE_NAMES[sf_args[i][1]]), "function-args")
                return True, sf_ret, "", False

        failed_builtin = False
        unsupported_builtin = False
        builtin_idx = None
        if argcount <= 4:
            defs = [d for d in BUILTINS.get(name, []) if d[2] == self.completion_class]
            start = 0
            for k, d in enumerate(defs):
                dargs = d[1]
                fail = False
                for i in range(argcount):
                    want = dargs[i] if i < len(dargs) else T_VOID
                    if args[i] != want:
                        fail = True
                        break
                if not fail:
                    start = k
                    break
            for k in range(start, len(defs)):
                d_ret, dargs, _tag, high_end = defs[k]
                failed_builtin = True
                fail = False
                for i in range(argcount):
                    node = func.args[i + 1]
                    if node.kind == N_ARRAY and node.call_expr is None and not node.indexed():
                        fail = True
                        break
                    converted = False
                    if scalar_type(args[i]) == args[i]:
                        want = dargs[i] if i < len(dargs) else T_VOID
                        if node.kind == N_CONST:
                            ok, _v = convert_constant_like(node, want, name in VEC_CONSTRUCTORS)
                            converted = ok
                        elif node.kind == N_OP:
                            ok, _v = convert_constant_like(node, want, name in VEC_CONSTRUCTORS)
                            converted = ok
                    want = dargs[i] if i < len(dargs) else T_VOID
                    if not converted and args[i] != want:
                        fail = True
                        break
                if not fail and self.rendering_method == "gl_compatibility" and high_end:
                    fail = True
                    unsupported_builtin = True
                    builtin_idx = k
                if not fail and argcount < 4 and (dargs[argcount] if argcount < len(dargs) else T_VOID) != T_VOID:
                    fail = True
                if fail:
                    continue
                # const arguments
                if name in CONST_ARGS:
                    arg, mn, mx = CONST_ARGS[name]
                    if len(func.args) > arg + 1:
                        values = self.node_values(block, finfo, func.args[arg + 1])
                        if func.args[arg + 1].datatype() == T_INT and values:
                            if values[0] < mn or values[0] > mx:
                                self.err("Expected integer constant within [%d..%d] range." % (mn, mx), "function-args")
                        else:
                            self.err("Expected integer constant within [%d..%d] range." % (mn, mx), "function-args")
                # out arguments
                if name in OUT_ARGS:
                    for arg_idx in OUT_ARGS[name]:
                        if arg_idx < argcount:
                            n = func.args[arg_idx + 1]
                            if n.kind not in (N_VAR, N_MEMBER, N_ARRAY):
                                self.err("Argument %d of function '%s' is not a variable, array, or member." % (arg_idx + 1, name), "function-args")
                            fail2 = False
                            if n.kind == N_ARRAY:
                                fail2 = n.is_const
                            elif n.kind == N_MEMBER:
                                fail2 = n.basetype_const
                            else:
                                if n.is_const:
                                    fail2 = True
                                elif n.name in self.shader.uniforms:
                                    fail2 = True
                                else:
                                    if n.name in self.shader.varyings:
                                        self.err("Varyings cannot be passed for the 'out' parameter.", "function-args")
                                    b = finfo.built_ins.get(n.name)
                                    if b is not None and b[1]:
                                        fail2 = True
                            if fail2:
                                self.err("A constant value cannot be passed for the 'out' parameter.", "function-args")
                            if n.kind == N_ARRAY:
                                var_name = n.name
                            elif n.kind == N_MEMBER:
                                o = n.owner
                                while o.kind == N_MEMBER:
                                    o = o.owner
                                if o.kind not in (N_VAR, N_ARRAY):
                                    self.err("Argument %d of function '%s' is not a variable, array, or member." % (arg_idx + 1, name), "function-args")
                                var_name = o.name
                            else:
                                var_name = n.name
                            b = block
                            valid = False
                            while b is not None:
                                if var_name in b.variables or var_name in finfo.built_ins:
                                    valid = True
                                    break
                                if b.parent_function is not None:
                                    for a in b.parent_function.arguments:
                                        if a.name == var_name:
                                            valid = True
                                            break
                                b = b.parent_block
                            if not valid:
                                self.err("Argument %d of function '%s' can only take a local variable, array, or member." % (arg_idx + 1, name), "function-args")
                # implicit conversion of constants
                for i in range(argcount):
                    node = func.args[i + 1]
                    want = dargs[i] if i < len(dargs) else T_VOID
                    if scalar_type(args[i]) != args[i] or args[i] == want or node.kind != N_CONST:
                        continue
                    ok, v = convert_constant_like(node, want)
                    conv = ConstNode(want, v if v is not None else [])
                    func.args[i + 1] = conv
                return True, d_ret, "", False
        if unsupported_builtin:
            self.err("Built-in function \"%s(%s)\" is only supported on high-end platforms." % (name, ", ".join(TYPE_NAMES[t] for t in defs[builtin_idx][1][:argcount])), "function-args")
        if failed_builtin:
            al = []
            for i in range(argcount):
                an = args2[i] if args[i] == T_STRUCT else TYPE_NAMES[args[i]]
                if args3[i] > 0:
                    an += "[%d]" % args3[i]
                al.append(an)
            self.err("Invalid arguments for the built-in function: \"%s(%s)\"." % (name, ",".join(al)), "function-args")

        # user functions
        exclude_function = ""
        b = block
        while b is not None:
            if b.parent_function is not None:
                exclude_function = b.parent_function.name
            b = b.parent_block
        if name == exclude_function:
            self.err("Recursion is not allowed.", "recursion")
        last_arg_count = 0
        exists = False
        arg_list = ""
        overload_fail = False
        overload_errors = []
        for pfunc in self.shader.vfunctions:
            if rname != pfunc.rname:
                continue
            exists = True
            if not pfunc.callable:
                self.err("Function '%s' can't be called from source code." % name, "main-function")

            def fname(a):
                n = a.struct_name if a.type == T_STRUCT else TYPE_NAMES[a.type]
                if a.array_size > 0:
                    n += "[%d]" % a.array_size
                return n
            arg_list = ", ".join(fname(a) for a in pfunc.arguments)
            if len(pfunc.arguments) != len(args):
                last_arg_count = len(pfunc.arguments)
                continue
            fail = False
            use_const_conv = self.function_overload_count.get(rname, 0) == 0
            for j in range(len(args)):
                node = func.args[j + 1]
                pa = pfunc.arguments[j]
                if use_const_conv and scalar_type(args[j]) == args[j] and node.kind == N_CONST and args3[j] == 0 and convert_constant_like(node, pa.type)[0]:
                    pass
                elif args[j] != pa.type or (args[j] == T_STRUCT and args2[j] != pa.struct_name) or args3[j] != pa.array_size:
                    an = args2[j] if args[j] == T_STRUCT else TYPE_NAMES[args[j]]
                    if args3[j] > 0:
                        an += "[%d]" % args3[j]
                    fail = True
                    overload_errors.append((arg_list, j + 1, fname(pa), an))
                    overload_fail = True
                    break
                else:
                    overload_fail = False
            if not fail:
                for k in range(len(args)):
                    node = func.args[k + 1]
                    if scalar_type(args[k]) != args[k] or args[k] == pfunc.arguments[k].type or node.kind != N_CONST:
                        continue
                    ok, v = convert_constant_like(node, pfunc.arguments[k].type)
                    func.args[k + 1] = ConstNode(pfunc.arguments[k].type, v if v is not None else [])
                return True, pfunc.return_type, pfunc.return_struct_name, True
        if overload_fail:
            if len(overload_errors) == 1:
                al, idx, fa, an = overload_errors[0]
                self.err("No matching function for \"%s(%s)\" call: argument %d should be %s but is %s." % (rname, al, idx, fa, an), "function-args")
            msg = "No matching function for \"%s\" call:" % rname
            for al, idx, fa, an in overload_errors:
                msg += "\n\tcandidate function \"%s(%s)\" not viable, argument %d should be %s but is %s." % (rname, al, idx, fa, an)
            self.err(msg, "function-args")
        if exists:
            if last_arg_count > len(args):
                self.err("Too few arguments for \"%s(%s)\" call. Expected at least %d but received %d." % (rname, arg_list, last_arg_count, len(args)), "function-args")
            elif last_arg_count < len(args):
                self.err("Too many arguments for \"%s(%s)\" call. Expected at most %d but received %d." % (rname, arg_list, last_arg_count, len(args)), "function-args")
        return False, T_VOID, "", False

    def parse_function_arguments(self, block, finfo, func):
        pos = self.pos
        tk = self.get_token()
        if tk.type == ")":
            return True
        self.pos = pos
        while True:
            arg = self.parse_and_reduce(block, finfo)
            if arg is None:
                return False
            if self.is_const_decl and arg.kind == N_VAR and not arg.is_const:
                self.err("Expected constant expression.", "const-expr")
            func.args.append(arg)
            tk = self.get_token()
            if tk.type == ")":
                return True
            if tk.type != ",":
                self.err("Expected ',' or ')' after argument.", "syntax")

    # -- array helpers -----------------------------------------------------------------------------------------------------
    def parse_array_size(self, block, finfo, forbid_unknown):
        """Returns (size, unknown_size, size_expr). The '[' has been consumed."""
        pos = self.pos
        tk = self.get_token()
        if tk.type == "]":
            if forbid_unknown:
                self.err("Unknown array size is forbidden in that context.", "array")
            return 0, True, None
        self.pos = pos
        array_size = 0
        expr = self.parse_and_reduce(block, finfo)
        if expr is not None:
            values = self.node_values(block, finfo, expr)
            if values:
                if expr.datatype() in (T_INT, T_UINT):
                    array_size = int(values[0])
        if array_size <= 0:
            self.err("Expected a positive integer constant.", "array")
        tk = self.get_token()
        if tk.type != "]":
            self.err_expected("]")
        return array_size, False, expr

    def parse_array_constructor_auto(self, block, finfo):
        """_parse_array_constructor(block, finfo): `type[N](...)` or `{...}` (type taken from the first member)."""
        dt = T_VOID
        struct_name = ""
        array_size = 0
        auto_size = False
        undefined_size = False
        tk = self.get_token()
        if tk.type == "{":
            auto_size = True
        else:
            if tk.text in self.shader.structs:
                dt = T_STRUCT
                struct_name = tk.text
            else:
                if not is_variable_datatype_tk(tk.type):
                    self.err("Invalid data type for the array.", "array")
                dt = TYPE_TOKENS[tk.type]
            tk = self.get_token()
            if tk.type == "[":
                array_size, undefined_size, _ = self.parse_array_size(block, finfo, False)
                tk = self.get_token()
            else:
                self.err_expected("[")
        an = ArrayConstructNode()
        if tk.type == "(" or auto_size:
            idx = 0
            while True:
                n = self.parse_and_reduce(block, finfo)
                if n is None:
                    return None
                if auto_size and idx == 0:
                    dt = n.datatype()
                    if dt == T_STRUCT:
                        struct_name = n.dtname()
                else:
                    self.compare_datatypes(dt, struct_name, 0, n.datatype(), n.dtname(), 0)
                tk = self.get_token()
                if tk.type == ",":
                    an.initializer.append(n)
                elif not auto_size and tk.type == ")":
                    an.initializer.append(n)
                    break
                elif auto_size and tk.type == "}":
                    an.initializer.append(n)
                    break
                else:
                    if auto_size:
                        self.err_expected("}", ",")
                    self.err_expected(")", ",")
                idx += 1
            if not auto_size and not undefined_size and len(an.initializer) != array_size:
                self.err("Array size mismatch. Expected %d elements (found %d)." % (array_size, len(an.initializer)), "array")
        else:
            self.err("Expected array initialization.", "array")
        an.dt = dt
        an.struct_name = struct_name
        return an

    def parse_array_constructor_typed(self, block, finfo, p_type, p_struct, p_size):
        dt = T_VOID
        struct_name = ""
        array_size = 0
        auto_size = False
        prev = self.pos
        tk = self.get_token()
        if tk.type == "{":
            auto_size = True
        else:
            if tk.text in self.shader.structs:
                dt = T_STRUCT
                struct_name = tk.text
            else:
                if not is_variable_datatype_tk(tk.type):
                    self.pos = prev
                    n = self.parse_and_reduce(block, finfo)
                    if n is None:
                        self.err("Invalid data type for the array.", "array")
                    self.compare_datatypes(p_type, p_struct, p_size, n.datatype(), n.dtname(), n.array_size())
                    return n
                dt = TYPE_TOKENS[tk.type]
            tk = self.get_token()
            if tk.type == "[":
                array_size, unknown, _ = self.parse_array_size(block, finfo, False)
                if unknown:
                    array_size = p_size
                tk = self.get_token()
            else:
                self.err_expected("[")
            if dt != p_type or struct_name != p_struct or array_size != p_size:
                frm = (struct_name if dt == T_STRUCT else TYPE_NAMES[dt]) + "[%d]'" % array_size
                to = (p_struct if dt == T_STRUCT else TYPE_NAMES[p_type]) + "[%d]'" % p_size
                self.err("Cannot convert from '%s' to '%s'." % (frm, to), "array")
        an = ArrayConstructNode()
        an.dt = p_type
        an.struct_name = p_struct
        if tk.type == "(" or auto_size:
            while True:
                n = self.parse_and_reduce(block, finfo)
                if n is None:
                    return None
                self.compare_datatypes(p_type, p_struct, 0, n.datatype(), n.dtname(), n.array_size())
                tk = self.get_token()
                if tk.type == ",":
                    an.initializer.append(n)
                elif not auto_size and tk.type == ")":
                    an.initializer.append(n)
                    break
                elif auto_size and tk.type == "}":
                    an.initializer.append(n)
                    break
                else:
                    if auto_size:
                        self.err_expected("}", ",")
                    self.err_expected(")", ",")
            if len(an.initializer) != p_size:
                self.err("Array size mismatch. Expected %d elements (found %d)." % (p_size, len(an.initializer)), "array")
        else:
            self.err("Expected array initialization.", "array")
        return an

    # -- restricted function usage (frag-only builtins in vertex etc.) --------------------------------------------------
    def validate_restricted_func(self, p_name, info, is_builtin_hint=False):
        in_restricted = info.name == "vertex"
        if not is_builtin_hint:
            for callee in info.calls:
                ci = self.calls_info.get(callee)
                if ci is None:
                    continue
                if in_restricted and ci.name != p_name:
                    continue
                self.validate_restricted_func(p_name, ci)
        if info.restricted:
            name, kind, pos = info.restricted[0]
            if kind == "varying":
                v = self.shader.varyings[name]
                if v.stage == "vertex":
                    return
            self.pos = pos
            if in_restricted:
                self.err("'%s' cannot be used within the 'vertex' processor function." % name, "stage-restricted")
            self.err("'%s' cannot be used here, because '%s' is called by the 'vertex' processor function (which is not allowed)." % (name, info.name), "stage-restricted")

    # -- expression parser -------------------------------------------------------------------------------------------------
    def parse_and_reduce(self, block, finfo, info=None):
        expr = self.parse_expression(block, finfo, info)
        if expr is None:
            return None
        return self.reduce_expression(block, expr)

    def reduce_expression(self, block, node):
        if node.kind != N_OP:
            return node
        op = node
        if op.op == "construct":
            t = op.datatype()
            base = scalar_type(t)
            card = cardinality(t)
            values = []
            for i in range(1, len(op.args)):
                op.args[i] = self.reduce_expression(block, op.args[i])
                a = op.args[i]
                if a.kind == N_CONST:
                    if scalar_type(a.dt) == base:
                        values.extend(a.values)
                    elif scalar_type(a.dt) == a.dt:
                        ok, v = convert_constant_like(a, base)
                        if not ok:
                            return node
                        values.append(v[0] if v else 0)
                    else:
                        return node
                else:
                    return node
            if len(values) == 1:
                if T_MAT2 <= t <= T_MAT4:
                    size = 2 + (t - T_MAT2)
                    v0 = values[0]
                    values = [v0 if i == j else 0.0 for i in range(size) for j in range(size)]
                else:
                    values = values * card
            elif len(values) != card:
                return node
            return ConstNode(op.datatype(), values)
        if op.op == "neg":
            op.args[0] = self.reduce_expression(block, op.args[0])
            a = op.args[0]
            if a.kind == N_CONST:
                base = scalar_type(a.dt)
                nv = []
                for v in a.values:
                    if base == T_BOOL:
                        nv.append(not v)
                    elif base == T_INT:
                        nv.append(_wrap_i32(-int(v)))
                    elif base == T_UINT:
                        nv.append(_wrap_u32(-int(v)))
                    elif base == T_FLOAT:
                        nv.append(-v)
                    else:
                        nv.append(v)
                a.values = nv
                return a
        return node

    def parse_expression(self, block, finfo, prev_info=None):
        expression = []   # entries: ("op", opname) or ("node", node)
        while True:
            expr = None
            prepos = self.pos
            tk = self.get_token()
            pos = self.pos
            is_const = False
            tt = tk.type
            if tt == "(":
                expr = self.parse_and_reduce(block, finfo)
                if expr is None:
                    return None
                tk = self.get_token()
                if tk.type != ")":
                    self.err("Expected ')' in expression.", "syntax")
            elif tt == "FLOAT_CONST":
                expr = ConstNode(T_FLOAT, [tk.const])
            elif tt == "INT_CONST":
                expr = ConstNode(T_INT, [_wrap_i32(tk.const)])
            elif tt == "UINT_CONST":
                expr = ConstNode(T_UINT, [_wrap_u32(tk.const)])
            elif tt == "true":
                expr = ConstNode(T_BOOL, [True])
            elif tt == "false":
                expr = ConstNode(T_BOOL, [False])
            elif tt == "void":
                self.err("Void value not allowed in expression.", "syntax")
            elif is_nonvoid_datatype_tk(tt) or tt == "{":
                if tt == "{":
                    self.pos = prepos
                    expr = self.parse_array_constructor_auto(block, finfo)
                    if expr is None:
                        return None
                else:
                    datatype = TYPE_TOKENS[tt]
                    tk = self.get_token()
                    if tk.type == "[":
                        self.pos = prepos
                        expr = self.parse_array_constructor_auto(block, finfo)
                        if expr is None:
                            return None
                    else:
                        if tk.type != "(":
                            self.err("Expected '(' after the type name.", "syntax")
                        func = OpNode("construct")
                        funcname = VarNode(TYPE_NAMES[datatype])
                        func.args.append(funcname)
                        if not self.parse_function_arguments(block, finfo, func):
                            return None
                        ok, ret, rstruct, _c = self.validate_function_call(block, finfo, func)
                        func.ret = ret
                        func.struct_name = rstruct
                        if not ok:
                            self.err("No matching constructor found for: '%s'." % funcname.name, "constructor")
                        expr = self.reduce_expression(block, func)
            elif tt == "ident":
                self.pos = prepos
                tk = self.get_token()   # identifier
                identifier = tk.text
                pstruct = self.shader.structs.get(identifier)
                struct_init = pstruct is not None
                tk = self.get_token()
                if tk.type == "(":
                    if struct_init:
                        func = OpNode("struct")
                        func.struct_name = identifier
                        func.ret = T_STRUCT
                        funcname = VarNode(identifier)
                        func.args.append(funcname)
                        for mi, m in enumerate(pstruct):
                            if m["array_size"] != 0:
                                nexpr = self.parse_array_constructor_typed(block, finfo, m["type"], m["struct_name"], m["array_size"])
                                if nexpr is None:
                                    return None
                            else:
                                nexpr = self.parse_and_reduce(block, finfo)
                                if nexpr is None:
                                    return None
                                if not self.compare_datatypes(m["type"], m["struct_name"], 0, nexpr.datatype(), nexpr.dtname(), nexpr.array_size()):
                                    return None
                            if mi + 1 < len(pstruct):
                                tk = self.get_token()
                                if tk.type != ",":
                                    self.err_expected(",")
                            func.args.append(nexpr)
                        tk = self.get_token()
                        if tk.type != ")":
                            self.err_expected(")")
                        expr = func
                    else:
                        expr = self.parse_function_call(block, finfo, identifier)
                        if expr is None:
                            return None
                else:
                    self.last_name = identifier
                    self.last_type = None
                    self.pos = pos
                    data_type = None
                    ident_type = None
                    array_size = 0
                    struct_name = ""
                    is_local = False
                    if block is not None and block.block_tag != "global":
                        found = any(d[2] == block.block_tag and True for d in BUILTINS.get(identifier, []))
                        if not found:
                            self.err("Unknown identifier in expression: '%s'." % identifier, "undefined-identifier")
                    else:
                        r = self.find_identifier(block, False, finfo, identifier)
                        if r is None:
                            if identifier in ("SCREEN_TEXTURE", "DEPTH_TEXTURE", "NORMAL_ROUGHNESS_TEXTURE"):
                                lower = identifier.lower()
                                self.err("%s has been removed in favor of using hint_%s with a uniform.\nTo continue with minimal code changes add 'uniform sampler2D %s : hint_%s, filter_linear_mipmap;' near the top of your shader." % (identifier, lower, identifier, lower), "undefined-identifier")
                            self.err(self.undefined_message(identifier), self.undefined_code(identifier))
                        data_type = r["type"]
                        ident_type = r["itype"]
                        is_const = r["is_const"]
                        array_size = r["asize"]
                        struct_name = r["struct_name"]
                        if self.is_const_decl and not is_const:
                            self.err("Expected constant expression.", "const-expr")
                        if ident_type == "function":
                            self.err("Can't use function as identifier: '%s'." % identifier, "undefined-identifier")
                        if ident_type == "varying":
                            prev_pos = self.pos
                            next_token = self.get_token()
                            if next_token.type == "[":
                                self.get_token()
                                self.get_token()
                                next_token = self.get_token()
                            self.pos = prev_pos
                            var = self.shader.varyings[identifier]
                            ci = self.calls_info.get(self.current_function)
                            if ci is not None:
                                ci.restricted.append((identifier, "varying", prev_pos))
                            if next_token.type in ASSIGN_TOKENS:
                                msg = self.validate_varying_assign(identifier, var)
                                if msg:
                                    self.err(msg, "varying")
                            elif var.stage == "unknown" and var.type < T_INT:
                                if self.current_function == "vertex":
                                    self.err("Varying with '%s' data type may only be used in the 'fragment' function." % TYPE_NAMES[var.type], "varying")
                                self.err("Varying '%s' must be assigned in the 'fragment' function first." % identifier, "varying")
                        self.last_type = "constant" if is_const else ident_type
                        is_local = ident_type in ("local", "argument")
                    index_expr = call_expr = assign_expr = None
                    if array_size > 0:
                        prepos2 = self.pos
                        tk = self.get_token()
                        if tk.type == "=":
                            if is_const:
                                self.err("Constants cannot be modified.", "assign-readonly")
                            assign_expr = self.parse_array_constructor_typed(block, finfo, data_type, struct_name, array_size)
                            if assign_expr is None:
                                return None
                        elif tk.type == ".":
                            self.completion_class = "array"
                            if block is not None:
                                block.block_tag = "array"
                            call_expr = self.parse_and_reduce(block, finfo)
                            if block is not None:
                                block.block_tag = "global"
                            if call_expr is None:
                                return None
                        elif tk.type == "[":
                            index_expr = self.parse_and_reduce(block, finfo)
                            if index_expr is None:
                                return None
                            if index_expr.array_size() != 0 or index_expr.datatype() not in (T_INT, T_UINT):
                                self.err("Only integer expressions are allowed for indexing.", "array")
                            if index_expr.kind == N_CONST and index_expr.values:
                                value = index_expr.values[0]
                                if value < 0 or value >= array_size:
                                    self.err("Index [%d] out of range [%d..%d]." % (value, 0, array_size - 1), "array")
                            tk = self.get_token()
                            if tk.type != "]":
                                self.err_expected("]")
                        else:
                            self.pos = prepos2
                        an = ArrayNode()
                        an.name = identifier
                        an.dt = data_type
                        an.struct_name = struct_name
                        an.index_expr = index_expr
                        an.call_expr = call_expr
                        an.assign_expr = assign_expr
                        an.is_const = is_const
                        an.asize = array_size
                        an.is_local = is_local
                        expr = an
                    else:
                        expr = VarNode(identifier, data_type if data_type is not None else T_MAX, is_const, struct_name, is_local)
            elif tt == "+":
                continue
            elif tt in ("-", "!", "~", "++", "--"):
                expression.append(("op", "neg" if tt == "-" else tt))
                continue
            else:
                valid = False
                if block is not None and block.block_type == "for_expression" and tt == ")":
                    valid = True
                    self.pos = prepos
                    expr = OpNode("empty")
                if not valid:
                    if tt != ";":
                        self.err("Expected expression, found: '%s'." % token_text(tk), "syntax")
                    self.pos = prepos
                    expr = OpNode("empty")
            # postfix: member, index, ++/--
            while True:
                pos2 = self.pos
                tk = self.get_token()
                if tk.type == ".":
                    dt = expr.datatype()
                    st = expr.dtname()
                    if not expr.indexed() and expr.array_size() > 0:
                        self.completion_class = "array"
                        if block is not None:
                            block.block_tag = "array"
                        call_expression = self.parse_and_reduce(block, finfo)
                        if block is not None:
                            block.block_tag = "global"
                        if call_expression is None:
                            return None
                        expr = call_expression
                        break
                    tk = self.get_token()
                    if tk.type != "ident":
                        self.err("Expected an identifier as a member.", "member")
                    ident = tk.text
                    ok = True
                    repeated = False
                    mix_error = False
                    member_type = T_VOID
                    member_struct = ""
                    asize = 0
                    if dt == T_STRUCT:
                        ok = False
                        for m in self.shader.structs.get(st, []):
                            if m["name"] == ident:
                                member_type = m["type"]
                                asize = m["array_size"]
                                if member_type == T_STRUCT:
                                    member_struct = m["struct_name"]
                                ok = True
                                break
                    elif dt in (T_BVEC2, T_IVEC2, T_UVEC2, T_VEC2, T_BVEC3, T_IVEC3, T_UVEC3, T_VEC3, T_BVEC4, T_IVEC4, T_UVEC4, T_VEC4):
                        ncomp = {T_BVEC2: 2, T_IVEC2: 2, T_UVEC2: 2, T_VEC2: 2, T_BVEC3: 3, T_IVEC3: 3, T_UVEC3: 3, T_VEC3: 3}.get(dt, 4)
                        l = len(ident)
                        if 1 <= l <= 4:
                            member_type = dt + (l - ncomp)
                        else:
                            ok = False
                        if ok:
                            used = [set(), set(), set()]
                            for ch in ident:
                                placed = False
                                for si, symbols in enumerate(SWIZZLE_SETS):
                                    if ch in symbols[:ncomp]:
                                        placed = True
                                        if any(used[sj] for sj in range(3) if sj != si):
                                            mix_error = True
                                            break
                                        if ch in used[si]:
                                            repeated = True
                                        else:
                                            used[si].add(ch)
                                        break
                                if mix_error:
                                    break
                                if not placed:
                                    ok = False
                    else:
                        ok = False
                    if mix_error:
                        self.err("Cannot combine symbols from different sets in expression '.%s'." % ident, "member")
                    if not ok:
                        self.err("Invalid member for '%s' expression: '.%s'." % (st if dt == T_STRUCT else TYPE_NAMES[dt] if dt < T_MAX else "?", ident), "member")
                    mn = MemberNode()
                    mn.basetype = dt
                    mn.basetype_const = is_const
                    mn.dt = member_type
                    mn.base_struct_name = st
                    mn.struct_name = member_struct
                    mn.asize = asize
                    mn.name = ident
                    mn.owner = expr
                    mn.dup = repeated
                    if asize > 0:
                        prev_pos = self.pos
                        tk = self.get_token()
                        if tk.type == "=":
                            if self.last_type == "constant":
                                self.err("Constants cannot be modified.", "assign-readonly")
                            mn.assign_expr = self.parse_array_constructor_typed(block, finfo, member_type, member_struct, asize)
                            if mn.assign_expr is None:
                                return None
                        elif tk.type == ".":
                            self.completion_class = "array"
                            if block is not None:
                                block.block_tag = "array"
                            mn.call_expr = self.parse_and_reduce(block, finfo)
                            if block is not None:
                                block.block_tag = "global"
                            if mn.call_expr is None:
                                return None
                        elif tk.type == "[":
                            index_expression = self.parse_and_reduce(block, finfo)
                            if index_expression is None:
                                return None
                            if index_expression.array_size() != 0 or index_expression.datatype() not in (T_INT, T_UINT):
                                self.err("Only integer expressions are allowed for indexing.", "array")
                            if index_expression.kind == N_CONST and index_expression.values:
                                value = index_expression.values[0]
                                if value < 0 or value >= asize:
                                    self.err("Index [%d] out of range [%d..%d]." % (value, 0, asize - 1), "array")
                            tk = self.get_token()
                            if tk.type != "]":
                                self.err_expected("]")
                            mn.index_expr = index_expression
                        else:
                            self.pos = prev_pos
                    expr = mn
                elif tk.type == "[":
                    index = self.parse_and_reduce(block, finfo)
                    if index is None:
                        return None
                    if index.array_size() != 0 or index.datatype() not in (T_INT, T_UINT):
                        self.err("Only integer expressions are allowed for indexing.", "array")
                    member_type = T_VOID
                    member_struct = ""
                    if expr.array_size() > 0:
                        if index.kind == N_CONST:
                            ic = index.values[0] & 0xFFFFFFFF if index.values else 0
                            if ic >= expr.array_size():
                                self.err("Index [%d] out of range [%d..%d]." % (ic, 0, expr.array_size() - 1), "array")
                        member_type = expr.datatype()
                        if member_type == T_STRUCT:
                            member_struct = expr.dtname()
                    else:
                        et = expr.datatype()
                        table = {T_BVEC2: (2, T_BOOL), T_VEC2: (2, T_FLOAT), T_IVEC2: (2, T_INT), T_UVEC2: (2, T_UINT), T_MAT2: (2, T_VEC2),
                                 T_BVEC3: (3, T_BOOL), T_VEC3: (3, T_FLOAT), T_IVEC3: (3, T_INT), T_UVEC3: (3, T_UINT), T_MAT3: (3, T_VEC3),
                                 T_BVEC4: (4, T_BOOL), T_VEC4: (4, T_FLOAT), T_IVEC4: (4, T_INT), T_UVEC4: (4, T_UINT), T_MAT4: (4, T_VEC4)}
                        if et not in table:
                            self.err("An object of type '%s' can't be indexed." % (expr.dtname() if et == T_STRUCT else TYPE_NAMES[et] if et < T_MAX else "?"), "array")
                        lim, member_type = table[et]
                        if index.kind == N_CONST:
                            ic = index.values[0] & 0xFFFFFFFF if index.values else 0
                            if ic >= lim:
                                self.err("Index [%d] out of range [%d..%d]." % (ic, 0, lim - 1), "array")
                    op = OpNode("index")
                    op.ret = member_type
                    op.struct_name = member_struct
                    op.args = [expr, index]
                    expr = op
                    tk = self.get_token()
                    if tk.type != "]":
                        self.err_expected("]")
                elif tk.type in ("++", "--"):
                    op = OpNode("post--" if tk.type == "--" else "post++")
                    op.args.append(expr)
                    ok, op.ret, op.ret_asize, _s = validate_operator(op)
                    if not ok:
                        self.err("Invalid base type for increment/decrement operator.", "operator-types")
                    msg = self.validate_assign(expr, finfo)
                    if msg:
                        self.err(msg, None)
                    expr = op
                else:
                    self.pos = pos2
                    break
            expression.append(("node", expr))
            pos = self.pos
            tk = self.get_token()
            if prev_info is not None and tk.type == prev_info.tt_break and not prev_info.is_last_expr:
                break
            if tk.type in OPERATOR_TOKENS:
                o = TOKEN_TO_OP[tk.type]
                expression.append(("op", o))
                if o == "?:":
                    info = ExprInfo(expression, ":")
                    expr = self.parse_and_reduce(block, finfo, info)
                    if expr is None:
                        return None
                    expression.append(("op", ":"))
                    info.is_last_expr = prev_info.is_last_expr if prev_info is not None else True
                    expr = self.parse_and_reduce(block, finfo, info)
                    if expr is None:
                        return None
                    break
            else:
                self.pos = pos
                break

        # reduce the flat list into a tree, respecting precedence
        while len(expression) > 1:
            next_op = -1
            min_priority = 0xFFFFF
            is_unary = False
            is_ternary = False
            for i, (k, v) in enumerate(expression):
                if k != "op":
                    continue
                prio = PRIORITY[v]
                unary = v in UNARY_OPS
                ternary = v in ("?:", ":")
                if prio < min_priority:
                    next_op = i
                    min_priority = prio
                    is_unary = unary
                    is_ternary = ternary
            if is_unary:
                expr_pos = next_op
                while expression[expr_pos][0] == "op":
                    expr_pos += 1
                    if expr_pos == len(expression):
                        self.err("Unexpected end of expression.", "syntax")
                for i in range(expr_pos - 1, next_op - 1, -1):
                    op = OpNode(expression[i][1])
                    if op.op in ("++", "--"):
                        msg = self.validate_assign(expression[i + 1][1], finfo)
                        if msg:
                            self.err(msg, None)
                    op.args.append(expression[i + 1][1])
                    ok, op.ret, op.ret_asize, _s = self.validate_op(block, finfo, op)
                    if not ok:
                        at = []
                        for a in op.args:
                            s = TYPE_NAMES[a.datatype()] if a.datatype() < T_MAX else "?"
                            if not a.indexed() and a.array_size() > 0:
                                s += "[%d]" % a.array_size()
                            at.append(s)
                        self.err("Invalid arguments to unary operator '%s': %s." % ("-" if op.op == "neg" else op.op, ", ".join(at)), "operator-types")
                    expression[i] = ("node", self.reduce_expression(block, op))
                    del expression[i + 1]
            elif is_ternary:
                if next_op < 1 or next_op >= len(expression) - 1:
                    self.err("Parser bug.", "syntax")
                if next_op + 2 >= len(expression) or expression[next_op + 2] != ("op", ":"):
                    self.err("Missing matching ':' for select operator.", "syntax")
                op = OpNode(expression[next_op][1])
                op.args = [expression[next_op - 1][1], expression[next_op + 1][1], expression[next_op + 3][1]]
                expression[next_op - 1] = ("node", op)
                ok, op.ret, op.ret_asize, op.struct_name = self.validate_op(block, finfo, op)
                if not ok:
                    at = []
                    for a in op.args:
                        dt = a.datatype()
                        s = a.dtname() if dt == T_STRUCT else TYPE_NAMES[dt] if dt < T_MAX else "?"
                        if not a.indexed() and a.array_size() > 0:
                            s += "[%d]" % a.array_size()
                        at.append(s)
                    self.err("Invalid argument to ternary operator: '%s'." % ", ".join(at), "operator-types")
                for _ in range(4):
                    del expression[next_op]
            else:
                if next_op < 1 or next_op >= len(expression) - 1:
                    self.err("Parser bug.", "syntax")
                op = OpNode(expression[next_op][1])
                if expression[next_op - 1][0] == "op":
                    self.err("Parser bug.", "syntax")
                if op.op in ASSIGN_OPS:
                    left = expression[next_op - 1][1]
                    if block is not None and left.kind == N_VAR:
                        block.use_op_eval = left.is_const
                    msg = self.validate_assign(left, finfo)
                    if msg:
                        self.err(msg, None)
                if expression[next_op + 1][0] == "op":
                    self.err("Parser bug.", "syntax")
                op.args = [expression[next_op - 1][1], expression[next_op + 1][1]]
                expression[next_op - 1] = ("node", op)
                ok, op.ret, op.ret_asize, _s = self.validate_op(block, finfo, op)
                if not ok:
                    at = []
                    for a in op.args:
                        dt = a.datatype()
                        s = a.dtname() if dt == T_STRUCT else TYPE_NAMES[dt] if dt < T_MAX else "?"
                        if not a.indexed() and a.array_size() > 0:
                            s += "[%d]" % a.array_size()
                        at.append(s)
                    self.err("Invalid arguments to operator '%s': '%s'." % (op.op, ", ".join(at)), "operator-types")
                del expression[next_op]
                del expression[next_op]
        if block is not None:
            block.use_op_eval = True
        if prev_info is not None:
            prev_info.expression.append(expression[0])
        return expression[0][1]

    def undefined_code(self, ident):
        """'wrong-stage' when the name is a built-in of another stage of the same shader type."""
        for fname, fi in self.stages.items():
            if ident in fi.built_ins and fname not in ("global", "constants"):
                return "wrong-stage"
        return "undefined-identifier"

    def undefined_message(self, ident):
        msg = "Unknown identifier in expression: '%s'." % ident
        for fname, fi in self.stages.items():
            if ident in fi.built_ins and fname not in ("global", "constants"):
                where = [f for f, g in self.stages.items() if ident in g.built_ins and f not in ("global", "constants")]
                msg += " (checker note: '%s' is a built-in of %s only; helper functions and other stages do not see it, pass it as an argument)" % (
                    ident, ", ".join(w + "()" for w in where))
                break
        return msg

    def validate_op(self, block, finfo, op):
        ok, ret, rsize, rstruct = validate_operator(op)
        if ok and (block is None or block.use_op_eval):
            if op.args[0].datatype() == T_STRUCT:
                return True, ret, rsize, rstruct
            op.ret = ret
            try:
                self._eval(block, finfo, op)
            except ShaderError as e:
                e.line = self.tk_line
                raise
        return ok, ret, rsize, rstruct

    def _eval(self, block, finfo, op):
        # fold with the values of constant variables: give eval_operator stand-in constants for variable operands
        proxies = []
        for a in op.args:
            if a.kind == N_VAR:
                proxies.append(ConstNode(a.dt, self.node_values(block, finfo, a), a.struct_name))
            else:
                proxies.append(a)
        orig = op.args
        op.args = proxies
        try:
            eval_operator(op)
        finally:
            op.args = orig


    # -- sampler arguments: filter / repeat / hint must agree for every call of a helper function -------------------------
    @staticmethod
    def _sanitize_hint(h):
        return h if h in ("hint_screen_texture", "hint_normal_roughness_texture", "hint_depth_texture") else None

    def propagate_sampler_uniform(self, fname, argument, flt, rep, hint):
        for f in self.shader.vfunctions:
            if f.name == fname:
                arg = f.arguments[argument]
                if arg.tex_builtin_check:
                    self.err("Sampler argument %d of function '%s' called more than once using both built-ins and uniform textures, this is not supported (use either one or the other)." % (argument, fname), "function-args")
                if arg.tex_argument_check:
                    if arg.tex_filter == flt and arg.tex_repeat == rep and arg.tex_hint == self._sanitize_hint(hint):
                        return
                    self.err("Sampler argument %d of function '%s' called more than once using textures that differ in either filter, repeat, or texture hint setting." % (argument, fname), "function-args")
                arg.tex_argument_check = True
                arg.tex_filter = flt
                arg.tex_repeat = rep
                arg.tex_hint = self._sanitize_hint(hint)
                for fn2, idxs in list(arg.tex_connect.items()):
                    for idx in list(idxs):
                        self.propagate_sampler_uniform(fn2, idx, flt, rep, hint)
                return

    def propagate_sampler_builtin(self, fname, argument, builtin):
        for f in self.shader.vfunctions:
            if f.name == fname:
                arg = f.arguments[argument]
                if arg.tex_argument_check:
                    self.err("Sampler argument %d of function '%s' called more than once using both built-ins and uniform textures, this is not supported (use either one or the other)." % (argument, fname), "function-args")
                if arg.tex_builtin_check:
                    if arg.tex_builtin == builtin:
                        return
                    self.err("Sampler argument %d of function '%s' called more than once using different built-ins. Only calling with the same built-in is supported." % (argument, fname), "function-args")
                arg.tex_builtin_check = True
                arg.tex_builtin = builtin
                for fn2, idxs in list(arg.tex_connect.items()):
                    for idx in list(idxs):
                        self.propagate_sampler_builtin(fn2, idx, builtin)
                return

    # -- function calls -------------------------------------------------------------------------------------------------
    def parse_function_call(self, block, finfo, identifier):
        """The identifier and the '(' are consumed. Mirrors the 'a function call' branch of _parse_expression."""
        if self.is_const_decl and identifier in self.shader.functions:
            self.err("Expected constant expression.", "const-expr")
        rname = name = identifier
        func = OpNode("call")
        funcname = VarNode(name)
        funcname.rname = name
        func.args.append(funcname)
        self.parse_function_arguments(block, finfo, func)
        b = block
        while b is not None:
            if name in b.variables:
                self.err("Expected a function name.", "syntax")
            b = b.parent_block
        arg_count = len(func.args)
        function_index = None
        max_valid_args = 0
        for i, f in enumerate(self.shader.vfunctions):
            if not f.callable or f.rname != rname or arg_count - 1 != len(f.arguments):
                continue
            found = True
            valid_args = 0
            for j in range(1, arg_count):
                a = f.arguments[j - 1]
                bn = func.args[j]
                if a.type == bn.datatype() and a.array_size == bn.array_size():
                    if a.type == T_STRUCT:
                        if a.struct_name != bn.dtname():
                            found = False
                            break
                        valid_args += 1
                    else:
                        valid_args += 1
                else:
                    if (self.function_overload_count.get(rname, 0) == 0 and scalar_type(a.type) == a.type and bn.kind == N_CONST
                            and a.array_size == 0 and convert_constant_like(bn, a.type)[0]):
                        continue
                    found = False
                    break
            if valid_args > max_valid_args:
                name = f.name
                funcname.name = name
                max_valid_args = valid_args
            if not found:
                continue
            name = f.name
            funcname.name = name
            function_index = i
            break

        if name != self.current_function:
            cur = self.calls_info.get(self.current_function)
            if cur is None:
                cur = self.calls_info[self.current_function] = CallInfo(self.current_function)
            if name in self.calls_info:
                cur.calls.append(name)
            is_builtin = False
            if self.is_supported_frag_only_funcs and self.stages:
                for fi in self.stages.values():
                    if name in fi.stage_functions:
                        cur.restricted.append((name, "builtin", self.pos))
                        is_builtin = True
                        break
            if not is_builtin and name in FRAG_ONLY:
                if not self.is_supported_frag_only_funcs:
                    self.err("Built-in function '%s' is not supported for the '%s' shader type." % (name, self.shader_type), "stage-restricted")
                cur.restricted.append((name, "builtin", self.pos))
                is_builtin = True
            if self.is_supported_frag_only_funcs and self.current_function == "vertex" and "vertex" in self.stages:
                self.validate_restricted_func(name, self.calls_info["vertex"], is_builtin)

        ok, ret, rstruct, is_custom = self.validate_function_call(block, finfo, func)
        func.ret = ret
        func.struct_name = rstruct
        if not ok:
            self.err("No matching function found for: '%s'." % funcname.rname, "function-args")
        self.completion_class = "global"
        if function_index is not None:
            cf = self.shader.vfunctions[function_index]
            func.ret = cf.return_type
            func.struct_name = cf.return_struct_name
            func.ret_asize = cf.return_array_size
            for i, ca in enumerate(cf.arguments):
                argidx = i + 1
                if argidx >= arg_count:
                    break
                error = False
                n = func.args[argidx]
                qual = ca.qualifier
                is_out = qual != "in"
                if n.kind in (N_VAR, N_ARRAY):
                    varname = n.name
                    v = self.shader.varyings.get(varname)
                    if v is not None:
                        if v.stage == "unknown":
                            error = is_out
                        elif v.stage == "vertex":
                            error = is_out and self.current_function != "vertex"
                        elif v.stage == "fragment":
                            if not is_out:
                                if self.current_function not in ("fragment", "light"):
                                    error = True
                            elif self.current_function != "fragment":
                                error = True
                        if error:
                            self.err("Varying '%s' cannot be passed for the '%s' parameter in that context." % (varname, qual), "varying")
                if ca.is_const or is_out:
                    varname = ""
                    if n.kind in (N_CONST, N_OP, N_ARRAY_CONSTRUCT):
                        if not ca.is_const:
                            error = True
                    elif n.kind == N_ARRAY:
                        if not ca.is_const and (n.call_expr is not None or n.is_const):
                            error = True
                        varname = n.name
                    elif n.kind == N_VAR:
                        if n.is_const and not ca.is_const:
                            error = True
                        varname = n.name
                    elif n.kind == N_MEMBER:
                        if n.basetype_const and is_out:
                            error = True
                    if not error and varname:
                        if varname in self.shader.constants or varname in self.shader.uniforms:
                            error = True
                        elif varname in finfo.built_ins and finfo.built_ins[varname][1]:
                            error = True
                    if error:
                        self.err("A constant value cannot be passed for the '%s' parameter." % qual, "function-args")
                if is_sampler(ca.type):
                    varname = n.name if n.kind in (N_VAR, N_ARRAY) else ""
                    u = self.shader.uniforms.get(varname)
                    if u is not None:
                        self.propagate_sampler_uniform(name, i, u.filter, u.repeat, u.hint)
                    elif varname in finfo.built_ins:
                        if is_custom and varname == "RADIANCE":
                            self.err("Unable to pass RADIANCE texture sampler as a parameter to a custom function. Consider sampling it in the main function and then passing the vector result to the custom function.", "function-args")
                        self.propagate_sampler_builtin(name, i, varname)
                    else:
                        base = self.enclosing_function(block)
                        if base is not None:
                            for a in base.parent_function.arguments:
                                if a.name == varname:
                                    a.tex_connect.setdefault(cf.name, set()).add(i)
                                    break
        return func

    # -- statements ------------------------------------------------------------------------------------------------------
    def find_flow(self, block, flow_op):
        for st in reversed(block.statements):
            if st.kind == N_FLOW:
                if st.flow_op == flow_op:
                    return True
                for b in reversed(st.blocks):
                    if b.kind == N_BLOCK and self.find_flow(b, flow_op):
                        return True
            elif st.kind == N_BLOCK:
                if self.find_flow(st, flow_op):
                    return True
        return False

    def enclosing_function(self, block):
        b = block
        while b is not None and b.parent_function is None:
            b = b.parent_block
        return b

    def parse_block(self, block, finfo, just_one=False, can_break=False, can_continue=False):
        while True:
            pos = self.pos
            tk = self.get_token()
            if block is not None and block.block_type == "switch":
                if tk.type not in ("case", "default", "}"):
                    self.err("A switch may only contain 'case' and 'default' blocks.", "syntax")
            is_struct = tk.text in self.shader.structs and tk.type == "ident" and not (
                block is not None and self.find_identifier(block, False, finfo, tk.text))
            is_var_init = False
            is_condition = False
            tt = tk.type
            if tt == "}":
                if just_one:
                    self.err_expected("}")
                return
            elif tt == "const" or tt in PRECISION_TOKENS or is_nonvoid_datatype_tk(tt) or is_struct:
                is_var_init = True
                struct_name = tk.text if is_struct else ""
                is_const = False
                if tt == "const":
                    is_const = True
                    tk = self.get_token()
                    if not is_struct:
                        is_struct = tk.type == "ident" and tk.text in self.shader.structs
                        struct_name = tk.text
                precision = None
                if tk.type in PRECISION_TOKENS:
                    precision = tk.type
                    tk = self.get_token()
                    if not is_struct:
                        is_struct = tk.type == "ident" and tk.text in self.shader.structs
                if precision is not None and not is_nonvoid_datatype_tk(tk.type):
                    self.err("Expected variable type after precision modifier.", "precision")
                if not is_struct and not is_variable_datatype_tk(tk.type):
                    self.err("Invalid variable type (samplers are not allowed).", "syntax")
                dtype = T_STRUCT if is_struct else TYPE_TOKENS[tk.type]
                if precision is not None:
                    self.validate_precision(dtype)
                array_size = 0
                fixed_array_size = False
                first = True
                while True:
                    unknown_size = False
                    size_expr = None
                    tk = self.get_token()
                    if first:
                        first = False
                        if tk.type != "ident" and tk.type != "[":
                            self.err("Expected an identifier or '[' after type.", "syntax")
                        if tk.type == "[":
                            array_size, unknown_size, size_expr = self.parse_array_size(block, finfo, False)
                            fixed_array_size = True
                            tk = self.get_token()
                    if tk.type != "ident":
                        self.err("Expected an identifier.", "syntax")
                    name = tk.text
                    r = self.find_identifier(block, True, finfo, name)
                    if r is not None and r["itype"] != "function":
                        self.err_redefinition(name)
                    self.is_const_decl = is_const
                    var = dict(type=dtype, precision=precision, line=self.tk_line, array_size=array_size, is_const=is_const,
                               struct_name=struct_name, values=[])
                    tk = self.get_token()
                    if tk.type == "[":
                        var["array_size"], unknown_size, size_expr = self.parse_array_size(block, finfo, False)
                        array_size = var["array_size"]
                        tk = self.get_token()
                    if var["array_size"] > 0 or unknown_size:
                        full_def = False
                        if tk.type == "=":
                            prev_pos = self.pos
                            tk = self.get_token()
                            if tk.type == "ident":
                                self.pos = prev_pos
                                n = self.parse_and_reduce(block, finfo)
                                if n is None:
                                    self.err("Expected array initializer.", "array")
                                if unknown_size:
                                    var["array_size"] = n.array_size()
                                self.compare_datatypes(var["type"], var["struct_name"], var["array_size"], n.datatype(), n.dtname(), n.array_size())
                                tk = self.get_token()
                            else:
                                if tk.type != "{":
                                    if unknown_size:
                                        self.err_expected("{")
                                    full_def = True
                                    precision2 = None
                                    if tk.type in PRECISION_TOKENS:
                                        precision2 = tk.type
                                        tk = self.get_token()
                                        if not is_nonvoid_datatype_tk(tk.type):
                                            self.err("Expected data type after precision modifier.", "precision")
                                    if tk.text in self.shader.structs and tk.type == "ident":
                                        type2 = T_STRUCT
                                        struct_name2 = tk.text
                                    else:
                                        struct_name2 = ""
                                        if not is_variable_datatype_tk(tk.type):
                                            self.err("Invalid data type for the array.", "array")
                                        type2 = TYPE_TOKENS[tk.type]
                                    if precision2 is not None:
                                        self.validate_precision(type2)
                                    array_size2 = 0
                                    tk = self.get_token()
                                    if tk.type == "[":
                                        array_size2, is_unknown, _e = self.parse_array_size(block, finfo, False)
                                        if is_unknown:
                                            array_size2 = var["array_size"]
                                        tk = self.get_token()
                                    else:
                                        self.err_expected("[")
                                    if precision != precision2 or dtype != type2 or struct_name != struct_name2 or var["array_size"] != array_size2:
                                        self.err("Cannot convert from '%s[%d]' to '%s[%d]'." % (
                                            struct_name2 if type2 == T_STRUCT else TYPE_NAMES[type2], array_size2,
                                            struct_name if dtype == T_STRUCT else TYPE_NAMES[dtype], var["array_size"]), "array")
                                curly = tk.type == "{"
                                if unknown_size:
                                    if not curly:
                                        self.err_expected("{")
                                elif full_def and curly:
                                    self.err_expected("(")
                                if tk.type == "(" or curly:
                                    count = 0
                                    while True:
                                        n = self.parse_and_reduce(block, finfo)
                                        if n is None:
                                            return
                                        if is_const and n.kind == N_OP and n.op == "call":
                                            self.err("Expected a constant expression.", "const-expr")
                                        self.compare_datatypes(var["type"], struct_name, 0, n.datatype(), n.dtname(), 0)
                                        count += 1
                                        tk = self.get_token()
                                        if tk.type == ",":
                                            continue
                                        elif not curly and tk.type == ")":
                                            break
                                        elif curly and tk.type == "}":
                                            break
                                        else:
                                            if curly:
                                                self.err_expected("}", ",")
                                            self.err_expected(")", ",")
                                    if unknown_size:
                                        var["array_size"] = count
                                    elif count != var["array_size"]:
                                        self.err("Array size mismatch. Expected %d elements (found %d)." % (var["array_size"], count), "array")
                                    tk = self.get_token()
                                else:
                                    self.err_expected("(")
                        else:
                            if unknown_size:
                                self.err("Expected array initialization.", "array")
                            if is_const:
                                self.err("Expected initialization of constant.", "const-expr")
                        array_size = var["array_size"]
                    elif tk.type == "=":
                        block.use_op_eval = is_const
                        n = self.parse_and_reduce(block, finfo)
                        if n is None:
                            return
                        if is_const and n.kind == N_OP and n.op == "call":
                            for i in range(1, len(n.args)):
                                if not self.check_node_constness(n.args[i]):
                                    self.err("Expected constant expression for argument %d of function call after '='." % (i - 1), "const-expr")
                        if is_const:
                            var["values"] = list(n.vals())
                        self.compare_datatypes(var["type"], var["struct_name"], var["array_size"], n.datatype(), n.dtname(), n.array_size())
                        tk = self.get_token()
                    else:
                        if is_const:
                            self.err("Expected initialization of constant.", "const-expr")
                    block.variables[name] = var
                    self.is_const_decl = False
                    if not fixed_array_size:
                        array_size = 0
                    if tk.type == ";":
                        break
                    elif tk.type != ",":
                        self.err_expected(",", ";")
                block.statements.append(OtherNode(N_VARDECL))
            elif tt == "{":
                nb = Block(block)
                self.parse_block(nb, finfo, False, can_break, can_continue)
                block.statements.append(nb)
            elif tt == "if":
                tk = self.get_token()
                if tk.type != "(":
                    self.err_expected_after("(", "if")
                cf = OtherNode(N_FLOW, "if")
                n = self.parse_and_reduce(block, finfo)
                if n is None:
                    return
                if n.datatype() != T_BOOL:
                    self.err("Expected a boolean expression.", "condition")
                tk = self.get_token()
                if tk.type != ")":
                    self.err_expected(")")
                b1 = Block(block)
                cf.expressions.append(n)
                cf.blocks.append(b1)
                block.statements.append(cf)
                self.parse_block(b1, finfo, True, can_break, can_continue)
                pos = self.pos
                tk = self.get_token()
                if tk.type == "else":
                    b2 = Block(block)
                    cf.blocks.append(b2)
                    self.parse_block(b2, finfo, True, can_break, can_continue)
                else:
                    self.pos = pos
            elif tt == "switch":
                tk = self.get_token()
                if tk.type != "(":
                    self.err_expected_after("(", "switch")
                cf = OtherNode(N_FLOW, "switch")
                n = self.parse_and_reduce(block, finfo)
                if n is None:
                    return
                data_type = n.datatype()
                if data_type not in (T_INT, T_UINT):
                    self.err("Expected an integer or unsigned integer expression.", "syntax")
                tk = self.get_token()
                if tk.type != ")":
                    self.err_expected(")")
                tk = self.get_token()
                if tk.type != "{":
                    self.err_expected_after("{", "switch")
                sb = Block(block)
                sb.block_type = "switch"
                sb.expected_type = data_type
                cf.expressions.append(n)
                cf.blocks.append(sb)
                block.statements.append(cf)
                pos = self.pos
                tk = self.get_token()
                has_default = False
                if tk.type in ("case", "default"):
                    if tk.type == "default":
                        has_default = True
                    self.pos = pos
                else:
                    self.err_expected("case", "default")
                while True:
                    self.parse_block(sb, finfo, True, True, False)
                    pos = self.pos
                    tk = self.get_token()
                    if tk.type == "case":
                        self.pos = pos
                        continue
                    elif tk.type == "default":
                        if has_default:
                            self.err("Default case must be defined only once.", "syntax")
                        has_default = True
                        self.pos = pos
                        continue
                    else:
                        break
            elif tt == "case":
                if block is not None and block.block_type == "case":
                    self.pos = pos
                    return
                if block is None or block.block_type != "switch":
                    self.err("'case' must be placed within a 'switch' block.", "syntax")
                tk = self.get_token()
                sign = 1
                if tk.type == "-":
                    sign = -1
                    tk = self.get_token()
                if tk.type not in ("INT_CONST", "UINT_CONST"):
                    correct = False
                    if tk.type == "ident":
                        r = self.find_identifier(block, False, finfo, tk.text)
                        if r is None:
                            self.err("Undefined identifier '%s' in a case label." % tk.text, "undefined-identifier")
                        if r["is_const"] and r["type"] == block.expected_type:
                            correct = True
                    if not correct:
                        self.err("Expected an unsigned integer constant." if block.expected_type == T_UINT else "Expected an integer constant.", "syntax")
                    r = self.find_identifier(block, False, finfo, tk.text)
                    v = r["values"]
                    key = v[0] if v else tk.text
                    if key in block.constants:
                        self.err("Duplicated case label: %s." % key, "syntax")
                    block.constants.add(key)
                else:
                    if block.expected_type == T_UINT:
                        if tk.type != "UINT_CONST":
                            self.err("Expected an unsigned integer constant.", "syntax")
                        key = tk.const
                    else:
                        if tk.type != "INT_CONST":
                            self.err("Expected an integer constant.", "syntax")
                        key = tk.const * sign
                    if key in block.constants:
                        self.err("Duplicated case label: %d." % key, "syntax")
                    block.constants.add(key)
                tk = self.get_token()
                if tk.type != ":":
                    self.err_expected(":")
                cf = OtherNode(N_FLOW, "case")
                cb = Block(block)
                cb.block_type = "case"
                cf.blocks.append(cb)
                block.statements.append(cf)
                self.parse_block(cb, finfo, False, True, False)
                return
            elif tt == "default":
                if block is not None and block.block_type == "case":
                    self.pos = pos
                    return
                if block is None or block.block_type != "switch":
                    self.err("'default' must be placed within a 'switch' block.", "syntax")
                tk = self.get_token()
                if tk.type != ":":
                    self.err_expected(":")
                cf = OtherNode(N_FLOW, "default")
                db = Block(block)
                db.block_type = "default"
                cf.blocks.append(db)
                block.statements.append(cf)
                self.parse_block(db, finfo, False, True, False)
                return
            elif tt in ("do", "while"):
                is_do = tt == "do"
                do_block = None
                if is_do:
                    do_block = Block(block)
                    self.parse_block(do_block, finfo, True, True, True)
                    tk = self.get_token()
                    if tk.type != "while":
                        self.err_expected_after("while", "do")
                tk = self.get_token()
                if tk.type != "(":
                    self.err_expected_after("(", "while")
                cf = OtherNode(N_FLOW, "do" if is_do else "while")
                n = self.parse_and_reduce(block, finfo)
                if n is None:
                    return
                tk = self.get_token()
                if tk.type != ")":
                    self.err_expected(")")
                if not is_do:
                    b1 = Block(block)
                    cf.expressions.append(n)
                    cf.blocks.append(b1)
                    block.statements.append(cf)
                    self.parse_block(b1, finfo, True, True, True)
                else:
                    cf.expressions.append(n)
                    cf.blocks.append(do_block)
                    block.statements.append(cf)
                    tk = self.get_token()
                    if tk.type != ";":
                        self.err_expected(";")
            elif tt == "for":
                tk = self.get_token()
                if tk.type != "(":
                    self.err_expected_after("(", "for")
                cf = OtherNode(N_FLOW, "for")
                init_block = Block(block)
                init_block.block_type = "for_init"
                cf.blocks.append(init_block)
                self.parse_block(init_block, finfo, True, False, False)
                cond_block = Block(init_block)
                cond_block.block_type = "for_condition"
                cf.blocks.append(cond_block)
                self.parse_block(cond_block, finfo, True, False, False)
                expr_block = Block(init_block)
                expr_block.block_type = "for_expression"
                cf.blocks.append(expr_block)
                self.parse_block(expr_block, finfo, True, False, False)
                body = Block(init_block)
                cf.blocks.append(body)
                block.statements.append(cf)
                self.parse_block(body, finfo, True, True, True)
            elif tt == "return":
                b = self.enclosing_function(block)
                if b is None:
                    self.err("Parser bug.", "syntax")
                if b.parent_function is not None and finfo.main_function:
                    self.err("Using 'return' in the '%s' processor function is incorrect." % b.parent_function.name, "return")
                pf = b.parent_function
                ret_struct = pf.return_struct_name
                asz = "[%d]" % pf.return_array_size if pf.return_array_size > 0 else ""
                flow = OtherNode(N_FLOW, "return")
                pos = self.pos
                tk = self.get_token()
                if tk.type == ";":
                    if pf.return_type != T_VOID:
                        self.err("Expected 'return' with an expression of type '%s'." % ((ret_struct or TYPE_NAMES[pf.return_type]) + asz), "return")
                else:
                    if pf.return_type == T_VOID:
                        self.err("'void' function cannot return a value.", "return")
                    self.pos = pos
                    expr = self.parse_and_reduce(block, finfo)
                    if expr is None:
                        return
                    if pf.return_type != expr.datatype() or pf.return_array_size != expr.array_size() or ret_struct != expr.dtname():
                        self.err("Expected return with an expression of type '%s'." % ((ret_struct or TYPE_NAMES[pf.return_type]) + asz), "return")
                    tk = self.get_token()
                    if tk.type != ";":
                        self.err_expected_after(";", "return")
                    flow.expressions.append(expr)
                block.statements.append(flow)
                bb = block
                while bb is not None:
                    if bb.block_type in ("case", "default"):
                        return
                    bb = bb.parent_block
            elif tt == "discard":
                if not self.is_discard_supported:
                    self.err("Use of 'discard' is not supported for the '%s' shader type." % self.shader_type, "discard")
                b = self.enclosing_function(block)
                if b is None:
                    self.err("Parser bug.", "syntax")
                if not b.parent_function.can_discard:
                    self.err("'discard' cannot be used within the '%s' processor function." % b.parent_function.name, "discard")
                flow = OtherNode(N_FLOW, "discard")
                pos = self.pos
                tk = self.get_token()
                ci = self.calls_info.get(b.parent_function.name)
                if ci is not None:
                    ci.restricted.append(("discard", "builtin", pos))
                if tk.type != ";":
                    self.err_expected_after(";", "discard")
                block.statements.append(flow)
            elif tt == "break":
                if not can_break:
                    self.err("'break' is not allowed outside of a loop or 'switch' statement.", "loop-control")
                flow = OtherNode(N_FLOW, "break")
                tk = self.get_token()
                if tk.type != ";":
                    self.err_expected_after(";", "break")
                block.statements.append(flow)
                bb = block
                while bb is not None:
                    if bb.block_type in ("case", "default"):
                        return
                    bb = bb.parent_block
            elif tt == "continue":
                if not can_continue:
                    self.err("'continue' is not allowed outside of a loop.", "loop-control")
                flow = OtherNode(N_FLOW, "continue")
                tk = self.get_token()
                if tk.type != ";":
                    self.err_expected_after(";", "continue")
                block.statements.append(flow)
            else:
                self.pos = pos
                expr = self.parse_and_reduce(block, finfo)
                if expr is None:
                    return
                is_condition = expr.datatype() == T_BOOL
                if expr.kind == N_OP and expr.op == "empty":
                    is_var_init = True
                    is_condition = True
                block.statements.append(expr)
                tk = self.get_token()
                if block.block_type == "for_condition":
                    if tk.type == ",":
                        if not is_condition:
                            self.err("The middle expression is expected to have a boolean data type.", "condition")
                        tk = self.peek()
                        if tk.type == ";":
                            self.err("Expected expression, found: '%s'." % token_text(tk), "syntax")
                        continue
                    if tk.type != ";":
                        self.err_expected(",", ";")
                elif block.block_type == "for_expression":
                    if tk.type == ",":
                        tk = self.peek()
                        if tk.type == ")":
                            self.err("Expected expression, found: '%s'." % token_text(tk), "syntax")
                        continue
                    if tk.type != ")":
                        self.err_expected(",", ")")
                elif tk.type != ";":
                    self.err_expected(";")
            if block is not None:
                if block.block_type == "for_init" and not is_var_init:
                    self.err("The left expression is expected to be a variable declaration.", "syntax")
                if block.block_type == "for_condition" and not is_condition:
                    self.err("The middle expression is expected to have a boolean data type.", "condition")
            if just_one:
                break

    def validate_precision(self, dtype):
        if dtype == T_STRUCT:
            self.err("The precision modifier cannot be used on structs.", "precision")
        if dtype in (T_BOOL, T_BVEC2, T_BVEC3, T_BVEC4):
            self.err("The precision modifier cannot be used on boolean types.", "precision")


    # -- render / stencil modes -----------------------------------------------------------------------------------------
    def parse_shader_mode(self, is_stencil, modes, defined):
        tk = self.get_token()
        mode = tk.text if tk.type == "ident" else ""
        if not mode:
            self.err("Expected an identifier for %s mode." % ("stencil" if is_stencil else "render"), "render-mode")
        current = self.shader.stencil_modes if is_stencil else self.shader.render_modes
        kind = "stencil" if is_stencil else "render"
        if mode in current:
            self.err("Duplicated %s mode: '%s'." % (kind, mode), "render-mode")
        found = False
        for info in modes:
            name = info[0]
            options = info[1:]
            if mode.startswith(name):
                if options:
                    if mode[len(name) + 1:] in options:
                        found = True
                        if name in defined:
                            self.err("Redefinition of %s mode: '%s'. The '%s' mode has already been set to '%s'." % (kind, mode, name, defined[name]), "render-mode")
                        defined[name] = mode
                        break
                else:
                    found = True
                    break
        if not found:
            self.err("Invalid %s mode: '%s'." % (kind, mode), "render-mode")
        current.append(mode)

    def parse_numeric_constant_expression(self, finfo):
        expr = self.parse_and_reduce(None, finfo)
        if expr is None:
            return None
        if expr.kind == N_VAR:
            r = self.find_identifier(None, False, finfo, expr.name)
            values = r["values"] if r else []
        else:
            values = expr.vals()
        if not values:
            return None
        if expr.datatype() in (T_FLOAT, T_INT, T_UINT):
            return float(values[0])
        return None

    # -- global declarations ------------------------------------------------------------------------------------------
    def has_builtin(self, name, check_global_funcs=False):
        if check_global_funcs and name in GLOBAL_FUNC_SET:
            return True
        for fi in self.stages.values():
            if name in fi.built_ins:
                return True
        return False

    def parse_shader(self, functions, render_modes, stencil_modes, shader_types):
        sh = self.shader
        self.stages = functions
        if not self.is_shader_inc:
            tk = self.get_token()
            valid = ", ".join("'%s'" % t for t in shader_types)
            if tk.type != "shader_type":
                self.err("Expected 'shader_type' at the beginning of shader. Valid types are: %s." % valid, "shader-type")
            tk = self.get_token()
            if tk.type != "ident":
                self.err("Expected an identifier after 'shader_type', indicating the type of shader. Valid types are: %s." % valid, "shader-type")
            self.shader_type = tk.text
            if self.shader_type not in shader_types:
                self.err("Invalid shader type. Valid types are: %s" % valid, "shader-type")
            prev_pos = self.pos
            tk = self.get_token()
            if tk.type != ";":
                self.pos = prev_pos
                self.err_expected_after(";", "shader_type " + self.shader_type)
        tk = self.get_token()
        self.is_discard_supported = self.shader_type in ("canvas_item", "spatial", "")
        self.is_supported_frag_only_funcs = self.is_discard_supported or self.shader_type == "sky"
        constants = functions.get("constants", FuncInfo())
        defined_render_modes = {}
        defined_stencil_modes = {}
        texture_uniforms = 0
        uniforms_n = 0
        instance_index = 0
        uniform_scope = "local"
        current_group = ""
        while tk.type != "eof":
            tt = tk.type
            if tt == "render_mode":
                while True:
                    self.parse_shader_mode(False, render_modes, defined_render_modes)
                    tk = self.get_token()
                    if tk.type == ",":
                        pass
                    elif tk.type == ";":
                        break
                    else:
                        self.err("Unexpected token: '%s'." % token_text(tk), "syntax")
            elif tt == "stencil_mode":
                while True:
                    pos = self.pos
                    tk = self.get_token()
                    if tk.type in ("INT_CONST", "UINT_CONST"):
                        ref = int(tk.const)
                        if sh.stencil_reference != -1:
                            self.err("Duplicated stencil mode reference value: '%s'." % ref, "render-mode")
                        if ref < 0:
                            self.err("Stencil mode reference value cannot be negative: '%s'." % ref, "render-mode")
                        if ref > 255:
                            self.err("Stencil mode reference value cannot be greater than 255: '%s'." % ref, "render-mode")
                        sh.stencil_reference = ref
                    else:
                        self.pos = pos
                        self.parse_shader_mode(True, stencil_modes, defined_stencil_modes)
                    tk = self.get_token()
                    if tk.type == ",":
                        pass
                    elif tk.type == ";":
                        break
                    else:
                        self.err("Unexpected token: '%s'." % token_text(tk), "syntax")
            elif tt == "struct":
                tk = self.get_token()
                if tk.type != "ident":
                    self.err("Expected a struct identifier.", "struct")
                sname = tk.text
                if sname in sh.functions or sname in sh.constants or sname in sh.structs:
                    self.err_redefinition(sname)
                tk = self.get_token()
                if tk.type != "{":
                    self.err_expected("{")
                members = []
                names = set()
                while True:
                    tk = self.get_token()
                    if tk.type == "}":
                        break
                    struct_name = ""
                    struct_dt = False
                    precision = None
                    if tk.type == "struct":
                        self.err("Nested structs are not allowed.", "struct")
                    if tk.type in PRECISION_TOKENS:
                        precision = tk.type
                        tk = self.get_token()
                    if tk.type == "ident" and tk.text in sh.structs:
                        struct_name = tk.text
                        struct_dt = True
                    if not is_datatype_tk(tk.type) and not struct_dt:
                        self.err("Expected data type.", "struct")
                    dtype = T_STRUCT if struct_dt else TYPE_TOKENS[tk.type]
                    if precision is not None:
                        self.validate_precision(dtype)
                    if dtype == T_VOID or is_sampler(dtype):
                        self.err("A '%s' data type is not allowed here." % TYPE_NAMES[dtype], "struct")
                    first = True
                    fixed = False
                    array_size = 0
                    while True:
                        tk = self.get_token()
                        if first:
                            first = False
                            if tk.type != "ident" and tk.type != "[":
                                self.err("Expected an identifier or '['.", "struct")
                            if tk.type == "[":
                                array_size, _u, _e = self.parse_array_size(None, constants, True)
                                fixed = True
                                tk = self.get_token()
                        if tk.type != "ident":
                            self.err("Expected an identifier.", "struct")
                        m = dict(name=tk.text, type=dtype, struct_name=struct_name, array_size=array_size)
                        if m["name"] in names:
                            self.err_redefinition(m["name"])
                        names.add(m["name"])
                        tk = self.get_token()
                        if tk.type == "[":
                            m["array_size"], _u, _e = self.parse_array_size(None, constants, True)
                            tk = self.get_token()
                        if not fixed:
                            array_size = 0
                        if tk.type not in (";", ","):
                            self.err_expected(",", ";")
                        members.append(m)
                        if tk.type != ",":
                            break
                if not members:
                    self.err("Empty structs are not allowed.", "struct")
                tk = self.get_token()
                if tk.type != ";":
                    self.err_expected(";")
                sh.structs[sname] = members
            elif tt in ("global", "instance", "uniform", "varying"):
                if tt == "global":
                    tk = self.get_token()
                    if tk.type != "uniform":
                        self.err_expected_after("uniform", "global")
                    uniform_scope = "global"
                elif tt == "instance":
                    if self.shader_type not in ("", "spatial", "canvas_item"):
                        self.err("Uniform instances are not yet implemented for '%s' shaders." % self.shader_type, "hint")
                    if uniform_scope == "local":
                        tk = self.get_token()
                        if tk.type != "uniform":
                            self.err_expected_after("uniform", "instance")
                        uniform_scope = "instance"
                is_uniform = tk.type == "uniform"
                if not is_uniform and self.shader_type in ("particles", "sky", "fog"):
                    self.err("Varyings cannot be used in '%s' shaders." % self.shader_type, "varying")
                precision = None
                interpolation = "default"
                tk = self.get_token()
                if tk.type in INTERP_TOKENS:
                    if is_uniform:
                        self.err("Interpolation qualifiers are not supported for uniforms.", "hint")
                    interpolation = tk.type
                    tk = self.get_token()
                if tk.type in PRECISION_TOKENS:
                    precision = tk.type
                    tk = self.get_token()
                if tk.type == "ident" and tk.text in sh.structs:
                    if is_uniform:
                        self.err("The 'struct' data type is not supported for uniforms.", "struct")
                    self.err("The 'struct' data type is not allowed here.", "struct")
                if not is_datatype_tk(tk.type):
                    self.err("Expected data type.", "syntax")
                dtype = TYPE_TOKENS[tk.type]
                if precision is not None:
                    self.validate_precision(dtype)
                if dtype == T_VOID:
                    self.err("The 'void' data type is not allowed here.", "syntax")
                if not is_uniform and interpolation != "default" and dtype < T_INT:
                    self.err("Interpolation modifier '%s' cannot be used with boolean types." % interpolation, "varying")
                if not is_uniform and dtype > T_MAT4:
                    self.err("Invalid data type for varying.", "varying")
                tk = self.get_token()
                if tk.type != "ident" and tk.type != "[":
                    self.err("Expected an identifier or '['.", "syntax")
                array_size = 0
                if tk.type == "[":
                    array_size, _u, _e = self.parse_array_size(None, constants, True)
                    tk = self.get_token()
                if tk.type != "ident":
                    self.err("Expected an identifier.", "syntax")
                prev_pos = self.pos
                name = tk.text
                if self.find_identifier(None, False, constants, name) is not None:
                    self.err_redefinition(name)
                if self.has_builtin(name):
                    self.err_redefinition(name)
                if is_uniform:
                    if uniform_scope == "global" and self.global_uniforms is not None:
                        gt = self.global_uniforms.get(name)
                        if gt is None:
                            self.err("Global uniform '%s' does not exist. Create it in Project Settings." % name, "global-uniform")
                        if gt != dtype:
                            self.err("Global uniform '%s' must be of type '%s'." % (name, TYPE_NAMES[gt]), "global-uniform")
                    u = Uniform()
                    u.name = name
                    u.type = dtype
                    u.scope = uniform_scope
                    u.array_size = array_size
                    u.line = self.tk_line
                    tk = self.get_token()
                    if tk.type == "[":
                        u.array_size, _u, _e = self.parse_array_size(None, constants, True)
                        tk = self.get_token()
                    if is_sampler(dtype):
                        if uniform_scope == "instance":
                            self.err("The 'SCOPE_INSTANCE' qualifier is not supported for sampler types.", "hint")
                        texture_uniforms += 1
                    else:
                        if uniform_scope == "instance" and dtype in (T_MAT2, T_MAT3, T_MAT4):
                            self.err("The 'SCOPE_INSTANCE' qualifier is not supported for matrix types.", "hint")
                        if uniform_scope != "instance":
                            uniforms_n += 1
                    if u.array_size > 0:
                        if uniform_scope == "global":
                            self.err("The 'SCOPE_GLOBAL' qualifier is not supported for uniform arrays.", "hint")
                        if uniform_scope == "instance":
                            self.err("The 'SCOPE_INSTANCE' qualifier is not supported for uniform arrays.", "hint")
                    custom_instance_index = -1
                    if tk.type == ":":
                        while True:
                            tk = self.get_token()
                            if tk.type not in HINT_TOKENS:
                                self.err("Expected valid type hint after ':'.", "hint")
                            if u.array_size > 0 and tk.type not in ("source_color", "color_conversion_disabled", "repeat_disable", "repeat_enable",
                                                                    "filter_linear", "filter_linear_mipmap", "filter_linear_mipmap_anisotropic",
                                                                    "filter_nearest", "filter_nearest_mipmap", "filter_nearest_mipmap_anisotropic",
                                                                    "no_storage", "no_editor"):
                                self.err("This hint is not supported for uniform arrays.", "hint")
                            new_hint = None
                            new_filter = None
                            new_repeat = None
                            unset_usage = None
                            ht = tk.type
                            if ht == "source_color":
                                if dtype not in (T_VEC3, T_VEC4) and not is_sampler(dtype):
                                    self.err("Source color hint is for 'vec3', 'vec4' or sampler types only.", "hint")
                                if is_sampler(dtype):
                                    if u.use_color:
                                        self.err("Duplicated hint: 'source_color'.", "hint")
                                    u.use_color = True
                                else:
                                    new_hint = "source_color"
                            elif ht == "color_conversion_disabled":
                                if dtype not in (T_VEC3, T_VEC4):
                                    self.err("Source color conversion disabled hint is for 'vec3', 'vec4'.", "hint")
                                if u.hint != "source_color":
                                    self.err("Hint 'color_conversion_disabled' should be preceded by 'source_color'.", "hint")
                                u.hint = None
                                new_hint = "color_conversion_disabled"
                            elif ht in ("hint_default_black", "hint_default_white", "hint_default_transparent", "hint_normal",
                                        "hint_roughness_normal", "hint_roughness_r", "hint_roughness_g", "hint_roughness_b",
                                        "hint_roughness_a", "hint_roughness_gray", "hint_anisotropy"):
                                new_hint = ht
                            elif ht == "hint_range":
                                if dtype not in (T_FLOAT, T_INT):
                                    self.err("Range hint is for 'float' and 'int' only.", "hint")
                                tk = self.get_token()
                                if tk.type != "(":
                                    self.err_expected_after("(", "hint_range")
                                if self.parse_numeric_constant_expression(constants) is None:
                                    self.err("Expected a valid numeric expression.", "hint")
                                tk = self.get_token()
                                if tk.type != ",":
                                    self.err_expected(",")
                                if self.parse_numeric_constant_expression(constants) is None:
                                    self.err("Expected a valid numeric expression after ','.", "hint")
                                tk = self.get_token()
                                if tk.type == ",":
                                    if self.parse_numeric_constant_expression(constants) is None:
                                        self.err("Expected a valid numeric expression after ','.", "hint")
                                    tk = self.get_token()
                                if tk.type != ")":
                                    self.err_expected(")")
                                new_hint = "hint_range"
                            elif ht == "hint_enum":
                                if dtype != T_INT:
                                    self.err("Enum hint is for 'int' only.", "hint")
                                tk = self.get_token()
                                if tk.type != "(":
                                    self.err_expected_after("(", "hint_enum")
                                while True:
                                    tk = self.get_token()
                                    if tk.type != "string":
                                        self.err("Expected a string constant.", "hint")
                                    tk = self.get_token()
                                    if tk.type == ")":
                                        break
                                    elif tk.type != ",":
                                        self.err("Expected ',' or ')' after string constant.", "hint")
                                new_hint = "hint_enum"
                            elif ht in ("no_storage", "no_editor"):
                                unset_usage = ht
                            elif ht == "instance_index":
                                if custom_instance_index != -1:
                                    self.err("Can only specify 'instance_index' once.", "hint")
                                tk = self.get_token()
                                if tk.type != "(":
                                    self.err_expected_after("(", "instance_index")
                                tk = self.get_token()
                                if tk.type == "-":
                                    self.err("The instance index can't be negative.", "hint")
                                if tk.type not in ("INT_CONST", "UINT_CONST"):
                                    self.err("Expected an integer constant.", "hint")
                                custom_instance_index = int(tk.const)
                                if custom_instance_index >= 16:
                                    self.err("Allowed instance uniform indices must be within [0..15] range.", "hint")
                                tk = self.get_token()
                                if tk.type != ")":
                                    self.err_expected(")")
                            elif ht == "hint_screen_texture":
                                new_hint = ht
                                if self.shader_type and self.shader_type not in ("spatial", "canvas_item"):
                                    self.err("'hint_screen_texture' is not supported in '%s' shaders." % self.shader_type, "hint")
                            elif ht == "hint_normal_roughness_texture":
                                new_hint = ht
                                if self.rendering_method != "forward_plus":
                                    self.err("'hint_normal_roughness_texture' is only available when using the Forward+ renderer.", "hint")
                                if self.shader_type and self.shader_type != "spatial":
                                    self.err("'hint_normal_roughness_texture' is not supported in '%s' shaders." % self.shader_type, "hint")
                            elif ht == "hint_depth_texture":
                                new_hint = ht
                                if self.shader_type and self.shader_type != "spatial":
                                    self.err("'hint_depth_texture' is not supported in '%s' shaders." % self.shader_type, "hint")
                            elif ht in ("hint_blit_source0", "hint_blit_source1", "hint_blit_source2", "hint_blit_source3"):
                                new_hint = ht
                                if self.shader_type and self.shader_type != "texture_blit":
                                    self.err("'hint_blit_source' is not supported in '%s' shaders." % self.shader_type, "hint")
                            elif ht.startswith("filter_"):
                                new_filter = ht
                            elif ht.startswith("repeat_"):
                                new_repeat = ht
                            is_sampler_hint = new_hint not in (None, "source_color", "color_conversion_disabled", "hint_range", "hint_enum")
                            if (new_filter is not None or new_repeat is not None or is_sampler_hint) and not is_sampler(dtype):
                                self.err("This hint is only for sampler types.", "hint")
                            if new_hint is not None:
                                if u.hint is not None:
                                    if u.hint == new_hint:
                                        self.err("Duplicated hint: '%s'." % new_hint, "hint")
                                    self.err("Redefinition of hint: '%s'. The hint has already been set to '%s'." % (new_hint, u.hint), "hint")
                                u.hint = new_hint
                            if unset_usage is not None:
                                flags = getattr(self, "_usage_flags", None)
                                if flags is None or flags[0] is not u:
                                    flags = self._usage_flags = (u, set())
                                if unset_usage in flags[1]:
                                    self.err("Duplicated property usage flag '%s'." % unset_usage, "hint")
                                flags[1].add(unset_usage)
                            if new_filter is not None:
                                if u.filter is not None:
                                    if u.filter == new_filter:
                                        self.err("Duplicated filter mode: '%s'." % new_filter, "hint")
                                    self.err("Redefinition of filter mode: '%s'. The filter mode has already been set to '%s'." % (new_filter, u.filter), "hint")
                                u.filter = new_filter
                            if new_repeat is not None:
                                if u.repeat is not None:
                                    if u.repeat == new_repeat:
                                        self.err("Duplicated repeat mode: '%s'." % new_repeat, "hint")
                                    self.err("Redefinition of repeat mode: '%s'. The repeat mode has already been set to '%s'." % (new_repeat, u.repeat), "hint")
                                u.repeat = new_repeat
                            tk = self.get_token()
                            if tk.type != ",":
                                break
                    if uniform_scope == "instance":
                        if custom_instance_index < 0:
                            instance_index += 1
                            if instance_index > 16:
                                self.err("Too many 'instance' uniforms in shader, maximum supported is 16.", "hint")
                    if tk.type == "=":
                        if u.array_size > 0:
                            self.err("Setting default values to uniform arrays is not supported.", "array")
                        expr = self.parse_and_reduce(None, constants)
                        if expr is None:
                            return
                        if expr.kind != N_CONST:
                            self.err("Expected constant expression after '='.", "const-expr")
                        if not convert_constant_like(expr, u.type)[0]:
                            self.err("Can't convert constant to '%s'." % TYPE_NAMES[u.type], "type-mismatch")
                        u.has_default = True
                        tk = self.get_token()
                    sh.uniforms[name] = u
                    uniform_scope = "local"
                    if tk.type != ";":
                        self.err_expected(";")
                else:
                    v = Varying()
                    v.type = dtype
                    v.interpolation = interpolation
                    v.pos = prev_pos
                    v.array_size = array_size
                    tk = self.get_token()
                    if tk.type not in (";", "["):
                        if array_size == 0:
                            self.err_expected(";", "[")
                        self.err_expected(";")
                    if tk.type == "[":
                        v.array_size, _u, _e = self.parse_array_size(None, constants, True)
                        tk = self.get_token()
                    sh.varyings[name] = v
            elif tt == "group_uniforms":
                tk = self.get_token()
                if tk.type == "ident":
                    current_group = tk.text
                    tk = self.get_token()
                    while tk.type == ".":
                        tk = self.get_token()
                        if tk.type == "ident":
                            current_group += "/" + tk.text
                        else:
                            self.err("Expected an uniform subgroup identifier.", "syntax")
                        tk = self.get_token()
                    if tk.type != ";":
                        self.err_expected(";", ".")
                else:
                    if tk.type != ";":
                        self.err("Expected an uniform group identifier." if not current_group else "Expected an uniform group identifier or `;`.", "syntax")
                    elif not current_group:
                        self.err("Group needs to be opened before.", "syntax")
                    else:
                        current_group = ""
            elif tt == "shader_type":
                self.err("Shader type is already defined.", "shader-type")
            else:
                self.parse_function_or_constant(tk, functions, constants)
            tk = self.get_token()

        # integer varyings must be flat
        for vname, v in sh.varyings.items():
            if v.stage != "fragment" and T_BVEC4 < v.type < T_FLOAT and v.interpolation != "flat":
                self.pos = v.pos
                self.err("Varying with integer data type must be declared with `flat` interpolation qualifier.", "varying")

    def parse_function_or_constant(self, tk, functions, constants):
        sh = self.shader
        is_constant = False
        is_struct = False
        struct_name = ""
        precision = None
        array_size = 0
        if tk.type == "const":
            is_constant = True
            tk = self.get_token()
        if tk.type in PRECISION_TOKENS:
            precision = tk.type
            tk = self.get_token()
        if tk.type == "ident" and tk.text in sh.structs:
            is_struct = True
            struct_name = tk.text
        else:
            if not is_datatype_tk(tk.type):
                self.err("Expected constant, function, uniform or varying.", "syntax")
            if not is_variable_datatype_tk(tk.type):
                self.err("Invalid constant type (samplers are not allowed)." if is_constant else "Invalid function type (samplers are not allowed).", "syntax")
        dtype = T_STRUCT if is_struct else TYPE_TOKENS[tk.type]
        if precision is not None:
            self.validate_precision(dtype)
        prev_pos = self.pos
        tk = self.get_token()
        unknown_size = False
        fixed_array_size = False
        if tk.type == "[":
            array_size, unknown_size, _e = self.parse_array_size(None, constants, not is_constant)
            fixed_array_size = True
            prev_pos = self.pos
        self.pos = prev_pos
        tk = self.get_token()
        name = tk.text if tk.type == "ident" else ""
        if not name:
            self.err("Expected an identifier or '[' after type." if is_constant else "Expected a function name after type.", "syntax")
        r = self.find_identifier(None, False, constants, name)
        if name in sh.structs or (r is not None and r["itype"] != "function") or self.has_builtin(name, not is_constant):
            self.err_redefinition(name)
        tk = self.get_token()
        if tk.type != "(":
            if dtype == T_VOID:
                self.err("Expected '(' after function identifier.", "syntax")
            # global constant(s)
            while True:
                const = dict(name=name, type=T_STRUCT if is_struct else dtype, struct_name=struct_name, array_size=array_size, initializer=None)
                self.is_const_decl = True
                if tk.type == "[":
                    const["array_size"], unknown_size, _e = self.parse_array_size(None, constants, False)
                    tk = self.get_token()
                if tk.type == "=":
                    if not is_constant:
                        self.err("Global non-constant variables are not supported. Expected 'const' keyword before constant definition.", "const-expr")
                    if const["array_size"] > 0 or unknown_size:
                        full_def = False
                        tk = self.get_token()
                        if tk.type != "{":
                            if unknown_size:
                                self.err_expected("{")
                            full_def = True
                            precision2 = None
                            if tk.type in PRECISION_TOKENS:
                                precision2 = tk.type
                                tk = self.get_token()
                                if not is_nonvoid_datatype_tk(tk.type):
                                    self.err("Expected data type after precision modifier.", "precision")
                            if tk.type == "ident" and tk.text in sh.structs:
                                type2 = T_STRUCT
                                struct_name2 = tk.text
                            else:
                                struct_name2 = ""
                                if not is_variable_datatype_tk(tk.type):
                                    self.err("Invalid data type for the array.", "array")
                                type2 = TYPE_TOKENS[tk.type]
                            array_size2 = 0
                            tk = self.get_token()
                            if tk.type == "[":
                                array_size2, is_unknown, _e = self.parse_array_size(None, constants, False)
                                if is_unknown:
                                    array_size2 = const["array_size"]
                                tk = self.get_token()
                            else:
                                self.err_expected("[")
                            if const["type"] != type2 or struct_name != struct_name2 or const["array_size"] != array_size2:
                                self.err("Cannot convert from '%s[%d]' to '%s[%d]'." % (
                                    struct_name2 if type2 == T_STRUCT else TYPE_NAMES[type2], array_size2,
                                    struct_name if dtype == T_STRUCT else TYPE_NAMES[dtype], const["array_size"]), "array")
                        curly = tk.type == "{"
                        if unknown_size:
                            if not curly:
                                self.err_expected("{")
                        elif full_def and curly:
                            self.err_expected("(")
                        init = ArrayConstructNode()
                        if tk.type == "(" or curly:
                            while True:
                                n = self.parse_and_reduce(None, constants)
                                if n is None:
                                    return
                                if n.kind == N_OP and n.op == "call":
                                    self.err("Expected constant expression.", "const-expr")
                                self.compare_datatypes(const["type"], struct_name, 0, n.datatype(), n.dtname(), 0)
                                tk = self.get_token()
                                init.initializer.append(n)
                                if tk.type == ",":
                                    continue
                                elif not curly and tk.type == ")":
                                    break
                                elif curly and tk.type == "}":
                                    break
                                else:
                                    if curly:
                                        self.err_expected("}", ",")
                                    self.err_expected(")", ",")
                            if unknown_size:
                                const["array_size"] = len(init.initializer)
                            elif len(init.initializer) != const["array_size"]:
                                self.err("Array size mismatch. Expected %d elements (found %d)." % (const["array_size"], len(init.initializer)), "array")
                        else:
                            self.err_expected("(")
                        array_size = const["array_size"]
                        init.dt = const["type"]
                        init.struct_name = struct_name
                        const["initializer"] = init
                    else:
                        expr = self.parse_and_reduce(None, constants)
                        if expr is None:
                            return
                        if expr.kind == N_OP and expr.op == "call":
                            for i in range(1, len(expr.args)):
                                if not self.check_node_constness(expr.args[i]):
                                    self.err("Expected constant expression for argument %d of function call after '='." % (i - 1), "const-expr")
                        const["initializer"] = expr
                        self.compare_datatypes(dtype, struct_name, 0, expr.datatype(), expr.dtname(), expr.array_size())
                    tk = self.get_token()
                else:
                    if const["array_size"] > 0 or unknown_size:
                        self.err("Expected array initialization.", "array")
                    self.err("Expected initialization of constant.", "const-expr")
                sh.constants[name] = const
                if tk.type == ",":
                    tk = self.get_token()
                    if tk.type != "ident":
                        self.err("Expected an identifier after type.", "syntax")
                    name = tk.text
                    if self.find_identifier(None, False, constants, name) is not None:
                        self.err_redefinition(name)
                    if self.has_builtin(name):
                        self.err_redefinition(name)
                    tk = self.get_token()
                    if not fixed_array_size:
                        array_size = 0
                    unknown_size = False
                elif tk.type == ";":
                    self.is_const_decl = False
                    break
                else:
                    self.err_expected(",", ";")
            return
        if is_constant:
            self.err("'const' qualifier cannot be used with a function return type.", "syntax")
        builtins = functions[name].copy() if name in functions else FuncInfo()
        if "global" in functions:
            builtins.built_ins.update(functions["global"].built_ins)
        if "constants" in functions:
            builtins.built_ins.update(functions["constants"].built_ins)
        for f in sh.vfunctions:
            if not f.callable and f.name == name:
                self.err_redefinition(name)
        func = Function()
        func.callable = name not in functions
        func.name = name
        func.rname = name
        func.return_type = dtype
        func.return_struct_name = struct_name
        func.return_array_size = array_size
        func.can_discard = functions[name].can_discard if name in functions else self.is_discard_supported
        if name not in self.function_overload_count:
            self.function_overload_count[name] = 0
        else:
            self.function_overload_count[name] += 1
        func.body = Block()
        func.body.parent_function = func
        tk = self.get_token()
        while True:
            if tk.type == ")":
                break
            param_is_const = False
            if tk.type == "const":
                param_is_const = True
                tk = self.get_token()
            qualifier = "in"
            if tk.type in ARG_QUAL_TOKENS:
                if tk.type in ("out", "inout") and param_is_const:
                    self.err("The '%s' qualifier cannot be used within a function parameter declared with 'const'." % tk.type, "function-args")
                qualifier = tk.type
                tk = self.get_token()
            param_precision = None
            if tk.type in PRECISION_TOKENS:
                param_precision = tk.type
                tk = self.get_token()
            p_struct = ""
            p_is_struct = False
            if tk.type == "ident" and tk.text in sh.structs:
                p_is_struct = True
                p_struct = tk.text
            if not p_is_struct and not is_datatype_tk(tk.type):
                self.err("Expected a valid data type for argument.", "syntax")
            if qualifier in ("out", "inout") and not p_is_struct and is_sampler(TYPE_TOKENS[tk.type]):
                self.err("Opaque types cannot be output parameters.", "function-args")
            if p_is_struct:
                ptype = T_STRUCT
            else:
                ptype = TYPE_TOKENS[tk.type]
                if ptype == T_VOID:
                    self.err("Void type not allowed as argument.", "function-args")
            if param_precision is not None:
                self.validate_precision(ptype)
            tk = self.get_token()
            arg_array_size = 0
            if tk.type == "[":
                arg_array_size, _u, _e = self.parse_array_size(None, constants, True)
                tk = self.get_token()
            if tk.type != "ident":
                self.err("Expected an identifier for argument name.", "syntax")
            pname = tk.text
            r = self.find_identifier(func.body, False, builtins, pname)
            if r is not None and r["itype"] != "function":
                self.err_redefinition(pname)
            if self.has_builtin(pname):
                self.err_redefinition(pname)
            arg = Arg()
            arg.type = ptype
            arg.name = pname
            arg.struct_name = p_struct
            arg.qualifier = qualifier
            arg.is_const = param_is_const
            tk = self.get_token()
            if tk.type == "[":
                arg_array_size, _u, _e = self.parse_array_size(None, constants, True)
                tk = self.get_token()
            arg.array_size = arg_array_size
            func.arguments.append(arg)
            if tk.type == ",":
                tk = self.get_token()
            elif tk.type != ")":
                self.err_expected(",", ")")
        function_index = 0
        for f in sh.vfunctions:
            if not f.callable or f.rname != name:
                continue
            function_index += 1
            if len(f.arguments) != len(func.arguments):
                continue
            same = True
            for a, b in zip(func.arguments, f.arguments):
                if a.type == b.type and a.array_size == b.array_size:
                    if a.type == T_STRUCT:
                        same = a.struct_name == b.struct_name
                else:
                    same = False
                if not same:
                    break
            if same:
                self.err_redefinition(name)
        name2 = name
        if function_index > 0:
            name2 = "%s@%d" % (name, function_index + 1)
            func.name = name2
        sh.functions[name2] = func
        sh.vfunctions.append(func)
        self.calls_info[name2] = CallInfo(name2)
        if name in functions:
            if func.arguments:
                self.err("Function '%s' expects no arguments." % name, "main-function")
            if func.return_type != T_VOID:
                self.err("Function '%s' must be of 'void' return type." % name, "main-function")
        tk = self.get_token()
        if tk.type != "{":
            self.err("Expected a '{' to begin function.", "syntax")
        self.current_function = name2
        body_open = self.pos - 1
        try:
            self.parse_block(func.body, builtins)
            if func.return_type != T_VOID:
                if not self.find_flow(func.body, "return"):
                    self.err("Expected at least one 'return' statement in a non-void function.", "return")
        except ShaderError as e:
            if not self.recover:
                raise
            self.errors.append(e)
            depth = 0
            i = body_open
            while i < len(self.toks) - 1:
                t = self.toks[i].type
                if t == "{":
                    depth += 1
                elif t == "}":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            self.pos = i + 1
        self.current_function = ""



# ---------------------------------------------------------------------------------------------------------------------
# Driver: project settings, one shader, a whole project
# ---------------------------------------------------------------------------------------------------------------------
GLOBAL_TYPE_MAP = {
    "bool": T_BOOL, "bvec2": T_BVEC2, "bvec3": T_BVEC3, "bvec4": T_BVEC4, "int": T_INT, "ivec2": T_IVEC2, "ivec3": T_IVEC3,
    "ivec4": T_IVEC4, "rect2i": T_IVEC4, "uint": T_UINT, "uvec2": T_UVEC2, "uvec3": T_UVEC3, "uvec4": T_UVEC4,
    "float": T_FLOAT, "vec2": T_VEC2, "vec3": T_VEC3, "vec4": T_VEC4, "color": T_VEC4, "rect2": T_VEC4, "mat2": T_MAT2,
    "mat3": T_MAT3, "mat4": T_MAT4, "transform_2d": T_MAT3, "transform": T_MAT4, "sampler2D": T_SAMPLER2D,
    "sampler2DArray": T_SAMPLER2DARRAY, "sampler3D": T_SAMPLER3D, "samplerCube": T_SAMPLERCUBE,
    "samplerExternalOES": T_SAMPLEREXT,
}


class Project:
    def __init__(self, root):
        self.root = root
        self.rendering_method = "forward_plus"
        self.global_uniforms = {}
        path = os.path.join(root, "project.godot")
        self.found = os.path.isfile(path)
        if self.found:
            self._parse(path)

    def _parse(self, path):
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")
        section = ""
        i = 0
        while i < len(lines):
            line = lines[i]
            m = re.match(r"\[(.+)\]\s*$", line)
            if m:
                section = m.group(1)
                i += 1
                continue
            if section == "rendering":
                m = re.match(r'renderer/rendering_method="(\w+)"', line)
                if m:
                    self.rendering_method = m.group(1)
            elif section == "shader_globals":
                m = re.match(r"([A-Za-z_]\w*)=\{\s*$", line)
                if m:
                    name = m.group(1)
                    depth = 1
                    body = []
                    i += 1
                    while i < len(lines) and depth > 0:
                        depth += lines[i].count("{") - lines[i].count("}")
                        body.append(lines[i])
                        i += 1
                    tm = re.search(r'"type"\s*:\s*"(\w+)"', "\n".join(body))
                    if tm:
                        self.global_uniforms[name] = GLOBAL_TYPE_MAP.get(tm.group(1), T_MAX)
                        self.global_type_names = getattr(self, "global_type_names", {})
                        self.global_type_names[name] = tm.group(1)
                    continue
            i += 1


def find_project_root(path):
    d = os.path.dirname(os.path.abspath(path))
    cur = d
    while True:
        if os.path.isfile(os.path.join(cur, "project.godot")):
            return cur
        up = os.path.dirname(cur)
        if up == cur:
            return d
        cur = up


def _merged_infos():
    merged = {}
    for mode in API["shader_types"]:
        for fname, fi in load_function_infos(mode).items():
            m = merged.setdefault(fname, FuncInfo())
            # standalone include: the real stage is unknown, so no built-in is read-only
            m.built_ins.update({n: (t, False) for n, (t, _c) in fi.built_ins.items()})
            m.stage_functions.update(fi.stage_functions)
            m.can_discard = m.can_discard or fi.can_discard
            m.main_function = m.main_function or fi.main_function
    return merged


class Result:
    def __init__(self):
        self.diags = []
        self.shader = None
        self.includes = []
        self.shader_type = ""
        self.path = ""


def analyze(path, project_root=None, text=None, is_include=None, recover=False):
    """Compile one shader file like the engine does. Returns a Result (diags, shader with its uniforms, includes)."""
    path = os.path.abspath(path)
    root = os.path.abspath(project_root) if project_root else find_project_root(path)
    proj = Project(root)
    res = Result()
    res.path = path
    if is_include is None:
        is_include = path.endswith(".gdshaderinc")
    pp = Preprocessor(root, proj.rendering_method)
    try:
        out = pp.run(path, text)
    except PPError as e:
        res.diags.append(Diag(e.path, e.line, "error", "preprocessor", e.msg))
        return res
    except OSError as e:
        res.diags.append(Diag(path, 1, "error", "io", str(e)))
        return res
    res.includes = list(pp.includes)
    lines = [o[0] for o in out]
    origin = [(o[1], o[2]) for o in out]
    toks = tokenize(lines)
    shader_type = ""
    if not is_include and len(toks) > 2 and toks[0].type == "shader_type" and toks[1].type == "ident":
        shader_type = toks[1].text
    if is_include:
        infos = _merged_infos()
        render_modes = []
        stencil_modes = []
        for m in API["modes"].values():
            render_modes.extend(m["modes"])
            stencil_modes.extend(m["stencil_modes"])
    else:
        st = shader_type if shader_type in API["modes"] else "spatial"
        infos = load_function_infos(st)
        render_modes = API["modes"][st]["modes"]
        stencil_modes = API["modes"][st]["stencil_modes"]
    parser = Parser(toks, origin, is_include=is_include, global_uniforms=proj.global_uniforms if proj.found else None,
                    rendering_method=proj.rendering_method)
    parser.recover = recover
    res.shader = parser.shader
    res.shader_type = shader_type

    def to_diag(e):
        ln = max(1, min(e.line, len(origin))) if origin else 1
        fpath, fline = origin[ln - 1] if origin else (path, 1)
        return Diag(fpath, fline, "error", e.code or classify(e.msg), e.msg)
    try:
        parser.parse_shader(infos, render_modes, stencil_modes, API["shader_types"])
    except ShaderError as e:
        parser.errors.append(e)
    except RecursionError:
        res.diags.append(Diag(path, 1, "error", "internal", "expression nesting too deep for the checker"))
    except Exception as e:   # a checker bug must never hide the other findings
        res.diags.append(Diag(path, 1, "warning", "internal", "shadercheck crashed on this file (checker bug, please report): %r" % (e,)))
    res.diags = [to_diag(e) for e in parser.errors] + res.diags
    return res


def check_file(path, project_root=None, all_errors=False):
    """Diagnostics for one shader file: one error at most like the engine, or with all_errors=True the first error
    of every broken function (later errors may be consequences of earlier ones)."""
    return analyze(path, project_root, recover=all_errors).diags


def _walk(root, exts):
    found = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if not d.startswith(".") and d not in ("node_modules",))
        for fn in sorted(fns):
            if fn.endswith(exts):
                found.append(os.path.join(dp, fn))
    return found


def check_project_shaders(root, recover=False):
    """Returns (diags, results dict path->Result)."""
    root = os.path.abspath(root)
    diags = []
    results = {}
    included = set()
    shaders = _walk(root, (".gdshader",))
    incs = _walk(root, (".gdshaderinc",))
    for p in shaders:
        r = analyze(p, root, recover=recover)
        results[p] = r
        diags.extend(r.diags)
        included.update(r.includes)
    for p in incs:
        if os.path.normpath(p) in included:
            continue
        r = analyze(p, root, is_include=True, recover=recover)
        results[p] = r
        diags.extend(r.diags)
    seen = set()
    unique = []
    for d in diags:
        key = (d.path, d.line, d.code, d.msg)
        if key not in seen:
            seen.add(key)
            unique.append(d)
    return unique, results


# ---------------------------------------------------------------------------------------------------------------------
# set_shader_parameter(...) names in scripts against the real uniforms.  scan_calls() is the only place that reads GDScript:
# swap it for the AST of tools/check/gdparse.py when that exists.
# ---------------------------------------------------------------------------------------------------------------------
_CALL_RE = re.compile(
    r"([A-Za-z_][\w]*(?:\s*\.\s*[A-Za-z_][\w]*|\([^()\n]*\)|\[[^\[\]\n]*\])*)\s*\.\s*"
    r"(set_shader_parameter|get_shader_parameter|set_instance_shader_parameter|get_instance_shader_parameter)\s*\(\s*"
    r"&?(\"([^\"\n]*)\"|'([^'\n]*)')(?!\s*[+%])\s*")
_PROP_RE = re.compile(r"[\"']shader_parameter/([A-Za-z_]\w*)[\"']")
_GLOBAL_CALL_RE = re.compile(r"global_shader_parameter_(set|get|add|remove|set_override|clear_override|get_type)\s*\(\s*&?\"([^\"\n]*)\"")
_SHADER_ASSIGN_RE = re.compile(r"([A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)\s*\.\s*shader\s*=\s*([^\n]+)")
_FUNC_RE = re.compile(r"^[ \t]*(?:static[ \t]+)?func[ \t]+(\w+)", re.M)
_SHADER_CONST_RE = re.compile(r"^\s*(?:const|var|static var)\s+([A-Za-z_]\w*)\s*(?::[^=\n]*)?[:]?=\s*(?:load|preload)\(\s*\"([^\"]+\.gdshader)\"\s*\)", re.M)
_SHADER_PATH_RE = re.compile(r"\"(res://[^\"\n]+\.gdshader)\"")


def _lineno(text, idx):
    return text.count("\n", 0, idx) + 1


def _read_args(text, idx):
    """Text of the arguments after the name literal up to the closing paren of the call."""
    depth = 1
    j = idx
    n = len(text)
    in_str = None
    while j < n:
        c = text[j]
        if in_str:
            if c == "\\":
                j += 2
                continue
            if c == in_str:
                in_str = None
        elif c in "\"'":
            in_str = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return text[idx:j]
        j += 1
    return text[idx:]


def scan_calls(text):
    """Returns (calls, globals_calls, shader_assigns, shader_consts, shader_paths) from a GDScript source."""
    calls = []
    for m in _CALL_RE.finditer(text):
        recv = re.sub(r"\s+", "", m.group(1))
        name = m.group(4) if m.group(4) is not None else m.group(5)
        rest = _read_args(text, m.end())
        value = rest.lstrip()
        if value.startswith(","):
            value = value[1:].strip()
        else:
            value = ""
        calls.append(dict(line=_lineno(text, m.start()), recv=recv, method=m.group(2), name=name, value=value))
    gcalls = [dict(line=_lineno(text, m.start()), op=m.group(1), name=m.group(2)) for m in _GLOBAL_CALL_RE.finditer(text)]
    for m in _PROP_RE.finditer(text):   # material.set("shader_parameter/name", v)
        calls.append(dict(line=_lineno(text, m.start()), recv="", method="set_shader_parameter", name=m.group(1), value="", fn=-1))
    consts = {m.group(1): m.group(2) for m in _SHADER_CONST_RE.finditer(text)}
    starts = [m.start() for m in _FUNC_RE.finditer(text)]

    def fn_of(idx):
        import bisect
        return bisect.bisect_right(starts, idx) - 1
    for c, m in zip(calls, _CALL_RE.finditer(text)):
        c["fn"] = fn_of(m.start())
    for g, m in zip(gcalls, _GLOBAL_CALL_RE.finditer(text)):
        g["fn"] = fn_of(m.start())
    assigns = []   # (function index, receiver (last identifier), path or None when the shader cannot be resolved)
    for m in _SHADER_ASSIGN_RE.finditer(text):
        recv = re.sub(r"\s+", "", m.group(1)).split(".")[-1]
        rhs = m.group(2).strip()
        pm = re.search(r"\"(res://[^\"\n]+\.gdshader)\"", rhs)
        path = pm.group(1) if pm else consts.get(rhs.rstrip(";").strip())
        assigns.append((fn_of(m.start()), recv, path))
    paths = set(_SHADER_PATH_RE.findall(text))
    return calls, gcalls, assigns, consts, paths


def literal_kind(expr):
    e = expr.strip()
    if not e:
        return None
    if re.match(r"^[-+]?\d[\d_]*$", e) or re.match(r"^[-+]?0x[0-9a-fA-F_]+$", e):
        return "int"
    if re.match(r"^[-+]?(\d[\d_]*\.\d*|\.\d+|\d[\d_]*)([eE][-+]?\d+)?$", e):
        return "float"
    if e in ("true", "false"):
        return "bool"
    if e == "null":
        return "null"
    if re.match(r"^&?(\"[^\"]*\"|'[^']*')$", e):
        return "string"
    m = re.match(r"^(Color|Vector2|Vector2i|Vector3|Vector3i|Vector4|Vector4i|Plane|Quaternion|Transform3D|Transform2D|Basis|Projection|Rect2|Rect2i|AABB)\b(?:\(|\.)", e)
    if m:
        # a complete constructor call or a constant, nothing else around it
        return m.group(1)
    return None


_UNIFORM_OK = {
    T_FLOAT: {"int", "float", "bool"}, T_INT: {"int", "float", "bool"}, T_UINT: {"int", "float", "bool"}, T_BOOL: {"bool", "int"},
    T_VEC2: {"Vector2"}, T_VEC3: {"Vector3", "Color"}, T_VEC4: {"Color", "Vector4", "Plane", "Quaternion", "Rect2"},
    T_IVEC2: {"Vector2i"}, T_IVEC3: {"Vector3i"}, T_IVEC4: {"Vector4i", "Rect2i"},
    T_UVEC2: {"Vector2i"}, T_UVEC3: {"Vector3i"}, T_UVEC4: {"Vector4i"},
    T_BVEC2: {"Vector2i", "Vector2", "bool"}, T_BVEC3: {"Vector3i", "Vector3", "bool"}, T_BVEC4: {"Vector4i", "Vector4", "bool"},
    T_MAT2: {"Projection", "Vector4", "Plane"}, T_MAT3: {"Basis", "Transform2D", "Projection"}, T_MAT4: {"Transform3D", "Projection", "Basis"},
}


def _compat(utype, kind):
    if kind is None:
        return True
    if is_sampler(utype):
        return kind in ("null",)
    ok = _UNIFORM_OK.get(utype)
    if ok is None:
        return True
    return kind in ok


_UNIFORM_DECL_RE = re.compile(r"^[ \t]*((?:instance|global)[ \t]+)?uniform[ \t]+(?:(?:lowp|mediump|highp)[ \t]+)?(\w+)[ \t]+(\w+)", re.M)


def project_uniforms(results):
    """name -> list of (shader path, Uniform) over every analysed shader. A shader that did not compile only gave the
    uniforms declared before its error, so its text is also scanned with a regex (types are then known by name only)."""
    out = {}
    for p, r in results.items():
        if r.shader is None:
            continue
        known = dict(r.shader.uniforms)
        if any(d.severity == "error" for d in r.diags) and p.endswith(".gdshader"):
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    text = strip_comments(f.read(), p)
            except (OSError, PPError):
                text = ""
            for m in _UNIFORM_DECL_RE.finditer(text):
                if m.group(3) not in known:
                    u = Uniform()
                    u.name = m.group(3)
                    u.type = TYPE_BY_NAME.get(m.group(2), T_MAX)
                    u.scope = "instance" if (m.group(1) or "").startswith("instance") else "local"
                    known[u.name] = u
        for name, u in known.items():
            out.setdefault(name, []).append((p, u))
    return out


def check_scripts(root, results=None, scripts=None):
    """set_shader_parameter names against the uniforms of the project's shaders. Returns list[Diag]."""
    root = os.path.abspath(root)
    if results is None:
        _d, results = check_project_shaders(root)
    uniforms = project_uniforms(results)
    proj = Project(root)
    by_path = {os.path.normpath(p): r for p, r in results.items()}
    scripts = scripts if scripts is not None else _walk(root, (".gd",))
    parsed = []
    added_globals = set()
    for sp in scripts:
        try:
            with open(sp, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        if "shader_parameter" not in text:
            continue
        calls, gcalls, assigns, consts, paths = scan_calls(text)
        parsed.append((sp, calls, gcalls, assigns, consts, paths))
        for g in gcalls:
            if g["op"] == "add":
                added_globals.add(g["name"])
    diags = []

    def res_path(p):
        if p.startswith("res://"):
            return os.path.normpath(os.path.join(root, p[6:]))
        return os.path.normpath(p)
    for sp, calls, gcalls, assigns, consts, paths in parsed:
        script_shaders = {res_path(p) for p in paths}
        local_assign = {}   # (function, receiver) -> list of paths / None
        any_assign = {}     # receiver -> list of paths / None (assigned somewhere in the script)
        for fn, recv, p in assigns:
            local_assign.setdefault((fn, recv), []).append(res_path(p) if p else None)
            any_assign.setdefault(recv, []).append(res_path(p) if p else None)
        for g in gcalls:
            if g["op"] in ("set", "get", "set_override", "clear_override", "get_type") and g["name"] not in proj.global_uniforms and g["name"] not in added_globals:
                diags.append(Diag(sp, g["line"], "error", "global-uniform",
                                  "global shader parameter '%s' is not declared in [shader_globals] of project.godot and no script adds it" % g["name"]))
        for c in calls:
            name = c["name"]
            is_instance = "instance" in c["method"]
            last = re.split(r"[.]", re.sub(r"\([^()]*\)|\[[^\[\]]*\]", "", c["recv"]))[-1]
            lst = local_assign.get((c.get("fn"), last)) or any_assign.get(last)
            if lst:
                known = {p for p in lst if p}
                if None in lst:   # a shader we cannot resolve: every shader named in the script is possible
                    known |= script_shaders
                known = {p for p in known if p in by_path}
            else:
                known = {p for p in script_shaders if p in by_path}
            where = "set" if c["method"].startswith("set") else "get"
            defs_all = uniforms.get(name, [])
            if not defs_all:
                diags.append(Diag(sp, c["line"], "error", "unknown-uniform",
                                  "shader parameter '%s' (%s_shader_parameter) is not a uniform of any shader in the project" % (name, where)))
                continue
            if known:
                defs = [(p, u) for p, u in defs_all if os.path.normpath(p) in known]
                if not defs:
                    names = ", ".join(sorted(os.path.basename(p) for p in known))
                    diags.append(Diag(sp, c["line"], "warning", "uniform-in-other-shader",
                                      "shader parameter '%s' is not a uniform of %s (it exists in other shaders)" % (name, names)))
                    continue
            else:
                defs = defs_all
            if is_instance and not any(u.scope == "instance" for _p, u in defs):
                diags.append(Diag(sp, c["line"], "error", "instance-uniform",
                                  "'%s' is not declared as `instance uniform` (set_instance_shader_parameter needs one)" % name))
                continue
            if not is_instance and where == "set" and all(u.scope == "instance" for _p, u in defs):
                diags.append(Diag(sp, c["line"], "warning", "instance-uniform",
                                  "'%s' is an `instance uniform`: use set_instance_shader_parameter" % name))
            if where == "set" and c["value"]:
                kind = literal_kind(c["value"])
                if kind is not None and not any(_compat(u.type, kind) for _p, u in defs):
                    tn = ", ".join(sorted({TYPE_NAMES[u.type] for _p, u in defs}))
                    diags.append(Diag(sp, c["line"], "error", "uniform-type",
                                      "shader parameter '%s' is %s but the value is a %s literal" % (name, tn, kind)))
    return diags


def uniform_table(root):
    """{ 'res://shaders/x.gdshader': {uniform name: (type name, scope, array size)} } for every shader that could be read.
    For the script checker of gdcheck (it can compare set_shader_parameter calls found in its AST with this table)."""
    root = os.path.abspath(root)
    _d, results = check_project_shaders(root)
    table = {}
    for p, r in results.items():
        if r.shader is None or p.endswith(".gdshaderinc"):
            continue
        table["res://" + os.path.relpath(p, root).replace(os.sep, "/")] = {
            n: (TYPE_NAMES[u.type], u.scope, u.array_size) for n, u in r.shader.uniforms.items()}
    return table


def check_project(root, scripts=True, all_errors=False):
    """All shaders and includes of a project plus (optionally) the shader parameters set from scripts."""
    diags, results = check_project_shaders(root, recover=all_errors)
    if scripts:
        diags = diags + check_scripts(root, results)
    return diags


# ---------------------------------------------------------------------------------------------------------------------
def main(argv):
    args = [a for a in argv if not a.startswith("-")]
    flags = [a for a in argv if a.startswith("-")]
    if not args or "-h" in flags or "--help" in flags:
        print(__doc__)
        return 2
    quiet = "-q" in flags
    as_json = "--json" in flags
    out_list = []
    errors = warnings = 0
    n_files = 0
    for target in args:
        target = os.path.abspath(target)
        if os.path.isdir(target):
            diags, results = check_project_shaders(target, recover="--all-errors" in flags)
            n_files += len(results)
            if "--no-scripts" not in flags:
                diags = diags + check_scripts(target, results)
        else:
            diags = check_file(target, all_errors="--all-errors" in flags)
            n_files += 1
        for d in diags:
            if d.severity == "error":
                errors += 1
            else:
                warnings += 1
            rel = os.path.relpath(d.path, os.getcwd()) if d.path.startswith(os.getcwd()) else d.path
            if as_json:
                out_list.append({"file": rel, "line": d.line, "severity": d.severity, "code": d.code, "message": d.msg})
            else:
                print("%s:%d: %s [%s] %s" % (rel, d.line, d.severity, d.code, d.msg.replace("\n", " ")))
    if as_json:
        print(json.dumps({"files": n_files, "errors": errors, "warnings": warnings, "diagnostics": out_list}, indent=1))
    elif not quiet or errors or warnings:
        print("shadercheck: %d file(s), %d error(s), %d warning(s)" % (n_files, errors, warnings))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
