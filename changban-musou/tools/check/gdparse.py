"""GDScript 4 lexer and parser (Godot 4.8 grammar, modelled on modules/gdscript/gdscript_parser.cpp).

    from gdparse import parse
    tree, diags = parse(source_text, filename)     # tree: gdast.Cls (the script's top-level class); diags: list[Diag]

The parser never raises on bad input: syntax problems become Diag entries (severity "error", code "syntax" or "indent"
or "loop-control") and the parser re-synchronises at the next line.

Layout rule (same as Godot): blocks are defined by indentation. The lexer emits an `NL` token at the end of every
logical line (also inside brackets) and every token carries `indent` (indentation of its physical line) and `bol`
(first token of a physical line). Inside brackets the parser skips `NL` tokens, except inside the body of a lambda
that has an indented block.
"""
from gdast import *  # noqa: F401,F403
from gdast import Diag

KEYWORDS = {
    "as", "and", "assert", "await", "break", "breakpoint", "class", "class_name", "const", "continue", "elif", "else",
    "enum", "extends", "for", "func", "if", "in", "is", "match", "namespace", "not", "or", "pass", "preload", "return",
    "self", "signal", "static", "super", "trait", "var", "void", "while", "when", "yield", "true", "false", "null",
}
# Keywords that Godot also accepts as identifiers (member names, variables): match (String.match), when.
SOFT_KEYWORDS = {"match", "when"}
CONST_NAMES = {"PI", "TAU", "INF", "NAN"}

OPS3 = ("**=", "<<=", ">>=", "...")
OPS2 = ("+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "==", "!=", "<=", ">=", "<<", ">>", "**", "&&", "||", "->", "..")
OPS1 = set("+-*/%&|^~<>=!.,:;()[]{}@$?`")
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "**="}


class Token:
    __slots__ = ("s", "v", "line", "col", "eline", "indent", "bol")

    def __init__(self, s, v, line, col, indent, bol, eline=None):
        self.s = s          # for ops/keywords the text; else ID INT FLOAT STR SN NP ANNOT NL EOF ERR
        self.v = v          # value: identifier text, number, string content
        self.line = line
        self.col = col
        self.eline = eline if eline is not None else line
        self.indent = indent
        self.bol = bol

    def __repr__(self):
        return "Tok(%s %r @%d:%d)" % (self.s, self.v, self.line, self.col)


class PErr(Exception):
    def __init__(self, msg, line, col, code="syntax"):
        Exception.__init__(self, msg)
        self.msg = msg
        self.line = line
        self.col = col
        self.code = code


def _is_ident_start(c):
    return c == "_" or c.isalpha()


def _is_ident_char(c):
    return c == "_" or c.isalnum()


ESC = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "'": "'", '"': '"', "\\": "\\"}


def lex(src, diags):
    toks = []
    n = len(src)
    i = 0
    line = 1
    ls = 0  # index of the start of the current line
    depth = 0
    at_bol = True
    cur_indent = 0
    first_on_line = True
    cont = False  # previous physical line ended with a backslash
    indent_char = None
    have_tokens = False  # tokens on the current logical line

    def err(msg, l, c, code="syntax"):
        diags.append(Diag(l, c, "error", code, msg))

    while i < n:
        if at_bol:
            # measure indentation
            j = i
            sp = tb = 0
            while j < n and src[j] in " \t":
                if src[j] == " ":
                    sp += 1
                else:
                    tb += 1
                j += 1
            if j >= n:
                break
            c = src[j]
            if c in "\r\n" or c == "#":
                # blank or comment-only line
                while j < n and src[j] != "\n":
                    j += 1
                i = j + 1
                line += 1
                ls = i
                continue
            if not cont:
                if sp and tb and depth == 0:
                    err("Mixed use of tabs and spaces for indentation.", line, 1, "indent")
                if depth == 0 and (sp or tb):
                    ch = "space" if sp else "tab"
                    if indent_char is None:
                        indent_char = ch
                    elif ch != indent_char and not (sp and tb):
                        err("Used %s character for indentation instead of %s as used before in the file." % (ch, indent_char),
                            line, 1, "indent")
            cur_indent = sp + tb
            i = j
            at_bol = False
            first_on_line = not cont
            cont = False
            have_tokens = False
        c = src[i]
        if c == " " or c == "\t" or c == "\r":
            i += 1
            continue
        if c == "\n":
            if have_tokens:
                toks.append(Token("NL", None, line, i - ls + 1, cur_indent, False))
                have_tokens = False
            i += 1
            line += 1
            ls = i
            at_bol = True
            continue
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "\\":
            # line continuation
            j = i + 1
            while j < n and src[j] in " \t\r":
                j += 1
            if j < n and src[j] == "\n":
                i = j + 1
                line += 1
                ls = i
                at_bol = True
                cont = True
                continue
            err('Unexpected "\\" in source.', line, i - ls + 1)
            i += 1
            continue
        col = i - ls + 1
        start_line = line

        def add(s, v, l=line, cc=col, eline=None):
            nonlocal first_on_line, have_tokens
            toks.append(Token(s, v, l, cc, cur_indent, first_on_line, eline))
            first_on_line = False
            have_tokens = True

        # --- numbers
        if c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit() and not (toks and toks[-1].s == "ID" and toks[-1].eline == line and False)):
            j = i
            is_float = False
            if c == "0" and i + 1 < n and src[i + 1] in "xX":
                j = i + 2
                while j < n and (src[j] in "0123456789abcdefABCDEF_"):
                    j += 1
                txt = src[i + 2:j].replace("_", "")
                if not txt:
                    err("Expected hexadecimal digits after \"0x\".", line, col)
                    txt = "0"
                add("INT", int(txt, 16))
                i = j
                continue
            if c == "0" and i + 1 < n and src[i + 1] in "bB":
                j = i + 2
                while j < n and src[j] in "01_":
                    j += 1
                txt = src[i + 2:j].replace("_", "")
                if not txt:
                    err("Expected binary digits after \"0b\".", line, col)
                    txt = "0"
                add("INT", int(txt, 2))
                i = j
                continue
            while j < n and (src[j].isdigit() or src[j] == "_"):
                j += 1
            if j < n and src[j] == "." and not (j + 1 < n and src[j + 1] == "."):
                # fraction (also "1." with nothing after the dot, but not "1.method" or "1..")
                if j + 1 < n and (src[j + 1].isdigit() or not (_is_ident_start(src[j + 1]))):
                    is_float = True
                    j += 1
                    while j < n and (src[j].isdigit() or src[j] == "_"):
                        j += 1
            if j < n and src[j] in "eE":
                k = j + 1
                if k < n and src[k] in "+-":
                    k += 1
                if k < n and src[k].isdigit():
                    is_float = True
                    while k < n and src[k].isdigit():
                        k += 1
                    j = k
            txt = src[i:j].replace("_", "")
            if txt.endswith("."):
                txt += "0"
            if txt.startswith("."):
                txt = "0" + txt
            if is_float:
                add("FLOAT", float(txt))
            else:
                try:
                    v = int(txt)
                except ValueError:
                    v = 0
                if v > 9223372036854775807:
                    err("Integer constant is too large.", line, col)
                    v = 0
                add("INT", v)
            if j < n and _is_ident_start(src[j]):
                err("Invalid numeric notation.", line, col)
            i = j
            continue
        # --- strings
        raw = False
        kind = "STR"
        si = i
        if c in "rR" and i + 1 < n and src[i + 1] in "\"'":
            raw = True
            si = i + 1
        elif c == "&" and i + 1 < n and src[i + 1] in "\"'":
            kind = "SN"
            si = i + 1
        elif c == "^" and i + 1 < n and src[i + 1] in "\"'":
            kind = "NP"
            si = i + 1
        if src[si] in "\"'" and (si != i or c in "\"'"):
            q = src[si]
            triple = src.startswith(q * 3, si)
            j = si + (3 if triple else 1)
            buf = []
            closed = False
            while j < n:
                ch = src[j]
                if triple:
                    if ch == q and src.startswith(q * 3, j):
                        j += 3
                        closed = True
                        break
                else:
                    if ch == q:
                        j += 1
                        closed = True
                        break
                    if ch == "\n":
                        break
                if ch == "\n":
                    line += 1
                    ls = j + 1
                    buf.append(ch)
                    j += 1
                    continue
                if ch == "\\":
                    if j + 1 >= n:
                        break
                    e = src[j + 1]
                    if raw:
                        buf.append(ch)
                        if e == q or e == "\\":
                            buf.append(e)
                        else:
                            buf.append(e) if e != "\n" else None
                        if e == "\n":
                            line += 1
                            ls = j + 2
                        j += 2
                        continue
                    if e in ESC:
                        buf.append(ESC[e])
                        j += 2
                    elif e in "uU":
                        hl = 6 if e == "U" else 4
                        h = src[j + 2:j + 2 + hl]
                        try:
                            if len(h) != hl:
                                raise ValueError
                            buf.append(chr(int(h, 16)))
                        except (ValueError, OverflowError):
                            err("Invalid hexadecimal digit in unicode escape sequence.", line, j - ls + 1)
                        j += 2 + hl
                    elif e == "\n":
                        line += 1
                        ls = j + 2
                        j += 2
                    elif e == "\r" and j + 2 < n and src[j + 2] == "\n":
                        line += 1
                        ls = j + 3
                        j += 3
                    else:
                        err("Invalid escape in string.", line, j - ls + 1)
                        j += 2
                    continue
                buf.append(ch)
                j += 1
            if not closed:
                err("Unterminated string.", start_line, col)
            add(kind, "".join(buf), start_line, col, line)
            i = j
            continue
        # --- identifiers / keywords
        if _is_ident_start(c):
            j = i + 1
            while j < n and _is_ident_char(src[j]):
                j += 1
            word = src[i:j]
            if word in KEYWORDS:
                add(word, word)
            else:
                add("ID", word)
            i = j
            continue
        # --- annotations
        if c == "@":
            j = i + 1
            while j < n and _is_ident_char(src[j]):
                j += 1
            if j > i + 1:
                add("ANNOT", src[i + 1:j])
                i = j
                continue
        # --- operators
        t3 = src[i:i + 3]
        if t3 in OPS3:
            add(t3, t3)
            i += 3
            continue
        t2 = src[i:i + 2]
        if t2 in OPS2:
            add(t2, t2)
            i += 2
            continue
        if c in OPS1:
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth = max(0, depth - 1)
            add(c, c)
            i += 1
            continue
        err('Unknown character "%s".' % c if c.isprintable() else "Unknown character.", line, col)
        i += 1
    if have_tokens:
        toks.append(Token("NL", None, line, i - ls + 1, cur_indent, False))
    toks.append(Token("EOF", None, line, 1, 0, True))
    return toks


