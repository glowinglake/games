// Real-time WebGL filters for smoothing 1999 Mir 2 pixel art and magic effects (PixiJS v8 GlProgram).
// All filters return null safely in headless Node test environments without a DOM canvas.
import { Filter, GlProgram, UniformGroup } from 'pixi.js';

const DEFAULT_FILTER_VERT = `
in vec2 aPosition;
out vec2 vTextureCoord;

uniform vec4 uInputSize;
uniform vec4 uOutputFrame;
uniform vec4 uOutputTexture;

vec4 filterVertexPosition(void) {
  vec2 position = aPosition * uOutputFrame.zw + uOutputFrame.xy;
  position.x = position.x * (2.0 / uOutputTexture.x) - 1.0;
  position.y = position.y * (2.0 * uOutputTexture.z / uOutputTexture.y) - uOutputTexture.z;
  return vec4(position, 0.0, 1.0);
}

vec2 filterTextureCoord(void) {
  return aPosition * (uOutputFrame.zw * uInputSize.zw);
}

void main(void) {
  gl_Position = filterVertexPosition();
  vTextureCoord = filterTextureCoord();
}
`;

// Real-time xBRZ pixel-art upscaler (adapted from Zenju's xBRZ / Hyllian xBR algorithm for GLSL 300 es).
// Runs with input resolution = 1 so uInputPixel matches the 1x 800x600 pixel grid while rendering to the HiDPI screen.
const XBRZ_FRAG = `
in vec2 vTextureCoord;
out vec4 finalColor;

uniform sampler2D uTexture;
uniform highp vec4 uInputPixel;
uniform vec4 uInputClamp;

const float LUMINANCE_WEIGHT = 1.0;
const float EQUAL_COLOR_TOLERANCE = 30.0 / 255.0;
const float STEEP_DIRECTION_THRESHOLD = 2.2;
const float DOMINANT_DIRECTION_THRESHOLD = 3.6;

float DistYCbCr(vec3 pixA, vec3 pixB) {
  const vec3 w = vec3(0.2627, 0.6780, 0.0593);
  const float scaleB = 0.5 / (1.0 - w.b);
  const float scaleR = 0.5 / (1.0 - w.r);
  vec3 diff = pixA - pixB;
  float Y = dot(diff, w);
  float Cb = scaleB * (diff.b - Y);
  float Cr = scaleR * (diff.r - Y);
  return sqrt(((LUMINANCE_WEIGHT * Y) * (LUMINANCE_WEIGHT * Y)) + (Cb * Cb) + (Cr * Cr));
}

bool IsPixEqual(vec3 pixA, vec3 pixB) {
  return DistYCbCr(pixA, pixB) < EQUAL_COLOR_TOLERANCE;
}

float get_left_ratio(vec2 center, vec2 origin, vec2 direction) {
  vec2 P0 = center - origin;
  vec2 proj = direction * (dot(P0, direction) / dot(direction, direction));
  vec2 distv = P0 - proj;
  vec2 orth = vec2(-direction.y, direction.x);
  float side = sign(dot(P0, orth));
  float v = side * length(distv);
  return smoothstep(-0.35, 0.35, v);
}

vec3 tap(vec2 tc, float dx, float dy) {
  vec2 uv = clamp(tc + vec2(dx, dy) * uInputPixel.zw, uInputClamp.xy, uInputClamp.zw);
  return texture(uTexture, uv).rgb;
}

#define eq(a, b) IsPixEqual(a, b)

void main() {
  vec2 px = vTextureCoord * uInputPixel.xy;
  vec2 f = fract(px);
  vec2 tc = (floor(px) + 0.5) * uInputPixel.zw;

  vec4 centerSample = texture(uTexture, clamp(tc, uInputClamp.xy, uInputClamp.zw));
  vec3 E = centerSample.rgb;

  // 5x5 neighborhood:
  //       A1 B1 C1
  //    A0  A  B  C C4
  //    D0  D  E  F F4
  //    G0  G  H  I I4
  //       G5 H5 I5
  vec3 A1 = tap(tc, -1.0, -2.0);
  vec3 B1 = tap(tc,  0.0, -2.0);
  vec3 C1 = tap(tc,  1.0, -2.0);
  vec3 A0 = tap(tc, -2.0, -1.0);
  vec3 A  = tap(tc, -1.0, -1.0);
  vec3 B  = tap(tc,  0.0, -1.0);
  vec3 C  = tap(tc,  1.0, -1.0);
  vec3 C4 = tap(tc,  2.0, -1.0);
  vec3 D0 = tap(tc, -2.0,  0.0);
  vec3 D  = tap(tc, -1.0,  0.0);
  vec3 F  = tap(tc,  1.0,  0.0);
  vec3 F4 = tap(tc,  2.0,  0.0);
  vec3 G0 = tap(tc, -2.0,  1.0);
  vec3 G  = tap(tc, -1.0,  1.0);
  vec3 H  = tap(tc,  0.0,  1.0);
  vec3 I  = tap(tc,  1.0,  1.0);
  vec3 I4 = tap(tc,  2.0,  1.0);
  vec3 G5 = tap(tc, -1.0,  2.0);
  vec3 H5 = tap(tc,  0.0,  2.0);
  vec3 I5 = tap(tc,  1.0,  2.0);

  // Blend types: 0 = NONE, 1 = NORMAL, 2 = DOMINANT.
  // Order: (br, bl, tr, tl)
  ivec4 blendResult = ivec4(0);

  if (!((eq(E, F) && eq(H, I)) || (eq(E, H) && eq(F, I)))) {
    float dist_H_F = DistYCbCr(G, E) + DistYCbCr(E, C) + DistYCbCr(I5, I) + DistYCbCr(I, F4) + (4.0 * DistYCbCr(H, F));
    float dist_E_I = DistYCbCr(D, H) + DistYCbCr(H, H5) + DistYCbCr(B, F) + DistYCbCr(F, I4) + (4.0 * DistYCbCr(E, I));
    bool dom = (DOMINANT_DIRECTION_THRESHOLD * dist_H_F) < dist_E_I;
    if (dist_H_F < dist_E_I && !eq(E, F) && !eq(E, H)) blendResult.x = dom ? 2 : 1;
  }
  if (!((eq(D, E) && eq(G, H)) || (eq(D, G) && eq(E, H)))) {
    float dist_D_H = DistYCbCr(A, E) + DistYCbCr(E, I) + DistYCbCr(D0, G) + DistYCbCr(G, G5) + (4.0 * DistYCbCr(D, H));
    float dist_E_G = DistYCbCr(B, D) + DistYCbCr(D, G0) + DistYCbCr(F, H) + DistYCbCr(H, H5) + (4.0 * DistYCbCr(E, G));
    bool dom = (DOMINANT_DIRECTION_THRESHOLD * dist_D_H) < dist_E_G;
    if (dist_D_H < dist_E_G && !eq(E, D) && !eq(E, H)) blendResult.y = dom ? 2 : 1;
  }
  if (!((eq(B, C) && eq(E, F)) || (eq(B, E) && eq(C, F)))) {
    float dist_B_F = DistYCbCr(A, E) + DistYCbCr(E, I) + DistYCbCr(B1, C) + DistYCbCr(C, F4) + (4.0 * DistYCbCr(B, F));
    float dist_E_C = DistYCbCr(D, B) + DistYCbCr(B, C1) + DistYCbCr(H, F) + DistYCbCr(F, C4) + (4.0 * DistYCbCr(E, C));
    bool dom = (DOMINANT_DIRECTION_THRESHOLD * dist_B_F) < dist_E_C;
    if (dist_B_F < dist_E_C && !eq(E, B) && !eq(E, F)) blendResult.z = dom ? 2 : 1;
  }
  if (!((eq(A, B) && eq(D, E)) || (eq(A, D) && eq(B, E)))) {
    float dist_B_D = DistYCbCr(C, E) + DistYCbCr(E, G) + DistYCbCr(B1, A) + DistYCbCr(A, D0) + (4.0 * DistYCbCr(B, D));
    float dist_E_A = DistYCbCr(F, B) + DistYCbCr(B, A1) + DistYCbCr(H, D) + DistYCbCr(D, A0) + (4.0 * DistYCbCr(E, A));
    bool dom = (DOMINANT_DIRECTION_THRESHOLD * dist_B_D) < dist_E_A;
    if (dist_B_D < dist_E_A && !eq(E, B) && !eq(E, D)) blendResult.w = dom ? 2 : 1;
  }

  vec3 dst = E;

  // Bottom-right corner (F / H)
  if (blendResult.x != 0) {
    float dFG = DistYCbCr(F, G);
    float dHC = DistYCbCr(H, C);
    bool doLine = (blendResult.x == 2 || !((blendResult.z != 0 && !eq(E, G)) || (blendResult.y != 0 && !eq(E, C)) || (eq(G, H) && eq(H, I) && eq(I, F) && eq(F, C) && !eq(E, I))));
    if (doLine) {
      bool shallow = (STEEP_DIRECTION_THRESHOLD * dFG <= dHC) && !eq(E, G) && !eq(D, G);
      bool steep   = (STEEP_DIRECTION_THRESHOLD * dHC <= dFG) && !eq(E, C) && !eq(B, C);
      vec2 origin = vec2(0.0, 1.0);
      vec2 dir = vec2(1.0, -1.0);
      if (shallow && steep) {
        float w1 = get_left_ratio(f, vec2(0.0, 0.75), vec2(2.0, -1.0));
        float w2 = get_left_ratio(f, vec2(0.25, 1.0), vec2(1.0, -2.0));
        float w = max(w1, w2);
        vec3 col = DistYCbCr(E, F) <= DistYCbCr(E, H) ? F : H;
        dst = mix(dst, col, w);
      } else {
        if (shallow) { origin = vec2(0.0, 0.75); dir = vec2(2.0, -1.0); }
        else if (steep) { origin = vec2(0.25, 1.0); dir = vec2(1.0, -2.0); }
        else { origin = vec2(0.5, 1.0); dir = vec2(1.0, -1.0); }
        float w = get_left_ratio(f, origin, dir);
        vec3 col = DistYCbCr(E, F) <= DistYCbCr(E, H) ? F : H;
        dst = mix(dst, col, w);
      }
    }
  }

  // Bottom-left corner (D / H)
  if (blendResult.y != 0) {
    float dHA = DistYCbCr(H, A);
    float dDI = DistYCbCr(D, I);
    bool doLine = (blendResult.y == 2 || !((blendResult.x != 0 && !eq(E, A)) || (blendResult.w != 0 && !eq(E, I)) || (eq(A, D) && eq(D, G) && eq(G, H) && eq(H, I) && !eq(E, G))));
    if (doLine) {
      vec2 rf = vec2(1.0 - f.x, f.y);
      bool shallow = (STEEP_DIRECTION_THRESHOLD * dDI <= dHA) && !eq(E, I) && !eq(F, I);
      bool steep   = (STEEP_DIRECTION_THRESHOLD * dHA <= dDI) && !eq(E, A) && !eq(B, A);
      vec3 col = DistYCbCr(E, D) <= DistYCbCr(E, H) ? D : H;
      if (shallow && steep) {
        float w = max(get_left_ratio(rf, vec2(0.0, 0.75), vec2(2.0, -1.0)), get_left_ratio(rf, vec2(0.25, 1.0), vec2(1.0, -2.0)));
        dst = mix(dst, col, w);
      } else {
        vec2 origin = shallow ? vec2(0.0, 0.75) : steep ? vec2(0.25, 1.0) : vec2(0.5, 1.0);
        vec2 dir = shallow ? vec2(2.0, -1.0) : steep ? vec2(1.0, -2.0) : vec2(1.0, -1.0);
        dst = mix(dst, col, get_left_ratio(rf, origin, dir));
      }
    }
  }

  // Top-right corner (F / B)
  if (blendResult.z != 0) {
    float dFA = DistYCbCr(F, A);
    float dBI = DistYCbCr(B, I);
    bool doLine = (blendResult.z == 2 || !((blendResult.w != 0 && !eq(E, I)) || (blendResult.x != 0 && !eq(E, A)) || (eq(A, B) && eq(B, C) && eq(C, F) && eq(F, I) && !eq(E, C))));
    if (doLine) {
      vec2 rf = vec2(f.x, 1.0 - f.y);
      bool shallow = (STEEP_DIRECTION_THRESHOLD * dFA <= dBI) && !eq(E, A) && !eq(D, A);
      bool steep   = (STEEP_DIRECTION_THRESHOLD * dBI <= dFA) && !eq(E, I) && !eq(H, I);
      vec3 col = DistYCbCr(E, F) <= DistYCbCr(E, B) ? F : B;
      if (shallow && steep) {
        float w = max(get_left_ratio(rf, vec2(0.0, 0.75), vec2(2.0, -1.0)), get_left_ratio(rf, vec2(0.25, 1.0), vec2(1.0, -2.0)));
        dst = mix(dst, col, w);
      } else {
        vec2 origin = shallow ? vec2(0.0, 0.75) : steep ? vec2(0.25, 1.0) : vec2(0.5, 1.0);
        vec2 dir = shallow ? vec2(2.0, -1.0) : steep ? vec2(1.0, -2.0) : vec2(1.0, -1.0);
        dst = mix(dst, col, get_left_ratio(rf, origin, dir));
      }
    }
  }

  // Top-left corner (D / B)
  if (blendResult.w != 0) {
    float dBC = DistYCbCr(B, G);
    float dDC = DistYCbCr(D, C);
    bool doLine = (blendResult.w == 2 || !((blendResult.y != 0 && !eq(E, C)) || (blendResult.z != 0 && !eq(E, G)) || (eq(G, D) && eq(D, A) && eq(A, B) && eq(B, C) && !eq(E, A))));
    if (doLine) {
      vec2 rf = vec2(1.0 - f.x, 1.0 - f.y);
      bool shallow = (STEEP_DIRECTION_THRESHOLD * dDC <= dBC) && !eq(E, C) && !eq(F, C);
      bool steep   = (STEEP_DIRECTION_THRESHOLD * dBC <= dDC) && !eq(E, G) && !eq(H, G);
      vec3 col = DistYCbCr(E, D) <= DistYCbCr(E, B) ? D : B;
      if (shallow && steep) {
        float w = max(get_left_ratio(rf, vec2(0.0, 0.75), vec2(2.0, -1.0)), get_left_ratio(rf, vec2(0.25, 1.0), vec2(1.0, -2.0)));
        dst = mix(dst, col, w);
      } else {
        vec2 origin = shallow ? vec2(0.0, 0.75) : steep ? vec2(0.25, 1.0) : vec2(0.5, 1.0);
        vec2 dir = shallow ? vec2(2.0, -1.0) : steep ? vec2(1.0, -2.0) : vec2(1.0, -1.0);
        dst = mix(dst, col, get_left_ratio(rf, origin, dir));
      }
    }
  }

  finalColor = vec4(dst, centerSample.a);
}
`;

