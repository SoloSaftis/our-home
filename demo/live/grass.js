// Real blades of grass, but only around the eye: further away nobody could tell them from the picture on the ground.
import * as T from "../vendor/three.module.js";
import {chance, inside, middle} from "./shape.js";
import {material} from "./stuff.js";

const CELL = .15, STEP = .056, hash = (a, b, c) => { let h = Math.imul(a, 374761393) ^ Math.imul(b, 668265263) ^ Math.imul(c, 1274126177); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
function clump(k) { // a few bent blades
  const p = [], n = []; for (let i = 0; i < 8; i++) { const q = s => chance("blade", k, i, s), a = q(1) * 6.283, x = (q(2) - .5) * .09, z = (q(3) - .5) * .09, h = .026 + .03 * q(4), w = .0024 + .0014 * q(5), lean = .006 + .024 * q(6), c = Math.cos(a), s = Math.sin(a), at = (u, t) => [x + c * u + s * lean * t * t, h * t, z - s * u + c * lean * t * t], up = t => { const l = [s * .45, .8 + .2 * t, c * .45], m = Math.hypot(...l); return l.map(v => v / m); };
    const A = at(-w, 0), B = at(w, 0), C = at(w * .8, .55), D = at(-w * .8, .55), E = at(0, 1); for (const [v, t] of [[A, 0], [B, 0], [C, .5], [A, 0], [C, .5], [D, .5], [D, .5], [C, .5], [E, 1]]) { p.push(...v); n.push(...up(t)); } }
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(p, 3)); g.setAttribute("normal", new T.Float32BufferAttribute(n, 3)); return g;
}
export class Grass {
  constructor(H, most = 34000) {
    this.H = H; const [w, d] = H.size; this.w = Math.ceil(w / CELL); this.d = Math.ceil(d / CELL); this.free = new Uint8Array(this.w * this.d); this.last = null; this.key = "";
    const list = H.rooms.filter(r => r.level < 0 && r.kind === "lawn"), holes = []; if (!list.length) return; for (const r of list) for (const q of r.furniture) { const [x, z] = [q.at[0] + r.move[0], q.at[1] + r.move[1]]; if (q.kind === "tree") holes.push([x + q.size[0] / 2 - .22, z + q.size[1] / 2 - .22, x + q.size[0] / 2 + .22, z + q.size[1] / 2 + .22]); else holes.push([x - .03, z - .03, x + q.size[0] + .03, z + q.size[1] + .03]); }
    for (const [x, , z] of H.drains || []) holes.push([x - .2, z - .2, x + .2, z + .2]); for (const [x, , z] of H.barrels || []) holes.push([x - .36, z - .36, x + .36, z + .36]); if (H.home.mowerDock) { const [x, z] = H.home.mowerDock; holes.push([x - .5, z - .5, x + .5, z + .5]); }
    for (let j = 0; j < this.d; j++) for (let i = 0; i < this.w; i++) { const p = [(i + .5) * CELL, (j + .5) * CELL], e = .09; this.free[j * this.w + i] = list.some(r => inside(p, r.poly)) && !holes.some(h => p[0] > h[0] && p[0] < h[2] && p[1] > h[1] && p[1] < h[3]) && ![[e, 0], [-e, 0], [0, e], [0, -e]].some(([x, z]) => !list.some(r => inside([p[0] + x, p[1] + z], r.poly))) ? 1 : 0; }
    const zone = list[0].zone; this.m = [0, 1, 2].map(k => { const m = new T.InstancedMesh(clump(k), material("grass" + k, zone), most); m.count = 0; m.frustumCulled = false; m.receiveShadow = true; m.userData.layer = "out"; H.group.add(m); return m; });
  }
  update(eye, dir, far = 9, thick = 1) { // puts the blades where the eye is now
    if (!this.m) return false; const H = this.H, y = eye.y - H.height(eye.x, eye.z), show = y < 6 && far > 0; if (!show) { if (this.key) { this.key = ""; this.m.forEach(m => m.count = 0); } return false; } const s = Math.min(3, y * .55), cx = eye.x + dir.x * s, cz = eye.z + dir.z * s, k = [Math.round(cx / .6), Math.round(cz / .6), far, thick].join(); if (k === this.key) return false; this.key = k; const n = [0, 0, 0], most = this.m[0].instanceMatrix.count;
    for (let i = Math.floor((cx - far) / STEP); i < (cx + far) / STEP; i++) for (let j = Math.floor((cz - far) / STEP); j < (cz + far) / STEP; j++) { const x = (i + hash(i, j, 1)) * STEP, z = (j + hash(i, j, 2)) * STEP, a = Math.floor(x / CELL), b = Math.floor(z / CELL); if (a < 0 || b < 0 || a >= this.w || b >= this.d || !this.free[b * this.w + a]) continue; const d = Math.hypot(x - cx, z - cz) / far; if (d > 1 || hash(i, j, 3) > thick * Math.pow(1 - d, .8) * 1.15) continue; const q = hash(i, j, 4) * 3 | 0; if (n[q] >= most) continue; const t = hash(i, j, 5) * 6.283, f = (.75 + .6 * hash(i, j, 6)) * (.55 + .45 * Math.min(1, (1 - d) * 3)), c = Math.cos(t) * f, u = Math.sin(t) * f; this.m[q].instanceMatrix.array.set([c, 0, -u, 0, 0, f, 0, 0, u, 0, c, 0, x, H.height(x, z) + .002, z, 1], n[q]++ * 16); }
    this.m.forEach((m, i) => { m.count = n[i]; m.instanceMatrix.clearUpdateRanges(); m.instanceMatrix.addUpdateRange(0, n[i] * 16); m.instanceMatrix.needsUpdate = true; }); return true;
  }
}
