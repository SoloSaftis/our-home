// Shapes, and one collector that joins everything of the same material in the same place, so that the graphics card gets few and large pieces.
import * as T from "../vendor/three.module.js";
import {RoundedBoxGeometry} from "../vendor/RoundedBoxGeometry.js";
import {mergeGeometries} from "../vendor/BufferGeometryUtils.js";
import {material, scaleOf} from "./stuff.js";

export const chance = (...w) => { let h = 2166136261; for (const c of w.join("|")) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; h = Math.imul(h, 2246822519); return ((h ^ h >>> 13) >>> 0) / 4294967296; };
export const area = p => p.reduce((s, [x, y], i) => { const [a, b] = p[(i + 1) % p.length]; return s + x * b - a * y; }, 0) / 2;
export const inside = ([x, y], s) => s.reduce((hit, [x1, y1], i) => { const [x2, y2] = s[(i + 1) % s.length]; return (y1 > y) !== (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1 ? !hit : hit; }, false);
export const middle = s => { let a = 0, x = 0, y = 0; s.forEach(([x1, y1], i) => { const [x2, y2] = s[(i + 1) % s.length], q = x1 * y2 - x2 * y1; a += q; x += (x1 + x2) * q; y += (y1 + y2) * q; }); return [x / (3 * a), y / (3 * a)]; };
export const step = (a, b, x) => { x = Math.max(0, Math.min(1, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
export function grow(poly, d) { // the same shape, d metres larger all the way round
  const p = area(poly) < 0 ? [...poly].reverse() : poly, n = p.length;
  return p.map((b, i) => {
    const a = p[(i + n - 1) % n], c = p[(i + 1) % n], u = [b[0] - a[0], b[1] - a[1]], v = [c[0] - b[0], c[1] - b[1]], lu = Math.hypot(...u), lv = Math.hypot(...v);
    const n1 = [u[1] / lu, -u[0] / lu], n2 = [v[1] / lv, -v[0] / lv], k = d / Math.max(.3, 1 + n1[0] * n2[0] + n1[1] * n2[1]); return [b[0] + (n1[0] + n2[0]) * k, b[1] + (n1[1] + n2[1]) * k];
  });
}

function painted(g, scale, grain, shift = 0) { // lays the picture on each side of a shape, in metres. grain: the direction of the wood
  const p = g.attributes.position, uv = new Float32Array(p.count * 2), a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3(), n = new T.Vector3();
  for (let i = 0; i < p.count; i += 3) {
    a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1); c.fromBufferAttribute(p, i + 2); n.copy(b).sub(a).cross(c.clone().sub(a)); const x = Math.abs(n.x), y = Math.abs(n.y), z = Math.abs(n.z);
    let u, v; if (y >= x && y >= z) [u, v] = grain === "z" ? [2, 0] : [0, 2]; else if (x >= z) [u, v] = grain === "y" ? [1, 2] : [2, 1]; else [u, v] = grain === "y" ? [1, 0] : [0, 1];
    [a, b, c].forEach((q, k) => { uv[(i + k) * 2] = q.getComponent(u) / scale + shift; uv[(i + k) * 2 + 1] = q.getComponent(v) / scale * (v === 2 ? -1 : 1) + shift * 1.7; });
  }
  g.setAttribute("uv", new T.BufferAttribute(uv, 2)); return g;
}
const plain = g => { const q = g.index ? g.toNonIndexed() : g; for (const k of Object.keys(q.attributes)) if (!["position", "normal", "uv"].includes(k)) q.deleteAttribute(k); q.clearGroups(); return q; };


export class Collector {
  constructor() { this.lists = new Map(); this.meshes = []; }
  add(g, key, zone, layer, o = {}) {
    const k = key + "|" + zone.id + "|" + layer + "|" + (o.shadow === false ? 0 : 1); if (!this.lists.has(k)) this.lists.set(k, {key, zone, layer, shadow: o.shadow !== false, list: []});
    this.lists.get(k).list.push(g); g.computeBoundingBox(); zone.box.union(g.boundingBox);
  }
  build(group) {
    for (const q of this.lists.values()) {
      const m = new T.Mesh(mergeGeometries(q.list), material(q.key, q.zone)); m.castShadow = q.shadow; m.receiveShadow = true; m.userData.layer = q.layer; m.matrixAutoUpdate = false; group.add(m); this.meshes.push(m); q.list.forEach(g => g.dispose());
    }
    this.lists.clear();
  }
}

// A pen that draws in one place of the house, and can be moved and turned
export class Pen {
  constructor(collector, zone, layer, m = new T.Matrix4()) { this.c = collector; this.zone = zone; this.layer = layer; this.m = m; this.o = {}; }
  at(x, y, z, turn = 0) { const p = new Pen(this.c, this.zone, this.layer, this.m.clone().multiply(new T.Matrix4().makeRotationY(-turn * Math.PI / 180).setPosition(x, y, z))); p.o = this.o; p.models = this.models; return p; }
  tilt(x, y, z, ax, ay, az) { const p = new Pen(this.c, this.zone, this.layer, this.m.clone().multiply(new T.Matrix4().makeRotationFromEuler(new T.Euler(ax, ay, az)).setPosition(x, y, z))); p.o = this.o; p.models = this.models; return p; }
  on(layer, zone = this.zone) { const p = new Pen(this.c, zone, layer, this.m); p.o = this.o; p.models = this.models; return p; }
  put(g, key, o = {}) { g.applyMatrix4(this.m); this.c.add(g, key, this.zone, this.layer, {...this.o, ...o}); return this; }
  box(x0, y0, z0, x1, y1, z1, key, o = {}) {
    const w = x1 - x0, h = y1 - y0, d = z1 - z0; if (w <= 0 || h <= 0 || d <= 0) return this; const r = Math.min(o.r || 0, w / 2.02, h / 2.02, d / 2.02);
    const g = plain(r > .001 ? new RoundedBoxGeometry(w, h, d, o.n || 2, r) : new T.BoxGeometry(w, h, d)); if (o.puff) { const p = g.attributes.position, [a, b, c] = o.puff; for (let i = 0; i < p.count; i++) { const x = p.getX(i) / w * 2, y = p.getY(i) / h * 2, z = p.getZ(i) / d * 2; p.setXYZ(i, p.getX(i) + Math.sign(x) * a * (1 - y * y) * (1 - z * z) * Math.abs(x), p.getY(i) + Math.sign(y) * b * (1 - x * x) * (1 - z * z) * Math.abs(y), p.getZ(i) + Math.sign(z) * c * (1 - x * x) * (1 - y * y) * Math.abs(z)); } g.computeVertexNormals(); }
    g.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); const e = this.m.elements; return this.put(painted(g, scaleOf(key), o.grain || (h > w && h > d ? "y" : d > w ? "z" : "x"), chance(e[12].toFixed(1), e[14].toFixed(1), x0.toFixed(2), z0.toFixed(2), y0.toFixed(1))), key, o);
  }
  cushion(x0, y0, z0, x1, y1, z1, key, puff = [.01, .035, .01], r) { const w = x1 - x0, h = y1 - y0, d = z1 - z0, g = plain(new T.BoxGeometry(w, h, d, 8, 4, 8)), p = g.attributes.position, R = r || Math.min(w, h, d) * .42, q = new T.Vector3(), i3 = new T.Vector3(w / 2 - R, h / 2 - R, d / 2 - R);
    for (let i = 0; i < p.count; i++) { q.fromBufferAttribute(p, i); const x = q.x / w * 2, y = q.y / h * 2, z = q.z / d * 2, c = q.clone().clamp(i3.clone().negate(), i3), n = q.clone().sub(c); if (n.length() > 0) n.setLength(R); q.copy(c).add(n); q.x += Math.sign(x) * puff[0] * (1 - y * y) * (1 - z * z) * Math.abs(x); q.y += Math.sign(y) * puff[1] * (1 - x * x) * (1 - z * z) * Math.abs(y); q.z += Math.sign(z) * puff[2] * (1 - x * x) * (1 - y * y) * Math.abs(z); p.setXYZ(i, q.x, q.y, q.z); }
    painted(g, scaleOf(key), "x", chance(x0, z0)); const smooth = softened(g); smooth.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); return this.put(smooth, key); }
  cyl(x, y0, y1, z, r, key, o = {}) { const g = plain(new T.CylinderGeometry(o.top ?? r, r, y1 - y0, o.n || 20, 1, !!o.open)); g.translate(x, (y0 + y1) / 2, z); return this.put(g, key, o); }
  ball(x, y, z, r, key, o = {}) { const g = plain(new T.SphereGeometry(r, o.n || 18, o.k || 12)); g.scale(1, o.sy || 1, 1); g.translate(x, y, z); return this.put(g, key, o); }
  lathe(x, y, z, points, key, o = {}) { const g = plain(new T.LatheGeometry(points.map(([a, b]) => new T.Vector2(a, b)), o.n || 28)); g.translate(x, y, z); return this.put(g, key, o); }
  ring(x, y, z, R, r, key, o = {}) { const g = plain(new T.TorusGeometry(R, r, o.k || 10, o.n || 40)); if (o.flat) g.rotateX(Math.PI / 2); if (o.side) g.rotateY(Math.PI / 2); g.translate(x, y, z); return this.put(g, key, o); }
  tube(points, r, key, o = {}) { const c = o.straight ? points.slice(1).reduce((q, p, i) => (q.add(new T.LineCurve3(new T.Vector3(...points[i]), new T.Vector3(...p))), q), new T.CurvePath()) : new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), !!o.closed); return this.put(plain(new T.TubeGeometry(c, o.n || points.length * 6, r, o.k || 8, !!o.closed)), key, o); }
  poly(points, y, key, o = {}) { // a flat shape with any corners. up: which side is seen
    const p = points.map(([x, z]) => new T.Vector2(x, -z)), s = new T.Shape(p); for (const h of o.holes || []) s.holes.push(new T.Path(h.map(([x, z]) => new T.Vector2(x, -z))));
    let g = plain(new T.ShapeGeometry(s)); g.rotateX(-Math.PI / 2); if (o.down) { const q = g.attributes.position, n = g.attributes.normal; for (let i = 0; i < q.count; i += 3) { const a = [q.getX(i), q.getY(i), q.getZ(i)]; q.setXYZ(i, q.getX(i + 1), q.getY(i + 1), q.getZ(i + 1)); q.setXYZ(i + 1, ...a); } for (let i = 0; i < n.count; i++) n.setXYZ(i, 0, -1, 0); }
    if (o.fine) g = finer(g, o.fine, o.where); g.translate(0, y, 0); if (o.height) { const q = g.attributes.position; for (let i = 0; i < q.count; i++) q.setY(i, y + o.height(q.getX(i), q.getZ(i))); g.computeVertexNormals(); }
    return this.put(painted(g, scaleOf(key), o.grain || "x", o.shift || 0), key, o);
  }
  quad(a, b, c, d, key, o = {}) { const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(new Float32Array([...a, ...b, ...c, ...a, ...c, ...d]), 3)); g.computeVertexNormals(); return this.put(painted(g, scaleOf(key), o.grain || "x"), key, o); }
  // small pictures with leaves, turned every way. normals point away from the middle, which makes soft round shapes
  leaves(cards, key) { // [x, y, z, size, middle x, middle y, middle z]
    const n = cards.length, pos = new Float32Array(n * 18), nor = new Float32Array(n * 18), uv = new Float32Array(n * 12), e = new T.Euler(), v = new T.Vector3(), m = new T.Matrix4(), c = [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]];
    cards.forEach(([x, y, z, s, a, b, d], i) => { e.set(chance(i, x) * 6.3, chance(i, y) * 6.3, chance(i, z) * 6.3); m.makeRotationFromEuler(e); const flip = chance(i, s) > .5 ? 1 : -1; c.forEach(([p, q], k) => { v.set(p * s / 2 * flip, q * s / 2, 0).applyMatrix4(m); const j = (i * 6 + k) * 3; pos.set([x + v.x, y + v.y, z + v.z], j); v.set(x + v.x * .5 - a, y + v.y * .5 - b, z + v.z * .5 - d).normalize(); nor.set([v.x, v.y, v.z], j); uv.set([(p + 1) / 2, (q + 1) / 2], (i * 6 + k) * 2); }); });
    const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(pos, 3)); g.setAttribute("normal", new T.BufferAttribute(nor, 3)); g.setAttribute("uv", new T.BufferAttribute(uv, 2)); return this.put(g, key);
  }
  model(name, o = {}) { this.models.push({name, zone: this.zone, layer: this.layer, m: this.m.clone().multiply(new T.Matrix4().makeRotationY(-(o.turn || 0) * Math.PI / 180).setPosition(o.x || 0, o.y || 0, o.z || 0)), ...o}); return this; }
}
function softened(g) { // the same normal where points meet, so that a cushion has no edges
  g.computeVertexNormals(); const p = g.attributes.position, n = g.attributes.normal, sum = new Map(), k = i => `${Math.round(p.getX(i) * 2000)},${Math.round(p.getY(i) * 2000)},${Math.round(p.getZ(i) * 2000)}`;
  for (let i = 0; i < p.count; i++) { const q = k(i), v = sum.get(q) || [0, 0, 0]; v[0] += n.getX(i); v[1] += n.getY(i); v[2] += n.getZ(i); sum.set(q, v); }
  for (let i = 0; i < p.count; i++) { const v = sum.get(k(i)), l = Math.hypot(...v) || 1; n.setXYZ(i, v[0] / l, v[1] / l, v[2] / l); } return g;
}
function finer(g, size, where = () => true) { // splits large triangles, for ground that is not flat
  let list = []; const p = g.attributes.position; for (let i = 0; i < p.count; i += 3) list.push([0, 1, 2].map(k => [p.getX(i + k), p.getY(i + k), p.getZ(i + k)])); const out = [];
  while (list.length) { const t = list.pop(), l = [0, 1, 2].map(k => Math.hypot(t[k][0] - t[(k + 1) % 3][0], t[k][2] - t[(k + 1) % 3][2])), k = l.indexOf(Math.max(...l)); if (l[k] <= size || !where(t)) { out.push(t); continue; } const a = t[k], b = t[(k + 1) % 3], c = t[(k + 2) % 3], m = a.map((v, i) => (v + b[i]) / 2); list.push([a, m, c], [m, b, c]); }
  const q = new T.BufferGeometry(); q.setAttribute("position", new T.BufferAttribute(new Float32Array(out.flat(2)), 3)); q.computeVertexNormals(); return q;
}