// AMD FidelityFX Contrast-Adaptive Sharpening (CAS) for linear-filtered textures at HiDPI resolution.
const CAS_FRAG = `
in vec2 vTextureCoord;
out vec4 finalColor;

uniform sampler2D uTexture;
uniform highp vec4 uInputSize;
uniform vec4 uInputClamp;
uniform float uSharpness;

void main() {
  // Sample at 0.5 logical-pixel radius so sharpening crisps bilinear upscaling without ringing.
  vec2 stepUv = uInputSize.zw * 0.55;
  vec4 c4 = texture(uTexture, clamp(vTextureCoord, uInputClamp.xy, uInputClamp.zw));
  vec3 e = c4.rgb;
  vec3 b = texture(uTexture, clamp(vTextureCoord + vec2(0.0, -stepUv.y), uInputClamp.xy, uInputClamp.zw)).rgb;
  vec3 d = texture(uTexture, clamp(vTextureCoord + vec2(-stepUv.x, 0.0), uInputClamp.xy, uInputClamp.zw)).rgb;
  vec3 f = texture(uTexture, clamp(vTextureCoord + vec2(stepUv.x, 0.0), uInputClamp.xy, uInputClamp.zw)).rgb;
  vec3 h = texture(uTexture, clamp(vTextureCoord + vec2(0.0, stepUv.y), uInputClamp.xy, uInputClamp.zw)).rgb;

  vec3 mn = min(min(min(d, e), min(f, b)), h);
  vec3 mx = max(max(max(d, e), max(f, b)), h);
  vec3 rcpM = 1.0 / max(mx, vec3(0.0001));
  vec3 amp = clamp(min(mn, 1.0 - mx) * rcpM, 0.0, 1.0);
  amp = sqrt(amp);

  float peak = -1.0 / mix(8.0, 5.0, clamp(uSharpness, 0.0, 1.0));
  vec3 w = amp * peak;
  vec3 rcpW = 1.0 / (1.0 + 4.0 * w);
  vec3 outRgb = clamp((b * w + d * w + f * w + h * w + e) * rcpW, 0.0, 1.0);

  finalColor = vec4(outRgb, c4.a);
}
`;

