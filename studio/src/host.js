// Judge Grudge. His rig is the one in the Blender file: the same nine controls, the same numbers behind them.
import * as THREE from 'three'
import { loader, cloth, turn } from './stage.js'
const clamp = (x, a = 0, z = 1) => Math.min(z, Math.max(a, x)), FELT = { scale: 120, bump: .8, mottle: .28, fuzz: .05 }, WEAVE = { scale: 92, bump: .9, mottle: .30, fuzz: .05 }
const KIND = { Apricot_fleece: FELT, Warm_fleece: FELT, Socket: FELT, Ear_shadow: FELT, Ear_shadow_001: FELT, Tongue: FELT, Tabs: { ...WEAVE, scale: 150, bump: .5 }, Gabardine: WEAVE, Yoke: WEAVE }
/** Hair is lit as one soft mass instead of strand by strand, so it never sparkles */
const soft = (m, o) => { o.geometry.computeBoundingBox(); const c = o.geometry.boundingBox.getCenter(new THREE.Vector3()), r = o.geometry.boundingBox.getSize(new THREE.Vector3()).length() / 2; m.onBeforeCompile = s => { s.uniforms.uMid = { value: c }; s.uniforms.uR = { value: r }; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform vec3 uMid;uniform float uR;').replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nobjectNormal=normalize(objectNormal*.35+normalize(position-uMid));'); s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', 'vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;') }; m.customProgramCacheKey = () => 'hair' }
// the range of each control, from the Blender file
export const RANGE = { Talk: [0, 1], Blink: [0, 1], Nod: [-.235, .235], Turn: [-.53, .53], Tilt: [-.26, .26], 'Side eye': [-1, 1], Brow: [-1, 1], Skeptic: [-1, 1], Gavel: [0, 1] }
export async function loadHost(base) {
  const [g, body, I] = await Promise.all([loader().loadAsync(base + 'assets/host.glb'), loader().loadAsync(base + 'assets/lounge_body.glb'), fetch(base + 'assets/host.json').then(r => r.json())]), root = g.scene, J = {}, lips = []
  const dress = r => r.traverse(o => { if (!o.isMesh) return; const nm = o.name.includes('~') ? o.name : o.parent.name, [kind, mat] = nm.split('~'), src = o.material, m = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness ?? .7, metalness: src.metalness ?? 0, side: kind === 'body' || kind === 'lid' ? 0 : 2 }); if (kind === 'mouth') lips.push(o); o.frustumCulled = false; o.receiveShadow = true; o.castShadow = kind === 'body' || kind === 'lid' || kind === 'hair' && /Head$/.test(nm) && /f9f0e7/.test(mat)
    if (mat === 'Catchlight') { o.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.7, 1.7, 1.7) }); o.castShadow = false; return } if (mat === 'Inside') { o.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(.010, .0010, .0030), side: 2 }); return }
    if (mat === 'Eye') { m.roughness = .25; m.metalness = 0 } if (mat === 'Pupil') { m.roughness = .16; m.metalness = 0 } if (mat === 'Brass') m.envMapIntensity = 1.3; if (kind === 'hair') { m.roughness = .7; m.envMapIntensity = .6; soft(m, o); o.receiveShadow = false }
    const c = KIND[mat]; if (c) { m.roughness = 1; m.envMapIntensity = .3; cloth(m, o, c) } o.material = m })
  dress(root); dress(body.scene); root.traverse(o => { const m = /^J_(\w+)$/.exec(o.name.trim()); if (m) J[m[1]] = o })
  // what he wears in court, and what he wears in the armchair. The head is shared
  const court = J.Root.children.filter(o => !/^J_/.test(o.name) || o === J.GavelArm).filter(o => o !== J.Head), lounge = new THREE.Group(); let lr = body.scene; body.scene.traverse(o => { if (o.name === 'J_Root') lr = o }); lounge.add(...[...lr.children]); J.Root.add(lounge); lounge.visible = false
  const R0 = {}; for (const k in I.drive) R0[k] = { p: J[k].position.clone(), q: J[k].quaternion.clone() }; const rp = J.Root.position.clone()
  const num = e => { const m = /^(?:(-?[\d.]+)\+)?(-?[\d.]*)\*?v$/.exec(e); return m[2] === '' ? 1 : m[2] === '-' ? -1 : +m[2] }, D = Object.entries(I.drive).map(([j, L]) => [j, L.map(([path, axis, e, name]) => [path, axis, num(e), name])]), C = {}
  /** c: the Blender controls. extra: breathing and a little life in the gaze that the drivers don't have */
  function pose(c, x = {}) {
    for (const k in RANGE) C[k] = clamp(c[k] || 0, ...RANGE[k])
    for (const [j, L] of D) { const e = [0, 0, 0], o = J[j], r = R0[j]; o.position.copy(r.p); for (const [path, axis, k, name] of L) { const v = k * C[name]; if (path === 'location') o.position.y += v; else e[axis] += v } if (/^Gaze/.test(j)) e[0] += clamp(x.gy || 0, -1, 1) * .16; if (/^Brow/.test(j)) e[1] += (j === 'Brow_L' ? 1 : -1) * (x.soft || 0) * .20; if (j === 'WristRoll') e[2] += x.wrist || 0; if (j === 'GavelArm') { e[0] += x.arm || 0; e[2] += x.swing || 0 } o.quaternion.copy(r.q).multiply(turn(e)) }
    J.Head.position.y += (x.breathe || 0) + (x.bob || 0); J.Head.position.z += x.crane || 0; J.Root.position.copy(rp); J.Root.rotation.set(x.lean || 0, 0, x.sway || 0); J.Root.scale.set(1, 1 + (x.breathe || 0) * .25, 1); for (const l of lips) if (l.morphTargetInfluences) l.morphTargetInfluences[0] = C.Talk
  }
  return { root, J, pose, I, wear(set) { const L = set === 'lounge'; lounge.visible = L; for (const o of court) o.visible = !L } }
}
