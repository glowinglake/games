"""gdlite translator: GDScript (restricted style) -> Python code object.

Design (see README.md):
  1. scan():   string/comment aware tokenizer that joins GDScript statements into logical lines (strings are masked).
  2. Conv:     line pre-pass that turns each statement into valid Python text, one output line per input line,
               so Python line numbers are GDScript line numbers.
  3. ast.parse the result and run Xform (an ast.NodeTransformer) which applies the GDScript semantics
     (name resolution, int division, value type copies, method dispatch, class layout).
"""
import ast
import re

PY_RESERVED = ("from", "import", "global", "del", "try", "except", "finally", "raise", "with", "yield", "nonlocal",
               "lambda", "async", "def")
RE_RESERVED = re.compile(r"\b(%s)\b" % "|".join(PY_RESERVED))
PH = re.compile("\x01(\\d+)\x02")


class TranslateError(Exception):
    def __init__(self, path, line, msg, text=""):
        self.path, self.line, self.msg, self.text = path, line, msg, text
        super().__init__("%s:%d: %s%s" % (path, line, msg, ("\n      | " + text.strip()) if text else ""))


class ClassInfo:
    """What the translator needs to know about a class to resolve bare names in derived classes."""

    def __init__(self, name, base):
        self.name = name
        self.base = base
        self.vars = []
        self.var_float = set()
        self.statics = set()
        self.consts = set()
        self.funcs = set()
        self.static_funcs = set()
        self.signals = []

    def signature(self):
        return repr((self.name, self.base, self.vars, sorted(self.statics), sorted(self.consts), sorted(self.funcs),
                     sorted(self.static_funcs), self.signals))


class StubInfo:
    """ClassInfo look-alike for a Python engine stub class."""

    def __init__(self, cls):
        self.name = cls.__name__
        self.cls = cls
        self.base = None
        names = {n for n in dir(cls) if not n.startswith("__") and not n.startswith("_g_")}
        for c in cls.__mro__:
            names.update(c.__dict__.get("_g_props", ()))
            names.update(c.__dict__.get("_g_signals", ()))
        self.members = frozenset(names)

    def signature(self):
        import hashlib
        return "stub:%s:%s" % (self.name, hashlib.sha1(",".join(sorted(self.members)).encode()).hexdigest()[:12])


# --------------------------------------------------------------------------- scanning

class LLine:
    __slots__ = ("no", "indent", "text")

    def __init__(self, no, indent, text):
        self.no, self.indent, self.text = no, indent, text


def _read_string(src, k, q):
    """src[k] is the opening quote. Returns (body, end index after the closing quote)."""
    n = len(src)
    if src.startswith(q * 3, k):
        j = k + 3
        while j < n:
            if src[j] == "\\":
                j += 2
                continue
            if src.startswith(q * 3, j):
                return src[k + 3:j], j + 3
            j += 1
        return src[k + 3:], n
    j = k + 1
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == q:
            return src[k + 1:j], j + 1
        j += 1
    return src[k + 1:], n


def scan(src):
    """Returns (logical lines, strings). Strings are replaced by \\x01N\\x02 placeholders, comments are dropped."""
    src = src.replace("\r\n", "\n").replace("\r", "\n")
    strings = []
    lines = []
    i, n, line_no = 0, len(src), 1
    buf, depth, start, indent, last = None, 0, 0, 0, " "
    while i < n:
        if buf is None:
            j = i
            while j < n and src[j] in " \t":
                j += 1
            if j >= n:
                break
            ch = src[j]
            if ch == "\n":
                i, line_no = j + 1, line_no + 1
                continue
            if ch == "#":
                while j < n and src[j] != "\n":
                    j += 1
                i = j
                continue
            ws = src[i:j]
            indent = ws.count("\t") + len(ws.replace("\t", "")) // 4
            buf, depth, start, i, last = [], 0, line_no, j, " "
            continue
        c = src[i]
        if c == "\n":
            line_no += 1
            i += 1
            if depth > 0:
                buf.append(" ")
                continue
            lines.append(LLine(start, indent, "".join(buf).strip()))
            buf = None
            continue
        if c == "\\" and i + 1 < n and src[i + 1] == "\n":
            i += 2
            line_no += 1
            buf.append(" ")
            continue
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        kind = None
        if c in "\"'":
            kind, k, q = "s", i, c
        elif c in "&^" and i + 1 < n and src[i + 1] in "\"'":
            kind, k, q = "n", i + 1, src[i + 1]
        elif c == "r" and i + 1 < n and src[i + 1] in "\"'" and not (last.isalnum() or last == "_"):
            kind, k, q = "r", i + 1, src[i + 1]
        if kind:
            body, end = _read_string(src, k, q)
            line_no += src.count("\n", i, end)
            buf.append("\x01%d\x02" % len(strings))
            strings.append((body, kind == "r"))
            i, last = end, ")"
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        buf.append(c)
        last = c
        i += 1
    if buf is not None and "".join(buf).strip():
        lines.append(LLine(start, indent, "".join(buf).strip()))
    return lines, strings


