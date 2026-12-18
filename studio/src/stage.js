// The studio, the light in it, and the cameras. The room's light was baked in Blender with the host at the desk. The host and anything that moves are lit live with the same lamps, and the screens are live displays.
// Two sets share one stage: the courtroom and the judge's lounge. Only the one on air is drawn.
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
export const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), b = (x, y, z) => V(x, z, -y)                                       // Blender's axes to the web's
export const phone = /iPhone|iPad|Android/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.userAgent))
{ const m = 'color = agxDefaultContrastApprox( color );', cc = THREE.ShaderChunk    // the Blender file uses AgX with medium high contrast
  cc.tonemapping_pars_fragment = cc.tonemapping_pars_fragment.replace(m, m + '\n color = pow(max(color, vec3(0.)), vec3(1.2)); float lk = dot(color, vec3(.2126, .7152, .0722)); color = max(vec3(0.), lk + 1.06 * (color - lk));') }
const NOISE = `
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 p){return (vn(p)+.5*vn(p*2.03+7.1))/1.5;}`
const _m = new THREE.Matrix4()
/** Felt, corduroy and fur: fine grain in colour and surface that fades out before it can shimmer. sway: loose fur that trails behind the head. */
export function cloth(m, mesh, { scale = 46, bump = 1, mottle = .34, fuzz = .1, sway = null, root = .55 } = {}) {
  mesh.updateMatrix(); const loc = mesh.matrix.clone()
  m.onBeforeCompile = s => { s.uniforms.uLoc = { value: loc }; s.uniforms.uNm = { value: mesh.userData.nm = new THREE.Matrix3() }; if (sway) { s.uniforms.uSway = sway; s.uniforms.uLocInv = { value: loc.clone().invert() } }
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 uLoc;varying vec3 vObj;' + (sway ? 'uniform vec4 uSway;uniform mat4 uLocInv;' : '')).replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj=(uLoc*vec4(position,1.)).xyz;' + (sway ? `float sw=smoothstep(${root.toFixed(2)},${(root + .5).toFixed(2)},length(vObj-vec3(0.,.35,0.)));vec3 sv=vObj+sw*(uSway.xyz+.012*vec3(sin(uSway.w*1.7+vObj.y*9.),sin(uSway.w*1.3+vObj.x*11.),cos(uSway.w*1.9+vObj.y*7.)));transformed=(uLocInv*vec4(sv,1.)).xyz;` : ''))
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vObj;uniform mat3 uNm;' + NOISE + 'float gn,fd;')
      .replace('#include <color_fragment>', `#include <color_fragment>\nvec3 q=vObj*${scale.toFixed(1)};fd=1.-smoothstep(.35,1.5,length(fwidth(q)));gn=fb(q);float big=fb(vObj*9.);diffuseColor.rgb*=1.+${mottle.toFixed(2)}*((gn-.5)*1.7*max(fd,.12)+(big-.5)*.5);`)
      .replace('#include <normal_fragment_maps>', bump ? `#include <normal_fragment_maps>\nif(fd>.01){vec3 o=vec3(.4,0,0);vec3 g=vec3(fb(q+o.xyy)-gn,fb(q+o.yxy)-gn,fb(q+o.yyx)-gn)*${(bump * 1.25).toFixed(2)};vec3 gv=uNm*g;normal=normalize(normal-fd*(gv-dot(gv,normal)*normal));}` : '#include <normal_fragment_maps>')
      .replace('#include <opaque_fragment>', `float rim=pow(1.-saturate(dot(normal,normalize(vViewPosition))),3.);outgoingLight+=diffuseColor.rgb*rim*${fuzz.toFixed(2)}*(reflectedLight.directDiffuse+reflectedLight.indirectDiffuse)*8.;\n#include <opaque_fragment>`) }
  mesh.onBeforeRender = (r, sc, cam) => { if (mesh.userData.nm) mesh.userData.nm.setFromMatrix4(_m.multiplyMatrices(cam.matrixWorldInverse, mesh.parent.matrixWorld)) }
  m.customProgramCacheKey = () => ['cloth', scale, bump, mottle, fuzz, !!sway, root].join(); return m
}
export const loader = () => { const l = new GLTFLoader(); l.setMeshoptDecoder(MeshoptDecoder); return l }
const fov = lens => 2 * Math.atan(18 / lens * 9 / 16) * 180 / Math.PI
/** A camera: where it is, what it looks at, the lens, and where it drifts to. Blender's axes. ease: 1 settles in, 2 a slow push */
export const C = (p, t, lens, p2 = p, t2 = t, o = {}) => ({ p: b(...p), t: b(...t), fov: fov(lens), p2: b(...p2), t2: b(...t2), ...o })
/** Blender's XYZ turn, in the web's axes. */
export const turn = ([x, y, z]) => { const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'ZYX')); return new THREE.Quaternion(q.x, q.z, -q.y, q.w) }
/** One set: its model, its baked light, its lamps, its reflections, and the live display on its wall. */
async function loadSet(R, pm, base, id, info, small) {
  const scene = new THREE.Scene(), tl = new THREE.TextureLoader(), d = `${base}assets/${id}/`; scene.background = new THREE.Color(.004, .003, .004)
  const [g, bake, env] = await Promise.all([loader().loadAsync(d + 'set.glb'), tl.loadAsync(d + `light${small ? '_small' : ''}.webp`), new HDRLoader().loadAsync(d + 'env.hdr')]), low = { value: 1 }, glow = []; let wall = null
  bake.flipY = false; bake.colorSpace = THREE.NoColorSpace; bake.anisotropy = 8; env.mapping = THREE.EquirectangularReflectionMapping; scene.environment = pm.fromEquirectangular(env).texture; env.dispose(); scene.add(g.scene); g.scene.updateMatrixWorld(true); const parts = []; g.scene.traverse(o => o.isMesh && parts.push(o))
  for (const o of parts) { const src = o.material, n = /^(SET|GLOW|SCREEN)/.exec(o.name)?.[0] || /^(SET|GLOW|SCREEN)/.exec(o.parent?.name)?.[0]
    if (n === 'GLOW') { const c = src.emissive.clone().multiplyScalar(src.emissiveIntensity || 1); o.material = new THREE.MeshBasicMaterial({ color: c }); glow.push({ m: o.material, c, name: src.name }); continue }
    if (n === 'SCREEN') { o.material = new THREE.MeshBasicMaterial({ transparent: true, toneMapped: false, opacity: 0 }); o.renderOrder = 2; o.position.z += .035; wall = o; continue }
    const m = o.material = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness, metalness: src.metalness, map: bake, emissive: src.emissive, emissiveIntensity: src.emissiveIntensity ?? 1 })
    m.onBeforeCompile = s => { s.uniforms.uLow = low; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uLow;').replace('#include <map_fragment>', 'vec3 baked=pow(texture2D(map,vMapUv).rgb,vec3(2.4))*4.0*uLow;').replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.directDiffuse=baked;reflectedLight.indirectDiffuse=vec3(0.);reflectedLight.indirectSpecular*=uLow*mix(.2,1.,metalnessFactor);reflectedLight.directSpecular*=mix(.62,1.,metalnessFactor);') } }
  const lamps = []; let n = 0; for (const L of info.lamps) { const l = new THREE.SpotLight(new THREE.Color(...L.c), L.e / Math.PI, 0, 1.0, 1, 2), sh = n++ < (small ? 1 : 2); l.position.copy(b(...L.p)); l.target.position.copy(b(L.p[0] + L.d[0] * 5, L.p[1] + L.d[1] * 5, L.p[2] + L.d[2] * 5)); scene.add(l, l.target); if (sh) { l.castShadow = true; l.shadow.mapSize.setScalar(small ? 1024 : 2048); l.shadow.camera.near = 1; l.shadow.camera.far = 14; l.shadow.bias = -.0006; l.shadow.normalBias = .05; l.shadow.radius = 7 } l.userData.E = L.e / Math.PI; lamps.push(l) }
  let tex = null; return { id, scene, info, glow, lamps, low, wall, display(cv) { if (!wall) return; if (!tex) { tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.flipY = false; tex.anisotropy = 16; tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter; wall.material.map = tex; wall.material.opacity = 1; wall.material.color.setScalar(.93); wall.material.needsUpdate = true } tex.needsUpdate = true } }
}
export async function buildStage(canvas, base, film, CFG) {
  const R = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: !!film }); R.toneMapping = THREE.AgXToneMapping; R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap
  const pm = new THREE.PMREMGenerator(R), ids = Object.keys(CFG.sets), infos = await Promise.all(ids.map(id => fetch(base + `assets/${id}/stage.json`).then(r => r.json()))), list = await Promise.all(ids.map((id, i) => loadSet(R, pm, base, id, infos[i], phone))), sets = Object.fromEntries(list.map(s => [s.id, s])); pm.dispose()
  for (const id of ids) for (const t of CFG.sets[id].tables || []) { const m = new THREE.Mesh(new THREE.PlaneGeometry(t.w, t.d), new THREE.ShadowMaterial({ opacity: t.k ?? .3 })); m.rotation.x = -Math.PI / 2; m.position.copy(b(t.x || 0, t.y, t.z)); m.receiveShadow = true; sets[id].scene.add(m) }
  // the cameras are the ones in the Blender files. Others in show.js are built from them
  const cams = {}; for (const id of ids) sets[id].info.cams.forEach((c, i) => { const k = 6; cams[id + (i + 1)] = C(c.p, [c.p[0] + c.d[0] * k, c.p[1] + c.d[1] * k, c.p[2] + c.d[2] * k], c.lens) }); Object.assign(cams, CFG.cams(cams))
  const cam = new THREE.PerspectiveCamera(30, 16 / 9, .2, 60), _p = V(), _t = V(), S = { R, sets, cams, cam, on: ids[0], actor: null, use(id) { if (S.on === id && S.actor?.parent) return; S.on = id; if (S.actor) { sets[id].scene.add(S.actor); S.actor.position.copy(b(...sets[id].info.host)) } }, get set() { return sets[S.on] },
    mood(s) { const q = S.set, k = 1 - .42 * (s.low || 0); q.low.value = k; for (const l of q.lamps) l.intensity = l.userData.E * (.45 + .55 * k) * (CFG.lamp || 1); q.scene.environmentIntensity = (CFG.env || .9) * k; for (const g of q.glow) g.m.color.copy(g.c).multiplyScalar(s.glow ?? 1) },
    shake: 0, render(shot, t, w, h) { const c = cams[shot.cam] || cams[S.on + '1'], u = Math.min(1, Math.max(0, (t - shot.s) / Math.max(1.5, shot.e - shot.s))), e = c.ease === 1 ? 1 - (1 - u) ** 3 : c.ease === 2 ? u * u * (3 - 2 * u) : u; _p.copy(c.p).lerp(c.p2, e); _t.copy(c.t).lerp(c.t2, e); const j = c.still ? .25 : 1; _p.x += j * (.010 * Math.sin(t * .51) + .003 * Math.sin(t * 1.7)); _p.y += j * .007 * Math.sin(t * .73 + 1); _p.y += S.shake * .035 * Math.sin(t * 95); _t.y += S.shake * .03 * Math.sin(t * 83); cam.position.copy(_p); cam.up.set(0, 1, 0); cam.lookAt(_t); cam.fov = c.fov; cam.aspect = w / h; cam.updateProjectionMatrix(); R.render(S.set.scene, cam) } }
  return S
}
