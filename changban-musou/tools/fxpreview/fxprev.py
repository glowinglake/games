#!/usr/bin/env python3 -I
"""Preview a Godot .gdshader outside the engine.

It converts the shader text to GLSL ES 3.00 and draws it in headless Chrome with WebGL. The vertex() and
fragment() functions both run per pixel, with fake mesh data (quad, tube, sphere). The result is a PNG.
This is for checking patterns, colors, timing and syntax. It does not draw the real engine lighting.

Usage:  python3 -I tools/fxpreview/fxprev.py spec.json
Spec (JSON):
{ "shader": "next/game/shaders/fx_aura.gdshader",     # path from the repo root or absolute
  "out": "/tmp/fx_prev/aura.png",
  "shape": "quad" | "tube" | "sphere",                 # how UV, NORMAL, VERTEX are made
  "size": [256, 256],                                  # one panel
  "bg": "dusk" | "ground" | "dark" | "#rrggbb",
  "exposure": 1.0,
  "uniforms": {"intensity": 1.0, "col": "#ff8800", "v": [1,2,3]},   # base values (override shader defaults)
  "frames": [ {"label": "t=0.2", "time": 0.2, "uniforms": {"t": 0.2}}, ... ],
  "instance_custom": [age, life, rnd, size],           # optional, for particle draw shaders
  "model_scale": 1.0 }
Colors given as "#rrggbb" are treated as sRGB for uniforms that have source_color (like the engine).
Prints GLSL compile errors. Exit code 1 on error.
"""
import json, os, re, subprocess, sys, base64, math

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

UNI_RE = re.compile(r'^\s*uniform\s+(?:(?:lowp|mediump|highp)\s+)?(\w+)\s+(\w+)\s*(?:\[\s*(\w+)\s*\])?\s*(?::\s*([^=;]*))?\s*(?:=\s*(.*?))?\s*;\s*(?://.*)?$')
VAR_RE = re.compile(r'^\s*varying\s+(?:flat\s+|smooth\s+)?(\w+)\s+(\w+)\s*(?:\[\s*(\w+)\s*\])?\s*;')


def parse_vec(txt, n):
    nums = re.findall(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', txt)
    vals = [float(x) for x in nums]
    if len(vals) == 1:
        vals = vals * n
    return vals[:n]


def convert(src):
    out = []
    uniforms = []      # dicts
    render_mode = []
    consts = {}
    for line in src.split("\n"):
        s = line.strip()
        if s.startswith("shader_type"):
            continue
        if s.startswith("render_mode"):
            render_mode += [x.strip() for x in s[len("render_mode"):].rstrip(";").split(",")]
            continue
        if s.startswith("group_uniforms"):
            continue
        m = re.match(r'^\s*const\s+int\s+(\w+)\s*=\s*(\d+)\s*;', line)
        if m:
            consts[m.group(1)] = int(m.group(2))
        m = UNI_RE.match(line)
        if m and not s.startswith("//"):
            typ, name, arr, hint, default = m.groups()
            hint = hint or ""
            uniforms.append({"type": typ, "name": name, "array": arr, "hint": hint, "default": default})
            a = "[%s]" % arr if arr else ""
            out.append("uniform %s %s%s;" % (typ, name, a))
            continue
        m = VAR_RE.match(line)
        if m:
            a = "[%s]" % m.group(3) if m.group(3) else ""
            out.append("%s %s%s;" % (m.group(1), m.group(2), a))
            continue
        line = re.sub(r'\bvoid\s+vertex\s*\(\s*\)', 'void vertex_fn()', line)
        line = re.sub(r'\bvoid\s+fragment\s*\(\s*\)', 'void fragment_fn()', line)
        out.append(line)
    return "\n".join(out), uniforms, render_mode, consts


def srgb_to_linear(c):
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]


def hex_to_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def uniform_value(u, user, consts):
    typ = u["type"]
    name = u["name"]
    is_color = "source_color" in u["hint"]
    val = None
    if name in user:
        val = user[name]
        if isinstance(val, str) and val.startswith("#"):
            val = hex_to_rgb(val)
    elif u["default"] is not None:
        d = u["default"]
        if typ in ("float",):
            val = parse_vec(d, 1)[0]
        elif typ in ("int", "uint"):
            val = int(float(parse_vec(d, 1)[0]))
        elif typ == "bool":
            val = 1 if "true" in d else 0
        elif typ in ("vec2", "vec3", "vec4"):
            val = parse_vec(d, int(typ[-1]))
    if val is None:
        if typ == "float": val = 0.0
        elif typ in ("int", "uint", "bool"): val = 0
        elif typ.startswith("vec"): val = [0.0] * int(typ[-1])
    if is_color and isinstance(val, list):
        val = srgb_to_linear(val[:3]) + val[3:]
    return val


