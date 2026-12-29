// Watches for a view that stands still, and draws it again slowly and finely. The first movement brings back the quick picture.
import * as T from "../vendor/three.module.js";

const AUTO = 400, PHOTO = 1200, STRIPS = 8;
export class Fine {
  constructor(see) { this.see = see; this.trace = null; this.shape = ""; this.state = "off"; this.on = false; this.asked = false; this.key = ""; this.since = 0; this.load = 1; this.tell = () => {}; const gl = see().renderer.getContext(); this.able = !!gl.getExtension("EXT_color_buffer_float") && gl.getParameter(gl.MAX_TEXTURE_SIZE) >= 8192 && gl.getParameter(gl.MAX_DRAW_BUFFERS) >= 3; }
  say(state, part = 0) { const k = state + Math.round(part * 100); if (k === this.said) return; this.said = k; this.state = state; this.part = part; this.tell(state, part); }
  stop() { if (this.on || this.state === "working") this.say("off"); this.on = false; this.asked = false; this.since = performance.now(); if (this.fence) { this.see().renderer.getContext().deleteSync(this.fence); this.fence = null; } }
  drop() { this.stop(); this.trace?.drop(); this.trace = null; this.shape = ""; for (const k of ["live", "good"]) { this[k]?.dispose(); this[k] = null; } }
  // key: everything that changes the picture. shape: what changes the form of the home. True while this draws instead of the quick way
  step(key, shape, may) {
    const now = performance.now(); if (!this.able) return false; if (key !== this.key) { this.key = key; const a = this.asked && !this.on && this.state === "off"; this.stop(); this.asked = a; if (!a) return false; } if (this.on) { this.work(now); return true; }
    if (this.making || !(this.asked || may && now - this.since > 1100)) return false; if (this.trace && this.shape === shape) { this.begin(); return true; }
    this.making = true; this.say("working"); const old = this.trace; this.trace = null; old?.drop(); const want = shape; (async () => { try { const {Trace} = await import("./trace.js"), q = await Trace.make(this.see(), {size: this.asked ? 1024 : 512}); this.trace = q; this.shape = want; } catch (e) { console.warn("The fine picture is not possible here.", e.message); this.able = false; this.say("off"); } finally { this.making = false; this.see().wake(); } })(); return false;
  }
  begin() {
    const w = this.see(), {renderer, canvas, post, eye, scene, exposure} = w, x = canvas.width, y = canvas.height, make = () => new T.WebGLRenderTarget(x, y, {depthBuffer: false}); if (!this.live || this.live.width !== x || this.live.height !== y) { this.live?.dispose(); this.good?.dispose(); this.live = make(); this.good = make(); }
    post.draw(scene, eye, exposure, 1, w.rad, this.live); this.trace.w = w; this.trace.begin(x, y, eye, {clamp: 4, day: 9, disc: 1}); this.want = this.bright(); this.on = true; this.at = 0; this.k = 0; this.has = false; this.shown = 0; this.ex = 0; this.last = 0; this.most = this.asked ? PHOTO : AUTO; this.say("working");
  }
  work(now) {
    const gl = this.see().renderer.getContext(), {post, exposure, canvas} = this.see(), t = this.trace; if (this.k < 1 && this.has) { this.k = Math.min(1, this.k + Math.min(.05, (now - this.last) / 1000) / .7); post.mix(this.live.texture, this.good.texture, this.k * this.k * (3 - 2 * this.k)); } this.last = now;
    if (t.n >= this.most && !this.at) { if (this.shown !== t.n) this.show(post, true); return this.k >= 1 ? this.say("done", 1) : null; }
    if (this.fence) { const s = gl.clientWaitSync(this.fence, 0, 0); if (s === gl.TIMEOUT_EXPIRED) return; gl.deleteSync(this.fence); this.fence = null; const ms = now - this.sent; this.load = ms > 60 ? Math.max(1, this.load * .75) : ms < 44 ? Math.min(40, this.load * 1.12) : this.load; } // as much in each frame as keeps the page quick
    this.sent = now; for (let i = 0, n = Math.round(this.load); i < n && t.n <= this.most; i++) if (t.part(this.at, STRIPS)) { this.at = 0; if (!this.ex && t.n === 5) { this.ex = t.meter(this.want * 1.15, .6, 16); t.again(5 / this.ex); } if (t.n >= 32 && t.n >= this.shown * 1.35) this.show(post); this.say("working", t.n / this.most); if (t.n >= this.most) break; } else this.at++; this.fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush();
  }
  bright() { // how light the quick picture is, so that the fine one does not jump
    const {width: w, height: h} = this.live, d = new Uint8Array(w * h * 4); this.see().renderer.readRenderTargetPixels(this.live, 0, 0, w, h, d); const back = [...Array(256)].map((_, i) => { let y = i / 255; y = Math.min(.985, y <= .04045 ? y / 12.92 : Math.pow((y + .055) / 1.055, 2.4)); const a = 2.43 * y - 2.51, b = .59 * y - .03; return (-b - Math.sqrt(Math.max(0, b * b - .56 * a * y))) / (2 * a) / .78; }); let s = 0, n = 0; for (let y = 0; y < h; y += 3) for (let x = 0; x < w; x += 3) { const i = (y * w + x) * 4, k = 1.3 - Math.hypot(x / w - .5, y / h - .5); s += Math.log(Math.min(4, back[d[i]] * .3 + back[d[i + 1]] * .59 + back[d[i + 2]] * .11) + .004) * k; n += k; } return Math.min(.5, Math.max(.05, Math.exp(s / n)));
  }
  show(post) { const t = this.trace, w = this.good.width, h = this.good.height; if (!this.shown) this.tone = t.tone().map(v => 1 + (v - 1) * .5); this.shown = t.n; post.finish(t.clean(t.n < 120 ? 8 : t.n < 300 ? 5 : 3, 6), w, h, this.ex, this.good, this.tone); this.has = true; if (this.k >= 1) post.mix(this.live.texture, this.good.texture, 1); }
  picture() { const {post, canvas} = this.see(); if (!this.has) return null; post.mix(this.live.texture, this.good.texture, 1); return new Promise(r => canvas.toBlob(r, "image/png")); }
}
