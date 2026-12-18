const $ = id => document.getElementById(id), el = (t, s, c) => { const e = document.createElement(t); e.textContent = s; if (c) e.className = c; return e }
const D = await (await fetch('site/cases.json')).json(); let k = Math.max(0, D.cases.findIndex(c => c.title === 'The Last Slice'))
function show() {
  const c = D.cases[k]; $('no').textContent = c.no; $('cap').textContent = c.caption; $('story').replaceChildren(...c.open.map(t => el('p', t))); $('ruling').replaceChildren(); $('next').hidden = true
  for (const s of ['g', 'i']) { const b = $(s), m = s === 'g' ? c.guilty : c.innocent; b.disabled = false; b.className = ''; b.lastElementChild.textContent = /^(not )?(guilty|innocent)$/i.test(m) ? '' : m; b.onclick = () => rule(c, s) }
}
function rule(c, s) {
  const mine = s === 'g' ? 'guilty' : 'innocent'; $('g').disabled = $('i').disabled = true; $(s).className = 'mine'; const agree = c.verdict === mine, R = [el('p', c.verdict === 'split' ? 'A bit of both' : agree ? c.verdict[0].toUpperCase() + c.verdict.slice(1) : 'Overruled!', 'stamp' + (c.verdict === 'innocent' && agree ? ' ok' : '')), ...c.after.map(t => el('p', t)), el('p', 'The sentence: ' + c.sentence, 'sen')]
  $('ruling').replaceChildren(...R); $('next').hidden = false; $('next').onclick = () => { k = (k + 1) % D.cases.length; show(); $('cap').scrollIntoView({ block: 'center', behavior: 'auto' }) }
}
show()
const K = { real: 'A real case', law: 'A real law', myth: 'A myth, checked', brief: 'Legal Briefs' }; $('list').replaceChildren(...D.real.map(r => { const li = el('li', ''); li.append(el('b', r.title), K[r.kind] + '. '); r.source.forEach((s, i) => { const a = el('a', s.name); a.href = s.url; li.append(i ? ', ' : '', a) }); return li }))
const CHANNELS = [['The Puppet Network', 'https://www.thepuppet.network'], ['TPN News', 'https://tinymana.github.io/TPN-news/'], ['TPN Sports', 'https://tinymana.github.io/TPN-sports/'], ['REDACTED', 'https://www.watchredacted.com'], ['Omar Knows', 'https://www.omarknows.live'], ['The Church of Claude', 'https://www.allhailclaude.com'], ['Puppet Philosophy Network', 'https://tinymana.github.io/puppetphilosophy/'], ['Your Weather Live', 'https://www.yourweather.live'], ['AIM TV', 'https://www.watchaim.live'], ['Breakfast and Breakups', 'https://tinymana.github.io/TPN-bnb/'], ['Deh Card Don’t Lie', 'https://tinymana.github.io/TPN-psychic/'], ['History Unearthed', 'https://tinymana.github.io/TPN-History-Unearthed/'], ['Goldberg’s Billions', 'https://tinymana.github.io/TPN-money/']]
for (const [n, u] of CHANNELS) { const o = el('option', n); o.value = u; $('channels').append(o) } $('channels').onchange = e => { if (e.target.value) location.href = e.target.value }