_ESC = {"n": "\n", "t": "\t", "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v", '"': '"', "'": "'", "\\": "\\"}


def unescape(body, raw):
    if raw or "\\" not in body:
        return body
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c == "\\" and i + 1 < n:
            d = body[i + 1]
            i += 2
            if d in _ESC:
                out.append(_ESC[d])
            elif d in "uU":
                ln = 4 if d == "u" else 6
                try:
                    out.append(chr(int(body[i:i + ln], 16)))
                    i += ln
                except ValueError:
                    out.append(d)
            else:
                out.append(d)
        else:
            out.append(c)
            i += 1
    return "".join(out)


# --------------------------------------------------------------------------- helpers on masked text

def split_top(t, sep=","):
    out, depth, cur = [], 0, []
    for c in t:
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    last = "".join(cur)
    if last.strip() or out:
        out.append(last)
    return out


def find_close(t, i):
    """t[i] is an opening bracket. Returns the index of its matching closing bracket or -1."""
    depth = 0
    for j in range(i, len(t)):
        if t[j] in "([{":
            depth += 1
        elif t[j] in ")]}":
            depth -= 1
            if depth == 0:
                return j
    return -1


def find_expr_end(t, i):
    """End index of the expression that starts at t[i]: stops at an unmatched closer or a top level comma."""
    depth = 0
    for j in range(i, len(t)):
        c = t[j]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return j
            depth -= 1
        elif c == "," and depth == 0:
            return j
    return len(t)


def find_top(t, ch, start=0):
    """Index of the first top level `ch` (not part of := or ==) at or after start, else -1."""
    depth = 0
    for j in range(start, len(t)):
        c = t[j]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ch and depth == 0:
            if ch == "=" and (t[j + 1:j + 2] == "=" or t[j - 1:j] in ("=", "!", "<", ">", ":", "+", "-", "*", "/", "%")):
                continue
            return j
    return -1


def default_for(type_text):
    t = (type_text or "").strip()
    base = t.split("[")[0].strip()
    return {"int": "0", "float": "0.0", "bool": "False", "String": '""', "StringName": '""', "Array": "[]",
            "Dictionary": "{}", "Vector2": "Vector2()", "Vector2i": "Vector2i()", "Vector3": "Vector3()",
            "Color": "Color()", "Rect2": "Rect2()", "Rect2i": "Rect2i()", "Transform2D": "Transform2D()",
            "PackedStringArray": "PackedStringArray()", "PackedFloat32Array": "PackedFloat32Array()",
            "PackedInt32Array": "PackedInt32Array()", "PackedVector2Array": "PackedVector2Array()",
            "PackedColorArray": "PackedColorArray()", "PackedByteArray": "PackedByteArray()",
            "PackedFloat64Array": "PackedFloat64Array()", "PackedInt64Array": "PackedInt64Array()",
            "PackedVector3Array": "PackedVector3Array()"}.get(base, "None")


def parse_decl(rest):
    """After `var name`: returns (type_text or None, init_text or None, inferred)."""
    rest = rest.strip()
    if rest.startswith(":="):
        return None, rest[2:].strip(), True
    if rest.startswith(":"):
        eq = find_top(rest, "=", 1)
        if eq < 0:
            return rest[1:].strip(), None, False
        return rest[1:eq].strip(), rest[eq + 1:].strip(), False
    if rest.startswith("="):
        return None, rest[1:].strip(), False
    return None, None, False


# --------------------------------------------------------------------------- pre-pass

RE_NAME = re.compile(r"[A-Za-z_]\w*")
RE_ANNOT = re.compile(r"^@(\w+)(\([^)]*\))?\s*")
RE_AS = re.compile(r"\s+as\s+[A-Za-z_]\w*(?:\.\w+)*(?:\[[^\[\]]*\])?")
RE_TYPED = re.compile(r"\b(Array|Dictionary)\s*\[[^\[\]]*\]")
RE_BANG = re.compile(r"!(?!=)")
RE_FOR = re.compile(r"^for\s+(\w+)\s*(?::\s*[\w\.\[\], ]+?)?\s+in\s+")