// Lightweight dual-ring radial bloom for the magic effects layer so spells glow softly without washing out.
const EFFECT_BLOOM_FRAG = `
in vec2 vTextureCoord;
out vec4 finalColor;

uniform sampler2D uTexture;
uniform highp vec4 uInputSize;
uniform vec4 uInputClamp;
uniform float uStrength;

vec4 tap(vec2 offsetPx) {
  vec2 uv = clamp(vTextureCoord + offsetPx * uInputSize.zw, uInputClamp.xy, uInputClamp.zw);
  return texture(uTexture, uv);
}

void main() {
  vec4 base = texture(uTexture, clamp(vTextureCoord, uInputClamp.xy, uInputClamp.zw));

  vec4 glow = vec4(0.0);
  // Inner ring (2.5 logical px)
  glow += tap(vec2( 2.5,  0.0)) + tap(vec2(-2.5,  0.0)) + tap(vec2( 0.0,  2.5)) + tap(vec2( 0.0, -2.5));
  glow += tap(vec2( 1.8,  1.8)) + tap(vec2(-1.8,  1.8)) + tap(vec2( 1.8, -1.8)) + tap(vec2(-1.8, -1.8));
  // Outer ring (6.0 logical px)
  vec4 outer = tap(vec2( 6.0,  0.0)) + tap(vec2(-6.0,  0.0)) + tap(vec2( 0.0,  6.0)) + tap(vec2( 0.0, -6.0));
  outer += tap(vec2( 4.2,  4.2)) + tap(vec2(-4.2,  4.2)) + tap(vec2( 4.2, -4.2)) + tap(vec2(-4.2, -4.2));

  vec4 halo = (glow * (1.0 / 8.0) * 0.65 + outer * (1.0 / 8.0) * 0.35) * uStrength;
  // Boost bright spell cores slightly while keeping dark/transparent pixels clean.
  float lum = max(halo.r, max(halo.g, halo.b));
  float mask = smoothstep(0.06, 0.35, lum);
  vec3 rgb = min(vec3(1.0), base.rgb + halo.rgb * mask);
  float a = min(1.0, max(base.a, halo.a * mask * 0.85));
  finalColor = vec4(rgb, a);
}
`;

