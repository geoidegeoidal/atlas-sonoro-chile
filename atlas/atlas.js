// The atlas: one song at a time fills the screen, as in the film it builds on. Chile, at the edge, is the navigation: down is south.
const $ = id => document.getElementById(id), root = document.documentElement, canvas = $('gl'), painter = createPainter(canvas);
const slug = b => b.name.normalize('NFD').replace(/[^\w\s-]/g, '').toLowerCase().replace(/\s+/g, '-');
const remembered = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
for (const b of BIRDS) b.phrases = phrasesOf(b);
// Plate 1 is the northernmost bird, and the atlas runs in that order
const plates = numbered(BIRDS), forms = [...BIRDS].sort((a, b) => plates.get(a) - plates.get(b)).map((bird, i) => ({ bird, no: i + 1, slug: slug(bird) }));
const plate = form => String(form.no).padStart(3, '0'), within = (v, low = 0, high = 1) => Math.max(low, Math.min(high, v));

let lang = remembered.get('atlas-language') ?? (navigator.language.startsWith('es') ? 'es' : 'en'), say = WORDS[lang] ?? WORDS.en;
let at = -1, cur = null, old = null, way = 1, slide = 1, clock = -.4, paused = false, sound = true, song = null, met = false, coarse = false, turn = .6, tilt = .38, rested = 0, drag = null, late = +remembered.get('atlas-late') || 0;
const view = { center: [0, 0, 0], far: 3 };