class Conv:
    def __init__(self, path, lines, strings, src_lines):
        self.path = path
        self.lines = lines
        self.strings = strings
        self.src_lines = src_lines
        self.out = {}
        self.class_name = None
        self.base = None
        self.info = None
        self.func_indent = None
        self.cur_func = ""
        self.match_stack = []
        self.match_n = 0
        self.header_line = None
        self.pending_signals = []

    # ---- errors
    def err(self, ll, msg):
        raise TranslateError(self.path, ll.no, msg, self.src_lines[ll.no - 1] if 0 < ll.no <= len(self.src_lines) else "")

    # ---- output
    def emit(self, ll, level, text):
        self.out[ll.no] = "    " * (level + 1) + text

    def unmask(self, t):
        def rep(m):
            body, raw = self.strings[int(m.group(1))]
            return repr(unescape(body, raw))
        return PH.sub(rep, t)

    # ---- expression conversion
    def lambdas(self, t, ll):
        while True:
            m = re.search(r"\bfunc\s*\(", t)
            if not m:
                return t
            p = m.end() - 1
            q = find_close(t, p)
            if q < 0:
                self.err(ll, "unbalanced parentheses in lambda")
            params = self.lambda_params(t[p + 1:q], ll)
            j = q + 1
            rest = t[j:]
            mm = re.match(r"\s*(?:->\s*[\w\.\[\], ]+?)?\s*:", rest)
            if not mm:
                self.err(ll, "unsupported lambda form")
            b0 = j + mm.end()
            if not t[b0:].strip():
                self.err(ll, "multi-line lambdas are not supported (use a single expression)")
            e = find_expr_end(t, b0)
            body = t[b0:e].strip()
            body = re.sub(r"^return\b\s*", "", body)
            t = t[:m.start()] + "(lambda %s: %s)" % (params, body) + t[e:]

    def lambda_params(self, ptxt, ll):
        out = []
        for part in split_top(ptxt):
            part = part.strip()
            if not part:
                continue
            mm = RE_NAME.match(part)
            if not mm:
                self.err(ll, "bad lambda parameter")
            name = mm.group()
            typ, init, _ = parse_decl(part[mm.end():])
            out.append(name + ("=" + init if init is not None else ""))
        return ", ".join(out)

    def awaits(self, t, ll):
        while True:
            m = re.search(r"\bawait\s+", t)
            if not m:
                return t
            e = find_expr_end(t, m.end())
            t = t[:m.start()] + "_gd_await(" + t[m.end():e] + ")" + t[e:]

    def expr(self, t, ll):
        t = self.lambdas(t, ll)
        t = self.awaits(t, ll)
        t = RE_AS.sub("", t)
        prev = None
        while prev != t:
            prev = t
            t = RE_TYPED.sub(r"\1", t)
        t = t.replace("&&", " and ").replace("||", " or ")
        t = RE_BANG.sub(" not ", t)
        t = re.sub(r"\btrue\b", "True", t)
        t = re.sub(r"\bfalse\b", "False", t)
        t = re.sub(r"\bnull\b", "None", t)
        t = re.sub(r"\bsuper\s*\(", "super().%s(" % (self.cur_func or "_init"), t)
        t = re.sub(r"\bsuper\.", "super().", t)
        if "$" in t:
            self.err(ll, "node paths ($Name) are not supported")
        return t

    # ---- parameters of a func header
    def params(self, ptxt, ll, static):
        out = [] if static else ["self"]
        for part in split_top(ptxt):
            part = part.strip()
            if not part:
                continue
            mm = RE_NAME.match(part)
            if not mm:
                self.err(ll, "bad parameter '%s'" % part)
            name = mm.group()
            typ, init, inferred = parse_decl(part[mm.end():])
            ann = "_gd_inf" if (typ is None) else RE_TYPED.sub(r"\1", typ)
            s = "%s: %s" % (name, ann)
            if init is not None:
                s += " = " + self.expr(init, ll)
            out.append(s)
        return ", ".join(out)

    def pytype(self, typ):
        return "_gd_any" if typ is None else RE_TYPED.sub(r"\1", typ)

    # ---- main loop
    def run(self):
        for ll in self.lines:
            text = RE_RESERVED.sub(lambda m: m.group(1) + "_", ll.text)
            if self.func_indent is not None and ll.indent <= self.func_indent:
                self.func_indent = None
            while True:
                m = RE_ANNOT.match(text)
                if not m:
                    break
                if m.group(1) in ("tool", "static_unload", "abstract"):
                    self.err(ll, "@%s is not supported" % m.group(1))
                text = text[m.end():]
            if not text:
                continue
            if ll.indent == 0 and self.func_indent is None:
                self.class_level(ll, text)
            elif self.func_indent is None:
                self.err(ll, "unsupported nested construct (inner class, property get/set or bad indentation)")
            else:
                self.statement(ll, text)
        return self

    # ---- class level
    def class_level(self, ll, text):
        m = re.match(r"^class_name\s+(\w+)(?:\s+extends\s+(.+?))?\s*(?:,.*)?$", text)
        if m:
            self.class_name = m.group(1)
            if m.group(2):
                self.base = m.group(2).strip()
            return
        m = re.match(r"^extends\s+(.+)$", text)
        if m:
            b = m.group(1).strip()
            if not re.fullmatch(r"[A-Za-z_]\w*", b):
                self.err(ll, "extends %s is not supported (only a class name)" % self.unmask(b))
            self.base = b
            return
        if text.startswith("class ") or text == "class":
            self.err(ll, "inner classes are not supported")
        if self.info is None:
            self.info = ClassInfo(self.class_name or "_Anon", self.base or "RefCounted")
        info = self.info
        m = re.match(r"^signal\s+(\w+)\s*(?:\(.*\))?\s*$", text)
        if m:
            info.signals.append(m.group(1))
            return
        m = re.match(r"^enum\s*(\w+)?\s*\{(.*)\}\s*$", text)
        if m:
            return self.enum(ll, m.group(1), m.group(2))
        m = re.match(r"^const\s+(\w+)\s*(.*)$", text)
        if m:
            name = m.group(1)
            typ, init, _ = parse_decl(m.group(2))
            if init is None:
                self.err(ll, "const without value")
            info.consts.add(name)
            self.emit(ll, 0, "%s: %s = %s" % (name, self.pytype(typ), self.expr(init, ll)))
            return
        m = re.match(r"^(static\s+)?var\s+(\w+)\s*(.*)$", text)
        if m:
            static, name = bool(m.group(1)), m.group(2)
            typ, init, _ = parse_decl(m.group(3))
            if m.group(3).rstrip().endswith(":"):
                self.err(ll, "properties with get/set are not supported")
            val = self.expr(init, ll) if init is not None else default_for(typ)
            if static:
                info.statics.add(name)
            else:
                info.vars.append(name)
                if typ and typ.strip() == "float":
                    info.var_float.add(name)
            self.emit(ll, 0, "%s: %s = %s" % (name, self.pytype(typ), val))
            return
        m = re.match(r"^(static\s+)?func\s+(\w+)\s*\(", text)
        if m:
            return self.func_header(ll, text, m)
        self.err(ll, "unsupported statement at class level")

    def enum(self, ll, name, body):
        parts, items, names, prev = [], [], [], None
        for part in split_top(body):
            part = part.strip()
            if not part:
                continue
            mm = RE_NAME.match(part)
            k = mm.group()
            v = part[mm.end():].strip()
            if v.startswith("="):
                parts.append("%s = %s" % (k, self.expr(v[1:].strip(), ll)))
            else:
                parts.append("%s = %s" % (k, "0" if prev is None else "%s + 1" % prev))
            names.append(k)
            items.append('"%s": %s' % (k, k))
            prev = k
        for k in names:
            self.info.consts.add(k)
        txt = "; ".join(parts)
        if name:
            self.info.consts.add(name)
            txt += "; %s = _gd_enum({%s})" % (name, ", ".join(items))
        self.emit(ll, 0, txt)

    def func_header(self, ll, text, m):
        static, name = bool(m.group(1)), m.group(2)
        p = m.end() - 1
        q = find_close(text, p)
        if q < 0:
            self.err(ll, "unbalanced parentheses in func header")
        ptxt = text[p + 1:q]
        rest = text[q + 1:].strip()
        mm = re.match(r"^->\s*([\w\.\[\], ]+?)\s*:\s*(.*)$", rest)
        if mm:
            ret, tail = RE_TYPED.sub(r"\1", mm.group(1)), mm.group(2)
        elif rest.startswith(":"):
            ret, tail = None, rest[1:].strip()
        else:
            self.err(ll, "bad func header")
        if self.info is None:
            self.info = ClassInfo(self.class_name or "_Anon", self.base or "RefCounted")
        (self.info.static_funcs if static else self.info.funcs).add(name)
        params = self.params(ptxt, ll, static)
        line = "def %s(%s)%s:" % (name, params, " -> " + ret if ret else "")
        if tail:
            line += " " + self.statement_text(ll, tail, in_func_header=True)
        self.func_indent = ll.indent
        self.cur_func = name
        self.emit(ll, 0, line)

    # ---- statements
    def statement(self, ll, text):
        level = ll.indent
        # leave match blocks
        while self.match_stack and ll.indent <= self.match_stack[-1]["indent"]:
            self.match_stack.pop()
        if self.match_stack and ll.indent == self.match_stack[-1]["indent"] + 1:
            ci = find_top(text, ":")
            if ci < 0:
                self.err(ll, "bad match pattern")
            line = self.match_pattern(ll, text[:ci + 1])
            tail = text[ci + 1:].strip()
            if tail:
                line += " " + self.statement_text(ll, tail)
            return self.emit(ll, level, line)
        if text.startswith("match ") and text.endswith(":"):
            self.match_n += 1
            tmp = "_gd_m%d" % self.match_n
            self.match_stack.append({"indent": ll.indent, "tmp": tmp, "first": True})
            return self.emit(ll, level, "if [(%s := %s)]:" % (tmp, self.expr(text[6:-1].strip(), ll)))
        self.emit(ll, level, self.statement_text(ll, text))

    def statement_text(self, ll, text, in_func_header=False):
        m = re.match(r"^(?:var|const)\s+(\w+)\s*(.*)$", text)
        if m:
            name = m.group(1)
            typ, init, _ = parse_decl(m.group(2))
            if typ is not None and typ.endswith(":"):
                self.err(ll, "properties with get/set are not supported")
            val = self.expr(init, ll) if init is not None else default_for(typ)
            return "%s: %s = %s" % (name, self.pytype(typ), val)
        if text.startswith("static "):
            self.err(ll, "static members inside functions are not supported")
        m = RE_FOR.match(text)
        if m:
            text = "for %s in %s" % (m.group(1), text[m.end():])
        text = re.sub(r"^assert\s*\(", "_gd_assert(", text)
        if re.match(r"^(func)\b", text):
            self.err(ll, "multi-line lambdas / nested functions are not supported")
        return self.expr(text, ll)

    def match_pattern(self, ll, text):
        ent = self.match_stack[-1]
        tmp = ent["tmp"]
        body = text[:-1].strip()
        guard = None
        mm = re.search(r"\swhen\s", body)
        if mm:
            guard = self.expr(body[mm.end():], ll)
            body = body[:mm.start()].strip()
        kw = "if" if ent["first"] else "elif"
        ent["first"] = False
        if body == "_":
            cond = "True"
        elif body.startswith("var ") and re.fullmatch(r"var\s+\w+", body):
            cond = "[(%s := %s)]" % (body[4:].strip(), tmp)
        else:
            alts = []
            for alt in split_top(body):
                alt = alt.strip()
                if alt.startswith("[") or alt.startswith("{") or alt == "..":
                    self.err(ll, "array/dictionary match patterns are not supported")
                alts.append("%s == %s" % (tmp, self.expr(alt, ll)))
            cond = " or ".join(alts) if len(alts) == 1 else "(" + " or ".join(alts) + ")"
        if guard:
            cond = "(%s) and (%s)" % (cond, guard)
        if cond == "True" and not guard:
            return "else:" if kw == "elif" else "if True:"
        return "%s %s:" % (kw, cond)


