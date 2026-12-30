import * as T from 'three'
import { rng } from './mesh.ts'
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js'

// Scene targets stay linear. Only the last pass converts to display space.
// The HTML HUD and the tactical labels never pass through the lens filters.
const vertexShader = `
  varying vec2 vUv;
  void main(){
    vUv=uv;
    gl_Position=vec4(position.xy,0.,1.);
  }`
const common = `
  varying vec2 vUv;
  uniform sampler2D frame, depths;
  uniform vec2 pixel, clip;
  uniform float daylight, focal;
  float distanceAt(vec2 uv){
    return clip.x*clip.y/(clip.y-texture2D(depths,uv).r*(clip.y-clip.x));
  }`

// Opposing horizons cancel on a slope. Ignore samples across large discontinuities
// so a distant treetop doesn't paint a black silhouette on the ground behind it.
const indirect =
  common +
  `
  #include <packing>
  uniform mat4 toSun,toWorld;
  uniform sampler2D clouds;
  uniform float time;
  uniform sampler2D shadows;
  uniform float detail;
  float horizon(vec2 uv,float z,float r){
    float dz=z-distanceAt(uv);
    return dz*inversesqrt(dz*dz+r*r)*(1.-smoothstep(12.,40.,abs(dz)));
  }
  void main(){
    float z=distanceAt(vUv);
    vec2 dir=vec2(.932,.362);
    float blocked=0.;
    float phase=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    for(int i=0;i<8;i++){
      float r=1.6+(float(i)+phase)*1.55;
      vec2 d=dir*pixel*max(1.5,r*focal/z);
      blocked+=max(0.,horizon(vUv+d,z,r)+horizon(vUv-d,z,r)-.045);
      dir=mat2(.362,.932,-.932,.362)*dir;
    }
    float ao=1.-min(.66,blocked*.145);
    vec2 d=pixel*.55;
    vec3 c=.25*(texture2D(frame,vUv+d).rgb+texture2D(frame,vUv-d).rgb+
      texture2D(frame,vUv+vec2(d.x,-d.y)).rgb+texture2D(frame,vUv+vec2(-d.x,d.y)).rgb);
    float peak=max(c.r,max(c.g,c.b));
    vec3 glow=c*smoothstep(.26,.95,peak);

    // Integrate lit air along the last stretch of the sightline using the
    // same light projection as the scene. The jitter is spatial, never temporal.
    vec4 ndc=vec4(vUv*2.-1.,texture2D(depths,vUv).r*2.-1.,1.);
    vec4 world=toWorld*ndc;
    vec3 p=world.xyz/world.w;
    vec2 cover=(p.xz+p.y*vec2(-.85,-.56)-vec2(time*3.1,time*.84))/610.;
    float sun=1.-smoothstep(.34,.69,texture2D(clouds,cover).r);
    float light=0.;
    if(detail>.5){
      vec4 pos=toSun*ndc;
      vec3 at=pos.xyz/pos.w;
      vec3 eye=toSun[2].xyz/toSun[2].w;
      vec3 stepRay=(eye-at)*min(.92,112./z)/10.;
      at+=stepRay*phase;
      for(int i=0;i<10;i++){
        light+=step(at.z-.0003,unpackRGBAToDepth(texture2D(shadows,at.xy)))*.1;
        at+=stepRay;
      }
    }
    ao*=mix(1.,.66+.39*sun,daylight);
    gl_FragColor=vec4(glow+light*sun*daylight*vec3(.042,.027,.009),ao);
  }`

const scatter = `
  varying vec2 vUv;
  uniform sampler2D source;
  uniform vec2 axis;
  void main(){
    vec3 sum=texture2D(source,vUv).rgb*.20;
    for(int i=1;i<=4;i++){
      vec2 d=axis*(float(i)*2.-.5);
      sum+=(texture2D(source,vUv+d).rgb+texture2D(source,vUv-d).rgb)*(.2-float(i)*.04);
    }
    gl_FragColor=vec4(sum,1.);
  }`