// Text
const make = (tag, text = '', props = {}) => Object.assign(document.createElement(tag), { textContent: text }, props), link = (text, href) => make('a', text, { href });
const number = (v, digits = 0) => v.toLocaleString(lang === 'es' ? 'es-CL' : 'en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const khz = hz => `${number(hz / 1000, hz < 1000 ? 2 : 1)} kHz`, degrees = lat => `${number(Math.abs(lat))}° S`, between = (a, b) => say.between.replace('{a}', a).replace('{b}', b);
const called = b => lang === 'es' ? b.name : b.english, other = b => lang === 'es' ? b.english : b.name;
const bare = text => plainCredit(text).replace(/, uploaded by .*/, '');
/** "Name, CC BY-NC" out of "(c) Name, some rights reserved (CC BY-NC)". */
const signed = text => { const t = bare(text), m = t.match(/^\(c\) (.*?), .*\((CC [A-Z-]+)\)/); return m ? `${m[1]}, ${m[2]}` : t; };
/** The same, with the licence as a link. */
function licensed(text) { const t = bare(text), m = t.match(/^\(c\) (.*?), .*\((CC ([A-Z-]+))\)/); return m ? [`${m[1]}, `, link(m[2], `https://creativecommons.org/licenses/${m[3].toLowerCase()}/4.0/`)] : [t]; }
const soundPage = b => `https://www.inaturalist.org/observations/${b.id}`, photoPage = b => `https://www.inaturalist.org/photos/${b.photo.url.match(/photos\/(\d+)/)[1]}`;

/** The form of a bird, made the first time it is shown. The numbers beside its points are written the way the language writes them. */
function shaped(form) {
  if (!form.mesh) { const shape = buildShape(form.bird); form.points = shape.points; form.whole = frameOf(shape.points, 1e6); form.mesh = painter.add(shape, lang === 'es'); }
  return form;
}

// Chile at the edge: a dot for each bird where it was recorded. It shows where we are, where the bird lives, and takes us anywhere.
const dots = [];
for (const form of forms) {
  const home = [mapX(form.bird.lon), mapY(form.bird.lat)]; let [x, y] = home;
  for (let k = 1; dots.some(d => Math.hypot(d.x - x, d.y - y) < .3); k++) { x = home[0] + Math.cos(k * 2.4) * Math.sqrt(k) * .08; y = home[1] + Math.sin(k * 2.4) * Math.sqrt(k) * .08; } // birds recorded in one place sit side by side
  dots.push({ x, y, form });
}
$('rail').innerHTML = `<clipPath id="band"><rect id="range" x="-3" width="16"/></clipPath><path d="${chilePath}"/><path class="reach" clip-path="url(#band)" d="${chilePath}"/>${dots.map(d => `<circle cx="${d.x}" cy="${d.y}" r=".1"/>`).join('')}<circle id="halo" r=".62"/><circle id="now" r=".24"/>`;
/** The dot the pointer means. Height counts more than side: the country is a scroll bar. */
function onRail(e) {
  const m = $('rail').getScreenCTM(), x = (e.clientX - m.e) / m.a, y = (e.clientY - m.f) / m.d; let best = dots[0], far = 1e9;
  for (const d of dots) { const gap = Math.hypot((d.x - x) * .5, d.y - y); if (gap < far) { far = gap; best = d; } }
  return best;
}
function tip(d) {
  if (!d) { $('tip').style.opacity = 0; return; }
  const r = $('rail').getBoundingClientRect(), m = $('rail').getScreenCTM(); $('tip').replaceChildren(called(d.form.bird), make('small', `${d.form.bird.place} · ${degrees(d.form.bird.lat)}`));
  $('tip').style.opacity = 1; $('tip').style.transform = `translate(${r.left - innerWidth - 14}px, ${m.f + d.y * m.d}px) translateY(-50%)`;
}
$('rail').onpointermove = e => tip(onRail(e)); $('rail').onpointerleave = () => tip(null);
$('rail').onpointerdown = e => { $('rail').setPointerCapture(e.pointerId); go(forms.indexOf(onRail(e).form)); };

// The scale says which colour is which pitch. A bracket marks the part of it this bird sings in.
const LOW = octave(300), HIGH = octave(9000), high = hz => within((octave(hz) - LOW) / (HIGH - LOW));
$('scale').style.background = `linear-gradient(to top, ${STOPS.map(([o, ...c]) => `rgb(${c.join(' ')}) ${(high(1000 * 2 ** o) * 100).toFixed(1)}%`).join(', ')})`;
$('figpoints').innerHTML = [[150, 160, '#ff5c34'], [184, 146, '#ff5c34'], [224, 106, '#ffc42e'], [234, 72, '#4af0b2'], [204, 78, '#4af0b2'], [170, 112, '#ffc42e']].map(([x, y, c]) => `<path fill="#000" stroke="${c}" stroke-width="2.5" d="M${x - 5} ${y - 5}h10v10h-10z"/>`).join('');

/** Everything written on the page, in the language chosen. */
function translate() {
  root.lang = lang;
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = say[e.dataset.t];
  for (const e of document.querySelectorAll('[data-t-label]')) e.setAttribute('aria-label', say[e.dataset.tLabel]);
  [...$('read').querySelectorAll('dt')].forEach((e, i) => { e.textContent = say.read[i]; });
  $('tongue').textContent = say.other; $('find').placeholder = say.search; $('what').textContent = say.what.replace('{n}', forms.length);
  $('based').innerHTML = say.based; $('sources').innerHTML = `${say.sources} ${say.caveat}`; $('made').innerHTML = say.made; $('sample').textContent = number(.48, 2); $('sample2').textContent = number(3.2, 1);
  for (const e of $('scale').querySelectorAll('span')) e.remove();
  for (const k of [.5, 1, 2, 4, 8]) { const e = make('span', `${number(k, k < 1 ? 1 : 0)}${k === 8 ? ' kHz' : ''}`); e.style.bottom = `${high(k * 1000) * 100}%`; $('scale').append(e); }
  $('credits').replaceChildren(...forms.map(f => { const b = f.bird, li = make('li'); li.append(`${plate(f)} ${called(b)}. `, link(say.soundLink, soundPage(b)), ': ', ...licensed(b.credit), '. ', link(say.photoLink, photoPage(b)), ': ', ...licensed(b.photo.credit), '.'); return li; }));
  delay(); names(); if (cur) label(); measure();
}
$('tongue').onclick = () => {
  lang = lang === 'es' ? 'en' : 'es'; say = WORDS[lang]; remembered.set('atlas-language', lang);
  for (const f of forms) f.mesh = null; old = null; shaped(cur); translate(); // the numbers beside the points change their comma, so the forms are made again
};
function delay() { $('delay').value = late; $('ms').textContent = `${number(late / 1000, 2)} ${say.seconds}`; if (song) song.late = late / 1000; }
$('delay').oninput = () => { late = +$('delay').value; remembered.set('atlas-late', late); delay(); };

// The caption of the bird on screen: its whole photograph, its name, a few lines and its facts
const part = (name, value) => { const e = make('div'), d = make('dd'); if (typeof value === 'string') d.textContent = value; else d.innerHTML = value.svg; e.append(make('dt', name), d); return e; };
function label() {
  const b = cur.bird, all = cur.points.map(q => q.hz).sort((x, y) => x - y), from = all[Math.floor(all.length * .03)], to = all[Math.floor(all.length * .97)], most = Math.max(...b.months);
  document.title = `${called(b) === say.name ? '' : `${called(b)}. `}${say.name}: ${say.title}`; $('no').textContent = `${plate(cur)} / ${forms.length}`; $('name').textContent = called(b); $('latin').replaceChildren(make('i', b.latin), ` · ${other(b)}`);
  $('place').textContent = `${b.place} · ${degrees(b.lat)} · ${new Date(`${b.date}T12:00`).toLocaleDateString(lang, { month: 'long', year: 'numeric' })}`;
  $('photo').alt = called(b); $('by').textContent = say.credit.replace('{p}', signed(b.photo.credit)).replace('{s}', signed(b.credit)); $('note').textContent = b.note[lang];
  const status = [say.origins[b.origin], say.levels[b.iucn], b.chile && b.chile !== b.iucn && say.inChile.replace('{s}', say.levels[b.chile])].filter(Boolean).join('. ');
  const months = { svg: `<svg viewBox="0 0 144 40" preserveAspectRatio="none" role="img" aria-label="${say.seen}">${b.months.map((v, i) => `<rect class="${v < most * .1 ? 'quiet' : ''}" x="${i * 12 + 2}" width="8" y="${27 - Math.max(1, v / most * 26)}" height="${Math.max(1, v / most * 26)}"/><text x="${i * 12 + 6}" y="38">${say.months[i]}</text>`).join('')}</svg>` };
  $('data').replaceChildren(...[between(degrees(b.reach[0]), degrees(b.reach[1])), number(b.seen), status, b.family, between(khz(from).replace(' kHz', ''), khz(to)), months].map((value, i) => part(say.facts[i], value)));
  $('voice').style.bottom = `${high(from) * 100}%`; $('voice').style.height = `${Math.max(1.5, (high(to) - high(from)) * 100)}%`;
}

/** Shows the bird at place `n`. Going south, the new song rises from below and the old one leaves upward. */
function go(n, quiet = false) {
  n = within(n, 0, forms.length - 1); if (n === at) return;
  way = n >= at ? 1 : -1; old = cur; at = n; cur = shaped(forms[n]); slide = old && !still ? 0 : 1; clock = -.4; rested = 0; paused = false; Object.assign(view, { center: [...cur.whole.center], far: 3 });
  const b = cur.bird, d = dots[n]; for (const id of ['now', 'halo']) { $(id).setAttribute('cx', d.x); $(id).setAttribute('cy', d.y); }
  $('range').setAttribute('y', mapY(b.reach[0]) - .1); $('range').setAttribute('height', Math.max(.7, b.reach[0] - b.reach[1] + .2)); // the coast lights up where the bird is reported
  $('photo').classList.remove('here'); $('photo').onload = e => e.target.classList.add('here'); $('photo').src = b.photo.url; // never the bird before
  label(); $('rest').scrollTop = 0; history.replaceState(null, '', `#${cur.slug}`); if (!quiet) met = true; // a new bird is read from its first line
  song?.pause(); song = null; if (sound) sing(0);
  for (const e of $('names').querySelectorAll('[aria-current]')) e.removeAttribute('aria-current'); cur.entry?.setAttribute('aria-current', 'true');
}
const wanted = () => { try { return decodeURIComponent(location.hash.slice(1)); } catch { return ''; } };
addEventListener('hashchange', () => { const n = forms.findIndex(f => f.slug === wanted()); if (n >= 0) go(n, true); }); // an address typed or followed

// Sound is on from the start. A browser only lets it out after a click, a tap or a key, so until then the song is drawn in silence
// and the line under it asks for a click. The first gesture of any kind, anywhere, lets the sound out.
function sing(from) { song = new Song(cur.bird); song.late = late / 1000; song.play(Math.max(0, from)); }
function hear(on) { sound = on; $('sound').setAttribute('aria-pressed', on); song?.pause(); song = null; if (on && !paused) sing(Math.min(clock, songLength(cur.bird) - .1)); }
function wake() { if (!sound || paused || !song?.blocked) return false; song.blocked = false; song.play(within(clock, 0, songLength(cur.bird) - .1)); met = true; return true; }
for (const gesture of ['pointerup', 'touchend', 'click']) addEventListener(gesture, e => { if (e.target !== $('sound')) wake(); }); // browsers differ in which of these may start sound
// While the browser holds the sound back the button lets it out, instead of turning it off: also after the last song has ended in silence.
$('sound').onclick = () => { if (wake()) return; if (sound && paused && song?.blocked) return pause(false); hear(!sound); };
function pause(on = !paused) {
  paused = on; if (on) return song?.pause();
  if (clock >= songLength(cur.bird)) clock = -.2;
  if (sound) { if (song) song.play(Math.max(0, clock)); else sing(clock); }
}
$('more').onclick = () => { measure(); const on = root.classList.toggle('facts'); $('more').setAttribute('aria-expanded', on); };

// Moving: the wheel, the arrow keys and a swipe all mean north or south
let wheel = 0, last = 0;
addEventListener('wheel', e => { if (document.querySelector('.sheet.open')) return; wheel += e.deltaY; const now = performance.now(); if (Math.abs(wheel) > 60 && now - last > 480) { go(at + Math.sign(wheel)); last = now; wheel = 0; } }, { passive: true });
addEventListener('keydown', e => {
  if (e.key === 'Escape') return shut();
  const woke = e.target !== $('sound') && wake();
  if (document.querySelector('.sheet.open') || e.ctrlKey || e.metaKey || e.altKey) return;
  if (['ArrowDown', 'ArrowRight', 'PageDown'].includes(e.key)) { e.preventDefault(); go(at + 1); } else if (['ArrowUp', 'ArrowLeft', 'PageUp'].includes(e.key)) { e.preventDefault(); go(at - 1); }
  else if (e.key === ' ' && e.target.tagName !== 'BUTTON') { e.preventDefault(); if (!woke) pause(); } else if (e.key === '/') { e.preventDefault(); sheet('list'); }
});
canvas.onpointerdown = e => { drag = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, far: 0, touch: e.pointerType === 'touch' }; canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = e => {
  if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; drag.far += Math.abs(dx) + Math.abs(dy);
  if (drag.far > 6) { turn += dx * .006; if (!drag.touch) tilt = within(tilt + dy * .005, -1.2, 1.4); }
};
canvas.onpointerup = e => {
  if (!drag) return; const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0, d = drag; drag = null;
  if (d.touch && Math.abs(dy) > 70 && Math.abs(dy) > Math.abs(dx) * 1.4) return go(at - Math.sign(dy)); // a swipe up goes south
  if (d.far <= 6) { met = true; if (!wake()) { if (!sound) hear(true); else pause(); } } // a click pauses, unless the sound was waiting for it
};
canvas.onpointercancel = () => { drag = null; };

// The index and the page about the atlas, each a quiet sheet over the song
function sheet(id) { shut(); $(id).classList.add('open'); if (id === 'list') { $('find').value = ''; names(); $('find').focus(); } else $(id).querySelector('.shut').focus(); }
function shut() { const s = document.querySelector('.sheet.open'); if (s) { s.classList.remove('open'); $(s.id === 'list' ? 'index' : 'info').focus(); } }
for (const b of document.querySelectorAll('.shut')) b.onclick = shut;
$('index').onclick = () => sheet('list'); $('info').onclick = () => sheet('about');
const plain = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
function names() {
  const text = plain($('find').value.trim()), found = forms.filter(f => !text || plain([f.bird.name, f.bird.english, f.bird.latin].join(' ')).includes(text)), of = new Map(forms.map(f => [f.bird, f]));
  $('names').replaceChildren(...(found.length ? arrange(found.map(f => f.bird), 'place', called).flatMap(({ key, birds }) => [make('h3', say.parts[key][0], { className: 'caps' }), ...birds.map(b => {
    const f = of.get(b), e = make('button'); e.append(make('span', plate(f)), called(b)); e.onclick = () => { shut(); go(forms.indexOf(f)); }; f.entry = e; if (f === cur) e.setAttribute('aria-current', 'true'); return e;
  })]) : [make('p', say.none)]));
}
$('find').oninput = names; $('find').onkeydown = e => { if (e.key === 'Enter') $('names').querySelector('button')?.click(); };

// The song is drawn in the room that the rest leaves free, whatever the size of the screen
let room = { x: 0, y: 0, w: innerWidth, h: innerHeight };
function measure() {
  const W = innerWidth, t = $('third').getBoundingClientRect(), rail = $('rail').getBoundingClientRect(), top = Math.max($('brand').getBoundingClientRect().bottom, $('menu').getBoundingClientRect().bottom) + 12;
  const floor = root.classList.contains('facts') ? room.y + room.h : t.top - 12, right = W < 700 ? W - (W - rail.left) * .45 : rail.left - 16; // on a phone the song may lean a little over Chile
  room = { x: t.left, y: top, w: Math.max(120, right - t.left), h: Math.max(90, floor - top) };
  coarse = matchMedia('(pointer: coarse)').matches; $('hint').style.width = `${room.w}px`; $('hint').style.transform = `translate(${room.x}px, ${room.y + room.h - 30}px)`; $('unmute').style.transform = `translate(calc(${room.x + room.w / 2}px - 50%), ${room.y + room.h - 92}px)`;
}
addEventListener('resize', measure); new ResizeObserver(measure).observe($('third'));

// As in the film: the reading of this instant
const set = (id, text) => { if ($(id).textContent !== text) $(id).textContent = text; };
/** The line under the song says how to move, until the first move. For as long as the browser holds the sound back, a button asks for it and the menu does not show it as on. */
function prompt() {
  const held = !!(sound && song?.blocked), show = song?.silent || !met ? '1' : '0';
  set('hint', song?.silent ? say.silent : say.south[coarse ? 'touch' : 'mouse']); if ($('hint').style.opacity !== show) $('hint').style.opacity = show;
  if ($('unmute').hidden === held) { $('unmute').hidden = !held; $('sound').classList.toggle('held', held); }
}
function reading(t) {
  const length = songLength(cur.bird), p = t >= 0 && t <= length ? soundAt(cur.points, t) : null;
  set('amp', number(p ? p.amp : 0, 2)); set('hz', p ? khz(p.hz) : '\u2013'); set('sec', `${number(within(t, 0, length), 2)} ${say.seconds}`);
  $('pitch').style.opacity = p ? 1 : 0; if (p) $('pitch').style.bottom = `${high(p.hz) * 100}%`;
}
// The song as a hairline: notes heard are bright, the rest wait
function seek(e) { const r = $('line').getBoundingClientRect(), t = within((e.clientX - r.x) / r.width, 0, .995) * songLength(cur.bird); clock = t; paused = false; if (sound) { if (song) song.play(t); else sing(t); } }
$('line').onpointerdown = e => { $('line').setPointerCapture(e.pointerId); seek(e); };
$('line').onkeydown = e => { const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!step) return; e.preventDefault(); e.stopPropagation(); wake(); clock = within(clock + step, 0, songLength(cur.bird) - .1); if (song?.playing) song.play(clock); };
function line(t) {
  const [c, w, h] = fit($('line')), f = cur, length = songLength(f.bird), [lo, hi] = f.range ??= pitchRange(f.bird, 1.4), x = s => s / length * w, y = hz => h - 8 - (octave(hz) - lo) / (hi - lo) * (h - 16);
  f.notes ??= notesOf(f.bird); c.fillStyle = '#ffffff1f'; c.fillRect(0, h - 1, w, 1); c.fillStyle = '#ebe8df'; c.fillRect(0, h - 1, x(within(t, 0, length)), 1);
  for (const note of f.notes) { const end = note.at(-1).t; if (end > t) { c.fillStyle = '#5b5852'; brush(c, [note], x, y, 5); } if (note[0].t <= t) { c.fillStyle = `rgb(${pitchColor(note[note.length >> 1].hz).join(' ')})`; brush(c, [note], x, y, 5, 0, t); } }
  $('line').setAttribute('aria-valuemax', length.toFixed(1)); $('line').setAttribute('aria-valuenow', Math.max(0, t).toFixed(1));
}

