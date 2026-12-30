// Walking inside: where the walls are, where the doors are, and the way from here to there.
import {inside} from "./shape.js";
const R = .26, CELL = .2;
export class Walk {
  constructor(H) {
    this.H = H; this.walls = {}; for (let k = 0; k < Math.max(1, H.levels); k++) this.walls[k] = H.solids.filter(s => s.level === k && Math.hypot(s.b[0] - s.a[0], s.b[1] - s.a[1]) > .02);
    this.stands = {}; for (const s of H.stands || []) (this.stands[s.level] ??= []).push(s); this.grids = {};
  }
  height(x, z, level) { const r = this.H.roomAt(x, z, level); if (!r) return level > 0 ? this.H.base(level) : this.H.height(x, z); return r.level < 0 ? r.up(x, z) : r.base; }
  free(x, z, level, pad = R) { // is there room for a person
    for (const s of this.walls[level] || []) { const ex = s.b[0] - s.a[0], ez = s.b[1] - s.a[1], l = ex * ex + ez * ez, t = Math.max(0, Math.min(1, ((x - s.a[0]) * ex + (z - s.a[1]) * ez) / l)); if (Math.hypot(x - s.a[0] - ex * t, z - s.a[1] - ez * t) < pad) return false; }
    for (const s of this.stands[level] || []) { const dx = x - s.x, dz = z - s.z, c = Math.cos(s.a), q = Math.sin(s.a), u = dx * c - dz * q, v = dx * q + dz * c; if (Math.abs(u) < s.w + pad * .6 && Math.abs(v) < s.d + pad * .6) return false; }
    return !!this.H.roomAt(x, z, level);
  }
  step(p, dx, dz) { // moves, and slides along what is in the way
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .06)), q = {x: p.x, z: p.z}; for (let i = 0; i < n; i++) { const x = q.x + dx / n, z = q.z + dz / n; if (this.free(x, z, p.level)) { q.x = x; q.z = z; } else if (this.free(x, q.z, p.level)) q.x = x; else if (this.free(q.x, z, p.level)) q.z = z; else if (!this.free(q.x, q.z, p.level)) { q.x = x; q.z = z; } else break; } return q;
  }
  spot(x, z, level) { // the nearest free place
    if (this.free(x, z, level)) return [x, z]; for (let r = .15; r < 4; r += .15) for (let a = 0; a < 6.28; a += .35) { const X = x + Math.cos(a) * r, Z = z + Math.sin(a) * r; if (this.free(X, Z, level)) return [X, Z]; } return [x, z];
  }
  grid(level) { if (this.grids[level]) return this.grids[level]; const [W, D] = this.H.size, w = Math.ceil(W / CELL), d = Math.ceil(D / CELL), g = new Uint8Array(w * d); for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) g[j * w + i] = this.free((i + .5) * CELL, (j + .5) * CELL, level, .24) ? 1 : 0; return this.grids[level] = {g, w, d}; }
  way(x0, z0, x1, z1, level) { // the shortest way round everything
    const {g, w, d} = this.grid(level), id = (x, z) => Math.max(0, Math.min(d - 1, Math.floor(z / CELL))) * w + Math.max(0, Math.min(w - 1, Math.floor(x / CELL))), near = i => { if (g[i]) return i; const x = i % w, z = i / w | 0; for (let r = 1; r < 9; r++) for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) { const X = x + a, Z = z + b; if (X >= 0 && Z >= 0 && X < w && Z < d && g[Z * w + X]) return Z * w + X; } return i; };
    const s = near(id(x0, z0)), e = near(id(x1, z1)), cost = new Map([[s, 0]]), from = new Map(), heap = [[0, s]], ex = e % w, ez = e / w | 0, push = q => { heap.push(q); let i = heap.length - 1; while (i && heap[(i - 1) >> 1][0] > heap[i][0]) { [heap[i], heap[(i - 1) >> 1]] = [heap[(i - 1) >> 1], heap[i]]; i = (i - 1) >> 1; } }, pop = () => { const t = heap[0], l = heap.pop(); if (heap.length) { heap[0] = l; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= heap.length) break; if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[i][0] <= heap[c][0]) break; [heap[i], heap[c]] = [heap[c], heap[i]]; i = c; } } return t; };
    let guard = 0; while (heap.length && guard++ < 60000) { const [, i] = pop(); if (i === e) break; const x = i % w, z = i / w | 0; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { if (!a && !b) continue; const X = x + a, Z = z + b, j = Z * w + X; if (X < 0 || Z < 0 || X >= w || Z >= d || !g[j] || a && b && !(g[z * w + X] && g[Z * w + x])) continue; const c = cost.get(i) + (a && b ? 1.414 : 1); if (c < (cost.get(j) ?? 1e9)) { cost.set(j, c); from.set(j, i); push([c + Math.hypot(X - ex, Z - ez), j]); } } }
    if (!from.has(e) && s !== e) return null; const p = []; for (let i = e; i !== undefined; i = from.get(i)) p.unshift([(i % w + .5) * CELL, ((i / w | 0) + .5) * CELL]); const out = [[x0, z0]]; let at = 0; // straight lines where nothing is in the way
    const clear = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.ceil(l / .1); for (let i = 1; i < n; i++) if (!g[id(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)]) return false; return true; }; while (at < p.length - 1) { let j = p.length - 1; while (j > at + 1 && !clear(p[at], p[j])) j--; out.push(p[j]); at = j; } return out;
  }
}
export {inside};
