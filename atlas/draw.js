// Draws the forms with WebGL 2. Everything is uploaded once; time only changes a few numbers.
// Light is added up without a ceiling, spread as a glow, and only then brought down to what a screen can show, so dense songs keep their colour.
function createPainter(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: false });
  if (!gl) return null;
  const program = (vs, fs) => {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float;\n' + src); gl.compileShader(s); gl.attachShader(p, s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(s));
    }
    gl.linkProgram(p);
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) || 0;
    for (let i = 0; i < n; i++) { const { name } = gl.getActiveUniform(p, i); u[name] = gl.getUniformLocation(p, name); }
    return { p, u };
  };
  // `glow` lasts about a second; `flash` is the instant a sound arrives.
  const HEAD = 'uniform mat4 m; uniform vec2 box; uniform float now, rest, scale, alpha, far;\n// what is near shines, what is behind recedes\nfloat depth(float w){ return far > 0. ? mix(.3, 1.45, smoothstep(-1.05, 1.05, far - w)) : 1.; }\nfloat glow(float t){ return exp(-(now - t) * 1.7); }\nfloat flash(float t){ return exp(-(now - t) * 6.5); }\nconst vec4 AWAY = vec4(2., 2., 2., 1.);\n';
  const LINES = program(HEAD + `
layout(location=0) in vec4 a; layout(location=1) in vec4 b; layout(location=2) in vec3 c; layout(location=3) in vec2 style; out vec4 col; out float side;
void main(){ if (b.w > now) { gl_Position = AWAY; return; }
 vec4 p = m * vec4(a.xyz, 1.), q = m * vec4(b.xyz, 1.); vec2 d = normalize((q.xy / q.w - p.xy / p.w) * box + 1e-5); side = float(gl_VertexID / 2) * 2. - 1.;
 vec4 at = gl_VertexID % 2 == 0 ? p : q; float w = style.x * scale + 1.; at.xy += vec2(-d.y, d.x) * side * w / box * at.w; gl_Position = at; side *= w;
 float h = glow(b.w), b4 = (gl_VertexID % 2 == 0 ? p : q).w; col = vec4(mix(c, vec3(1.), h * .7), style.y * alpha * depth(b4) * (rest + h)); }`, `
in vec4 col; in float side; out vec4 o; void main(){ o = vec4(col.rgb * col.a * exp(-side * side * .9), 1.); }`);
  const FACES = program(HEAD + `
layout(location=0) in vec4 a; layout(location=1) in vec3 c; layout(location=2) in float born; out vec3 col;
void main(){ gl_Position = born > now ? AWAY : m * vec4(a.xyz, 1.); col = c * alpha * depth(gl_Position.w) * (rest * .055 + glow(born) * .16); }`, 'in vec3 col; out vec4 o; void main(){ o = vec4(col, 1.); }');
  const DOTS = program(HEAD + `
layout(location=0) in vec4 a; layout(location=1) in vec4 c; out vec2 uv; out vec3 col; out vec2 h; out float px;
void main(){ if (a.w > now) { gl_Position = AWAY; return; }
 h = vec2(glow(a.w), flash(a.w)); vec4 p = m * vec4(a.xyz, 1.); uv = (vec2(gl_VertexID % 2, gl_VertexID / 2) * 2. - 1.) * 3.2; px = scale * (c.w < 0. ? .62 : 1.6 + c.w * 1.7) * (1. + h.y * 2.2 + h.x * .5) * 3.6 / p.w;
 p.xy += uv * px / box * p.w * 2.; gl_Position = p; col = mix(c.rgb, vec3(1.), h.x * .85) * alpha * depth(p.w) * (rest + h.x * .55); }`, `
in vec2 uv; in vec3 col; in vec2 h; in float px; out vec4 o;
void main(){ float d = max(abs(uv.x), abs(uv.y)), e = .7 / px; float body = smoothstep(1. + e, 1. - e, d), ring = body * smoothstep(.66 - e, .66 + e, d), core = smoothstep(.26 + e, .26 - e, d);
 o = vec4(col * (mix(body * .75, ring + core, smoothstep(2.2, 4.5, px)) + exp(-dot(uv, uv) * .7) * (.1 + h.x * .1 + h.y * .22)), 1.); }`);
  const HAZE = 'out vec2 at; void main(){ at = vec2(gl_VertexID % 2, gl_VertexID / 2) * 2.; gl_Position = vec4(at * 2. - 1., 0., 1.); }';
  const DOWN = program(HAZE, `in vec2 at; uniform sampler2D from; uniform vec2 dot1; out vec4 o; vec3 s(float x, float y){ return texture(from, at + vec2(x, y) * dot1).rgb; }
void main(){ o = vec4(s(0., 0.) * .25 + (s(-1., -1.) + s(1., -1.) + s(-1., 1.) + s(1., 1.)) * .125 + (s(-2., 0.) + s(2., 0.) + s(0., -2.) + s(0., 2.)) * .0625, 1.); }`);
  const UP = program(HAZE, `in vec2 at; uniform sampler2D from; uniform vec2 dot1; uniform float share; out vec4 o; vec3 s(float x, float y){ return texture(from, at + vec2(x, y) * dot1).rgb; }
void main(){ o = vec4((s(0., 0.) * 4. + (s(-1., 0.) + s(1., 0.) + s(0., -1.) + s(0., 1.)) * 2. + s(-1., -1.) + s(1., -1.) + s(-1., 1.) + s(1., 1.)) / 16. * share, 1.); }`);
  // The brightest channel is compressed and the others follow it, so the hue stays. Only the very brightest turns white.
  const SHOW = program(HAZE, `in vec2 at; uniform sampler2D from, haze; uniform float glow; out vec4 o; float grain(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main(){ vec3 c = texture(from, at).rgb + texture(haze, at).rgb * glow; float top = max(c.r, max(c.g, c.b)) + 1e-6, lit = 1. - exp(-top * 1.75);
 c = mix(c / top, vec3(1.), smoothstep(1.4, 7., top) * .8) * lit; o = vec4(c + (grain(gl_FragCoord.xy) - .5) / 255., 1.); }`);
  // Drawing off screen needs numbers above one. Where that is missing the forms go straight to the page.
  const deep = !!gl.getExtension('EXT_color_buffer_float'), LEVELS = 6, blank = gl.createVertexArray(); let layers = [];
  function layersFor(w, h) {
    if (layers[0]?.w === w && layers[0].h === h) return;
    for (const l of layers) { gl.deleteTexture(l.tex); gl.deleteFramebuffer(l.fbo); }
    layers = Array.from({ length: LEVELS }, (_, i) => {
      const l = { w: Math.max(1, w >> i), h: Math.max(1, h >> i), tex: gl.createTexture(), fbo: gl.createFramebuffer() };
      gl.bindTexture(gl.TEXTURE_2D, l.tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.R11F_G11F_B10F, l.w, l.h);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      gl.bindFramebuffer(gl.FRAMEBUFFER, l.fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, l.tex, 0); return l;
    });
  }
  function pass(prog, from, to, more = {}) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, to?.fbo ?? null); gl.viewport(0, 0, to?.w ?? canvas.width, to?.h ?? canvas.height); gl.useProgram(prog.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, from.tex); gl.uniform1i(prog.u.from, 0);
    if (prog.u.dot1) gl.uniform2f(prog.u.dot1, 1 / from.w, 1 / from.h);
    for (const [k, v] of Object.entries(more)) gl.uniform1f(prog.u[k], v);
    gl.bindVertexArray(blank); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  // Numbers beside the points, as in the film. Every glyph is a small quad that takes its place and its size from the point it belongs to.
  const GLYPHS = '0123456789,.', TEXT = program(HEAD + `
layout(location=0) in vec4 a; layout(location=1) in vec4 c; layout(location=2) in vec3 g; uniform float cells; out vec2 uv; out vec3 col;
void main(){ if (a.w > now) { gl_Position = AWAY; return; }
 vec2 h = vec2(glow(a.w), flash(a.w)), corner = vec2(gl_VertexID % 2, gl_VertexID / 2); vec4 p = m * vec4(a.xyz, 1.);
 float px = scale * (1.6 + c.w * 1.7) * (1. + h.y * 2.2 + h.x * .5) * 3.6 / p.w, tall = px * 1.1;
 p.xy += vec2(g.y * tall * .54 + (corner.x - .5) * tall * .6, g.z * (px * 1.45 + tall * .62) + (.5 - corner.y) * tall) / box * p.w * 2.; gl_Position = p;
 uv = vec2((g.x + corner.x) / cells, corner.y); col = mix(c.rgb, vec3(1.), .4 + h.x * .6) * alpha * depth(p.w) * (rest * .7 + h.x * .7) * smoothstep(5., 8.5, tall); }`, `
in vec2 uv; in vec3 col; uniform sampler2D font; out vec4 o; void main(){ o = vec4(col * texture(font, uv).r, 1.); }`);
  const font = gl.createTexture();
  function letters(face = 'sans-serif') {
    const sheet = document.createElement('canvas'), c = sheet.getContext('2d'); sheet.width = 40 * GLYPHS.length; sheet.height = 64;
    c.fillStyle = '#000'; c.fillRect(0, 0, sheet.width, 64); c.fillStyle = '#fff'; c.font = `400 52px ${face}`; c.textAlign = 'center'; c.textBaseline = 'middle';
    [...GLYPHS].forEach((glyph, i) => c.fillText(glyph, i * 40 + 20, 35)); // each in the middle of its own cell, so the digits line up
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, font); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, sheet); gl.generateMipmap(gl.TEXTURE_2D);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.activeTexture(gl.TEXTURE0);
  }
  letters();
  const STYLE = { song: [1.15, 1.1], fan: [.15, .24], echo: [.1, .13] };
  const upload = (data, layout, each) => {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
    const stride = layout.reduce((s, n) => s + n, 0) * 4; let at = 0;
    layout.forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, at); if (each) gl.vertexAttribDivisor(i, 1); at += n * 4; });
    return { vao, count: data.length * 4 / stride };
  };
  return {
    gl,
    letters,
    /** `comma` writes the numbers beside the points the Spanish way. */
    add({ points, links, faces, notes }, comma = true) {
      const thin = Math.min(1, 45 / notes); // many notes, many threads: each one fainter
      const tone = points.map(p => pitchColor(p.hz).map(v => v / 255)), at = p => [p.x, p.y, p.z, p.t];
      return {
        lines: upload(links.flatMap(l => [...at(points[l.a]), ...at(points[l.b]), ...tone[l.b], STYLE[l.kind][0], STYLE[l.kind][1] * (l.kind === 'song' ? 1 : thin)]), [4, 4, 3, 2], true),
        faces: upload(faces.flatMap(f => f.flatMap(i => [...at(points[i]), ...tone[i].map(v => v * (.35 + .65 * thin)), points[f[2]].t])), [4, 3, 1], false),
        dots: upload(points.flatMap((p, i) => [...at(p), ...tone[i], p.mark ? p.amp : -1]), [4, 4], true),
        text: upload(points.flatMap((p, i) => p.mark ? labelOf(p, comma).flatMap((word, row) => { let x = 0; const steps = [...word].map(glyph => { const half = glyph < '0' ? .25 : .5, place = x + half; x += half * 2; return place; }); // a comma takes half the room of a digit
          return [...word].flatMap((glyph, n) => [...at(p), ...tone[i], p.amp, GLYPHS.indexOf(glyph), steps[n] - x / 2, row ? -1 : 1]); }) : []), [4, 4, 3], true),
      };
    },
    clear() { if (deep) { layersFor(canvas.width, canvas.height); gl.bindFramebuffer(gl.FRAMEBUFFER, layers[0].fbo); } gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); },
    /** Spreads the light and puts the picture on the page. Call it once, after the last form. `glow` is how much of the spread light is kept. */
    show(glow = .22) {
      if (!deep) return;
      gl.disable(gl.BLEND); for (let i = 1; i < LEVELS; i++) pass(DOWN, layers[i - 1], layers[i]);
      gl.enable(gl.BLEND); for (let i = LEVELS - 1; i > 1; i--) pass(UP, layers[i], layers[i - 1], { share: .85 });
      gl.disable(gl.BLEND); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, layers[1].tex); gl.useProgram(SHOW.p); gl.uniform1i(SHOW.u.haze, 1); pass(SHOW, layers[0], null, { glow }); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, null);
    },
    /** rect is in canvas pixels, measured from the top left. `lean` leaves the fans out, `text` writes the numbers beside the points, `lines` dims the lines. */
    form(mesh, rect, m, { now = 1e6, rest = 1, alpha = 1, scale = 1, lean = false, text = false, lines = 1 }) {
      gl.viewport(rect.x, canvas.height - rect.y - rect.h, rect.w, rect.h);
      for (const [prog, part, mode, n] of [[FACES, mesh.faces, gl.TRIANGLES], [LINES, mesh.lines, gl.TRIANGLE_STRIP, 4], [DOTS, mesh.dots, gl.TRIANGLE_STRIP, 4], [TEXT, mesh.text, gl.TRIANGLE_STRIP, 4]]) {
        if ((lean && prog === FACES) || (prog === TEXT && !(text && part.count))) continue; // a form drawn very small is clearer without its fans
        gl.useProgram(prog.p);
        if (prog === TEXT) { gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, font); gl.uniform1i(TEXT.u.font, 2); gl.uniform1f(TEXT.u.cells, GLYPHS.length); gl.activeTexture(gl.TEXTURE0); } gl.uniformMatrix4fv(prog.u.m, false, m); gl.uniform2f(prog.u.box, rect.w, rect.h);
        for (const [k, v] of Object.entries({ now, rest, scale, alpha: prog === LINES ? alpha * lines : alpha, far: m.far })) gl.uniform1f(prog.u[k], v);
        gl.bindVertexArray(part.vao); n ? gl.drawArraysInstanced(mode, 0, n, part.count) : gl.drawArrays(mode, 0, part.count);
      }
    },
  };
}

/** Camera: turned by `turn` and `tilt`, `far` away from `center`, picture raised by `lift`. */
function matrix(turn, tilt, aspect, far, lift = 0, center = [0, 0, 0]) {
  const f = 2.1 / Math.max(1, .95 / aspect), [s, c, S, C] = [Math.sin(turn), Math.cos(turn), Math.sin(tilt), Math.cos(tilt)], n = .05, z = 20;
  const row = [[c, 0, s, 0], [S * s, C, -S * c, lift], [-C * s, S, C * c, -far]], a = (z + n) / (n - z), b = 2 * z * n / (n - z), out = [];
  for (const r of row) r[3] -= r[0] * center[0] + r[1] * center[1] + r[2] * center[2];
  for (let i = 0; i < 4; i++) out.push(row[0][i] * f / aspect, row[1][i] * f, row[2][i] * a + (i === 3 ? b : 0), -row[2][i]);
  out.far = far; return out;
}
const project = (m, p) => { const w = m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15]; return [0, 1].map(r => (m[r] * p.x + m[4 + r] * p.y + m[8 + r] * p.z + m[12 + r]) / w); };
