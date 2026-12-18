// Shrinks the raw Blender exports for the web: thins the fur a little, then quantizes and compresses.   node tools/pack_models.mjs <work dir>
import { NodeIO } from '@gltf-transform/core'
import { EXTMeshoptCompression, KHRMeshQuantization, KHRMaterialsEmissiveStrength } from '@gltf-transform/extensions'
import { weld, simplifyPrimitive, quantize, reorder, dedup, prune } from '@gltf-transform/functions'
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer'
import fs from 'node:fs'
const W = process.argv[2] || 'work', A = 'studio/assets/'; await MeshoptEncoder.ready; await MeshoptSimplifier.ready
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization, KHRMaterialsEmissiveStrength]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder })
const KEEP = { hair: [.5, .012], lid: [1, 0], mouth: [1, 0] }
async function pack(src, dst, bits) {
  if (!fs.existsSync(src)) return console.log('skipped', src)
  const d = await io.read(src); await d.transform(dedup(), weld())
  for (const n of d.getRoot().listNodes()) { const m = n.getMesh(), k = KEEP[n.getName().split('~')[0]] || (n.getName().startsWith("body~") ? [.6, .004] : null); if (m && k) for (const p of m.listPrimitives()) if (!p.listTargets().length && p.getIndices().getCount() > 2400) simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: k[0], error: k[1] }) }
  let tri = 0; for (const m of d.getRoot().listMeshes()) for (const p of m.listPrimitives()) tri += p.getIndices().getCount() / 3
  await d.transform(prune({ keepAttributes: true, keepLeaves: true }), reorder({ encoder: MeshoptEncoder }), quantize({ quantizePosition: bits, quantizeNormal: 10, quantizeTexcoord: 16 }))
  d.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE })
  await io.write(dst, d); console.log(dst, Math.round(tri), 'triangles', (fs.statSync(dst).size / 1e6).toFixed(2), 'MB', d.getRoot().listMeshes().flatMap(m => m.listPrimitives().map(p => p.listTargets().length)).filter(Boolean).join(), 'mouth shapes')
}
for (const s of ['court', 'lounge']) { fs.mkdirSync(`${A}${s}`, { recursive: true }); await pack(`${W}/${s}/set_raw.glb`, `${A}${s}/set.glb`, 16); for (const f of ['stage.json', 'env.hdr']) if (fs.existsSync(`${W}/${s}/${f}`)) fs.copyFileSync(`${W}/${s}/${f}`, `${A}${s}/${f}`) }
await pack(`${W}/host_raw.glb`, A + 'host.glb', 14); await pack(`${W}/lounge_body_raw.glb`, A + 'lounge_body.glb', 14); fs.copyFileSync(`${W}/host.json`, A + 'host.json')