# --------------------------------------------------------------------------- AST transformer

FRESH_CALLS = {"Vector2", "Vector2i", "Vector3", "Color", "Rect2", "Rect2i", "Transform2D", "PackedStringArray",
               "PackedFloat32Array", "PackedFloat64Array", "PackedInt32Array", "PackedInt64Array", "PackedByteArray",
               "PackedVector2Array", "PackedVector3Array", "PackedColorArray", "Array", "Dictionary", "str", "int",
               "float", "bool", "String", "len", "range", "_gd_div", "_gd_mod"}


def _is_name(node, name):
    return isinstance(node, ast.Name) and node.id == name


def _lit(d):
    try:
        v = ast.literal_eval(d)
    except Exception:
        return False
    return v is None or isinstance(v, (int, float, str, bool))


def collect_locals(nodes):
    out = set()
    stack = list(nodes)
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Lambda):
            continue
        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            out.add(n.target.id)
        elif isinstance(n, ast.For):
            for t in ast.walk(n.target):
                if isinstance(t, ast.Name):
                    out.add(t.id)
        elif isinstance(n, ast.NamedExpr):
            out.add(n.target.id)
        stack.extend(ast.iter_child_nodes(n))
    return out


def mutated_roots(nodes):
    """Names that are the root of an attribute/subscript assignment target (v.x = 1, r.position.x += 2)."""
    out = set()
    stack = list(nodes)
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Lambda):
            continue
        tgts = []
        if isinstance(n, ast.Assign):
            tgts = n.targets
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
            tgts = [n.target]
        for t in tgts:
            if isinstance(t, (ast.Attribute, ast.Subscript)):
                r = t
                while isinstance(r, (ast.Attribute, ast.Subscript)):
                    r = r.value
                if isinstance(r, ast.Name):
                    out.add(r.id)
        stack.extend(ast.iter_child_nodes(n))
    return out