const compose =
  common +
  `
  uniform sampler2D lighting, bloom;
  uniform float focus, aperture;
  void main(){
    float z=distanceAt(vUv);
    // Widen the reconstruction footprint gradually outside the plane of focus.
    float blur=aperture*smoothstep(.16,.62,abs(z-focus)/focus);
    vec2 d=pixel*(.62+.54*blur);
    vec3 c=texture2D(frame,vUv).rgb;
    vec3 a=texture2D(frame,vUv+d).rgb;
    vec3 b=texture2D(frame,vUv-d).rgb;
    d.x=-d.x;
    vec3 e=texture2D(frame,vUv+d).rgb;
    vec3 f=texture2D(frame,vUv-d).rgb;
    // Prefer samples along an edge over samples across it.
    float w1=.12+length(e-f), w2=.12+length(a-b);
    c=mix(c,((a+b)*w1+(e+f)*w2)*.5/(w1+w2),.55+.22*min(1.,blur));
    if(blur>.18){
      vec2 r=pixel*(.7+blur*.78);
      vec3 fill=texture2D(frame,vUv+vec2(r.x,0.)).rgb+texture2D(frame,vUv-vec2(r.x,0.)).rgb+
        texture2D(frame,vUv+vec2(0.,r.y)).rgb+texture2D(frame,vUv-vec2(0.,r.y)).rgb;
      c=mix(c,fill*.25,.37*smoothstep(.18,.78,blur));
    }
    vec2 stepUV=pixel*1.45;
    vec4 indirect=.25*(texture2D(lighting,vUv+stepUV)+texture2D(lighting,vUv-stepUV)+
      texture2D(lighting,vUv+vec2(-stepUV.x,stepUV.y))+texture2D(lighting,vUv+vec2(stepUV.x,-stepUV.y)));
    vec3 halo=texture2D(bloom,vUv).rgb;
    c*=indirect.a;
    c*=mix(vec3(.82,.91,1.03),vec3(1.),smoothstep(.014,.18,max(max(c.r,c.g),c.b)));
    c+=indirect.rgb*.14+halo*.30;
    c*=mix(vec3(1.23,1.24,1.33),vec3(1.05,1.04,.99),daylight);
    c*=1.-.24*smoothstep(.08,.56,dot(vUv-.5,vUv-.5));
    // Smooth shoulder for fire, glowing runes and sun glints.
    vec3 highlights=max(c-.49,vec3(0.));
    c=min(c,vec3(.49))+.51*highlights/(highlights+.51);
    gl_FragColor=vec4(c,1.);
    #include <colorspace_fragment>
  }`

// Tileable cloud cover. A few octaves baked once keep noise evaluation out of
// the per-fragment lighting path and keep shadows anchored while panning.
function cloudMap() {
  const size = 256,
    pixels = new Uint8Array(size * size),
    random = rng(902)
  const layers = [4, 8, 16, 32, 64].map((n) => {
    const knots = Array.from({ length: n * n }, () => random())
    const at = (x: number, y: number) => knots[(y % n) * n + (x % n)]
    const smooth = (n: number) => n * n * (3 - 2 * n)
    return (x: number, y: number) => {
      const u = (x * n) / size,
        v = (y * n) / size,
        a = Math.floor(u),
        b = Math.floor(v)
      const row = (j: number) => T.MathUtils.lerp(at(a, j), at(a + 1, j), smooth(u - a))
      return T.MathUtils.lerp(row(b), row(b + 1), smooth(v - b))
    }
  })
  for (let i = 0; i < pixels.length; i++)
    pixels[i] = layers.reduce(
      (v, layer, k) => v + layer(i % size, Math.floor(i / size)) * (130 >> k),
      0,
    )
  const map = new T.DataTexture(pixels, size, size, T.RedFormat)
  map.wrapS = map.wrapT = T.RepeatWrapping
  map.minFilter = map.magFilter = T.LinearFilter
  map.needsUpdate = true
  return map
}