let before = performance.now();
function frame(time) {
  const dt = Math.min(.05, (time - before) / 1000), k = Math.min(devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight; before = time;
  if (canvas.width !== Math.round(W * k) || canvas.height !== Math.round(H * k)) { canvas.width = Math.round(W * k); canvas.height = Math.round(H * k); }
  const length = songLength(cur.bird), playing = !paused && clock < length;
  if (song?.playing) { song.tick(); if (!song.waiting) clock = song.time; } else if (!paused && !song?.waiting) clock += dt; // with sound the song keeps the time
  prompt();
  if (clock >= length && !paused) { rested += dt; if (rested > 1.8 && !drag && !document.querySelector('.sheet.open')) { if (at < forms.length - 1) go(at + 1, true); else pause(true); } } // like a film, the next song follows
  if (!drag && !still) turn += dt * .12; slide = Math.min(1, slide + dt * 1.9);
  // the camera stays close to what has been sung and steps back as the form grows
  const e = 1 - (1 - slide) ** 3, heard = playing && clock > .05 ? frameOf(cur.points, clock) : cur.whole, goal = heard.radius ? heard : cur.whole, pace = still ? 1 : 1 - Math.exp(-dt * 1.6), stand = radius => within(radius * 2.6 + .22, 1.8, 3.1);
  view.center = view.center.map((v, i) => v + (goal.center[i] - v) * pace); view.far += (stand(goal.radius) - view.far) * pace;
  // points first, with their numbers, as in the film; the camera stands as far back as the room asks
  painter.clear(); const least = Math.min(room.w, room.h), scale = k * within(least / 500, .72, 1.25), fits = within(.77 * H / Math.max(1, .95 * H / W) / (1.08 * least), 1, 3.2), film = { text: true, lean: true, lines: .5 };
  const shot = (f, center, far, drop, o) => painter.form(f.mesh, { x: (room.x + room.w / 2 - W / 2) * k, y: (room.y + room.h / 2 - H / 2 + drop) * k, w: canvas.width, h: canvas.height }, matrix(turn, tilt, W / H, far * fits, 0, center), { ...film, ...o });
  if (old?.mesh && slide < 1) shot(old, old.whole.center, stand(old.whole.radius), -e * way * H * .55, { alpha: (1 - e) ** 2, scale }); else old = null;
  if (clock >= length || still) shot(cur, view.center, view.far, (1 - e) * way * H * .55, { alpha: e, scale });
  else shot(cur, view.center, view.far, (1 - e) * way * H * .55, { now: Math.max(0, clock) + .0001, rest: .8, alpha: e, scale });
  painter.show(.2); line(clock); reading(clock);
  requestAnimationFrame(frame);
}

if (painter) {
  canvas.addEventListener('webglcontextlost', e => e.preventDefault()); canvas.addEventListener('webglcontextrestored', () => location.reload());
  go(Math.max(0, forms.findIndex(f => f.slug === wanted())), true); translate(); requestAnimationFrame(frame);
  document.fonts?.ready.then(() => { painter.letters('Jost, sans-serif'); measure(); });
} else { root.lang = lang; $('alert').hidden = false; $('alert').textContent = say.webgl; }
