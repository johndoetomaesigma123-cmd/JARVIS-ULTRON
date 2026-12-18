/* The JARVIS core: the animated rings in the middle of the window, and the
   small electronic sounds it makes. No image or sound files are needed. */

const TAU = Math.PI * 2;
// radius, segments, line width, direction, the progress at which it appears
const RINGS = [[.17, 3, 5, 1, .02], [.215, 1, 1, -1, .12], [.25, 9, 3, -.6, .2], [.30, 2, 7, .45, .34], [.335, 48, 2, -.25, .46], [.385, 4, 2.5, .8, .6], [.43, 1, 1, 1, .7], [.46, 12, 5, -.35, .82]];
const ease = x => 1 - (1 - Math.min(1, Math.max(0, x))) ** 3;

export class Core {
  constructor(canvas) {
    this.c = canvas;
    this.g = canvas.getContext("2d");
    this.want = this.at = 0; // progress, 0..1
    this.pulse = 0; // a flash when a step finishes
    this.end = 0; // 0..1 while it opens up into the window
    this.progress = true; // the amber start-up arc
    this.talk = 0; // 0..1, how loud JARVIS is speaking right now
    this.dots = Array.from({ length: 70 }, () => ({ a: Math.random() * TAU, d: Math.random(), v: .12 + Math.random() * .3 }));
  }
  set(p) { if (p > this.want + .001) this.pulse = 1; this.want = p; }
  draw(ms) {
    const C = globalThis.coreColour || "79,216,255", { g, c } = this, t = ms / 1000, dt = Math.min(.1, t - (this.last ?? t));
    this.last = t;
    const k = Math.min(2, devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * k) || c.height !== Math.round(h * k)) { c.width = Math.round(w * k); c.height = Math.round(h * k); }
    this.at += (this.want - this.at) * (1 - Math.exp(-dt * 1.8));
    this.pulse *= Math.exp(-dt * 2.4);
    const p = this.at, out = ease(this.end), size = Math.min(w, h * .86) * .84;
    g.setTransform(k, 0, 0, k, 0, 0);
    g.clearRect(0, 0, w, h);
    g.globalAlpha = 1 - out;
    g.fillStyle = "#02060a";
    g.fillRect(0, 0, w, h);
    g.strokeStyle = `rgba(${C},${.05 * ease(p * 2)})`;
    g.lineWidth = 1;
    g.beginPath();
    for (let x = (w / 2) % 48; x < w; x += 48) { g.moveTo(x, 0); g.lineTo(x, h); }
    for (let y = (h * .4) % 48; y < h; y += 48) { g.moveTo(0, y); g.lineTo(w, y); }
    g.stroke();
    const scan = (t * .16 % 1) * h, shine = g.createLinearGradient(0, scan - 70, 0, scan);
    shine.addColorStop(0, `rgba(${C},0)`);
    shine.addColorStop(1, `rgba(${C},${.1 * ease(p * 3)})`);
    g.fillStyle = shine;
    g.fillRect(0, scan - 70, w, 70);

    g.translate(w / 2, h * .4);
    g.scale(1 + out * 1.6, 1 + out * 1.6);
    for (const d of this.dots) { // sparks drawn in by the core
      d.d -= d.v * dt * (.4 + p);
      if (d.d < .12) { d.d = 1; d.a = Math.random() * TAU; }
      const r = size * .55 * d.d;
      g.fillStyle = `rgba(${C},${.5 * (1 - d.d) * ease(p * 2.5)})`;
      g.fillRect(Math.cos(d.a) * r, Math.sin(d.a) * r, 2, 2);
    }
    const r = size * (.045 + .035 * ease(p) + .03 * this.pulse + .006 * Math.sin(t * 3) + .025 * this.talk);
    const glow = g.createRadialGradient(0, 0, 1, 0, 0, r * 2.6);
    glow.addColorStop(0, `rgba(235,252,255,${.35 + .65 * ease(p * 2)})`);
    glow.addColorStop(.22, `rgba(${C},.75)`);
    glow.addColorStop(.5, `rgba(${C},.18)`);
    glow.addColorStop(1, `rgba(${C},0)`);
    g.fillStyle = glow;
    g.beginPath(); g.arc(0, 0, r * 2.6, 0, TAU); g.fill();
    for (const [rad, seg, width, dir, from] of RINGS) {
      const on = ease((p - from) / .12);
      if (on <= 0) continue;
      const R = size * rad * (1.25 - .25 * on), spin = t * .5 * dir + (1 - on) * 3 * dir, part = TAU / seg;
      g.lineWidth = width;
      g.strokeStyle = `rgba(${C},${(.3 + .35 * this.pulse + .2) * on})`;
      for (let i = 0; i < seg; i++) { g.beginPath(); g.arc(0, 0, R, spin + i * part, spin + i * part + part * (seg === 1 ? 1 : .62) * on); g.stroke(); }
    }
    // How far along we really are.
    if (this.progress) {
    g.lineWidth = 3;
    g.strokeStyle = "#ffb454";
    g.beginPath(); g.arc(0, 0, size * .365, -TAU / 4, -TAU / 4 + TAU * p); g.stroke();
    }
    if (this.end) {
      g.lineWidth = 6 * (1 - out);
      g.strokeStyle = "rgba(235,252,255,.9)";
      g.beginPath(); g.arc(0, 0, size * .9 * out, 0, TAU); g.stroke();
    }
    g.globalAlpha = 1;
  }
}

/* Small electronic sounds made on the spot, so there are no sound files. */
export class Sound {
  constructor(context) {
    this.ac = context || new AudioContext();
    this.out = this.ac.createGain();
    this.out.gain.value = .5;
    this.out.connect(this.ac.destination);
  }
  tone(freq, to, long, loud, type = "sine", wait = 0) {
    const t = this.ac.currentTime + wait, o = this.ac.createOscillator(), v = this.ac.createGain();
    o.type = type;
    o.frequency.setValueAtTime(freq, t);
    o.frequency.exponentialRampToValueAtTime(to, t + long);
    v.gain.setValueAtTime(.0001, t);
    v.gain.exponentialRampToValueAtTime(loud, t + Math.min(.06, long / 4));
    v.gain.exponentialRampToValueAtTime(.0001, t + long);
    o.connect(v).connect(this.out);
    o.start(t);
    o.stop(t + long + .05);
  }
  power() { this.tone(38, 92, 3.2, .3); this.tone(76, 185, 3.2, .07, "triangle"); }
  step() { this.tone(880, 1320, .09, .12); this.tone(1760, 1760, .12, .06, "sine", .08); }
  ready() { this.tone(110, 55, 1.6, .35); [440, 554, 659, 880].forEach((f, i) => this.tone(f, f, 1.5 - i * .1, .07, "sine", i * .07)); }
}
