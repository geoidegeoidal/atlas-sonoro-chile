// Turns the measurements of a song into notes and into a 3D form. Pure: no page, no sound.
const FRAMES = 60;

const songLength = bird => bird.to - bird.from;
const octave = hz => Math.log2(hz / 1000);

// The text made by tools/build.py: two letters of pitch and one of loudness per frame. "!" and a letter skip frames.
const LETTERS = Array.from({ length: 92 }, (_, i) => String.fromCharCode(35 + i)).filter(c => c !== '\\' && c !== '<').join('');
function unpack(text) {
  const n = LETTERS.length, read = i => LETTERS.indexOf(text[i]), points = [];
  for (let i = 0, frame = 0; i < text.length;) {
    if (text[i] === '!') { frame += read(i + 1); i += 2; continue; }
    points.push([frame++, 200 * 2 ** ((read(i) * n + read(i + 1)) / (n * n - 1) * 6), read(i + 2) / (n - 1)]); i += 3;
  }
  return points;
}
const phrasesOf = bird => bird.song.map(([at, text]) => ({ at, points: unpack(text) }));

/** The pitch in the middle of the song: half of it is lower, half is higher. */
function middlePitch(bird) {
  if (bird.middle) return bird.middle;
  const all = bird.phrases.flatMap(p => p.points.map(q => q[1])).sort((a, b) => a - b);
  return bird.middle = all[all.length >> 1];
}

const KINDS = { Accipitriformes: 'prey', Falconiformes: 'prey', Strigiformes: 'night', Caprimulgiformes: 'night', Psittaciformes: 'parrots', Apodiformes: 'hummingbirds', Piciformes: 'woodpeckers', Columbiformes: 'doves', Galliformes: 'quails',
  Charadriiformes: 'shore', Anseriformes: 'water', Podicipediformes: 'water', Gruiformes: 'water', Pelecaniformes: 'water', Rhinocryptidae: 'tapaculos', Furnariidae: 'ovenbirds', Tyrannidae: 'flycatchers', Cotingidae: 'flycatchers' };
const kindOf = b => KINDS[b.family] ?? KINDS[b.order] ?? 'songbirds';
const WAYS = {
  place: { parts: ['north', 'centre', 'south', 'patagonia'], part: b => b.lat > -32 ? 'north' : b.lat > -37 ? 'centre' : b.lat > -44 ? 'south' : 'patagonia', by: (a, b) => b.lat - a.lat },
  pitch: { parts: ['deep', 'middle', 'high', 'thin'], part: b => { const hz = middlePitch(b); return hz < 1000 ? 'deep' : hz < 2500 ? 'middle' : hz < 4500 ? 'high' : 'thin'; }, by: (a, b) => middlePitch(a) - middlePitch(b) },
  kind: { parts: ['tapaculos', 'ovenbirds', 'flycatchers', 'songbirds', 'hummingbirds', 'woodpeckers', 'parrots', 'doves', 'quails', 'night', 'prey', 'shore', 'water'], part: kindOf },
  name: { parts: ['all'], part: () => 'all' },
};
/** The birds in the parts of one way of sorting: [{key, birds}]. `call` gives the name shown. */
function arrange(birds, way, call = b => b.name) {
  const { parts, part, by = (a, b) => call(a).localeCompare(call(b)) } = WAYS[way];
  return parts.map(key => ({ key, birds: birds.filter(b => part(b) === key).sort(by) })).filter(p => p.birds.length);
}

/** Plate numbers: 1 is the northernmost bird, and they count south. */
function numbered(birds) {
  return new Map([...birds].sort((a, b) => b.lat - a.lat || a.name.localeCompare(b.name)).map((b, i) => [b, i + 1]));
}

/** A scale from 0 to 1 over [low, high] that gives crowded values more room: `share` of it follows rank, the rest follows value. */
function spread(values, low, high, share) {
  const sorted = [...values].sort((a, b) => a - b), n = sorted.length;
  return v => {
    let i = 0; while (i < n && sorted[i] <= v) i++;
    const rank = i === 0 ? 0 : i === n ? 1 : (i - 1 + (v - sorted[i - 1]) / (sorted[i] - sorted[i - 1])) / (n - 1);
    return (1 - share) * Math.max(0, Math.min(1, (v - low) / (high - low))) + share * rank;
  };
}

/** The two numbers written beside a point, as in the film: loudness from 0 to 1, and pitch in kHz. */
function labelOf(point, comma = true) {
  const write = (v, digits) => comma ? v.toFixed(digits).replace('.', ',') : v.toFixed(digits);
  return [write(point.amp, 2), write(point.hz / 1000, point.hz < 1000 ? 2 : 1)];
}

/** What sounds at instant `t`: the last measurement, or null where the song is silent. */
function soundAt(points, t, hold = .1) {
  let low = 0, high = points.length - 1;
  while (low < high) { const mid = (low + high + 1) >> 1; if (points[mid].t <= t) low = mid; else high = mid - 1; }
  const last = points[low];
  return last && last.t <= t && t - last.t < hold ? last : null;
}

/** Cuts the corners of a closed ring, `times` times. */
function smoothRing(ring, times = 1) {
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  for (; times > 0; times--) { ring = ring.slice(0, -1).flatMap((p, i) => [mix(p, ring[i + 1], .25), mix(p, ring[i + 1], .75)]); ring.push(ring[0]); }
  return ring;
}