def has_super_init(nodes):
    for n in ast.walk(ast.Module(body=list(nodes), type_ignores=[])):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "_init"
                and isinstance(n.func.value, ast.Call) and _is_name(n.func.value.func, "super")):
            return True
    return False


class Ctx:
    def __init__(self, locals_, static, ret_float, kind="func"):
        self.locals, self.static, self.ret_float, self.kind = locals_, static, ret_float, kind


class Xform(ast.NodeTransformer):
    def __init__(self, path, info, find_class, src_lines):
        self.path = path
        self.info = info
        self.find_class = find_class
        self.src_lines = src_lines
        self.ctx = Ctx(set(), False, False, "classbody")
        self.in_test = False
        self.cur_line = 0

    def err(self, node, msg):
        ln = getattr(node, "lineno", self.cur_line) or self.cur_line
        raise TranslateError(self.path, ln, msg, self.src_lines[ln - 1] if 0 < ln <= len(self.src_lines) else "")

    # ---- class chain lookup
    def chain(self):
        c, seen = self.info, 0
        while c is not None and seen < 40:
            yield c
            nb = c.base
            c = self.find_class(nb) if nb else None
            seen += 1

    def lookup(self, name):
        """(kind, owner) for a member name or None. kinds: var func sfunc static const signal stub"""
        for c in self.chain():
            if isinstance(c, StubInfo):
                if name in c.members:
                    return ("stub", c.name)
                continue
            if name in c.vars:
                return ("var", c.name)
            if name in c.signals:
                return ("signal", c.name)
            if name in c.funcs:
                return ("func", c.name)
            if name in c.static_funcs:
                return ("sfunc", c.name)
            if name in c.statics:
                return ("static", c.name)
            if name in c.consts:
                return ("const", c.name)
        return None

    # ---- generic hooks
    def visit(self, node):
        if node is None:
            self.err(None, "internal: None node")
        saved = self.in_test
        if not isinstance(node, (ast.BoolOp, ast.UnaryOp)):
            self.in_test = False
        ln = getattr(node, "lineno", None)
        if ln:
            self.cur_line = ln
        r = super().visit(node)
        self.in_test = saved
        return r

    def test(self, e):
        saved = self.in_test
        self.in_test = True
        r = self.visit(e)
        self.in_test = saved
        return r

    # ---- names
    def visit_Name(self, node):
        name = node.id
        if name in self.ctx.locals or name in ("self", "super"):
            return node
        mem = self.lookup(name)
        if mem is None:
            if isinstance(node.ctx, ast.Store):
                self.err(node, "assignment to undeclared name '%s'" % name)
            return node
        kind, owner = mem
        c = self.ctx
        own = owner == self.info.name
        if c.kind == "classbody":
            if own:
                return node
            return ast.copy_location(ast.Attribute(value=ast.Name(id=owner, ctx=ast.Load()), attr=name, ctx=node.ctx), node)
        if kind in ("var", "func", "signal"):
            if c.static:
                self.err(node, "'%s' is an instance member and cannot be used in a static function" % name)
            return ast.copy_location(ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr=name, ctx=node.ctx), node)
        if kind == "stub":
            if c.static:
                return ast.copy_location(ast.Attribute(value=ast.Name(id=owner, ctx=ast.Load()), attr=name, ctx=node.ctx), node)
            return ast.copy_location(ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr=name, ctx=node.ctx), node)
        return ast.copy_location(ast.Attribute(value=ast.Name(id=owner, ctx=ast.Load()), attr=name, ctx=node.ctx), node)

    def is_class_ref(self, node):
        if not isinstance(node, ast.Name):
            return False
        n = node.id
        if n in self.ctx.locals or not (n[:1].isupper()):
            return False
        return self.lookup(n) is None

    # ---- calls
    def visit_Call(self, node):
        f = node.func
        args = [self.visit(a) for a in node.args]
        if isinstance(f, ast.Attribute):
            base = f.value
            direct = False
            if isinstance(base, ast.Name) and (base.id in ("self", "super") or self.is_class_ref(base)):
                direct = True
            elif isinstance(base, ast.Call) and _is_name(base.func, "super"):
                direct = True
            if direct:
                f.value = self.visit(base)
                node.func, node.args = f, args
                return node
            nb = self.visit(base)
            return ast.copy_location(ast.Call(func=ast.Name(id="_gd_call", ctx=ast.Load()),
                                              args=[nb, ast.Constant(f.attr)] + args, keywords=[]), node)
        node.func = self.visit(f)
        node.args = args
        return node

    # ---- operators
    def visit_BinOp(self, node):
        node.left, node.right = self.visit(node.left), self.visit(node.right)
        if isinstance(node.op, ast.Div):
            return ast.copy_location(ast.Call(func=ast.Name(id="_gd_div", ctx=ast.Load()), args=[node.left, node.right], keywords=[]), node)
        if isinstance(node.op, ast.Mod):
            return ast.copy_location(ast.Call(func=ast.Name(id="_gd_mod", ctx=ast.Load()), args=[node.left, node.right], keywords=[]), node)
        return node

    def visit_BoolOp(self, node):
        was = self.in_test
        node.values = [self.visit(v) for v in node.values]
        if was:
            return node
        return ast.copy_location(ast.Call(func=ast.Name(id="_gd_bool", ctx=ast.Load()), args=[node], keywords=[]), node)

    def visit_Compare(self, node):
        if len(node.ops) == 1 and isinstance(node.ops[0], ast.Is) and not (
                isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value is None):
            return ast.copy_location(ast.Call(func=ast.Name(id="_gd_is", ctx=ast.Load()),
                                              args=[self.visit(node.left), self.visit(node.comparators[0])], keywords=[]), node)
        node.left = self.visit(node.left)
        node.comparators = [self.visit(c) for c in node.comparators]
        return node

    def visit_IfExp(self, node):
        node.test = self.test(node.test)
        node.body = self.visit(node.body)
        node.orelse = self.visit(node.orelse)
        return node

    def visit_If(self, node):
        node.test = self.test(node.test)
        node.body = self.body(node.body)
        node.orelse = self.body(node.orelse)
        return node

    def visit_While(self, node):
        node.test = self.test(node.test)
        node.body = self.body(node.body)
        return node

    def visit_Assert(self, node):
        node.test = self.test(node.test)
        return node

    def body(self, stmts):
        out = []
        for s in stmts:
            r = self.visit(s)
            if isinstance(r, list):
                out.extend(r)
            elif r is not None:
                out.append(r)
        return out

    def visit_For(self, node):
        muts = mutated_roots(node.body)
        node.iter = ast.copy_location(ast.Call(func=ast.Name(id="_gd_iter", ctx=ast.Load()), args=[self.visit(node.iter)], keywords=[]), node.iter)
        node.target = self.visit(node.target)
        body = self.body(node.body)
        pre = []
        for t in ast.walk(node.target):
            if isinstance(t, ast.Name) and t.id in muts:
                pre.append(self.copy_stmt(t.id, node))
        node.body = pre + body
        return node

    def copy_stmt(self, name, at):
        s = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())],
                       value=ast.Call(func=ast.Name(id="_gd_cp", ctx=ast.Load()), args=[ast.Name(id=name, ctx=ast.Load())], keywords=[]))
        return ast.copy_location(s, at)

    def fresh(self, v):
        if isinstance(v, (ast.Constant, ast.BinOp, ast.UnaryOp, ast.Compare, ast.List, ast.Dict, ast.Tuple, ast.Set,
                          ast.JoinedStr, ast.Lambda)):
            return True
        if isinstance(v, ast.Call):
            f = v.func
            if isinstance(f, ast.Name) and f.id in FRESH_CALLS:
                return True
            if isinstance(f, ast.Attribute) and f.attr == "new":
                return True
        return False

    def wrap_cp(self, orig, new):
        if self.fresh(orig):
            return new
        return ast.copy_location(ast.Call(func=ast.Name(id="_gd_cp", ctx=ast.Load()), args=[new], keywords=[]), new)

    def coerce(self, ann, orig, new):
        if _is_name(ann, "float") and not (isinstance(orig, ast.Constant) and isinstance(orig.value, float)):
            return ast.copy_location(ast.Call(func=ast.Name(id="_gd_f", ctx=ast.Load()), args=[new], keywords=[]), new)
        return new

    def visit_Assign(self, node):
        orig = node.value
        node.value = self.wrap_cp(orig, self.visit(orig))
        node.targets = [self.visit(t) for t in node.targets]
        return node

    def visit_AnnAssign(self, node):
        # a local declaration inside a function
        orig = node.value
        val = self.wrap_cp(orig, self.visit(orig))
        val = self.coerce(node.annotation, orig, val)
        tgt = self.visit(node.target)
        return ast.copy_location(ast.Assign(targets=[tgt], value=val), node)

    def visit_AugAssign(self, node):
        node.target = self.visit(node.target)
        node.value = self.visit(node.value)
        if isinstance(node.op, (ast.Div, ast.Mod)):
            tgt = self.visit_load_copy(node.target)
            name = "_gd_div" if isinstance(node.op, ast.Div) else "_gd_mod"
            val = ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=[tgt, node.value], keywords=[])
            return ast.copy_location(ast.Assign(targets=[node.target], value=val), node)
        return node

    def visit_load_copy(self, t):
        import copy
        c = copy.deepcopy(t)
        for n in ast.walk(c):
            if hasattr(n, "ctx"):
                n.ctx = ast.Load()
        return c

    def visit_Return(self, node):
        if node.value is None:
            return node
        orig = node.value
        val = self.wrap_cp(orig, self.visit(orig))
        if self.ctx.ret_float and not (isinstance(orig, ast.Constant) and isinstance(orig.value, float)):
            val = ast.copy_location(ast.Call(func=ast.Name(id="_gd_f", ctx=ast.Load()), args=[val], keywords=[]), val)
        node.value = val
        return node

    def visit_Lambda(self, node):
        saved = self.ctx
        names = {a.arg for a in node.args.args}
        self.ctx = Ctx(saved.locals | names, saved.static, False, "func" if saved.kind == "classbody" else saved.kind)
        node.body = self.visit(node.body)
        node.args.defaults = [self.visit(d) for d in node.args.defaults]
        self.ctx = saved
        return node

    # ---- functions
    def visit_FunctionDef(self, fn):
        static = fn.name in self.info.static_funcs
        args = fn.args.args
        locs = {a.arg for a in args} | collect_locals(fn.body)
        saved = self.ctx
        self.ctx = Ctx(locs, static, _is_name(fn.returns, "float"))
        prologue = []
        # defaults: anything that is not an immutable literal is evaluated at call time
        defaults = fn.args.defaults
        new_defaults = []
        for a, d in zip(args[len(args) - len(defaults):], defaults):
            try:
                ok = _lit(ast.unparse(d))
            except Exception:
                ok = False
            if ok:
                new_defaults.append(d)
            else:
                new_defaults.append(ast.Name(id="_gd_unset", ctx=ast.Load()))
                cond = ast.Compare(left=ast.Name(id=a.arg, ctx=ast.Load()), ops=[ast.Is()], comparators=[ast.Name(id="_gd_unset", ctx=ast.Load())])
                prologue.append(ast.If(test=cond, body=[ast.Assign(targets=[ast.Name(id=a.arg, ctx=ast.Store())], value=self.wrap_cp(d, self.visit(d)))], orelse=[]))
        for a in args:
            if _is_name(a.annotation, "float"):
                prologue.append(ast.Assign(targets=[ast.Name(id=a.arg, ctx=ast.Store())], value=ast.Call(
                    func=ast.Name(id="_gd_f", ctx=ast.Load()), args=[ast.Name(id=a.arg, ctx=ast.Load())], keywords=[])))
        muts = mutated_roots(fn.body)
        for a in args:
            if a.arg in muts and a.arg != "self":
                prologue.append(self.copy_stmt(a.arg, fn))
        body = self.body(fn.body)
        if fn.name == "_init" and not has_super_init(fn.body):
            body.insert(0, ast.parse("super()._init()").body[0])
        fn.body = prologue + body
        for a in args:
            a.annotation = None
        fn.args.defaults = new_defaults
        fn.returns = None
        fn.decorator_list = [ast.Name(id="staticmethod", ctx=ast.Load())] if static else []
        self.ctx = saved
        return fn

    # ---- class
    def visit_ClassDef(self, cls):
        info = self.info
        new_body, var_inits = [], []
        self.ctx = Ctx(set(), True, False, "classbody")
        for st in cls.body:
            if isinstance(st, ast.FunctionDef):
                new_body.append(self.visit(st))
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                name = st.target.id
                if name in info.vars and name not in info.consts and name not in info.statics:
                    var_inits.append(st)
                else:
                    self.ctx = Ctx(set(), True, False, "classbody")
                    val = self.visit(st.value)
                    val = self.coerce(st.annotation, st.value, val)
                    new_body.append(ast.copy_location(ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=val), st))
            elif isinstance(st, ast.Assign):
                self.ctx = Ctx(set(), True, False, "classbody")
                st.value = self.visit(st.value)
                new_body.append(st)
            else:
                new_body.append(st)
        if var_inits or info.signals:
            self.ctx = Ctx(set(), False, False, "func")
            body = []
            for s in info.signals:
                body.append(ast.parse("self.%s = Signal(self, %r)" % (s, s)).body[0])
            for st in var_inits:
                self.ctx = Ctx(set(), False, False, "func")
                val = self.wrap_cp(st.value, self.visit(st.value))
                val = self.coerce(st.annotation, st.value, val)
                body.append(ast.copy_location(ast.Assign(targets=[ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr=st.target.id, ctx=ast.Store())], value=val), st))
            fn = ast.FunctionDef(name="_gd_vars", args=ast.arguments(posonlyargs=[], args=[ast.arg(arg="self")], kwonlyargs=[], kw_defaults=[], defaults=[]),
                                 body=body, decorator_list=[], returns=None, type_params=[])
            ast.copy_location(fn, cls)
            new_body.append(fn)
        if not new_body:
            new_body = [ast.Pass()]
        cls.body = new_body
        return cls


