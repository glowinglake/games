import * as T from 'three'
import type { MapSpec } from '../../maps.ts'
import { clamp, H } from '../../navigation.ts'
import { bank, bridgeEdgeDist, ground, smoothstep } from './elevation.ts'

const { min } = Math

export function stream(
  scene: T.Scene,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
) {
  const geo = new T.PlaneGeometry(380, H, 52, 148)
  geo.rotateX(-Math.PI / 2)
  geo.translate(750, -6, H / 2)
  const pos = geo.attributes.position
  const depths = new Float32Array(pos.count)
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i),
      z = pos.getZ(i)
    depths[i] = -bank(x, z) - 4 - ground(x, z)
  }
  geo.setAttribute('shore', new T.BufferAttribute(depths, 1))
  const time = { value: 0 }
  const water = new T.MeshPhongMaterial({ specular: 0xc2d9e8, shininess: 68 })
  water.onBeforeCompile = (shader) => {
    shader.uniforms.flowTime = time
    shader.vertexShader =
      'attribute float shore; varying vec3 stream;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\nstream=vec3(position.xz,shore);',
      )
    shader.fragmentShader =
      'uniform float flowTime; varying vec3 stream;\n' +
      shader.fragmentShader
        .replace(
          '#include <color_fragment>',
          `
      vec2 p=stream.xy;
      float t=flowTime;
      float swell=sin(p.x*.073+sin(p.y*.081-t*.6)*2.);
      float wave=sin(p.y*.39-t*2.3+swell*2.3+p.x*.063);
      float curl=sin(p.y*.81+p.x*.17-t*3.4+wave*1.2);
      float ripple=sin(p.x*.31+p.y*.56-t*2.+swell+curl*.8);
      float edge=stream.z+wave*1.25+ripple*.5;
      float shallows=1.-smoothstep(0.,36.,edge+5.*swell);
      vec3 deep=mix(vec3(.008,.062,.108),vec3(.021,.185,.226),
                    .5+.22*swell+.1*wave+.06*curl+.08*ripple);
      vec3 lagoon=mix(deep,vec3(.085,.34,.28),shallows);
      float caust=smoothstep(0.55,1.,sin(p.x*.42+t*1.2)*sin(p.y*.38-t*1.6));
      lagoon += shallows*caust*vec3(.06,.11,.09);
      float foam=(1.-smoothstep(.1,4.6,abs(edge-2.)))*smoothstep(-.65,1.,wave+ripple);
      float chop=sin(p.x*.89+sin(p.y*.5+t)*2.3+t)+sin(p.y*1.35-t*3.+p.x*.49);
      float glitter=smoothstep(2.35,3.3,wave+curl+ripple+.45*chop);
      float bridge=min(abs(p.y-277.),abs(p.y-697.));
      float fresnel=pow(1.-clamp(dot(normalize(vViewPosition),vec3(0.,1.,0.)),0.,1.),3.);
      vec3 skyRef=vec3(.22,.36,.48)*fresnel*.48;
      diffuseColor.rgb=(lagoon+skyRef+foam*vec3(.34,.47,.46)+glitter*vec3(.45,.62,.66))*
        mix(.32,1.,smoothstep(16.,36.,bridge+wave*1.4));`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `
        vec3 waterNormal=vec3(.13*ripple+.06*swell,1.,.13*curl+.1*wave);
        normal=normalize(mat3(viewMatrix)*waterNormal);`,
        )
  }
  const mesh = new T.Mesh(geo, water)
  mesh.receiveShadow = true
  scene.add(mesh)
  added.push(mesh)
  ownGeos.add(geo)
  ownMats.add(water)
  return time
}

