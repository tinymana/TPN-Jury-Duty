// The vision mixer. Same segment, same cuts, every time. The numbered cameras are the ones in the Blender files.
const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296 }
export const panelAt = (seg, t) => { let r = null; for (const c of seg.cues) { if (c.s > t) break; if (c.do === 'show') r = { name: c.arg.split(' ')[0], p: seg.panels[c.arg.split(' ')[0]], at: c.s, mode: 'wall' }; if (c.do === 'hide') r = null } return r }
const SETS = { court: { main: 'court1', close: 'court2', wide: 'court3', face: 'court4', wall: 'cwall', board: 'cboard', tight: 'ctight', hand: 'cgavel', mix: ['court4', 'court1', 'court2', 'court4', 'cwall'] }, lounge: { main: 'lounge1', close: 'lounge2', wide: 'lounge3', face: 'lounge2', wall: 'lounge1', board: 'lboard', tight: 'ltight', hand: 'lounge2', mix: ['lounge1', 'lounge2', 'lounge1', 'lounge2', 'ltight'] } }
export function direct(seg) {
  const K = SETS[seg.set] || SETS.court, out = [], L = seg.lines.filter(l => l.who !== 'do'), at = k => seg.cues.find(c => c.do === k)?.s ?? null, cut = (s, cam, o = {}) => { s = Math.max(0, +s.toFixed(2)); const p = out.at(-1); if (p && s - p.s < 1.2 && !o.hard) return; if (p && p.cam === cam && !o.full && !p.full) return; if (p && s <= p.s + .05) out.pop(); out.push({ s, cam, ...o }) }
  if (seg.kind === 'opening') { const l = L[0]; return [{ s: 0, e: l.s + (l.e - l.s) * .52, cam: 'cslow' }, { s: l.s + (l.e - l.s) * .52, e: seg.drop, cam: K.close }, { s: seg.drop, e: seg.drop + 5.2, cam: K.wide, full: 'logo' }, { s: seg.drop + 5.2, e: seg.dur, cam: K.wide, full: 'ending' }] }
  const vote = at('vote') ?? 1e9, shut = at('close') ?? 1e9; let n = 0, P = false; cut(0, seg.kind === 'welcome' || seg.kind === 'bye' ? K.wide : seg.kind === 'hearing' ? K.wide : K.main)
  for (const e of [...L.map((l, i) => ({ at: l.s, l, i })), ...seg.cues.map(c => ({ at: c.s, c }))].sort((a, b) => a.at - b.at)) {
    if (e.c) { const c = e.c, d = +c.arg || 0
      if (c.do === 'show') { P = true; cut(c.s - .05, K.board, { hard: 1 }) } if (c.do === 'hide') { P = false; cut(c.s + .1, K.face, { hard: 1 }) } if (c.do === 'tally') cut(c.s, K.wall, { hard: 1 }); if (c.do === 'over') cut(c.s - .25, K.close, { hard: 1 }); if (c.do === 'vote') cut(c.s, K.wall, { hard: 1 }); if (c.do === 'close') cut(c.s - .05, K.hand, { hard: 1 })
      if (c.do === 'beat' && d >= .9 && !P) { if (d < 4) cut(c.s + .05, K.tight); else { const r = hash(seg.id + c.s); cut(c.s + .2, r < .5 ? K.main : K.wide); cut(c.s + d * .55, r < .35 ? K.hand : K.face) } } continue }
    const l = e.l, r = hash(seg.id + e.i), d = l.e - l.s; if (P) { if (l.look === 'cam' && d > 1.6) cut(l.s + .4, K.wall); continue }
    if (l.s > shut && l.s < shut + 30 && seg.cues.some(c => c.do === 'close')) { cut(l.s - .1, r < .5 ? K.face : K.main); continue }
    if (l.act === 'gavel' && seg.set !== 'lounge') cut(l.s - .55, d < 2.4 ? K.close : K.main, { hard: 1 }); else if (l.mood === 'whisper' || l.mood === 'tender') cut(l.s - .1, K.tight); else if (l.mood === 'disbelief' || l.mood === 'grand') cut(l.s - .1, K.close); else if (n++ % 2 || d > 5) cut(l.s - .1, K.mix[Math.floor(r * 5)]); if (d > 6.2) cut(l.s + d * .55, r < .5 ? K.face : K.main) }
  return out.map((s, i) => ({ ...s, e: out[i + 1]?.s ?? seg.dur }))
}
export const shotAt = (S, t) => { let a = S[0]; for (const s of S) if (s.s <= t) a = s; return a }