// Sharp-bilinear upscaler: keeps crisp pixel-art edges while eliminating uneven pixel shimmer at fractional zoom.
const SHARP_BILINEAR_FRAG = `
in vec2 vTextureCoord;
out vec4 finalColor;

uniform sampler2D uTexture;
uniform highp vec4 uInputPixel;
uniform vec4 uInputClamp;
uniform float uPixelWidth;

void main() {
  vec2 texel = vTextureCoord * uInputPixel.xy;
  vec2 texelFloor = floor(texel);
  vec2 f = texel - texelFloor;
  vec2 fw = vec2(max(uPixelWidth, 0.05));
  vec2 region = clamp((f - 0.5) / fw + 0.5, 0.0, 1.0);
  vec2 sharpUv = (texelFloor + 0.5 + (region - 0.5)) * uInputPixel.zw;
  finalColor = texture(uTexture, clamp(sharpUv, uInputClamp.xy, uInputClamp.zw));
}
`;

export function createXbrzFilter(): Filter | null {
  if (typeof document === 'undefined') return null;
  const glProgram = GlProgram.from({
    vertex: DEFAULT_FILTER_VERT,
    fragment: XBRZ_FRAG,
    name: 'mir2-xbrz-filter',
  });
  return new Filter({ glProgram, resolution: 1 });
}