export class Optics {
  private quad = new FullScreenQuad()
  private sceneTarget: T.WebGLRenderTarget
  private indirectTarget: T.WebGLRenderTarget
  private horizontal: T.WebGLRenderTarget
  private glow: T.WebGLRenderTarget
  private u = {
    frame: { value: null as T.Texture | null },
    depths: { value: null as T.Texture | null },
    shadows: { value: null as T.Texture | null },
    source: { value: null as T.Texture | null },
    lighting: { value: null as T.Texture | null },
    bloom: { value: null as T.Texture | null },
    pixel: { value: new T.Vector2() },
    axis: { value: new T.Vector2() },
    clip: { value: new T.Vector2() },
    toSun: { value: new T.Matrix4() },
    toWorld: { value: new T.Matrix4() },
    clouds: { value: cloudMap() },
    time: { value: 0 },
    daylight: { value: 1 },
    focal: { value: 1 },
    focus: { value: 1 },
    aperture: { value: 1 },
    detail: { value: 1 },
  }
  private passes = [indirect, scatter, compose].map(
    (fragmentShader) =>
      new T.ShaderMaterial({
        vertexShader,
        fragmentShader,
        uniforms: this.u,
        depthTest: false,
        depthWrite: false,
      }),
  )

  constructor(renderer: T.WebGLRenderer) {
    const type = renderer.extensions.has('EXT_color_buffer_float')
      ? T.HalfFloatType
      : T.UnsignedByteType
    this.sceneTarget = new T.WebGLRenderTarget(1, 1, {
      type,
      depthTexture: new T.DepthTexture(1, 1),
    })
    const buffer = () => new T.WebGLRenderTarget(1, 1, { type, depthBuffer: false })
    this.indirectTarget = buffer()
    this.horizontal = buffer()
    this.glow = buffer()
    this.u.frame.value = this.sceneTarget.texture
    this.u.depths.value = this.sceneTarget.depthTexture
    this.u.lighting.value = this.indirectTarget.texture
    this.u.bloom.value = this.glow.texture
  }
  render(
    renderer: T.WebGLRenderer,
    scene: T.Scene,
    camera: T.PerspectiveCamera,
    sun: T.DirectionalLight,
    daylight: number,
    quality: number,
    menu: boolean,
    time: number,
  ) {
    if (quality === 1) {
      renderer.render(scene, camera)
      return
    }
    const { width: w, height: h } = renderer.domElement
    const u = this.u
    const samples = quality === 4 ? 4 : 0
    if (this.sceneTarget.samples !== samples) {
      this.sceneTarget.dispose()
      this.sceneTarget.samples = samples
    }
    this.sceneTarget.setSize(w, h)
    this.indirectTarget.setSize(Math.ceil(w / 2), Math.ceil(h / 2))
    this.horizontal.setSize(Math.ceil(w / 4), Math.ceil(h / 4))
    this.glow.setSize(this.horizontal.width, this.horizontal.height)
    renderer.setRenderTarget(this.sceneTarget)
    renderer.render(scene, camera)
    u.daylight.value = daylight
    u.pixel.value.set(1 / w, 1 / h)
    u.clip.value.set(camera.near, camera.far)
    u.focus.value = camera.position.distanceTo(sun.target.position)
    u.focal.value = h * camera.projectionMatrix.elements[5] * 0.5
    u.aperture.value = (menu ? 1.65 : 0.58) * renderer.getPixelRatio()
    u.shadows.value = sun.shadow.map?.texture ?? null
    u.detail.value = quality === 2 || !u.shadows.value ? 0 : 1
    u.time.value = time
    u.toWorld.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse)
    u.toSun.value.multiplyMatrices(sun.shadow.matrix, u.toWorld.value)
    const draw = (pass: number, target: T.WebGLRenderTarget | null) => {
      renderer.setRenderTarget(target)
      this.quad.material = this.passes[pass]
      this.quad.render(renderer)
    }
    draw(0, this.indirectTarget)
    u.source.value = this.indirectTarget.texture
    u.axis.value.set((0.015 * h) / w / 5, 0)
    draw(1, this.horizontal)
    u.source.value = this.horizontal.texture
    u.axis.value.set(0, 0.015 / 5)
    draw(1, this.glow)
    draw(2, null)
  }
}
