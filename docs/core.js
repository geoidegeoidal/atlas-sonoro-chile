// Sound, colour and small drawing helpers.
const STOPS = [[-1.2, 58, 84, 255], [-.2, 139, 74, 255], [.6, 255, 62, 158], [1.2, 255, 92, 52], [1.8, 255, 196, 46], [2.4, 74, 240, 178], [3.1, 214, 250, 255]];

/** One colour scale for every bird, low to high, so songs can be compared. */
function pitchColor(hz) {
  const o = octave(hz);
  let i = 1;
  while (i < STOPS.length - 1 && o > STOPS[i][0]) i++;
  const [a, b] = [STOPS[i - 1], STOPS[i]], k = Math.min(1, Math.max(0, (o - a[0]) / (b[0] - a[0])));
  return [1, 2, 3].map(c => Math.round(a[c] + (b[c] - a[c]) * k));
}

const kiloHz = hz => (hz / 1000).toFixed(hz < 1000 ? 2 : 1);
const plainCredit = text => new DOMParser().parseFromString(text, 'text/html').body.textContent;
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Plays one recording between its marks. If the sound cannot load, time still runs, in silence.
 * `late` is how long the sound takes to reach the ear (wireless headphones): the drawing waits for it. */
/** Where a bird's song is: the stretch of its recording that is drawn, cleaned and levelled by tools/clean.py and kept beside this file. */
const HOME = typeof document === 'undefined' ? '' : document.currentScript.src, clipOf = bird => new URL(`audio/${bird.id}.m4a`, HOME).href;

class Song {
  constructor(bird, gain = 1) {
    this.bird = bird; this.length = songLength(bird); this.playing = false; this.silent = false; this.blocked = false; this.at = 0; this.clock = 0; this.rate = 1; this.late = 0;
    this.audio = new Audio(); this.audio.preload = 'none'; this.audio.volume = Math.min(1, gain); // every clip already has the loudness of the others
    this.audio.addEventListener('error', () => { if (this.audio.src) { this.at = this.time; this.silent = true; this.clock = performance.now(); } });
  }
  get time() {
    if (this.silent) return Math.min(this.length, this.at + (this.playing ? (performance.now() - this.clock) / 1000 * this.rate : 0));
    if (!this.audio.src || this.audio.readyState < 1) return this.at;
    return Math.max(0, Math.min(this.length, this.audio.currentTime - (this.playing ? this.late * this.rate : 0)));
  }
  get waiting() { return this.playing && !this.silent && this.audio.readyState < 3; }
  get done() { return this.time >= this.length - .02 || (!this.silent && this.audio.ended); }
  play(at = this.done ? 0 : this.time) {
    this.at = at; this.playing = true; this.clock = performance.now();
    if (this.silent) return;
    if (!this.audio.src) this.audio.src = clipOf(this.bird);
    const go = () => { this.audio.currentTime = at; };
    if (this.audio.readyState >= 1) go(); else this.audio.addEventListener('loadedmetadata', () => { this.audio.currentTime = this.at; }, { once: true });
    // a browser refuses sound until the page has had a click, a tap or a key: `blocked` says so, and the song can be played again from that gesture
    this.audio.play().then(() => { this.blocked = false; }, e => { if (e.name === 'NotAllowedError') { this.playing = false; this.blocked = true; } });
  }
  /** 1 is the real speed. The pitch stays the same when slowed. */
  speed(rate) { this.at = this.time; this.clock = performance.now(); this.rate = rate; this.audio.defaultPlaybackRate = this.audio.playbackRate = rate; }
  pause() { this.at = this.time; this.playing = false; this.audio.pause(); }
  toggle() { this.playing && !this.done ? this.pause() : this.play(); }
  seek(at) { if (this.playing) return this.play(at); this.at = at; if (this.audio.readyState >= 1) this.audio.currentTime = at; }
  /** Call every frame: ends the song at its mark. Returns true once, when it ends. */
  tick() { if (this.playing && this.done) { this.audio.pause(); this.playing = false; this.at = this.length; return true; } return false; }
}

/** Sizes a canvas to its box and returns its context in page pixels. */
function fit(canvas) {
  const k = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * k) || canvas.height !== Math.round(h * k)) { canvas.width = Math.round(w * k); canvas.height = Math.round(h * k); }
  const c = canvas.getContext('2d'); c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, w, h);
  return [c, w, h];
}

/** A song as brush strokes: x is time, y is pitch, thickness is loudness. */
function brush(c, notes, x, y, thick, from = 0, to = Infinity) {
  c.beginPath();
  for (const note of notes) {
    const part = note.filter(p => p.t >= from && p.t <= to);
    if (!part.length) continue;
    if (part.length === 1) { c.moveTo(x(part[0].t) + 1, y(part[0].hz)); c.arc(x(part[0].t), y(part[0].hz), Math.max(.7, Math.min(thick * .1, thick * part[0].amp / 2)), 0, 7); continue; }
    const half = (p, i) => Math.max(.45, thick * p.amp / 2 * Math.sin(Math.PI * (i + .6) / (part.length + .2)) ** .5);
    part.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](x(p.t), y(p.hz) - half(p, i)));
    for (let i = part.length - 1; i >= 0; i--) c.lineTo(x(part[i].t), y(part[i].hz) + half(part[i], i));
    c.closePath();
  }
  c.fill();
}

/** Chile's outline as an SVG path in degrees, narrowed the way it looks at its middle latitude. */
const SQUEEZE = Math.cos(37 * Math.PI / 180);
const mapX = lon => (lon + 76) * SQUEEZE, mapY = lat => -17 - lat;
const chilePath = CHILE.map(ring => 'M' + smoothRing(ring, 2).map(([x, y]) => `${mapX(x).toFixed(2)} ${mapY(y).toFixed(2)}`).join('L') + 'Z').join('');
