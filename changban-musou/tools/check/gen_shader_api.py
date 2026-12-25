#!/usr/bin/env python3
"""Extract the shader language tables of Godot 4.8-stable into data/shader_api.json.

Input (plain text, read only, never executed): tools/check/data/src_ref/
    servers__rendering__shader_types.cpp      built-in variables, render modes, stage functions per shader type
    servers__rendering__shader_language.cpp   keyword list, built-in function table, out/const argument tables
Output: tools/check/data/shader_api.json
Run: python3 tools/check/gen_shader_api.py        (python3 -I is fine)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "src_ref")
OUT = os.path.join(HERE, "data", "shader_api.json")

TYPES = [
    "void", "bool", "bvec2", "bvec3", "bvec4", "int", "ivec2", "ivec3", "ivec4", "uint", "uvec2", "uvec3", "uvec4",
    "float", "vec2", "vec3", "vec4", "mat2", "mat3", "mat4", "sampler2D", "isampler2D", "usampler2D", "sampler2DArray",
    "isampler2DArray", "usampler2DArray", "sampler3D", "isampler3D", "usampler3D", "samplerCube", "samplerCubeArray",
    "samplerExternalOES", "struct",
]
TYPE_ENUM = ["TYPE_" + n.upper() for n in TYPES]  # TYPE_VOID, TYPE_BOOL, ... (enum names are upper-case of type names)
TYPE_ENUM[TYPES.index("samplerExternalOES")] = "TYPE_SAMPLEREXT"
TYPE_INDEX = {n: i for i, n in enumerate(TYPE_ENUM)}

SHADER_MODES = {
    "SHADER_SPATIAL": "spatial",
    "SHADER_CANVAS_ITEM": "canvas_item",
    "SHADER_PARTICLES": "particles",
    "SHADER_SKY": "sky",
    "SHADER_FOG": "fog",
    "SHADER_TEXTURE_BLIT": "texture_blit",
}


def read(name):
    with open(os.path.join(SRC, name), encoding="utf-8") as f:
        return f.read()


def tname(enum_name):
    """TYPE_VEC3 -> 'vec3' (checked against the TYPES table)."""
    idx = TYPE_INDEX[enum_name]
    return TYPES[idx]


def parse_types_cpp():
    text = read("servers__rendering__shader_types.cpp")
    modes = {}
    # built-ins and flags
    re_builtin = re.compile(
        r'shader_modes\[RSE::(SHADER_\w+)\]\.functions\["(\w+)"\]\.built_ins\["(\w+)"\]\s*=\s*'
        r'(?:(constt|constvt)\(\s*)?ShaderLanguage::(TYPE_\w+)')
    re_flag = re.compile(r'shader_modes\[RSE::(SHADER_\w+)\]\.functions\["(\w+)"\]\.(can_discard|main_function)\s*=\s*(true|false);')
    re_mode = re.compile(r'shader_modes\[RSE::(SHADER_\w+)\]\.(modes|stencil_modes)\.push_back\(\{(.*?)\}\);')
    re_stage_assign = re.compile(
        r'shader_modes\[RSE::(SHADER_\w+)\]\.functions\["(\w+)"\]\.stage_functions\["(\w+)"\]\s*=\s*(\w+);')
    for m in re_builtin.finditer(text):
        sm, fn, name, kind, ty = m.groups()
        mode = SHADER_MODES[sm]
        f = modes.setdefault(mode, {"functions": {}, "modes": [], "stencil_modes": []})["functions"].setdefault(
            fn, {"built_ins": {}, "stage_functions": {}, "can_discard": False, "main_function": False})
        f["built_ins"][name] = {"type": tname(ty), "const": bool(kind)}
    for m in re_flag.finditer(text):
        sm, fn, flag, val = m.groups()
        mode = SHADER_MODES[sm]
        f = modes.setdefault(mode, {"functions": {}, "modes": [], "stencil_modes": []})["functions"].setdefault(
            fn, {"built_ins": {}, "stage_functions": {}, "can_discard": False, "main_function": False})
        f[flag] = (val == "true")
    for m in re_mode.finditer(text):
        sm, kind, body = m.groups()
        mode = SHADER_MODES[sm]
        body = body.strip()
        # PNAME("blend"), "mix", "add" ...   or   PNAME("depth_test"), { "default", "disabled" }
        name = re.search(r'PNAME\("(\w+)"\)', body).group(1)
        rest = body[body.index(")") + 1:]
        opts = re.findall(r'"(\w+)"', rest)
        modes[mode][kind].append([name] + opts)
    # stage functions: blocks of "ShaderLanguage::StageFunctionInfo xxx;" ... assignments
    # We parse the C++ in order: argument pushes and return types apply to the named StageFunctionInfo variable.
    cur = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r'ShaderLanguage::StageFunctionInfo (\w+);', line)
        if m:
            cur[m.group(1)] = {"arguments": [], "return_type": "void", "skip_function": ""}
            last = m.group(1)
            continue
        m = re.match(r'(\w+)\.skip_function = "(\w+)";', line)
        if m:
            cur[m.group(1)]["skip_function"] = m.group(2)
            continue
        m = re.match(r'(\w+)\.arguments\.push_back\(ShaderLanguage::StageFunctionInfo::Argument\("(\w+)", ShaderLanguage::(TYPE_\w+)\)\);', line)
        if m:
            cur[m.group(1)]["arguments"].append([m.group(2), tname(m.group(3))])
            continue
        m = re.match(r'(\w+)\.return_type = ShaderLanguage::(TYPE_\w+);', line)
        if m:
            cur[m.group(1)]["return_type"] = tname(m.group(2))
            continue
        m = re_stage_assign.match(line)
        if m:
            sm, fn, name, var = m.groups()
            mode = SHADER_MODES[sm]
            f = modes[mode]["functions"][fn]
            snap = json.loads(json.dumps(cur[var]))  # copy at assignment time (return_type changes between assignments)
            f["stage_functions"][name] = snap
    return modes


def parse_language_cpp():
    text = read("servers__rendering__shader_language.cpp")
    # keyword list
    kw = []
    start = text.index("const ShaderLanguage::KeyWord ShaderLanguage::keyword_list[] = {")
    end = text.index("};", start)
    for m in re.finditer(r'\{\s*(TK_\w+),\s*"(\w+)",\s*[^{}]*?,\s*\{([^{}]*)\},\s*\{([^{}]*)\}\s*\}', text[start:end]):
        tok, word, ex_types, ex_funcs = m.groups()
        kw.append({"token": tok[3:], "text": word,
                   "excluded_shader_types": re.findall(r'"(\w+)"', ex_types),
                   "excluded_functions": re.findall(r'"(\w+)"', ex_funcs)})
    # built-in functions
    start = text.index("const ShaderLanguage::BuiltinFuncDef ShaderLanguage::builtin_func_defs[] = {")
    end = text.index("{ nullptr, TYPE_VOID", start)
    funcs = []
    re_def = re.compile(
        r'\{\s*"(\w+)",\s*(TYPE_\w+),\s*\{\s*([^{}]*?)\s*\},\s*\{\s*([^{}]*?)\s*\},\s*(TAG_\w+),\s*(true|false)\s*\}')
    for m in re_def.finditer(text[start:end]):
        name, ret, args, arg_names, tag, high = m.groups()
        a = [tname(x.strip()) for x in args.split(",") if x.strip()]
        if a and a[-1] == "void":  # the terminator is optional when the array is full
            a = a[:-1]
        funcs.append({"name": name, "ret": tname(ret), "args": a,
                      "arg_names": re.findall(r'"(\w*)"', arg_names), "tag": tag[4:].lower(), "high_end": high == "true"})
    # count entries by counting lines that start an entry to be sure the regex did not miss one
    n_lines = len(re.findall(r'^\s*\{ "\w+", TYPE_', text[start:end], flags=re.M))
    assert n_lines == len(funcs), (n_lines, len(funcs))
    # out args
    s = text.index("ShaderLanguage::builtin_func_out_args[] = {")
    e = text.index("};", s)
    out_args = {}
    for m in re.finditer(r'\{\s*"(\w+)",\s*\{\s*(-?\d+),\s*(-?\d+)\s*\}\s*\}', text[s:e]):
        out_args[m.group(1)] = [int(x) for x in m.groups()[1:] if int(x) >= 0]
    # const args
    s = text.index("ShaderLanguage::builtin_func_const_args[] = {")
    e = text.index("};", s)
    const_args = {}
    for m in re.finditer(r'\{\s*"(\w+)",\s*(\d+),\s*(\d+),\s*(\d+)\s*\}', text[s:e]):
        const_args[m.group(1)] = [int(m.group(2)), int(m.group(3)), int(m.group(4))]
    # frag only
    s = text.index("ShaderLanguage::frag_only_func_defs[] = {")
    e = text.index("};", s)
    frag_only = re.findall(r'\{\s*"(\w+)"\s*\}', text[s:e])
    s = text.index("ShaderLanguage::builtin_vectorized_constructors[] = {")
    e = text.index("};", s)
    vec_ctors = re.findall(r'\{\s*"(\w+)"\s*\}', text[s:e])
    return kw, funcs, out_args, const_args, frag_only, vec_ctors


def main():
    modes = parse_types_cpp()
    kw, funcs, out_args, const_args, frag_only, vec_ctors = parse_language_cpp()
    data = {
        "version": "4.8-stable",
        "commit": "6b1d9928daae3867beddb1110a99468b4b09cf34",
        "types": TYPES,
        "shader_types": ["spatial", "canvas_item", "particles", "sky", "fog", "texture_blit"],
        "keywords": kw,
        "modes": modes,
        "builtin_funcs": funcs,
        "out_args": out_args,
        "const_args": const_args,
        "frag_only": frag_only,
        "vectorized_constructors": vec_ctors,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=None, separators=(",", ":"))
    n_builtins = sum(len(fn["built_ins"]) for m in modes.values() for fn in m["functions"].values())
    print("wrote %s: %d keywords, %d builtin function overloads, %d built-in variables, shader types %s" % (
        OUT, len(kw), len(funcs), n_builtins, ", ".join(sorted(modes))))


if __name__ == "__main__":
    sys.exit(main())