def noise_png():
    """Seamless fbm value noise, 256x256, like FastNoiseLite simplex fbm (similar statistics, not identical)."""
    import numpy as np
    from PIL import Image
    import io
    N = 256
    rng = np.random.default_rng(4)
    def layer(freq, seed):
        r = np.random.default_rng(seed)
        g = r.random((freq, freq))
        # periodic cubic interpolation
        xs = np.linspace(0, freq, N, endpoint=False)
        i0 = np.floor(xs).astype(int)
        f = xs - i0
        f = f * f * (3 - 2 * f)
        i1 = (i0 + 1) % freq
        a = g[np.ix_(i0, i0)]
        b = g[np.ix_(i0, i1)]
        c = g[np.ix_(i1, i0)]
        d = g[np.ix_(i1, i1)]
        fx = f[None, :]
        fy = f[:, None]
        return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
    t = np.zeros((N, N))
    amp = 1.0
    tot = 0.0
    for k, fr in enumerate([5, 10, 20, 40]):
        t += amp * layer(fr, 10 + k)
        tot += amp
        amp *= 0.5
    t /= tot
    t = (t - t.min()) / (t.max() - t.min())
    t = np.clip((t - 0.5) * 1.5 + 0.5, 0, 1)
    img = Image.fromarray((t * 255).astype("uint8"), "L").convert("RGBA")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