# --------------------------------------------------------------------------- driver

class Translated:
    def __init__(self, path, class_name, base, info, code):
        self.path, self.class_name, self.base, self.info, self.code = path, class_name, base, info, code


def header_of(src):
    """Quick scan: (class_name, base) without translating."""
    cn = base = None
    lines, _ = scan(src)
    for ll in lines:
        if ll.indent != 0:
            continue
        m = re.match(r"^class_name\s+(\w+)(?:\s+extends\s+(\w+))?", ll.text)
        if m:
            cn = m.group(1)
            base = m.group(2) or base
            continue
        m = re.match(r"^extends\s+([A-Za-z_]\w*)\s*$", ll.text)
        if m:
            base = m.group(1)
        elif ll.text.startswith("extends "):
            base = ll.text[8:].strip()
        if ll.text.startswith(("func ", "var ", "const ", "static ", "signal ")):
            break
    return cn, base


def translate(path, src, find_class, default_name):
    """Translate GDScript source. find_class(name) returns a ClassInfo/StubInfo (or None). Returns Translated."""
    src_lines = src.replace("\r\n", "\n").split("\n")
    try:
        lines, strings = scan(src)
        conv = Conv(path, lines, strings, src_lines).run()
    except TranslateError:
        raise
    cname = conv.class_name or default_name
    base = conv.base or "RefCounted"
    if conv.info is None:
        conv.info = ClassInfo(cname, base)
    info = conv.info
    info.name, info.base = cname, base
    if find_class(base) is None:
        raise TranslateError(path, 1, "unknown base class '%s' (not an engine stub and not a loaded script)" % base)
    # python text: line 1 is the class header, source line N goes to python line N+1
    n = len(src_lines)
    py = ["class %s(%s):" % (cname, base)]
    for i in range(1, n + 1):
        py.append(conv.unmask(conv.out[i]) if i in conv.out else "")
    py.append("    pass")
    text = "\n".join(py)
    try:
        tree = ast.parse(text, path)
    except SyntaxError as e:
        ln = max(1, (e.lineno or 2) - 1)
        raise TranslateError(path, ln, "cannot translate (%s)" % e.msg, src_lines[ln - 1] if ln <= len(src_lines) else "")
    ast.increment_lineno(tree, -1)
    cls = tree.body[0]
    cls.lineno = cls.end_lineno = 1
    xf = Xform(path, info, find_class, src_lines)
    tree.body[0] = xf.visit_ClassDef(cls)
    ast.fix_missing_locations(tree)
    try:
        code = compile(tree, path, "exec")
    except Exception as e:  # pragma: no cover
        raise TranslateError(path, getattr(e, "lineno", 1) or 1, "python compile failed: %s" % e)
    return Translated(path, cname, base, info, code)