// Shoreline-aware animated water plane driven by a DataTexture baked from map.waterDepth().
export function genericWater(
  scene: T.Scene,
  map: MapSpec,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
  ownTexs: Set<T.Texture>,
) {
  const N = 256
  const data = new Uint8Array(N * N * 4)
  for (let j = 0; j < N; j++) {
    const z = ((j + 0.5) / N) * map.h
    for (let i = 0; i < N; i++) {
      const x = ((i + 0.5) / N) * map.w
      const wd = map.waterDepth({ x, y: z })
      const dNorm = clamp((wd + 64) / 192, 0, 1)
      let bShadow = 1
      for (const b of map.bridges) {
        const bd = bridgeEdgeDist(x, z, b)
        if (bd < 18) {
          bShadow = min(bShadow, smoothstep(-4, 18, bd) * 0.62 + 0.38)
        }
      }
      const idx = (j * N + i) * 4
      data[idx] = Math.round(dNorm * 255)
      data[idx + 1] = Math.round(bShadow * 255)
      data[idx + 2] = 0
      data[idx + 3] = 255
    }
  }
  const shoreTex = new T.DataTexture(data, N, N, T.RGBAFormat)
  shoreTex.flipY = false
  shoreTex.magFilter = T.LinearFilter
  shoreTex.minFilter = T.LinearFilter
  shoreTex.wrapS = T.ClampToEdgeWrapping
  shoreTex.wrapT = T.ClampToEdgeWrapping
  shoreTex.needsUpdate = true
  ownTexs.add(shoreTex)

  const geo = new T.PlaneGeometry(map.w, map.h, 1, 1)
  geo.rotateX(-Math.PI / 2)
  geo.translate(map.w / 2, -1.1, map.h / 2)

  const palette =
    map.theme === 'coastal'
      ? {
          deep: new T.Vector3(0.012, 0.16, 0.27),
          mid: new T.Vector3(0.032, 0.28, 0.36),
          shallow: new T.Vector3(0.095, 0.44, 0.42),
        }
      : map.theme === 'summer'
        ? {
            deep: new T.Vector3(0.010, 0.11, 0.20),
            mid: new T.Vector3(0.025, 0.21, 0.29),
            shallow: new T.Vector3(0.075, 0.35, 0.31),
          }
        : map.theme === 'ruins'
          ? {
              deep: new T.Vector3(0.008, 0.078, 0.12),
              mid: new T.Vector3(0.020, 0.155, 0.18),
              shallow: new T.Vector3(0.06, 0.25, 0.22),
            }
          : {
              deep: new T.Vector3(0.014, 0.13, 0.22),
              mid: new T.Vector3(0.028, 0.23, 0.30),
              shallow: new T.Vector3(0.08, 0.33, 0.33),
            }

  const time = { value: 0 }
  const water = new T.MeshPhongMaterial({
    specular: 0x243e48,
    shininess: 38,
    transparent: true,
    depthWrite: true,
  })
  water.onBeforeCompile = (shader) => {
    shader.uniforms.flowTime = time
    shader.uniforms.shoreMap = { value: shoreTex }
    shader.uniforms.uMapSize = { value: new T.Vector2(map.w, map.h) }
    shader.uniforms.uDeep = { value: palette.deep }
    shader.uniforms.uMid = { value: palette.mid }
    shader.uniforms.uShallow = { value: palette.shallow }
    shader.vertexShader =
      'varying vec2 vWaterXZ; varying vec2 vWaterUv;\nuniform vec2 uMapSize;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vec4 wPos = modelMatrix * vec4(transformed, 1.0);
        vWaterXZ = wPos.xz;
        vWaterUv = clamp(wPos.xz / uMapSize, 0.0, 1.0);`,
      )
    shader.fragmentShader =
      `uniform float flowTime;
       uniform sampler2D shoreMap;
       uniform vec3 uDeep;
       uniform vec3 uMid;
       uniform vec3 uShallow;
       varying vec2 vWaterXZ;
       varying vec2 vWaterUv;\n` +
      shader.fragmentShader
        .replace(
          '#include <color_fragment>',
          `
      vec2 sd = texture2D(shoreMap, vWaterUv).rg;
      float depth = sd.r * 192.0 - 64.0;
      if (depth < -1.4) discard;
      float bridgeShade = sd.g;
      vec2 p = vWaterXZ;
      float t = flowTime;
      float swell = sin(p.x * 0.068 + sin(p.y * 0.075 - t * 0.55) * 2.0);
      float wave = sin(p.y * 0.34 - t * 2.1 + swell * 2.0 + p.x * 0.09);
      float curl = sin(p.y * 0.72 + p.x * 0.21 - t * 3.1 + wave * 1.1);
      float ripple = sin(p.x * 0.29 + p.y * 0.52 - t * 1.9 + swell + curl * 0.7);
      float edge = depth + wave * 1.4 + ripple * 0.55;
      float shallows = 1.0 - smoothstep(0.0, 44.0, edge + 4.5 * swell);
      vec3 deepCol = mix(uDeep, uMid, clamp(0.5 + 0.22 * swell + 0.1 * wave + 0.08 * ripple, 0.0, 1.0));
      vec3 col = mix(deepCol, uShallow, shallows);
      float caust = smoothstep(0.54, 1.0, sin(p.x * 0.38 + t * 1.2) * sin(p.y * 0.35 - t * 1.5));
      col += shallows * caust * vec3(0.055, 0.095, 0.085);
      float foam = (1.0 - smoothstep(0.2, 5.0, abs(edge - 2.2))) * smoothstep(-0.55, 1.0, wave + ripple);
      float chop = sin(p.x * 0.85 + sin(p.y * 0.48 + t) * 2.2 + t) + sin(p.y * 1.28 - t * 2.8 + p.x * 0.46);
      float glitter = smoothstep(2.45, 3.35, wave + curl + ripple + 0.45 * chop);
      float fresnel = pow(1.0 - clamp(dot(normalize(vViewPosition), vec3(0.0, 1.0, 0.0)), 0.0, 1.0), 3.2);
      vec3 skyRef = vec3(0.16, 0.28, 0.36) * fresnel * 0.26;
      diffuseColor.rgb = (col + skyRef + foam * vec3(0.25, 0.33, 0.33) + glitter * vec3(0.16, 0.24, 0.26)) * bridgeShade;
      diffuseColor.a = smoothstep(-1.2, 2.6, depth);`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `
      vec3 waterNormal = vec3(0.12 * ripple + 0.06 * swell, 1.0, 0.12 * curl + 0.09 * wave);
      normal = normalize(mat3(viewMatrix) * waterNormal);`,
        )
  }
  const mesh = new T.Mesh(geo, water)
  mesh.receiveShadow = true
  scene.add(mesh)
  added.push(mesh)
  ownGeos.add(geo)
  ownMats.add(water)
  return time
}