HTML = r'''<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#101010;color:#ddd;font:12px monospace}
.p{display:inline-block;margin:2px;vertical-align:top}
canvas{display:block}
</style></head><body><div id="err" style="color:#f66;white-space:pre"></div><div id="root"></div>
<script>
const CFG = __CFG__;
const FS_BODY = __FS__;
const NOISE = "data:image/png;base64,__NOISE__";
const err = document.getElementById('err');
function mkctx(w, h){ const c=document.createElement('canvas'); c.width=w; c.height=h; return c; }
const VS = `#version 300 es
in vec2 p; out vec2 sp; void main(){ sp=p*0.5+0.5; gl_Position=vec4(p,0.,1.); }`;
function compile(gl, type, src){ const s=gl.createShader(type); gl.shaderSource(s,src); gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){ err.textContent += 'GLSL ERROR:\n'+gl.getShaderInfoLog(s)+'\n'; return null;} return s; }
function bgCanvas(w,h,kind){
  const c=mkctx(w,h), g=c.getContext('2d');
  let gr=g.createLinearGradient(0,0,0,h);
  if(kind==='dark'){ gr.addColorStop(0,'#0c0c10'); gr.addColorStop(1,'#1a1816'); }
  else if(kind==='ground'){ gr.addColorStop(0,'#5a4a3a'); gr.addColorStop(1,'#2c2218'); }
  else if(kind && kind[0]==='#'){ gr.addColorStop(0,kind); gr.addColorStop(1,kind); }
  else { gr.addColorStop(0,'#2a2438'); gr.addColorStop(0.45,'#a8704a'); gr.addColorStop(0.5,'#5a4430'); gr.addColorStop(1,'#241a12'); }
  g.fillStyle=gr; g.fillRect(0,0,w,h);
  return c;
}
function tex(gl, unit, src, repeat){
  const t=gl.createTexture(); gl.activeTexture(gl.TEXTURE0+unit); gl.bindTexture(gl.TEXTURE_2D,t);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,src);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  const w = repeat?gl.REPEAT:gl.CLAMP_TO_EDGE;
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,w); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,w);
  return t;
}
function setUniform(gl, pr, name, type, val, arr, unitMap){
  const loc = gl.getUniformLocation(pr, arr ? name+'[0]' : name);
  if(loc===null) return;
  if(type==='sampler2D'){ gl.uniform1i(loc, unitMap[name]||0); return; }
  if(arr){
    const flat = [].concat.apply([], val.map(v=>Array.isArray(v)?v:[v]));
    if(type==='vec4') gl.uniform4fv(loc, new Float32Array(flat));
    else if(type==='vec3') gl.uniform3fv(loc, new Float32Array(flat));
    else if(type==='vec2') gl.uniform2fv(loc, new Float32Array(flat));
    else if(type==='float') gl.uniform1fv(loc, new Float32Array(flat));
    else if(type==='int') gl.uniform1iv(loc, new Int32Array(flat));
    return;
  }
  if(type==='float') gl.uniform1f(loc, val);
  else if(type==='int'||type==='uint'||type==='bool') gl.uniform1i(loc, val|0);
  else if(type==='vec2') gl.uniform2f(loc, val[0], val[1]);
  else if(type==='vec3') gl.uniform3f(loc, val[0], val[1], val[2]);
  else if(type==='vec4') gl.uniform4f(loc, val[0], val[1], val[2], val[3]===undefined?1:val[3]);
}
const root=document.getElementById('root');
const noiseImg=new Image();
noiseImg.onload=()=>{ run(); document.title='done'; };
noiseImg.src=NOISE;
function run(){
  const W=CFG.size[0], H=CFG.size[1];
  CFG.frames.forEach((fr, idx)=>{
    const div=document.createElement('div'); div.className='p';
    const cv=mkctx(W,H); div.appendChild(cv);
    const lb=document.createElement('div'); lb.textContent=fr.label||('frame '+idx); div.appendChild(lb);
    root.appendChild(div);
    const gl=cv.getContext('webgl2',{preserveDrawingBuffer:true});
    const vs=compile(gl,gl.VERTEX_SHADER,VS), fs=compile(gl,gl.FRAGMENT_SHADER,FS_BODY);
    if(!vs||!fs) return;
    const pr=gl.createProgram(); gl.attachShader(pr,vs); gl.attachShader(pr,fs); gl.linkProgram(pr);
    if(!gl.getProgramParameter(pr,gl.LINK_STATUS)){ err.textContent+='LINK ERROR '+gl.getProgramInfoLog(pr)+'\n'; return; }
    gl.useProgram(pr);
    const b=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER,b);
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
    const l=gl.getAttribLocation(pr,'p'); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);
    const unitMap={};
    let unit=0;
    const bg=bgCanvas(W,H,CFG.bg);
    for(const u of CFG.uniforms){
      if(u.type==='sampler2D'){
        const isScreen = u.hint.indexOf('hint_screen_texture')>=0;
        tex(gl, unit, isScreen?bg:noiseImg, !isScreen);
        unitMap[u.name]=unit; unit++;
      }
    }
    // background texture for blending
    tex(gl, unit, bg, false); gl.uniform1i(gl.getUniformLocation(pr,'u_bg'), unit); unit++;
    const merged = Object.assign({}, CFG.values, fr.values||{});
    for(const u of CFG.uniforms){
      if(u.type==='sampler2D') { setUniform(gl,pr,u.name,u.type,0,false,unitMap); continue; }
      const v = (u.name in merged) ? merged[u.name] : CFG.defaults[u.name];
      if(v===undefined) continue;
      setUniform(gl,pr,u.name,u.type,v,!!u.array,unitMap);
    }
    const sl=(n,f)=>{const q=gl.getUniformLocation(pr,n); if(q!==null) f(q);};
    sl('u_time',q=>gl.uniform1f(q, fr.time===undefined?0:fr.time));
    sl('u_shape',q=>gl.uniform1i(q, {quad:0,tube:1,sphere:2}[CFG.shape]));
    sl('u_exposure',q=>gl.uniform1f(q, CFG.exposure));
    sl('u_blend',q=>gl.uniform1i(q, CFG.blend));
    sl('u_ic',q=>gl.uniform4fv(q, new Float32Array(fr.instance_custom||CFG.instance_custom)));
    sl('u_mscale',q=>gl.uniform1f(q, CFG.model_scale));
    sl('u_res',q=>gl.uniform2f(q, W, H));
    gl.viewport(0,0,W,H);
    gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
  });
}
</script></body></html>'''

