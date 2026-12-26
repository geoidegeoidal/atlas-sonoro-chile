const test = require('node:test');
const assert = require('node:assert/strict');
const { notesOf, buildShape, songLength, warp, frameOf, unpack, phrasesOf, arrange, middlePitch, smoothRing, numbered, spread, labelOf, soundAt } = require('../shape.js');
const { BIRDS } = require('../birds.js');
const { WORDS } = require('../words.js');
for (const b of BIRDS) b.phrases = phrasesOf(b);

const bird = { phrases: [
  { at: 1, points: [[0, 2000, .2], [1, 2100, .9], [2, 2200, .3], [10, 2000, .5], [11, 4000, .5]] },
  { at: 3, points: [[0, 3000, .4], [1, 3000, .8]] },
] };

test('notes break at silences, pitch leaps and phrases', () => {
  assert.deepEqual(notesOf(bird).map(n => n.length), [3, 1, 1, 2]);
  assert.equal(notesOf(bird)[3][0].t, 3);
});

test('height is pitch, distance is loudness', () => {
  const { points } = buildShape(bird);
  assert.ok(points[2].y > points[0].y);
  assert.equal(points[5].y, points[6].y);
  const far = p => Math.hypot(p.x, p.z);
  assert.ok(far(points[1]) > far(points[0]));
});

test('every line joins an earlier sound to a later one', () => {
  for (const b of BIRDS) {
    const { points, links } = buildShape(b);
    assert.ok(links.length >= points.length / 2, b.name);
    for (const l of links) assert.ok(points[l.a].t < points[l.b].t, b.name);
    for (const p of points) assert.ok(Number.isFinite(p.x + p.y + p.z) && Math.hypot(p.x, p.z) < 1.3 && Math.abs(p.y) < 1, b.name);
  }
});

test('every bird has sound, a credit and a place in Chile', () => {
  assert.ok(BIRDS.length >= 100);
  for (const b of BIRDS) {
    assert.ok(songLength(b) > 1.5 && b.credit && b.url.startsWith('https://'), b.name);
    assert.ok(b.lat < -17 && b.lat > -56 && b.lon < -66 && b.lon > -76, b.name);
  }
});

test('warp shortens silences, keeps order and can be undone', () => {
  const w = warp(bird, .25);
  assert.equal(w.to(1), 0);
  assert.ok(Math.abs(w.to(3 + 1 / 60) - 1) < 1e-9);
  assert.ok(w.to(2) > w.to(1.2) && w.to(3) > w.to(2));
  assert.ok(w.to(3) - w.to(1 + 11 / 60) < .7, 'the long pause no longer rules the drawing');
  assert.ok(Math.abs(w.back(w.to(2.3)) - 2.3) < 1e-9);
});

test('the frame holds every point heard so far and nothing yet to come', () => {
  const { points } = buildShape(BIRDS.find(b => b.name === 'Chercán'));
  for (const t of [2, 9, 99]) {
    const { center, radius } = frameOf(points, t), heard = points.filter(p => p.t <= t);
    for (const p of heard) assert.ok(Math.hypot(p.x - center[0], p.y - center[1], p.z - center[2]) <= radius + 1e-9);
  }
  assert.ok(frameOf(points, 1).radius < frameOf(points, 99).radius);
  assert.deepEqual(frameOf(points, -1), { center: [0, 0, 0], radius: 0 });
});

test('reads back the song written by build.py (test_build.py writes this exact text)', () => {
  const wanted = [[0, 250, .02], [1, 1000, .5], [2, 4000, 1], [9, 11000, .25], [300, 880, .75]], read = unpack("'p%FoPeo~!){e9!~!~!~!:D(h");
  assert.deepEqual(read.map(p => p[0]), wanted.map(p => p[0]));
  wanted.forEach(([, hz, amp], i) => { assert.ok(Math.abs(read[i][1] / hz - 1) < .002, `${read[i][1]} for ${hz}`); assert.ok(Math.abs(read[i][2] - amp) < .012); });
});

test('long songs keep few squares, always at the loudest sound of each note', () => {
  for (const b of BIRDS) {
    const { points } = buildShape(b), marked = points.filter(p => p.mark).length;
    if (points.length <= 320) assert.equal(marked, points.length, b.name); else assert.ok(marked >= 100 && marked <= 340, `${b.name} ${marked}`);
  }
});

test('every way of sorting shows every bird once', () => {
  for (const way of ['place', 'pitch', 'kind', 'name']) {
    const parts = arrange(BIRDS, way, b => b.name), all = parts.flatMap(p => p.birds);
    assert.equal(new Set(all).size, BIRDS.length, way); assert.equal(all.length, BIRDS.length, way);
    assert.ok(parts.every(p => p.key && p.birds.length), way);
  }
  const lats = arrange(BIRDS, 'place').flatMap(p => p.birds.map(b => b.lat)), tones = arrange(BIRDS, 'pitch').flatMap(p => p.birds.map(middlePitch));
  assert.deepEqual(lats, [...lats].sort((a, b) => b - a)); assert.deepEqual(tones, [...tones].sort((a, b) => a - b));
  const names = arrange(BIRDS, 'name', b => b.name).flatMap(p => p.birds.map(b => b.name));
  assert.ok(names.indexOf('Águila') < names.indexOf('Bandurria'));
});