export function createCasFilter(sharpness = 0.72): Filter | null {
  if (typeof document === 'undefined') return null;
  const glProgram = GlProgram.from({
    vertex: DEFAULT_FILTER_VERT,
    fragment: CAS_FRAG,
    name: 'mir2-cas-filter',
  });
  const casUniforms = new UniformGroup({
    uSharpness: { value: sharpness, type: 'f32' },
  });
  return new Filter({ glProgram, resolution: 'inherit', resources: { casUniforms } });
}

export function createSharpBilinearFilter(resolution = 3): Filter | null {
  if (typeof document === 'undefined') return null;
  const glProgram = GlProgram.from({
    vertex: DEFAULT_FILTER_VERT,
    fragment: SHARP_BILINEAR_FRAG,
    name: 'mir2-sharp-bilinear-filter',
  });
  const sharpUniforms = new UniformGroup({
    uPixelWidth: { value: 1 / Math.max(1, resolution), type: 'f32' },
  });
  return new Filter({ glProgram, resolution: 1, resources: { sharpUniforms } });
}

export function createEffectBloomFilter(strength = 0.58): Filter | null {
  if (typeof document === 'undefined') return null;
  const glProgram = GlProgram.from({
    vertex: DEFAULT_FILTER_VERT,
    fragment: EFFECT_BLOOM_FRAG,
    name: 'mir2-effect-bloom-filter',
  });
  const bloomUniforms = new UniformGroup({
    uStrength: { value: strength, type: 'f32' },
  });
  return new Filter({ glProgram, resolution: 'inherit', padding: 14, resources: { bloomUniforms } });
}