/** Runs of continuous sound: [{t, hz, amp}] split at silences, pitch leaps and phrase ends. */
function notesOf(bird, longest = Infinity) {
  const notes = [];
  for (const phrase of bird.phrases) {
    let note = null, last = null;
    for (const [frame, hz, amp] of phrase.points) {
      const joined = last && frame - last[0] <= 2 && Math.abs(octave(hz) - octave(last[1])) < .3 && note.length < longest;
      if (!joined) notes.push(note = []);
      note.push({ t: phrase.at + frame / FRAMES, hz, amp });
      last = [frame, hz];
    }
  }
  return notes;
}

/** [lowest, highest] octave around the middle of the song, never narrower than `least`. */
function pitchRange(bird, least = 1.1) {
  const all = bird.phrases.flatMap(p => p.points.map(q => octave(q[1])));
  const low = Math.min(...all), high = Math.max(...all), extra = Math.max(0, least - (high - low)) / 2;
  return [low - extra, high + extra];
}

/** The song wound once around an axis. Height is pitch, distance is loudness, angle is time. */
function buildShape(bird) {
  const notes = notesOf(bird, 26), [low, high] = pitchRange(bird);
  const count = notes.reduce((n, note) => n + note.length, 0), breath = Math.max(1, count * .35 / notes.length);
  const turn = count + breath * notes.length;
  const points = [], links = [], faces = [], hubs = [], ends = [];
  let step = 0;
  for (const note of notes) {
    const first = points.length;
    for (const { t, hz, amp } of note) {
      const angle = step++ / turn * Math.PI * 2, far = .1 + amp * 1.05;
      points.push({ t, hz, amp, x: Math.cos(angle) * far, y: ((octave(hz) - low) / (high - low) - .5) * 1.8, z: Math.sin(angle) * far });
      if (points.length - 1 > first) links.push({ a: points.length - 2, b: points.length - 1, kind: 'song' });
    }
    step += breath;
    const last = points.length - 1, before = hubs.at(-1);
    if (before !== undefined) {
      const skip = Math.max(1, Math.ceil(note.length / 12));
      for (let i = first; i <= last; i += skip) {
        links.push({ a: before, b: i, kind: 'fan' });
        if (i + skip <= last) faces.push([before, i, i + skip]);
      }
      const near = hubs.slice(0, -3).map(h => [Math.hypot(points[h].x - points[first].x, points[h].y - points[first].y, points[h].z - points[first].z), h]);
      near.sort((p, q) => p[0] - q[0]);
      for (const [, h] of near.slice(0, 2)) links.push({ a: h, b: first, kind: 'echo' });
    }
    let hub = first;
    for (let i = first; i <= last; i++) if (points[i].amp > points[hub].amp) hub = i;
    hubs.push(hub); ends.push(first, last);
  }
  // a short song shows a square per measurement; a long one only where notes start, peak and end, and a few between
  const budget = 320, spare = [...hubs, ...(hubs.length * 3 < budget ? ends : [])], every = Math.ceil(points.length / Math.max(1, budget - spare.length));
  points.forEach((p, i) => { p.mark = points.length <= budget || (spare.length < budget && i % every === 0); });
  spare.forEach((i, k) => { if (k < budget) points[i].mark = true; });
  return { points, links, faces, notes: hubs.length };
}

/** Time -> 0..1 with long silences shortened to `gap` seconds, so the drawing is about the song. */
function warp(bird, gap = .22) {
  const marks = []; // [time, drawn time]
  let drawn = 0, last = null;
  for (const note of notesOf(bird)) {
    const start = note[0].t, end = note.at(-1).t;
    drawn += last === null ? 0 : Math.min(gap, Math.max(0, start - last)); marks.push([start, drawn]);
    if (end > start) marks.push([end, drawn += end - start]);
    last = end;
  }
  const total = drawn || 1, read = (from, to) => v => {
    let i = 1;
    while (i < marks.length - 1 && v > marks[i][from]) i++;
    const a = marks[i - 1], b = marks[i], k = Math.min(1, Math.max(0, (v - a[from]) / (b[from] - a[from] || 1)));
    return a[to] + (b[to] - a[to]) * k;
  };
  const to = read(0, 1), back = read(1, 0);
  return { to: t => to(t) / total, back: u => back(u * total) };
}

/** The sphere around what has been heard up to `t`: where the camera should look. */
function frameOf(points, t) {
  const heard = points.filter(p => p.t <= t);
  if (!heard.length) return { center: [0, 0, 0], radius: 0 };
  const center = ['x', 'y', 'z'].map(k => (Math.min(...heard.map(p => p[k])) + Math.max(...heard.map(p => p[k]))) / 2);
  return { center, radius: Math.max(...heard.map(p => Math.hypot(p.x - center[0], p.y - center[1], p.z - center[2]))) };
}

if (typeof module !== 'undefined') module.exports = { unpack, phrasesOf, middlePitch, kindOf, arrange, smoothRing, numbered, spread, labelOf, soundAt, FRAMES, songLength, octave, notesOf, pitchRange, buildShape, warp, frameOf };