test('every bird has its facts in both languages', () => {
  for (const b of BIRDS) {
    assert.ok(b.note.es.length > 60 && b.note.en.length > 60, b.name);
    assert.ok(b.english && b.family && b.order && b.months.length === 12 && b.reach[0] >= b.reach[1] && b.photo?.url && b.photo.credit, b.name);
    assert.ok(['native', 'endemic', 'introduced'].includes(b.origin), b.name);
  }
});

test('a smoothed coast stays closed and inside the old one', () => {
  const ring = [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]], soft = smoothRing(ring, 2);
  assert.deepEqual(soft[0], soft.at(-1)); assert.ok(soft.length > ring.length);
  assert.ok(soft.every(([x, y]) => x >= 0 && x <= 4 && y >= 0 && y <= 4));
});

test('both languages say whose work the atlas builds on and who made it', () => {
  assert.deepEqual(Object.keys(WORDS.es), Object.keys(WORDS.en));
  for (const say of [WORDS.es, WORDS.en]) {
    assert.match(say.based, /Lucio Arese/); assert.match(say.based, /youtube\.com\/watch\?v=7lEiYqCV25s/); assert.match(say.sources, /inaturalist\.org/);
    assert.match(say.sources, /filter|filtr/, 'the licences ask to say that the recordings were changed'); assert.doesNotMatch(say.sources, /unchanged|sin cambios/);
    assert.match(say.made, /Jorge Ulloa Roa/); assert.match(say.made, /href="https:\/\/github\.com\/geoidegeoidal"/); assert.match(say.made, /href="https:\/\/www\.linkedin\.com\/in\/jorge-ulloa-roa\/"/);
    assert.match(say.made, /Created by|Creado por/); assert.match(say.made, /href="https:\/\/julloa\.space\/"/, 'the site of whoever created the atlas'); assert.match(say.by, /Jorge Ulloa Roa/);
  }
});

test('plates are numbered from the northernmost bird, counting south', () => {
  const plates = numbered(BIRDS), order = [...BIRDS].sort((a, b) => plates.get(a) - plates.get(b));
  assert.deepEqual(order.map(b => plates.get(b)), BIRDS.map((_, i) => i + 1));
  order.forEach((b, i) => assert.ok(i === 0 || b.lat <= order[i - 1].lat, b.name));
});

test('a spread scale runs from 0 to 1 in order and gives crowded values more room', () => {
  const values = [0, 4, 4.1, 4.2, 4.3, 4.4, 10], even = spread(values, 0, 10, 0), roomy = spread(values, 0, 10, .7);
  assert.equal(roomy(0), 0); assert.equal(roomy(10), 1); assert.equal(even(5), .5);
  for (let v = 0, last = 0; v <= 10; v += .05) { assert.ok(roomy(v) >= last, `falls at ${v}`); last = roomy(v); }
  assert.ok(roomy(4.4) - roomy(4) > 3 * (even(4.4) - even(4)));
});

test('the two numbers beside a point: loudness from 0 to 1 and pitch in kHz', () => {
  assert.deepEqual(labelOf({ amp: .476, hz: 3234 }), ['0,48', '3,2']);
  assert.deepEqual(labelOf({ amp: 1, hz: 640 }), ['1,00', '0,64']); // under 1 kHz one decimal would hide the difference
  assert.deepEqual(labelOf({ amp: .05, hz: 7302 }, false), ['0.05', '7.3']);
});

test('both languages have every word the screen shows', () => {
  for (const say of [WORDS.es, WORDS.en]) {
    assert.ok(say.what.includes('{n}'), 'the count of birds comes from the data');
    assert.equal(say.read.length, 3); assert.equal(say.facts.length, 6); assert.equal(say.months.length, 12);
    assert.equal(say.name, 'Chincol'); assert.match(say.title, /aves de Chile|birds of Chile/, 'the atlas holds birds only, and its line says so');
    assert.ok(say.short && say.title.startsWith(say.short), 'where the whole line does not fit, its beginning stands for it'); assert.match(say.why, /chincol/, 'why the atlas carries that name');
    assert.ok(say.south.mouse && say.south.touch, 'how to move'); assert.ok(say.unmute && !say.hint, 'the request to let the sound out is a button of its own, not part of the line that says how to move');
    assert.ok(say.caveat.length > 30 && say.index && say.sound && say.about && say.more && say.close && say.search && say.none);
    for (const zone of ['north', 'centre', 'south', 'patagonia']) assert.ok(say.parts[zone][0], zone);
  }
});

test('what sounds at an instant is the last measurement, unless the song is silent there', () => {
  const points = [{ t: 0, hz: 1000, amp: .5 }, { t: .1, hz: 2000, amp: .6 }, { t: 1, hz: 3000, amp: .7 }];
  assert.equal(soundAt(points, .12).hz, 2000); assert.equal(soundAt(points, 1.05).hz, 3000);
  assert.equal(soundAt(points, .5), null); assert.equal(soundAt(points, -1), null); assert.equal(soundAt([], 1), null);
});