WRAP_HEAD = '''#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
in vec2 sp; out vec4 outc;
uniform sampler2D u_bg; uniform float u_time; uniform int u_shape; uniform float u_exposure; uniform int u_blend;
uniform vec4 u_ic; uniform float u_mscale; uniform vec2 u_res;
vec2 UV; vec2 UV2; vec2 SCREEN_UV; float TIME; vec3 NORMAL; vec3 VIEW; vec3 ALBEDO; float ALPHA; vec3 EMISSION; vec4 COLOR;
bool FRONT_FACING; vec3 VERTEX; vec4 POSITION; vec4 FRAGCOORD; float ROUGHNESS; float METALLIC; float SPECULAR; vec3 BACKLIGHT; float POINT_SIZE;
mat4 MODEL_MATRIX; mat4 VIEW_MATRIX; mat4 INV_VIEW_MATRIX; mat4 PROJECTION_MATRIX; mat4 INV_PROJECTION_MATRIX; mat4 MODEL_NORMAL_MATRIX;
vec3 CAMERA_POSITION_WORLD; vec3 NODE_POSITION_WORLD; vec4 INSTANCE_CUSTOM; int INSTANCE_ID; vec2 VIEWPORT_SIZE; vec3 NORMAL_MAP; float NORMAL_MAP_DEPTH; float RIM; float CLEARCOAT;
float EMISSION_ENERGY;
'''
WRAP_TAIL = '''
vec3 s2l(vec3 c){ return pow(c, vec3(2.2)); }
vec3 aces(vec3 x){ x*=0.62; return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.0,1.0); }
void main(){
  TIME = u_time; SCREEN_UV = sp; FRONT_FACING = true; COLOR = vec4(1.0); INSTANCE_CUSTOM = u_ic; INSTANCE_ID = 0;
  VIEWPORT_SIZE = u_res; FRAGCOORD = vec4(gl_FragCoord.xy, 0.5, 1.0);
  MODEL_MATRIX = mat4(1.0); VIEW_MATRIX = mat4(1.0); INV_VIEW_MATRIX = mat4(1.0); PROJECTION_MATRIX = mat4(1.0); INV_PROJECTION_MATRIX = mat4(1.0);
  CAMERA_POSITION_WORLD = vec3(0.0, 0.0, 4.0); NODE_POSITION_WORLD = vec3(0.0);
  vec2 q = sp * 2.0 - 1.0;
  float inside = 1.0;
  if (u_shape == 0) {
    UV = vec2(sp.x, 1.0 - sp.y); UV2 = UV;
    VERTEX = vec3((UV - 0.5) * u_mscale, 0.0); NORMAL = vec3(0.0, 0.0, 1.0); VIEW = vec3(0.0, 0.0, 1.0);
  } else if (u_shape == 1) {
    // Cylinder seen from the side. x is the angle across the front, y is height (UV.y 1 at the bottom, 0 at the top like Godot's CylinderMesh is not assumed: the Fx tubes use UV.y = 0 at the bottom).
    float a = asin(clamp(q.x * 0.98, -1.0, 1.0));
    UV = vec2(0.5 + a / 6.2831853, sp.y); UV2 = UV;
    NORMAL = vec3(q.x * 0.98, 0.0, sqrt(max(1.0 - q.x * q.x * 0.96, 0.0))); VIEW = vec3(0.0, 0.0, 1.0);
    VERTEX = vec3(NORMAL.x, (sp.y - 0.5) * 2.0, NORMAL.z) * u_mscale;
  } else {
    float r2 = dot(q, q);
    if (r2 > 1.0) inside = 0.0;
    float z = sqrt(max(1.0 - r2, 0.0));
    NORMAL = vec3(q, z); VIEW = vec3(0.0, 0.0, 1.0);
    UV = vec2(0.5 + atan(q.x, z) / 6.2831853, 0.5 - asin(clamp(q.y, -1.0, 1.0)) / 3.1415926); UV2 = UV;
    VERTEX = NORMAL * u_mscale;
  }
  ALBEDO = vec3(1.0); ALPHA = 1.0; EMISSION = vec3(0.0);
  vec2 sc = SCREEN_UV;
  vertex_fn();
  SCREEN_UV = sc;
  fragment_fn();
  vec3 bg = s2l(texture(u_bg, sp).rgb);
  vec3 col;
  vec3 c = ALBEDO + EMISSION;
  if (u_blend == 1) col = bg + c * ALPHA;           // blend_add
  else if (u_blend == 2) col = bg * (1.0 - ALPHA) + c * ALPHA * 1.0; // premul or mix
  else col = mix(bg, c, ALPHA);                      // blend_mix and opaque
  col *= u_exposure;
  col = aces(col);
  col = pow(col, vec3(1.0/2.2));
  outc = vec4(mix(pow(bg * u_exposure, vec3(1.0/2.2)) * 0.0, col, inside), 1.0);
}
'''


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    spec = json.load(open(sys.argv[1]))
    sh = spec["shader"]
    if not os.path.isabs(sh):
        sh = os.path.join(ROOT, sh)
    src = open(sh).read()
    def inc(m):
        path = m.group(1).replace("res://", os.path.join(ROOT, "next/game") + "/")
        return open(path).read()
    src = re.sub(r'#include\s+"([^"]+)"', inc, src)
    body, uniforms, rmodes, consts = convert(src)
    blend = 3
    if "blend_add" in rmodes: blend = 1
    elif "blend_premul_alpha" in rmodes: blend = 2
    elif "blend_mix" in rmodes: blend = 0
    user = spec.get("uniforms", {})
    defaults = {}
    for u in uniforms:
        if u["type"] == "sampler2D":
            continue
        v = uniform_value(u, user, consts)
        if u["array"]:
            n = consts.get(u["array"], int(u["array"]) if u["array"].isdigit() else 40)
            if u["name"] in user:
                v = user[u["name"]]
            else:
                v = [[0.0] * (int(u["type"][-1]) if u["type"].startswith("vec") else 1) for _ in range(n)]
        defaults[u["name"]] = v
    values = {}
    for k, v in user.items():
        uu = next((x for x in uniforms if x["name"] == k), None)
        if uu is None:
            print("note: spec uniform not in shader:", k)
            continue
        if uu["array"]:
            values[k] = v
        else:
            values[k] = uniform_value(uu, user, consts)
    frames = spec.get("frames") or [{"label": "frame", "time": 0.0}]
    for fr in frames:
        fv = {}
        for k, v in (fr.get("uniforms") or {}).items():
            uu = next((x for x in uniforms if x["name"] == k), None)
            if uu is None:
                print("note: frame uniform not in shader:", k)
                continue
            fv[k] = v if uu["array"] else uniform_value(uu, {k: v}, consts)
        fr["values"] = fv
    glsl = WRAP_HEAD + body + WRAP_TAIL
    cfg = {"size": spec.get("size", [256, 256]), "shape": spec.get("shape", "quad"), "bg": spec.get("bg", "dusk"), "exposure": spec.get("exposure", 1.0),
           "uniforms": [{"name": u["name"], "type": u["type"], "array": u["array"], "hint": u["hint"]} for u in uniforms],
           "values": values, "defaults": defaults, "frames": frames, "blend": blend, "instance_custom": spec.get("instance_custom", [0.2, 1.0, 0.3, 1.0]),
           "model_scale": spec.get("model_scale", 1.0)}
    html = HTML.replace("__CFG__", json.dumps(cfg)).replace("__FS__", json.dumps(glsl)).replace("__NOISE__", noise_png())
    out = spec.get("out", "/tmp/fx_prev/out.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    hp = out.rsplit(".", 1)[0] + ".html"
    open(hp, "w").write(html)
    cols = min(len(frames), spec.get("cols", 4))
    rows = (len(frames) + cols - 1) // cols
    w = cols * (cfg["size"][0] + 8) + 20
    h = rows * (cfg["size"][1] + 26) + 40
    cmd = [CHROME, "--headless=new", "--disable-gpu-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars",
           "--virtual-time-budget=4000", "--screenshot=" + out, "--window-size=%d,%d" % (w, h), "file://" + hp]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    # Look for GLSL errors by dumping the DOM text.
    cmd2 = [CHROME, "--headless=new", "--disable-gpu-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--virtual-time-budget=4000", "--dump-dom", "file://" + hp]
    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=120)
    m = re.search(r'<div id="err"[^>]*>(.*?)</div>', r2.stdout, re.S)
    errtxt = (m.group(1).strip() if m else "")
    if errtxt:
        print(errtxt.replace("&gt;", ">").replace("&lt;", "<"))
        # Show the offending lines with GLSL line numbers.
        print("(line numbers are in the converted GLSL: %s)" % (out.rsplit(".", 1)[0] + ".glsl"))
        open(out.rsplit(".", 1)[0] + ".glsl", "w").write(glsl)
        return 1
    print("ok", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