class Parser:
    def __init__(self, src, filename="<src>"):
        self.src = src
        self.filename = filename
        self.diags = []
        self.toks = lex(src, self.diags)
        self.p = 0
        self.nest = 0           # bracket nesting: NL tokens are skipped while > 0
        self.loop_depth = 0
        self.func_stack = []
        self.pending_ann = []
        self.stmt_indent = 0
        self.lambda_inline = 0  # >0 while parsing an inline lambda body inside brackets
        self.block_indents = [0]
        self.semicolon_cont = False
        self.lambda_depth = 0

    # ---- token access
    def cur(self):
        t = self.toks[self.p]
        if self.nest > 0 and t.s == "NL":
            p = self.p
            while self.toks[p].s == "NL":
                p += 1
            self.p = p
            t = self.toks[p]
        return t

    def peek(self, k=1):
        """Token k positions after the current one (NL skipped when nested)."""
        self.cur()
        p = self.p
        for _ in range(k):
            p += 1
            if self.nest > 0:
                while self.toks[p].s == "NL":
                    p += 1
            if self.toks[p].s == "EOF":
                break
        return self.toks[p]

    def adv(self):
        t = self.cur()
        if t.s != "EOF":
            self.p += 1
        return t

    def at(self, s):
        return self.cur().s == s

    def accept(self, s):
        if self.cur().s == s:
            return self.adv()
        return None

    def prev_tok(self):
        j = self.p - 1
        if j < 0:
            return self.toks[0]
        if self.nest > 0:
            while j > 0 and self.toks[j].s == "NL":
                j -= 1
        return self.toks[j]

    def error(self, msg, tok=None, code="syntax"):
        # Godot reports parser errors at the previous (last consumed) token unless a node is given.
        t = tok or self.prev_tok()
        raise PErr(msg, t.line, t.col, code)

    def expect(self, s, msg=None):
        t = self.cur()
        if t.s != s:
            self.error(msg or 'Expected "%s" but found %s.' % (s, self.tok_desc(t)))
        return self.adv()

    def tok_desc(self, t):
        if t.s == "NL":
            return "end of line"
        if t.s == "EOF":
            return "end of file"
        if t.s in ("ID",):
            return 'identifier "%s"' % t.v
        if t.s in ("INT", "FLOAT", "STR"):
            return "literal"
        return '"%s"' % t.s

    def soft_error(self, msg, tok=None, code="syntax"):
        t = tok or self.prev_tok()
        self.diags.append(Diag(t.line, t.col, "error", code, msg))

    def is_ident(self, t=None):
        t = t or self.cur()
        return t.s == "ID" or t.s in SOFT_KEYWORDS

    def ident(self, msg):
        t = self.cur()
        if t.s == "ID" or t.s in SOFT_KEYWORDS:
            self.adv()
            return t.v
        self.error(msg)

    # ---- recovery
    def skip_line(self):
        """Skip to after the next NL that ends the current logical line (bracket aware)."""
        depth = 0
        while True:
            t = self.toks[self.p]
            if t.s == "EOF":
                return
            if t.s in ("(", "[", "{"):
                depth += 1
            elif t.s in (")", "]", "}"):
                depth = max(0, depth - 1)
            self.p += 1
            if t.s == "NL" and depth == 0:
                return
            if t.s == "NL" and depth > 0:
                # an unbalanced bracket: stop at a line that starts at a lower or equal indent than the statement
                nt = self.toks[self.p]
                if nt.bol and nt.indent <= self.stmt_indent:
                    return

    def skip_block(self, indent):
        """After an error: skip the following lines that are indented deeper than `indent`."""
        while True:
            t = self.toks[self.p]
            if t.s == "EOF" or not (t.bol and t.indent > indent):
                return
            self.skip_line()

    # ---- types
    def parse_type(self, allow_void=False):
        t = self.cur()
        if t.s == "void":
            if not allow_void:
                self.error('"void" is only allowed for a function return type.')
            self.adv()
            return TypeRef(["void"], [], line=t.line, col=t.col)
        if not self.is_ident(t):
            self.error("Expected type name.")
        names = [self.adv().v]
        args = []
        if self.at("["):
            self.adv()
            self.nest += 1
            first = True
            while True:
                if not (self.is_ident() or self.at("void")):
                    self.nest -= 1
                    self.error('Expected type for collection after "%s".' % ("[" if first else ","))
                a = self.parse_type(False)
                if a.args:
                    self.soft_error("Nested typed collections are not supported.")
                else:
                    args.append(a)
                first = False
                if not self.accept(","):
                    break
            self.nest -= 1
            self.expect("]", 'Expected closing "]" after collection type.')
            return TypeRef(names, args, line=t.line, col=t.col)
        while self.at(".") :
            self.adv()
            if not self.is_ident():
                self.error('Expected inner type name after ".".')
            names.append(self.adv().v)
        return TypeRef(names, args, line=t.line, col=t.col)

    # ---- expressions
    PREC = {
        "ASSIGN": 1, "CAST": 2, "TERN": 3, "OR": 4, "AND": 5, "NOT": 6, "IN": 7, "CMP": 8, "BOR": 9, "BXOR": 10,
        "BAND": 11, "SHIFT": 12, "ADD": 13, "MUL": 14, "SIGN": 15, "BNOT": 16, "POW": 17, "IS": 18, "AWAIT": 19,
        "CALL": 20, "ATTR": 21, "SUB": 22,
    }
    INFIX = {
        "<": 8, "<=": 8, ">": 8, ">=": 8, "==": 8, "!=": 8, "and": 5, "&&": 5, "or": 4, "||": 4, "not": 7, "in": 7,
        "&": 11, "|": 9, "^": 10, "<<": 12, ">>": 12, "+": 13, "-": 13, "*": 14, "/": 14, "%": 14, "**": 17,
        "if": 3, "as": 2, "is": 18, "(": 20, ".": 21, "[": 22, "?": 2,
    }
    for _a in ASSIGN_OPS:
        INFIX[_a] = 1

    def parse_expr(self, prec=1, can_assign=False, stop_eq=False):
        t = self.cur()
        left = self.parse_prefix(t, can_assign)
        if left is None:
            return None
        while True:
            t = self.cur()
            ip = self.INFIX.get(t.s)
            if ip is None or ip < prec:
                break
            if t.bol and self.nest == 0:
                break  # a new line at bracket depth 0 starts a new statement (e.g. after a lambda block)
            if stop_eq and t.s == "=":
                break
            left = self.parse_infix(left, t, can_assign)
            if left is None:
                return None
        return left

    def need_expr(self, what, prec=1, can_assign=False):
        e = self.parse_expr(prec, can_assign)
        if e is None:
            self.error(what)
        return e

    def parse_prefix(self, t, can_assign):
        s = t.s
        L = dict(line=t.line, col=t.col)
        if s == "INT":
            self.adv()
            return Lit(t.v, "int", **L)
        if s == "FLOAT":
            self.adv()
            return Lit(t.v, "float", **L)
        if s == "STR":
            self.adv()
            return Lit(t.v, "string", **L)
        if s == "SN":
            self.adv()
            return Lit(t.v, "sname", **L)
        if s == "NP":
            self.adv()
            return Lit(t.v, "npath", **L)
        if s == "true" or s == "false":
            self.adv()
            return Lit(s == "true", "bool", **L)
        if s == "null":
            self.adv()
            return Lit(None, "null", **L)
        if s == "ID" or s in SOFT_KEYWORDS:
            self.adv()
            return Name(t.v, **L)
        if s == "self":
            self.adv()
            return SelfE(**L)
        if s == "super":
            return self.parse_super()
        if s == "preload":
            self.adv()
            self.expect("(", 'Expected "(" after "preload".')
            self.nest += 1
            e = self.need_expr('Expected resource path after "preload(".')
            self.accept(",")
            self.nest -= 1
            self.expect(")", 'Expected ")" after preload path.')
            return PreloadE(e, **L)
        if s == "await":
            self.adv()
            x = self.parse_expr(self.PREC["AWAIT"], False)
            if x is None:
                self.error('Expected signal or coroutine after "await".')
            if self.func_stack:
                self.func_stack[-1].is_coroutine = True
            return AwaitE(x, **L)
        if s == "func":
            return self.parse_lambda()
        if s == "[":
            return self.parse_array()
        if s == "{":
            return self.parse_dict()
        if s == "(":
            self.adv()
            self.nest += 1
            e = self.parse_expr(1, False)
            if e is None:
                self.nest -= 1
                self.error('Expected expression after "(".')
            self.nest -= 1
            self.expect(")", 'Expected closing ")" after grouping expression.')
            return e
        if s in ("-", "+", "~", "not", "!"):
            self.adv()
            if s == "-" or s == "+":
                p = self.PREC["SIGN"]
            elif s == "~":
                p = self.PREC["BNOT"]
            else:
                p = self.PREC["NOT"]
            x = self.parse_expr(p, False)
            if x is None:
                self.error('Expected expression after "%s" operator.' % s)
            return Un("not" if s == "!" else s, x, **L)
        if s == "$" or s == "%":
            return self.parse_get_node()
        if s == "yield":
            self.adv()
            self.error('"yield" was removed in Godot 4. Use "await" instead.')
        return None

    def parse_super(self):
        t = self.adv()
        L = dict(line=t.line, col=t.col)
        if self.at("("):
            fn = SuperE(None, **L)
        else:
            self.expect(".", 'Expected "." or "(" after "super".')
            name = self.ident('Expected function name after ".".')
            fn = SuperE(name, **L)
            if not self.at("("):
                self.error('Expected "(" after function name.')
        return self.parse_call_args(fn, t)

    def parse_call_args(self, fn, t):
        self.expect("(")
        self.nest += 1
        args = []
        while True:
            if self.at(")"):
                break
            a = self.parse_expr(1, False)
            if a is None:
                self.nest -= 1
                self.error("Expected expression as the function argument.")
            args.append(a)
            if not self.accept(","):
                break
        self.nest -= 1
        self.expect(")", 'Expected closing ")" after call arguments.')
        return Call(fn, args, line=fn.line if not isinstance(fn, SuperE) else t.line,
                    col=fn.col if not isinstance(fn, SuperE) else t.col)

    def parse_array(self):
        t = self.adv()
        self.nest += 1
        items = []
        while not self.at("]"):
            e = self.parse_expr(1, False)
            if e is None:
                self.nest -= 1
                self.error("Expected expression as array element.")
            items.append(e)
            if not self.accept(","):
                break
        self.nest -= 1
        self.expect("]", 'Expected closing "]" after array elements.')
        return ArrayE(items, line=t.line, col=t.col)

    def parse_dict(self):
        t = self.adv()
        self.nest += 1
        items = []
        lua = None
        while not self.at("}"):
            kt = self.cur()
            k = self.parse_expr(1, False, stop_eq=True)
            if k is None:
                self.nest -= 1
                self.error("Expected expression as dictionary key.")
            if self.accept(":"):
                if lua is True:
                    self.soft_error("Mixing Lua-style and Python-style dictionary syntax is not allowed.")
                lua = False
            elif self.accept("="):
                if lua is False:
                    self.soft_error("Mixing Lua-style and Python-style dictionary syntax is not allowed.")
                lua = True
                if not isinstance(k, Name):
                    self.soft_error("Expected identifier as Lua-style dictionary key.", kt)
                else:
                    k = Lit(k.name, "string", line=k.line, col=k.col)
            else:
                self.nest -= 1
                self.error('Expected ":" or "=" after dictionary key.')
            v = self.parse_expr(1, False)
            if v is None:
                self.nest -= 1
                self.error("Expected expression as dictionary value.")
            items.append((k, v))
            if not self.accept(","):
                break
        self.nest -= 1
        self.expect("}", 'Expected closing "}" after dictionary elements.')
        return DictE(items, bool(lua), line=t.line, col=t.col)

    def parse_get_node(self):
        t = self.adv()
        L = dict(line=t.line, col=t.col)
        dollar = t.s == "$"
        path = ""
        if dollar:
            if self.accept("/"):
                path += "/"
        else:
            path += "%"
        state = "start"
        first = True
        while True:
            c = self.cur()
            if not first:
                pass
            first = False
            if c.s == "STR":
                self.adv()
                path += c.v
                state = "name"
            elif c.s == "ID" or c.s in KEYWORDS or c.s in SOFT_KEYWORDS:
                self.adv()
                path += c.v if c.s == "ID" else c.s
                state = "name"
            elif c.s in ("/", "%"):
                pass
            else:
                self.error('Expected node path as string or identifier after "%s".' % ("$" if dollar else "%"))
            n = self.cur()
            if n.s == "/" and n.line == c.line or (n.s == "/" and not n.bol):
                self.adv()
                path += "/"
                if self.cur().s == "%":
                    self.adv()
                    path += "%"
                continue
            if n.s == "%" and state == "slash":
                self.adv()
                path += "%"
                continue
            break
        return GetNodeE(path, dollar, **L)

    def parse_lambda(self):
        t = self.adv()
        name = None
        if self.is_ident():
            name = self.adv().v
        fn = Func(name, [], None, None, [], False, True, [], line=t.line, col=t.col)
        self.expect("(", 'Expected opening "(" after "func".')
        nest0 = self.nest
        self.nest += 1
        self.parse_params(fn)
        self.nest = nest0 + 1
        self.expect(")", 'Expected closing ")" after lambda parameters.')
        self.nest = nest0
        if self.accept("->"):
            fn.ret = self.parse_type(True)
        self.func_stack.append(fn)
        saved_loop = self.loop_depth
        self.loop_depth = 0
        nest_in = self.nest
        was_nested = nest_in > 0
        colon = self.cur()
        if colon.s != ":":
            self.func_stack.pop()
            self.loop_depth = saved_loop
            self.error('Expected ":" after lambda declaration.')
        self.adv()
        # body: inline or block
        self.nest = 0
        saved_inline = self.lambda_inline
        if was_nested:
            self.lambda_inline += 1
        self.lambda_depth += 1
        try:
            fn.body = self.parse_suite_after_colon(self.stmt_indent, "lambda declaration", in_lambda_nested=was_nested)
        finally:
            self.lambda_depth -= 1
            self.nest = nest_in
            self.lambda_inline = saved_inline
            self.func_stack.pop()
            self.loop_depth = saved_loop
        return LambdaE(fn, line=t.line, col=t.col)

    def parse_infix(self, left, t, can_assign):
        s = t.s
        L = dict(line=t.line, col=t.col)
        P = self.PREC
        if s == "(":
            if isinstance(left, (Name,)) or isinstance(left, Attr):
                return self.parse_call_args(left, t)
            self.error('Cannot call on an expression. Use ".call()" if it\'s a Callable.')
        if s == ".":
            self.adv()
            nt = self.cur()
            if nt.s == "ID" or nt.s in SOFT_KEYWORDS:
                self.adv()
                return Attr(left, nt.v, line=nt.line, col=nt.col)
            if nt.s in KEYWORDS and nt.s not in ("in", "is", "as", "and", "or", "not", "if", "elif", "else", "func", "var", "const"):
                # Godot: only identifiers (and a few keywords already in the engine API) are allowed here
                self.error('Expected identifier after "." for attribute access.')
            self.error('Expected identifier after "." for attribute access.')
        if s == "[":
            self.adv()
            self.nest += 1
            idx = self.parse_expr(1, False)
            if idx is None:
                self.nest -= 1
                self.error("Expected expression as subscript index.")
            self.nest -= 1
            self.expect("]", 'Expected "]" after subscript index.')
            return Index(left, idx, **L)
        if s in ASSIGN_OPS:
            if not can_assign:
                self.error("Assignment is not allowed inside an expression.")
            if not isinstance(left, (Name, Attr, Index)):
                self.error("Only identifier, attribute access, and subscription access can be used as assignment target.")
            self.adv()
            v = self.parse_expr(1, False)
            if v is None:
                self.error('Expected an expression after "%s".' % s)
            return Assign(left, s, v, line=left.line, col=left.col)
        if s == "if":
            self.adv()
            cond = self.parse_expr(P["TERN"], False)
            if cond is None:
                self.error('Expected expression as ternary condition after "if".')
            self.expect("else", 'Expected "else" after ternary operator condition.')
            b = self.parse_expr(P["TERN"], False)
            if b is None:
                self.error('Expected expression after "else".')
            return Tern(left, cond, b, line=left.line, col=left.col)
        if s == "as":
            self.adv()
            ty = self.parse_type()
            return Cast(left, ty, line=left.line, col=left.col)
        if s == "is":
            self.adv()
            neg = bool(self.accept("not"))
            ty = self.parse_type()
            r = IsE(left, ty, line=left.line, col=left.col)
            if neg:
                return Un("not", r, line=left.line, col=left.col)
            return r
        if s == "not":
            # "x not in y"
            self.adv()
            self.expect("in", 'Expected "in" after "not" in content-test operator.')
            r = self.parse_expr(P["IN"] + 1, False)
            if r is None:
                self.error('Expected expression after "in" operator.')
            return Un("not", Bin("in", left, r, line=left.line, col=left.col), line=left.line, col=left.col)
        if s == "?":
            self.error('Unexpected "?" in source. If you want a ternary operator, use "truthy_value if true_condition else falsy_value".')
        # binary operators
        self.adv()
        pr = self.INFIX[s] + 1
        r = self.parse_expr(pr, False)
        if r is None:
            self.error('Expected expression after "%s" operator.' % s)
        op = {"&&": "and", "||": "or"}.get(s, s)
        return Bin(op, left, r, line=left.line, col=left.col)

    # ---- parameters
    def parse_params(self, fn):
        seen_default = False
        names = set()
        while not self.at(")"):
            rest = bool(self.accept("..."))
            nt = self.cur()
            name = self.ident("Expected parameter name.")
            ptype = None
            default = None
            infer = False
            if self.accept(":"):
                if self.at("="):
                    infer = True
                else:
                    ptype = self.parse_type()
            if self.accept("="):
                default = self.parse_expr(1, False)
                if default is None:
                    self.error('Expected default value after "=".')
                if rest:
                    self.soft_error("The rest parameter cannot have a default value.", nt)
                seen_default = True
            elif seen_default and not rest:
                self.soft_error("Cannot have mandatory parameters after optional parameters.", nt)
            if infer and default is None:
                self.soft_error('Cannot infer the type of "%s" parameter because the default value is missing.' % name, nt)
            if name in names:
                self.soft_error('Parameter with name "%s" was already declared for this %s.' % (name, "lambda" if fn.is_lambda else "function"), nt)
            names.add(name)
            prm = Param(name, ptype, default, infer, line=nt.line, col=nt.col)
            if rest:
                fn.rest = prm
            else:
                if fn.rest is not None:
                    self.soft_error("Cannot have parameters after the rest parameter.", nt)
                fn.params.append(prm)
            if not self.accept(","):
                break

    # ---- statements / blocks
    def end_statement(self, what):
        t = self.toks[self.p] if self.nest == 0 else self.cur()
        if self.p > 0 and self.toks[self.p - 1].s == "NL" and (t.bol or t.s == "EOF"):
            return  # the line already ended (a lambda block or inline body consumed the NL)
        if t.s == ";":
            self.adv()
            t = self.toks[self.p]
            if t.s == "NL":
                self.p += 1
            elif t.s != "EOF":
                self.semicolon_cont = True
            return
        if t.s == "NL":
            self.p += 1
            return
        if t.s == "EOF":
            return
        if self.lambda_inline and t.s in (",", ")", "]", "}"):
            return
        self.error('Expected end of statement after %s, found %s instead.' % (what, self.tok_desc(t)))

    def parse_suite_after_colon(self, parent_indent, what, in_lambda_nested=False):
        """Parse the body after ':' : inline statements or an indented block. Returns list of statements."""
        t = self.toks[self.p]
        stmts = []
        if t.s != "NL" and t.s != "EOF":
            # inline body: one or more simple statements separated by ';'
            while True:
                st = self.parse_simple_statement()
                if st is not None:
                    stmts.append(st)
                tt = self.toks[self.p]
                if tt.s == ";":
                    self.p += 1
                    tt = self.toks[self.p]
                    if tt.s == "NL":
                        self.p += 1
                        break
                    if tt.s == "EOF":
                        break
                    if self.lambda_inline and tt.s in (",", ")", "]", "}"):
                        break
                    continue
                if tt.s == "NL":
                    self.p += 1
                    break
                break_ok = tt.s == "EOF" or (self.lambda_inline and tt.s in (",", ")", "]", "}"))
                if not break_ok:
                    self.error("Expected end of statement after %s, found %s instead." % (what, self.tok_desc(tt)))
                break
            return stmts
        # block on the following lines
        if t.s == "NL":
            self.p += 1
        t = self.toks[self.p]
        if t.s == "EOF" or not (t.bol and t.indent > parent_indent):
            self.error("Expected indented block after %s." % what, None, "indent")
        block_indent = t.indent
        self.block_indents.append(block_indent)
        try:
            return self.parse_block(block_indent)
        finally:
            self.block_indents.pop()

    def parse_block(self, block_indent):
        stmts = []
        while True:
            t = self.toks[self.p]
            if t.s == "EOF":
                break
            if self.semicolon_cont:
                self.semicolon_cont = False
                try:
                    st = self.parse_statement(block_indent)
                except PErr as e:
                    self.diags.append(Diag(e.line, e.col, "error", e.code, e.msg))
                    self.skip_line()
                    self.skip_block(block_indent)
                    continue
                if st is not None:
                    stmts.append(st)
                continue
            if not t.bol:
                # a token that is not at the beginning of a line (e.g. after a lambda block): end of block
                break
            if self.lambda_depth and t.s in (")", "]", "}", ","):
                break  # the closing bracket of a call that holds a multi-line lambda
            if t.indent < block_indent:
                if t.indent not in self.block_indents and (self.lambda_inline == 0):
                    self.soft_error("Unindent doesn't match the previous indentation level.", t, "indent")
                    # lenient: treat as belonging to the nearest outer block, skip the line
                    self.skip_line()
                    continue
                break
            if t.indent > block_indent:
                self.soft_error("Unexpected indentation.", t, "indent")
                self.skip_line()
                self.skip_block(block_indent)
                continue
            self.stmt_indent = t.indent
            try:
                st = self.parse_statement(block_indent)
            except PErr as e:
                self.diags.append(Diag(e.line, e.col, "error", e.code, e.msg))
                self.skip_line()
                self.skip_block(block_indent)
                continue
            if st is not None:
                stmts.append(st)
        return stmts

    def parse_annotation(self):
        t = self.adv()
        args = []
        if self.at("(") and not self.cur().bol:
            self.adv()
            self.nest += 1
            while not self.at(")"):
                a = self.parse_expr(1, False)
                if a is None:
                    self.nest -= 1
                    self.error("Expected expression as annotation argument.")
                args.append(a)
                if not self.accept(","):
                    break
            self.nest -= 1
            self.expect(")", 'Expected ")" after annotation arguments.')
        return Annot(t.v, args, line=t.line, col=t.col)

    def parse_statement(self, block_indent):
        t = self.toks[self.p]
        s = t.s
        ann = []
        while s == "ANNOT":
            ann.append(self.parse_annotation())
            nt = self.toks[self.p]
            if nt.s == "NL":
                self.p += 1
                nt = self.toks[self.p]
                if nt.s == "EOF" or not nt.bol:
                    return None
            t = nt
            s = t.s
        st = self._parse_statement_inner(t, s, block_indent)
        if st is not None and ann:
            st.ann = ann
        return st

    def _parse_statement_inner(self, t, s, block_indent):
        L = dict(line=t.line, col=t.col)
        if s == "if":
            return self.parse_if(block_indent)
        if s == "while":
            self.adv()
            cond = self.need_expr('Expected conditional expression after "while".')
            self.expect(":", 'Expected ":" after "while" condition.')
            self.loop_depth += 1
            try:
                body = self.parse_suite_after_colon(block_indent, '"while" condition')
            finally:
                self.loop_depth -= 1
            return While(cond, body, **L)
        if s == "for":
            self.adv()
            if not self.is_ident():
                self.error('Expected loop variable name after "for".')
            vt = self.adv()
            vtype = None
            if self.accept(":"):
                vtype = self.parse_type()
            self.expect("in", 'Expected "in" after "for" variable name.')
            it = self.need_expr('Expected iterable after "in".')
            self.expect(":", 'Expected ":" after "for" condition.')
            self.loop_depth += 1
            try:
                body = self.parse_suite_after_colon(block_indent, '"for" condition')
            finally:
                self.loop_depth -= 1
            return For(vt.v, vtype, it, body, line=vt.line, col=vt.col)
        if s == "match":
            return self.parse_match(block_indent)
        if s in ("var", "const"):
            return self.parse_local_var(s == "const")
        # simple statements
        st = self.parse_simple_statement()
        self.end_statement("statement")
        return st

    def parse_simple_statement(self):
        t = self.cur()
        s = t.s
        L = dict(line=t.line, col=t.col)
        if s == "pass":
            self.adv()
            return Pass(**L)
        if s == "break":
            self.adv()
            if self.loop_depth == 0:
                self.soft_error('Cannot use "break" outside of a loop.', t, "loop-control")
            return Break(**L)
        if s == "continue":
            self.adv()
            if self.loop_depth == 0:
                self.soft_error('Cannot use "continue" outside of a loop.', t, "loop-control")
            return Continue(**L)
        if s == "breakpoint":
            self.adv()
            return Breakpoint(**L)
        if s == "return":
            self.adv()
            x = None
            nt = self.toks[self.p] if self.nest == 0 else self.cur()
            if nt.s not in ("NL", ";", "EOF") and not (self.lambda_inline and nt.s in (",", ")", "]", "}")):
                x = self.parse_expr(1, False)
                if x is None:
                    self.error("Expected expression after return.")
            return Return(x, **L)
        if s == "assert":
            self.adv()
            self.expect("(", 'Expected "(" after "assert".')
            self.nest += 1
            cond = self.parse_expr(1, False)
            if cond is None:
                self.nest -= 1
                self.error("Expected expression to assert.")
            msg = None
            if self.accept(","):
                if not self.at(")"):
                    msg = self.parse_expr(1, False)
                    self.accept(",")
            self.nest -= 1
            self.expect(")", 'Expected ")" after assert expression.')
            return Assert(cond, msg, **L)
        if s in ("var", "const"):
            return self.parse_local_var(s == "const", end=False)
        e = self.parse_expr(1, True)
        if e is None:
            bad = self.adv()
            self.error('Expected statement, found "%s" instead.' % (bad.s if bad.s not in ("ID", "NL") else (bad.v if bad.s == "ID" else "Newline")), bad)
        if isinstance(e, LambdaE):
            self.soft_error("Standalone lambdas cannot be accessed. Consider assigning it to a variable.", t)
        return ExprS(e, **L)

    def parse_local_var(self, is_const, end=True):
        kw = self.adv()
        nt = self.cur()
        name = self.ident('Expected %s name after "%s".' % ("constant" if is_const else "variable", kw.s))
        vtype = None
        infer = False
        init = None
        if self.accept(":"):
            if self.at("="):
                infer = True
            else:
                vtype = self.parse_type()
        if self.accept("="):
            init = self.parse_expr(1, False)
            if init is None:
                self.error('Expected expression for %s value after "=".' % ("constant" if is_const else "variable initial"))
        elif is_const:
            self.error('Expected initializer after constant name.' if False else 'Expected initializer for constant "%s".' % name) if False else None
        if infer and init is None:
            self.soft_error("Cannot infer the type of variable \"%s\" because the value is missing." % name, nt)
        v = VarS(name, vtype, init, infer, is_const, line=nt.line, col=nt.col)
        if end:
            self.end_statement("variable declaration")
        return v

    def parse_if(self, block_indent, is_elif=False):
        t = self.adv()
        cond = self.need_expr('Expected conditional expression after "%s".' % t.s)
        self.expect(":", 'Expected ":" after "%s" condition.' % t.s)
        body = self.parse_suite_after_colon(block_indent, '"%s" condition' % t.s)
        node = If(cond, body, [], line=t.line, col=t.col)
        node.is_elif = is_elif
        nt = self.toks[self.p]
        if nt.bol and nt.indent == block_indent and nt.s == "elif":
            node.orelse = [self.parse_if(block_indent, True)]
        elif nt.bol and nt.indent == block_indent and nt.s == "else":
            self.adv()
            self.expect(":", 'Expected ":" after "else".')
            node.orelse = self.parse_suite_after_colon(block_indent, '"else"')
        elif nt.s in ("elif", "else") and not nt.bol and self.lambda_inline == 0:
            pass
        return node

    # ---- match
    def parse_match(self, block_indent):
        t = self.adv()
        subj = self.need_expr('Expected expression to match after "match".')
        self.expect(":", 'Expected ":" after "match" expression.')
        nt = self.toks[self.p]
        if nt.s == "NL":
            self.p += 1
            nt = self.toks[self.p]
        if nt.s == "EOF" or not (nt.bol and nt.indent > block_indent):
            self.error('Expected indented block after "match" expression.', None, "indent")
        bi = nt.indent
        self.block_indents.append(bi)
        branches = []
        try:
            while True:
                nt = self.toks[self.p]
                if nt.s == "EOF" or not nt.bol or nt.indent < bi:
                    break
                if nt.indent > bi:
                    self.soft_error("Unexpected indentation.", nt, "indent")
                    self.skip_line()
                    self.skip_block(bi)
                    continue
                self.stmt_indent = bi
                try:
                    pats = [self.parse_pattern()]
                    while self.accept(","):
                        if self.at(":"):
                            break
                        pats.append(self.parse_pattern())
                    guard = None
                    if self.accept("when"):
                        guard = self.need_expr('Expected expression as match guard after "when".')
                    self.expect(":", 'Expected ":" after match pattern.')
                    body = self.parse_suite_after_colon(bi, "match pattern")
                    branches.append(Branch(pats, guard, body, line=nt.line, col=nt.col))
                except PErr as e:
                    self.diags.append(Diag(e.line, e.col, "error", e.code, e.msg))
                    self.skip_line()
                    self.skip_block(bi)
        finally:
            self.block_indents.pop()
        if not branches:
            self.soft_error('Expected at least one match pattern.', t)
        return Match(subj, branches, line=t.line, col=t.col)

    def parse_pattern(self):
        t = self.cur()
        L = dict(line=t.line, col=t.col)
        if t.s == "var":
            self.adv()
            name = self.ident('Expected identifier for pattern variable name after "var".')
            return PBind(name, **L)
        if t.s == "ID" and t.v == "_":
            self.adv()
            return PWild(**L)
        if t.s == "..":
            self.adv()
            return PRest(**L)
        if t.s == "[":
            self.adv()
            self.nest += 1
            items = []
            while not self.at("]"):
                items.append(self.parse_pattern())
                if not self.accept(","):
                    break
            self.nest -= 1
            self.expect("]", 'Expected "]" to close the array pattern.')
            return PArr(items, **L)
        if t.s == "{":
            self.adv()
            self.nest += 1
            items = []
            while not self.at("}"):
                if self.at(".."):
                    self.adv()
                    items.append((None, None))
                else:
                    k = self.parse_expr(1, False)
                    if k is None:
                        self.nest -= 1
                        self.error("Expected pattern key.")
                    pat = None
                    if self.accept(":"):
                        pat = self.parse_pattern()
                    items.append((k, pat))
                if not self.accept(","):
                    break
            self.nest -= 1
            self.expect("}", 'Expected "}" to close the dictionary pattern.')
            return PDict(items, **L)
        e = self.parse_expr(1, False)
        if e is None:
            self.error("Expected pattern.")
        return PLit(e, **L)

    # ---- members
    def parse_class_body(self, cls, body_indent, top=False):
        """Parse class members at `body_indent` until dedent. cls.members is filled."""
        members = cls.members
        ann = []
        self.block_indents.append(body_indent)
        try:
            while True:
                t = self.toks[self.p]
                if t.s == "EOF":
                    break
                if not t.bol:
                    self.soft_error("Unexpected %s in class body." % self.tok_desc(t), t)
                    self.skip_line()
                    continue
                if t.indent < body_indent:
                    if t.indent not in self.block_indents:
                        self.soft_error("Unindent doesn't match the previous indentation level.", t, "indent")
                        self.skip_line()
                        continue
                    break
                if t.indent > body_indent:
                    self.soft_error("Unexpected indentation.", t, "indent")
                    self.skip_line()
                    self.skip_block(body_indent)
                    continue
                self.stmt_indent = t.indent
                try:
                    m = self.parse_member(cls, body_indent, ann, top)
                except PErr as e:
                    self.diags.append(Diag(e.line, e.col, "error", e.code, e.msg))
                    self.skip_line()
                    self.skip_block(body_indent)
                    ann = []
                    continue
                if m is None:
                    continue
                if m == "ann":
                    continue
                members.append(m)
                ann = []
        finally:
            self.block_indents.pop()
        # trailing annotations without a declaration
        return members

    STANDALONE_ANN = {"tool", "icon", "static_unload", "export_category", "export_group", "export_subgroup",
                      "warning_ignore_start", "warning_ignore_restore"}

    def parse_member(self, cls, indent, ann, top):
        t = self.toks[self.p]
        s = t.s
        while s == "ANNOT":
            a = self.parse_annotation()
            nt = self.toks[self.p]
            if nt.s == "NL":
                self.p += 1
                if a.name in self.STANDALONE_ANN:
                    cls.ann.append(a)
                    return "ann"
                self.pending_ann.append(a)
                nt = self.toks[self.p]
                if nt.s == "EOF" or not nt.bol or nt.indent != indent:
                    return "ann"
            elif nt.s == "EOF":
                self.pending_ann.append(a)
                return "ann"
            else:
                self.pending_ann.append(a)
            t = self.toks[self.p]
            s = t.s
        ann = self.pending_ann
        self.pending_ann = []
        is_static = False
        if s == "pass":
            self.adv()
            self.end_statement('"pass"')
            return "ann"
        if s == "static":
            self.adv()
            is_static = True
            s = self.cur().s
            if s not in ("func", "var"):
                self.error('Expected "func" or "var" after "static".')
        if s == "var":
            v = self.parse_member_var(is_static, indent)
            v.ann = ann
            return v
        if s == "const":
            v = self.parse_member_const()
            v.ann = ann
            return v
        if s == "func":
            f = self.parse_function(is_static, indent)
            f.ann = ann
            return f
        if s == "signal":
            sg = self.parse_signal()
            sg.ann = ann
            return sg
        if s == "enum":
            e = self.parse_enum()
            e.ann = ann
            return e
        if s == "class":
            c = self.parse_inner_class(indent)
            c.ann = ann
            return c
        if s == "class_name":
            self.adv()
            nt = self.cur()
            name = self.ident('Expected identifier for the global class name after "class_name".')
            if not top:
                self.soft_error('"class_name" can only be used at the top level of a script.', t)
            if cls.class_name is not None:
                self.soft_error('"class_name" can only be used once.', t)
            cls.class_name = name
            cls.name = name
            cls.ann = list(cls.ann) + ann
            if self.at("extends"):
                self.parse_extends(cls)
            else:
                if self.accept(","):
                    self.error('The icon path syntax of "class_name" was removed; use "@icon" instead.')
                self.end_statement('"class_name"')
            return "ann"
        if s == "extends":
            self.parse_extends(cls)
            cls.ann = list(cls.ann) + ann
            return "ann"
        bad = self.adv()
        names = {
            "export": 'The "export" keyword was removed in Godot 4. Use an export annotation ("@export", "@export_range", etc.) instead.',
            "tool": 'The "tool" keyword was removed in Godot 4. Use the "@tool" annotation instead.',
            "onready": 'The "onready" keyword was removed in Godot 4. Use the "@onready" annotation instead.',
            "remote": 'The "remote" keyword was removed in Godot 4. Use the "@rpc" annotation with "any_peer" instead.',
            "remotesync": 'The "remotesync" keyword was removed in Godot 4. Use the "@rpc" annotation with "any_peer" and "call_local" instead.',
            "puppet": 'The "puppet" keyword was removed in Godot 4. Use the "@rpc" annotation with "authority" instead.',
            "puppetsync": 'The "puppetsync" keyword was removed in Godot 4. Use the "@rpc" annotation with "authority" and "call_local" instead.',
            "master": 'The "master" keyword was removed in Godot 4. Use the "@rpc" annotation with "any_peer" and perform a check inside the function instead.',
            "mastersync": 'The "mastersync" keyword was removed in Godot 4. Use the "@rpc" annotation with "any_peer" and "call_local", and perform a check inside the function instead.',
        }
        if bad.s == "ID" and bad.v in names:
            self.error(names[bad.v], bad)
        if bad.s == "STR":
            return "ann"  # a standalone string (doc comment style) is allowed in the class body
        self.error("Unexpected %s in class body." % (('identifier "%s"' % bad.v) if bad.s == "ID" else '"%s"' % bad.s), bad)

    def parse_extends(self, cls):
        t = self.adv()
        if cls.ext is not None:
            self.soft_error('"extends" can only be used once.', t)
        path = None
        names = []
        nt = self.cur()
        if nt.s == "STR":
            self.adv()
            path = nt.v
        elif self.is_ident(nt):
            names.append(self.adv().v)
        else:
            self.error('Expected superclass name after "extends".')
        while self.at(".") and self.is_ident(self.peek()):
            self.adv()
            names.append(self.adv().v)
        if self.at(".") :
            self.error('Expected superclass name after ".".')
        cls.ext = Ext(path, names, line=t.line, col=t.col)
        self.end_statement('"extends"')

    def parse_inner_class(self, indent):
        t = self.adv()
        nt = self.cur()
        name = self.ident('Expected identifier for the class name after "class".')
        cls = Cls(name, None, [], True, [], line=t.line, col=t.col)
        cls.header_indent = indent
        if self.at("extends"):
            et = self.adv()
            path = None
            names = []
            x = self.cur()
            if x.s == "STR":
                self.adv()
                path = x.v
            elif self.is_ident(x):
                names.append(self.adv().v)
            else:
                self.error('Expected superclass name after "extends".')
            while self.at(".") and self.is_ident(self.peek()):
                self.adv()
                names.append(self.adv().v)
            cls.ext = Ext(path, names, line=et.line, col=et.col)
        self.expect(":", 'Expected ":" after class declaration.')
        nl = self.toks[self.p]
        if nl.s == "NL":
            self.p += 1
        bt = self.toks[self.p]
        if bt.s == "EOF" or not (bt.bol and bt.indent > indent):
            self.error('Expected indented block after class declaration.', None, "indent")
        saved_pending = self.pending_ann
        self.pending_ann = []
        saved_func = self.func_stack
        self.func_stack = []
        self.parse_class_body(cls, bt.indent)
        self.func_stack = saved_func
        self.pending_ann = saved_pending
        cls.end_line = self.toks[self.p - 1].line
        return cls

    def parse_member_var(self, is_static, indent):
        kw = self.adv()
        nt = self.cur()
        name = self.ident('Expected variable name after "var".')
        vtype = None
        infer = False
        init = None
        v = Var(name, None, None, False, False, is_static, [], line=nt.line, col=nt.col)
        has_prop = False
        if self.accept(":"):
            if self.toks[self.p].s == "NL":
                # property block follows on the next lines
                has_prop = "block"
            elif self.at("="):
                infer = True
            else:
                if self.cur().s == "ID" and self.cur().v in ("get", "set") and self.peek().s in ("(", ":", "=", ",") and self.peek().s != ":" or (
                        self.cur().s == "ID" and self.cur().v in ("get", "set") and self.peek().s == ":"):
                    has_prop = "inline"
                else:
                    vtype = self.parse_type()
        if has_prop is False and self.accept("="):
            init = self.parse_expr(1, False)
            if init is None:
                self.error('Expected expression for variable initial value after "=".')
        if has_prop is False and self.at(":"):
            self.adv()
            has_prop = "block" if self.toks[self.p].s == "NL" else "inline"
        v.type = vtype
        v.infer = infer
        v.init = init
        if infer and init is None and not has_prop:
            self.soft_error('Cannot infer the type of variable "%s" because the value is missing.' % name, nt)
        if has_prop:
            self.parse_property(v, indent, has_prop == "block")
        else:
            self.end_statement("variable declaration")
        return v

    def parse_property(self, v, indent, block):
        pind = indent
        if block:
            self.p += 1  # NL
            bt = self.toks[self.p]
            if not (bt.bol and bt.indent > indent):
                self.error('Expected indented block for property after ":".', None, "indent")
            pind = bt.indent
            self.block_indents.append(pind)
        try:
            used = set()
            after_comma = False
            first = True
            while True:
                t = self.toks[self.p]
                if not after_comma:
                    if block:
                        if t.s == "EOF" or not t.bol or t.indent < pind:
                            break
                        if t.indent > pind:
                            self.soft_error("Unexpected indentation.", t, "indent")
                            self.skip_line()
                            continue
                    elif not first:
                        break
                first = False
                after_comma = False
                if not (t.s == "ID" and t.v in ("get", "set")):
                    self.error('Expected "get" or "set" for property declaration.')
                self.adv()
                which = t.v
                if which in used:
                    self.soft_error("Properties can only have one %s." % ("setter" if which == "set" else "getter"), t)
                used.add(which)
                if self.at("="):
                    self.adv()
                    nm = self.ident('Expected %s function name after "=".' % ("setter" if which == "set" else "getter"))
                    if which == "set":
                        v.setter_name = nm
                    else:
                        v.getter_name = nm
                    if self.accept(","):
                        if self.toks[self.p].s == "NL":
                            if not block:
                                self.soft_error('Inline setter/getter setting cannot span across multiple lines (use "\\" if needed).')
                            self.p += 1
                        after_comma = True
                        continue
                    self.end_statement("property declaration")
                    if not block:
                        break
                    continue
                # accessor with code
                fn = Func("@%s_%s" % (v.name, "setter" if which == "set" else "getter"), [], None, None, [], v.is_static,
                          False, [], line=t.line, col=t.col)
                if which == "set":
                    self.expect("(", 'Expected "(" after "set".')
                    pt = self.cur()
                    pname = self.ident('Expected parameter name after "(".')
                    ptype = None
                    if self.accept(":"):
                        ptype = self.parse_type()
                    fn.params.append(Param(pname, ptype, None, False, line=pt.line, col=pt.col))
                    v.setter_param = pname
                    self.expect(")", 'Expected ")" after parameter name.')
                    self.expect(":", 'Expected ":" after ")".')
                else:
                    if self.accept("("):
                        self.expect(")", 'Expected ")" after "get(".')
                    if self.at("->"):
                        self.adv()
                        fn.ret = self.parse_type(True)
                    self.expect(":", 'Expected ":" or "(" after "get".')
                self.func_stack.append(fn)
                saved_loop = self.loop_depth
                self.loop_depth = 0
                try:
                    fn.body = self.parse_suite_after_colon(pind if block else indent,
                                                           "%s declaration" % ("setter" if which == "set" else "getter"))
                finally:
                    self.func_stack.pop()
                    self.loop_depth = saved_loop
                if which == "set":
                    v.setter = fn
                else:
                    v.getter = fn
                if not block:
                    break
        finally:
            if block:
                self.block_indents.pop()

    def parse_member_const(self):
        kw = self.adv()
        nt = self.cur()
        name = self.ident('Expected constant name after "const".')
        vtype = None
        infer = False
        if self.accept(":"):
            if self.at("="):
                infer = True
            else:
                vtype = self.parse_type()
        init = None
        if self.accept("="):
            init = self.parse_expr(1, False)
            if init is None:
                self.error('Expected initializer expression for constant.')
        else:
            self.error('Expected initializer after constant name "%s".' % name) if False else self.soft_error('Constant "%s" must have an initializer.' % name, nt)
        v = Var(name, vtype, init, infer, True, False, [], line=nt.line, col=nt.col)
        self.end_statement("constant declaration")
        return v

    def parse_signal(self):
        t = self.adv()
        nt = self.cur()
        name = self.ident('Expected signal name after "signal".')
        sg = Sig(name, [], [], line=nt.line, col=nt.col)
        if self.at("("):
            self.adv()
            self.nest += 1
            fake = Func(name, sg.params, None, None, [], False, False, [], line=t.line, col=t.col)
            self.parse_params(fake)
            for pr in sg.params:
                if pr.default is not None:
                    self.soft_error("Signal parameters cannot have a default value.", self.cur() if False else None)
                    break
            self.nest -= 1
            self.expect(")", 'Expected closing ")" after signal parameters.')
        self.end_statement("signal declaration")
        return sg

    def parse_enum(self):
        t = self.adv()
        name = None
        if self.is_ident():
            name = self.adv().v
        self.expect("{", 'Expected "{" in enum declaration.')
        self.nest += 1
        items = []
        while not self.at("}"):
            nt = self.cur()
            iname = self.ident("Expected identifier for enum key.")
            val = None
            if self.accept("="):
                val = self.parse_expr(1, False)
                if val is None:
                    self.nest -= 1
                    self.error("Expected expression value after \"=\".")
            items.append(EnumItem(iname, val, line=nt.line, col=nt.col))
            if not self.accept(","):
                break
        self.nest -= 1
        self.expect("}", 'Expected closing "}" for enum.')
        self.end_statement("enum declaration")
        return Enum(name, items, [], line=t.line, col=t.col)

    def parse_function(self, is_static, indent):
        t = self.adv()  # func
        nt = self.cur()
        name = self.ident('Expected function name after "func".')
        fn = Func(name, [], None, None, [], is_static, False, [], line=nt.line, col=nt.col)
        self.expect("(", 'Expected opening "(" after function name.')
        self.nest += 1
        self.parse_params(fn)
        self.nest -= 1
        self.expect(")", 'Expected closing ")" after function parameters.')
        if self.accept("->"):
            fn.ret = self.parse_type(True)
        self.func_stack.append(fn)
        saved_loop = self.loop_depth
        self.loop_depth = 0
        try:
            if not self.at(":"):
                # abstract function without a body is only valid with @abstract; the analyzer checks that
                self.end_statement("function declaration")
                fn.abstract = True
                fn.body = None
            else:
                self.adv()
                fn.body = self.parse_suite_after_colon(indent, "function declaration")
        finally:
            self.func_stack.pop()
            self.loop_depth = saved_loop
        return fn


def parse(src, filename="<src>"):
    """Parse a script. Returns (Cls, diags)."""
    p = Parser(src, filename)
    cls = Cls(None, None, [], False, [], line=1, col=1)
    cls.end_line = src.count("\n") + 1
    p.parse_class_body(cls, 0, top=True)
    t = p.toks[p.p]
    while t.s != "EOF":
        # leftovers after a stray dedent at the top level
        p.soft_error("Unexpected %s." % p.tok_desc(t), t)
        p.skip_line()
        p.parse_class_body(cls, 0, top=True)
        t = p.toks[p.p]
    for a in p.pending_ann:
        p.diags.append(Diag(a.line, a.col, "error", "annotation-misuse", 'Annotation "@%s" is not followed by a declaration.' % a.name))
    p.diags.sort(key=lambda d: (d.line, d.col))
    return cls, p.diags


if __name__ == "__main__":
    import sys
    import time
    bad = 0
    t0 = time.time()
    n = 0
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        tree, diags = parse(text, path)
        n += 1
        for d in diags:
            print("%s:%d:%d: %s: %s" % (path, d.line, d.col, d.code, d.msg))
            bad += 1
    print("%d files, %d diagnostics, %.2fs" % (n, bad, time.time() - t0))
