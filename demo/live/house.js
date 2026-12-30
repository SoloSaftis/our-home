// Builds the house and the ground from the home file. x goes right and y goes down in the file. Here y is up, so the file's y is called z.
import * as T from "../vendor/three.module.js";
import {Zone} from "./stuff.js";
import {Collector, Pen, area, chance, grow, inside, middle, step} from "./shape.js";
import {furnish} from "./things.js";
import {fit} from "./lamps.js";
import {devices} from "./devices.js";
import {machines} from "./robots.js";

export const HIGH = 2.7, SLAB = .38, HEAD = 2.35, IN = .06, OUT = .24;
export const OPEN = {lawn: 1, drive: 1, terrace: 1, beds: 1, balcony: 1};
const FLOOR = {kitchen: "oak", living: "oak", garden: "oak", hall: "tiles", bath: "tiles", store: "tiles", garage: "concrete", bed: "walnut", work: "walnut", dressing: "walnut", terrace: "paving", balcony: "paving", drive: "drive", lawn: "lawn", beds: "gravel"};
const WALL = {bath: "walltiles", garage: "paint_grey", store: "paint"}, SILL = {kitchen: 1.02, bath: 1.25, garage: 1.5, store: 1.2};
const OUTER = {render: "render", timber: "cladding", stone: "stone", glass: "frame"};
const near = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < .03;
const on = (p, a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]), t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / l, d = Math.abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / l; return d < .03 ? t : null; };
const turned = p => area(p) < 0 ? [...p].reverse() : p;

export function build(home, state = home) {
  const outside = home.floors.find(f => f.outside), floors = home.floors.filter(f => !f.outside), [ox, oz] = outside?.house || [0, 0];
  const fall = outside?.fall, by = fall?.by || .06, height = fall ? (x, z) => by * (1 - step(fall.from, fall.to, z)) : () => 0, BASE = outside ? by + .04 : 0;
  const H = {home, floors, outside, rooms: [], zones: new Map(), solids: [], holes: [], moving: [], models: [], lamps: [], spots: {}, group: new T.Group(), height, by, BASE, base: k => BASE + k * (HIGH + SLAB), levels: floors.length, rails: [], covers: []};
  const c = H.collector = new Collector(), zone = (id, ins, level) => { if (!H.zones.has(id)) H.zones.set(id, new Zone(id, ins, level)); return H.zones.get(id); };
  const pen = (z, layer) => { const p = new Pen(c, z, layer); p.models = H.models; return p; }; H.pen = pen; H.zone = zone;
  const span = floors.flatMap(f => f.rooms.flatMap(r => r.shape)); H.size = outside?.size || [Math.max(...span.map(p => p[0])), Math.max(...span.map(p => p[1]))];

  floors.forEach((f, level) => f.rooms.forEach(r => { const out = !!OPEN[r.kind], q = {...r, floor: f.id, level, base: H.base(level), poly: turned(r.shape.map(p => [p[0] + ox, p[1] + oz])), move: [ox, oz], open: out, index: H.rooms.length, zone: zone(r.id, !out, level)}; q.zone.u.uHead.value = q.base + HEAD; H.rooms.push(q); }));
  const box = p => { const xs = p.map(q => q[0]), zs = p.map(q => q[1]); return [Math.min(...xs), Math.min(...zs), Math.max(...xs), Math.max(...zs)]; }; H.boxOf = box;
  const indoor = k => H.rooms.filter(r => r.level === k && !r.open), touch = r => indoor(0).some(q => q.poly.some((a, i) => { const b = q.poly[(i + 1) % q.poly.length]; return r.poly.some((c2, j) => { const d = r.poly[(j + 1) % r.poly.length], s = on(c2, a, b), e = on(d, a, b), l = Math.hypot(b[0] - a[0], b[1] - a[1]); return s != null && e != null && Math.min(Math.max(s, e), l) - Math.max(Math.min(s, e), 0) > .3; }); }));
  if (outside) outside.rooms.forEach(r => { const q = {...r, floor: outside.id, level: -1, poly: turned(r.shape), move: [0, 0], open: true, index: H.rooms.length, zone: zone(r.id, false, 0)}, m = middle(q.poly); q.flat = r.kind === "terrace" || r.kind === "drive"; q.base = q.flat ? touch(q) ? by : height(...m) + .02 : height(...m); q.up = q.flat ? () => q.base : height; H.rooms.push(q); });
  H.roomAt = (x, z, level) => H.rooms.find(r => (level > 0 ? r.level === level : r.level <= 0) && (r.level === 0 || level > 0 || !0) && inside([x, z], r.poly) && r.level === (level > 0 ? level : 0)) || (level > 0 ? null : H.rooms.find(r => r.level === -1 && inside([x, z], r.poly)));

  if (outside) ground(H, c, pen, zone, box);
  for (let k = 0; k < H.levels; k++) storey(H, k, pen, zone, box);
  for (const r of H.rooms.filter(r => r.kind === "balcony")) balcony(H, r, pen, zone, box);
  for (const r of H.rooms) for (const q of r.furniture) { const x = q.at[0] + q.size[0] / 2 + r.move[0], z = q.at[1] + q.size[1] / 2 + r.move[1], y = r.open && r.level < 0 ? r.up(x, z) : r.base; furnish(H, r, q, pen(r.zone, r.level < 0 ? "out" : "f" + r.level).at(x, y, z, q.turn || 0), x, z); }
  for (const r of H.rooms) r.lights.forEach((l, i) => fit(H, r, l, i, pen));
  devices(H, state); machines(H, state); for (const r of H.rooms) for (const [x, z] of r.gate?.posts || []) H.solids.push({level: 0, a: [x - .22, z], b: [x + .22, z]});
  rain(H, pen, zone, box); c.build(H.group); return H;
}

// ---- walls, floors and ceilings of one floor
function storey(H, k, pen, zone, box) {
  const list = H.rooms.filter(r => r.level === k && !r.open), below = H.rooms.filter(r => r.level === k - 1 && !r.open), above = H.rooms.filter(r => r.level === k + 1), y0 = H.base(k), F = "f" + k, U = "u" + k, R = "r" + k; if (!list.length) return;
  const stairs = r => (r ? r.furniture : []).filter(q => q.kind === "stairs").map(q => ({x0: q.at[0] + r.move[0], z0: q.at[1] + r.move[1], x1: q.at[0] + q.size[0] + r.move[0], z1: q.at[1] + q.size[1] + r.move[1]})), rect = s => [[s.x0, s.z0], [s.x1, s.z0], [s.x1, s.z1], [s.x0, s.z1]];
  for (const r of list) { // holes: doors and windows, each once
    for (const [kind, l] of [["door", r.doors], ["window", r.windows]]) for (const q of l) {
      const a = [q[0] + r.move[0], q[1] + r.move[1]], b = [q[2] + r.move[0], q[3] + r.move[1]], m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], w = Math.hypot(b[0] - a[0], b[1] - a[1]); if (H.holes.some(h => h.level === k && near(h.m, m))) continue;
      const u = [(b[0] - a[0]) / w, (b[1] - a[1]) / w], n = [u[1], -u[0]], side = s => list.find(q => inside([m[0] + n[0] * .1 * s, m[1] + n[1] * .1 * s], q.poly)), both = [side(1), side(-1)], other = both.find(q => q && q.id !== r.id), outer = !both[0] || !both[1], gate = r.kind === "garage" && kind === "door" && w > 2.2;
      const outw = outer ? (both[0] ? [-n[0], -n[1]] : n) : null, sill = kind === "window" ? SILL[r.kind] ?? (w < .7 ? .9 : 0) : 0; H.holes.push({level: k, a, b, m, w, u, n: outw || n, kind, room: r, other: other || null, outer, gate, sill, leaf: both[0]?.id === r.id ? 1 : -1, base: y0, look: gate ? "gate" : kind === "window" ? "window" : outer ? w < 1.6 ? "front" : "slide" : w < 1.6 ? "leaf" : "open"});
    }
  }
  const holes = H.holes.filter(h => h.level === k), free = [];
  for (const r of list) {
    const P = pen(r.zone, F), up = pen(r.zone, U), top = pen(r.zone, R), cap = pen(zone("cap", false, k), "c" + k), p = r.poly, inn = grow(p, -IN), wall = WALL[r.kind] || "paint", accent = {main_bedroom: [-1, 0, "paint_dark"], study: [0, 1, "paint_dark"], cinema: [0, 0, "paint_dark"], room_ivy: [-1, 0, "paint_clay"], room_theo: [-1, 0, "paint_blue"], room_nora: [1, 0, "paint_plum"]}[r.id];
    const voids = k > 0 ? stairs(r) : [], over = above.length ? stairs(r).filter(s => above.some(q => stairs(q).some(e => Math.abs(e.x0 - s.x0) < .3 && Math.abs(e.z0 - s.z0) < .3))) : [];
    P.poly(p, y0, r.id === "conservatory" ? "tiles" : FLOOR[r.kind] || "oak", {holes: voids.map(rect), shift: chance(r.id), shadow: false}); top.poly(p, y0 + HIGH, r.kind === "garage" ? "paint_grey" : "ceiling", {down: true, holes: r.beams ? [glassRoof(r, box)] : over.map(rect)});
    for (const s of voids) { const q = rect(s); q.forEach((a, i) => { const b = q[(i + 1) % 4]; P.quad([a[0], y0 - SLAB, a[1]], [b[0], y0 - SLAB, b[1]], [b[0], y0, b[1]], [a[0], y0, a[1]], "ceiling"); }); r.voids = voids; }
    p.forEach((a, i) => {
      const b = p[(i + 1) % p.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], out = [u[1], -u[0]], ia = inn[i], ib = inn[(i + 1) % p.length], at = (t, o) => [a[0] + u[0] * t + out[0] * o, a[1] + u[1] * t + out[1] * o];
      const cuts = [0, l]; for (const q of list) if (q !== r) for (const c of q.poly) { const t = on(c, a, b); if (t > .01 && t < l - .01) cuts.push(t); } cuts.sort((x, y) => x - y);
      const gaps = holes.map(h => { const s = on(h.a, a, b), e = on(h.b, a, b); return s == null || e == null ? null : {h, s: Math.max(0, Math.min(s, e)), e: Math.min(l, Math.max(s, e))}; }).filter(q => q && q.e - q.s > .1).sort((x, y) => x.s - y.s);
      const s0 = (ia[0] - a[0]) * u[0] + (ia[1] - a[1]) * u[1], s1 = (ib[0] - a[0]) * u[0] + (ib[1] - a[1]) * u[1], key = accent && (!accent[0] && !accent[1] || out[0] * accent[0] + out[1] * accent[1] > .9) ? accent[2] : r.kind === "bed" ? "paint_warm" : wall;
      const face = (q, s, e, lo, hi) => { if (e - s < .002 || hi - lo < .002) return; const A = at(s, -IN), B = at(e, -IN); q.quad([A[0], y0 + lo, A[1]], [B[0], y0 + lo, B[1]], [B[0], y0 + hi, B[1]], [A[0], y0 + hi, A[1]], key); };
      const skirt = (s, e) => { if (e - s < .05 || r.kind === "bath" || r.kind === "garage") return; const A = at(s, -IN - .012), B = at(e, -IN - .012), C = at(s, -IN), D = at(e, -IN); P.quad([A[0], y0, A[1]], [B[0], y0, B[1]], [B[0], y0 + .09, B[1]], [A[0], y0 + .09, A[1]], "skirting"); P.quad([A[0], y0 + .09, A[1]], [B[0], y0 + .09, B[1]], [D[0], y0 + .09, D[1]], [C[0], y0 + .09, C[1]], "skirting"); };
      let t = s0; for (const q of gaps) { face(P, t, q.s, 0, HEAD); skirt(t, q.s); H.solids.push({level: k, a: at(t, 0), b: at(q.s, 0)}); if (q.h.sill) { face(P, q.s, q.e, 0, q.h.sill); skirt(q.s, q.e); } if (q.h.kind === "window") H.solids.push({level: k, a: at(q.s, 0), b: at(q.e, 0)}); t = q.e; } face(P, t, s1, 0, HEAD); skirt(t, s1); H.solids.push({level: k, a: at(t, 0), b: at(s1, 0)}); face(up, s0, s1, HEAD, HIGH);
      t = 0; const lid = (s, e) => { if (e - s < .002) return; const A = at(s === 0 ? s0 : s, -IN), B = at(e === l ? s1 : e, -IN), C = at(e, 0), D = at(s, 0); cap.quad([A[0], y0 + HEAD, A[1]], [B[0], y0 + HEAD, B[1]], [C[0], y0 + HEAD, C[1]], [D[0], y0 + HEAD, D[1]], "cap", {shadow: false}); cap.quad([D[0], y0 + HEAD, D[1]], [C[0], y0 + HEAD, C[1]], [B[0], y0 + HEAD, B[1]], [A[0], y0 + HEAD, A[1]], "cap", {shadow: false}); };
      for (const q of gaps) { lid(t, q.s); t = q.e; } lid(t, l);
      for (const {h, s, e} of gaps) reveal(P, at, s, e, -IN, 0, y0, h.sill, h.outer ? "frame" : h.look === "open" ? wall : "skirting", out, u, up, h.sill || h.outer ? null : FLOOR[r.kind]);
      for (let j = 0; j < cuts.length - 1; j++) { const s = cuts[j], e = cuts[j + 1]; if (e - s < .01) continue; const m = at((s + e) / 2, .1); if (!list.some(q => q !== r && inside(m, q.poly))) free.push({a: at(s, 0), b: at(e, 0), r}); }
    });
  }
  // the outer walls, end to end
  const left = [...free], loops = []; while (left.length) { const run = [left.shift()]; for (;;) { const i = left.findIndex(e => near(e.a, run.at(-1).b)); if (i < 0) break; run.push(left.splice(i, 1)[0]); } loops.push(run); } H.loops ??= []; H.loops[k] = loops;
  const covered = (x, z) => above.some(r => inside([x, z], r.poly)), last = k === H.levels - 1;
  for (const run of loops) {
    const p = run.map(e => e.a), big = grow(p, OUT);
    run.forEach((e, i) => {
      const a = e.a, b = e.b, A = big[i], B = big[(i + 1) % run.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], out = [u[1], -u[0]], at = (t, o) => [a[0] + u[0] * t + out[0] * o, a[1] + u[1] * t + out[1] * o];
      const side = Math.abs(out[1]) > .7 ? out[1] < 0 ? "north" : "south" : out[0] < 0 ? "west" : "east", z = zone(`wall${k}${side}`, false, k), P = pen(z, F), up = pen(z, U), cap = pen(zone("cap", false, k), "c" + k), key = OUTER[e.r.outer] || "render", s0 = (A[0] - a[0]) * u[0] + (A[1] - a[1]) * u[1], s1 = (B[0] - a[0]) * u[0] + (B[1] - a[1]) * u[1];
      const face = (q, s, f, lo, hi, m = key, o = OUT) => { if (f - s < .002 || hi - lo < .002) return; const C = at(s, o), D = at(f, o); q.quad([D[0], y0 + lo, D[1]], [C[0], y0 + lo, C[1]], [C[0], y0 + hi, C[1]], [D[0], y0 + hi, D[1]], m, {grain: "x"}); };
      const gaps = holes.filter(h => h.outer).map(h => { const s = on(h.a, a, b), f = on(h.b, a, b); return s == null || f == null || Math.max(s, f) < .05 || Math.min(s, f) > l - .05 ? null : {h, s: Math.min(s, f), e: Math.max(s, f)}; }).filter(Boolean).sort((x, y) => x.s - y.s);
      let t = s0; for (const q of gaps) { face(P, t, q.s, 0, HEAD); if (q.h.sill) face(P, q.s, q.e, 0, q.h.sill); reveal(P, at, q.s, q.e, 0, OUT, y0, q.h.sill, "frame", out, u, up); t = q.e; } face(P, t, s1, 0, HEAD); face(up, s0, s1, HEAD, HIGH + (last ? .02 : 0));
      if (k === 0) face(P, s0, s1, -H.BASE - .1, 0, "graphite", OUT - .03); else { face(P, s0, s1, -SLAB, 0); const C = at(0, 0), D = at(l, 0); P.quad([D[0], y0 - SLAB + .015, D[1]], [B[0], y0 - SLAB + .015, B[1]], [A[0], y0 - SLAB + .015, A[1]], [C[0], y0 - SLAB + .015, C[1]], "soffit"); P.quad([C[0], y0 - SLAB + .015, C[1]], [A[0], y0 - SLAB + .015, A[1]], [B[0], y0 - SLAB + .015, B[1]], [D[0], y0 - SLAB + .015, D[1]], "soffit"); }
      t = 0; const lid = (s, f) => { if (f - s < .002) return; const C = at(s, 0), D = at(f, 0), E = at(s === 0 ? s0 : s, OUT), G = at(f === l ? s1 : f, OUT); for (const q of [[C, D, G, E], [E, G, D, C]]) cap.quad(...q.map(v => [v[0], y0 + HEAD, v[1]]), "cap", {shadow: false}); }; for (const q of gaps) { lid(t, q.s); t = q.e; } lid(t, l);
      // the edge of the roof, where nothing is built on top
      const roof = pen(zone("roof" + k, false, k + (last ? 0 : 1)), R), n = Math.max(1, Math.round(l / .1)); let from = null; const edge = (s, f) => {
        const s2 = s < .01 ? s0 : s, f2 = f > l - .01 ? s1 : f, hi = HIGH + SLAB + .16, rp = pen(z, R), C = at(s2, -.05), D = at(f2, -.05); face(rp, s2, f2, HIGH, hi); roof.quad([C[0], y0 + HIGH, C[1]], [D[0], y0 + HIGH, D[1]], [D[0], y0 + hi, D[1]], [C[0], y0 + hi, C[1]], key === "frame" ? "graphite" : "render");
        const q = [at(s2 - (s < .01 ? .03 : 0), -.08), at(f2 + (f > l - .01 ? .03 : 0), -.08), at(f2 + (f > l - .01 ? .03 : 0), OUT + .03), at(s2 - (s < .01 ? .03 : 0), OUT + .03)], xs = q.map(v => v[0]), zs = q.map(v => v[1]); if (Math.abs(u[0]) > .99 || Math.abs(u[1]) > .99) roof.box(Math.min(...xs), y0 + hi, Math.min(...zs), Math.max(...xs), y0 + hi + .035, Math.max(...zs), "graphite"); else roof.quad(...[3, 2, 1, 0].map(j => [q[j][0], y0 + hi + .02, q[j][1]]), "graphite");
      };
      for (let j = 0; j <= n; j++) { const m = at((j + .5) * l / n, -.12), bare = j < n && (last || !covered(...m)); if (bare && from == null) from = j; if (!bare && from != null) { edge(from * l / n, j * l / n); from = null; } }
    });
  }
  for (const r of list) { const roof = pen(zone("roof" + k, false, k + (last ? 0 : 1)), R), over = above.length ? stairs(r) : [];
    if (r.kind === "garden" && !above.some(q => inside(middle(r.poly), q.poly))) { const hole = glassRoof(r, box), g = pen(r.zone, R), [a, b, c, d] = r.skylight = [...hole[0], ...hole[2]], lo = y0 + HIGH, hi = lo + SLAB; roof.poly(r.poly, hi - .06, "roofing", {holes: [hole]});
      hole.forEach((p, i) => { const q = hole[(i + 1) % 4]; g.quad([p[0], lo, p[1]], [q[0], lo, q[1]], [q[0], hi, q[1]], [p[0], hi, p[1]], "ceiling"); g.quad([q[0], lo, q[1]], [p[0], lo, p[1]], [p[0], hi + .03, p[1]], [q[0], hi + .03, q[1]], "graphite"); }); // the sides of the opening
      for (const [x0, z0, x1, z1] of r.beams || []) { const [X0, Z0, X1, Z1] = [x0 + r.move[0], z0 + r.move[1], x1 + r.move[0], z1 + r.move[1]], along = Math.abs(X1 - X0) > Math.abs(Z1 - Z0), w = along ? .035 : .05, tall = along ? .12 : .2; g.box(along ? X0 : X0 - w, lo, along ? Z0 - w : Z0, along ? X1 : X0 + w, lo + tall, along ? Z0 + w : Z1, "iron"); } // steel from wall to wall
      const n = Math.round((d - b) / .85), m = 3; for (let i = 0; i <= n; i++) { const z = b + (d - b) * i / n; g.box(a, hi - .05, z - .02, c, hi + .012, z + .02, "frame"); } for (let i = 0; i <= m; i++) { const x = a + (c - a) * i / m; g.box(x - .02, hi - .05, b, x + .02, hi + .012, d, "frame"); } }
    else roof.poly(r.poly, y0 + HIGH + SLAB - .06, "roofing", {holes: over.map(rect)}); }
  if (last) panels(H, list, y0 + HIGH + SLAB - .06, pen(zone("roof" + k, false, k), R));
  if (k > 0) for (const r of [...list, ...H.rooms.filter(q => q.level === k && q.open)]) pen(zone("soffit", false, 0), F).poly(r.poly, y0 - SLAB + .02, "soffit", {down: true, holes: stairs(r).map(rect), grain: "x"});
  for (const h of holes) opening(H, h, pen, zone);
}

const glassRoof = (r, box) => { const b = box(r.poly); return [[b[0] + .45, b[1] + .5], [b[2] - .45, b[1] + .5], [b[2] - .45, b[3] - .5], [b[0] + .45, b[3] - .5]]; };

function reveal(P, at, s, e, o0, o1, y0, sill, key, out, u, up, floor) { // the sides of a hole in a wall
  const A = at(s, o0), B = at(s, o1), C = at(e, o0), D = at(e, o1), lo = y0 + sill, hi = y0 + HEAD, o = {shadow: false};
  P.quad([A[0], lo, A[1]], [B[0], lo, B[1]], [B[0], hi, B[1]], [A[0], hi, A[1]], key, o); P.quad([D[0], lo, D[1]], [C[0], lo, C[1]], [C[0], hi, C[1]], [D[0], hi, D[1]], key, o);
  up.quad([A[0], hi, A[1]], [B[0], hi, B[1]], [D[0], hi, D[1]], [C[0], hi, C[1]], key, o); up.quad([C[0], hi, C[1]], [D[0], hi, D[1]], [B[0], hi, B[1]], [A[0], hi, A[1]], key, o);
  P.quad([C[0], lo + (floor ? .0005 : .002), C[1]], [D[0], lo + (floor ? .0005 : .002), D[1]], [B[0], lo + (floor ? .0005 : .002), B[1]], [A[0], lo + (floor ? .0005 : .002), A[1]], floor || key, o); P.quad([A[0], lo + (floor ? .0005 : .002), A[1]], [B[0], lo + (floor ? .0005 : .002), B[1]], [D[0], lo + (floor ? .0005 : .002), D[1]], [C[0], lo + (floor ? .0005 : .002), C[1]], floor || key, o);
}

function panels(H, list, y, P) { // solar panels in rows that lean to the south
  const want = Math.round((H.home.energy?.peak || 0) / 410); if (!want) return; const outline = list.map(r => r.poly), xs = outline.flat().map(p => p[0]), zs = outline.flat().map(p => p[1]), ok = (x, z) => outline.some(o => inside([x, z], o)); let n = 0; H.panels = [];
  for (let z = Math.min(...zs) + 1; z < Math.max(...zs) - 1.5 && n < want; z += 1.75) for (let x = Math.max(...xs) - 2.8; x > Math.min(...xs) + .8 && n < want; x -= 1.78) {
    if (![[x - .3, z - .3], [x + 2, z - .3], [x - .3, z + 1.4], [x + 2, z + 1.4]].every(p => ok(...p))) continue; n++; const q = P.tilt(x, y + .14, z, .24, 0, 0); q.box(0, .02, 0, 1.7, .055, 1.04, "panel_line"); q.box(.015, .05, .015, 1.685, .058, 1.025, "panel"); for (let i = 1; i < 10; i++) q.box(i * .17 - .002, .058, .02, i * .17 + .002, .0585, 1.02, "panel_line", {shadow: false}); for (let i = 1; i < 6; i++) q.box(.02, .058, i * .173 - .002, 1.68, .0585, i * .173 + .002, "panel_line", {shadow: false}); P.box(x + .1, y, z + .02, x + 1.6, y + .2, z + .06, "iron"); P.box(x + .1, y, z + .95, x + 1.6, y + .07, z + .99, "iron"); H.panels.push([x + .85, y + .35, z + .5]);
  }
}

// ---- windows and doors
function opening(H, h, pen, zone) {
  const turn = Math.atan2(h.u[1], h.u[0]) * 180 / Math.PI, y = h.base, F = "f" + h.level, w = h.w, z = h.room.zone, outw = h.n[0] * -h.u[1] + h.n[1] * h.u[0] > 0 ? 1 : -1; // outw: which way is out, along the pen's z
  const pane = (P, G, x0, x1, y0, y1, d, t = .045) => { P.box(x0, y0, d - .03, x0 + t, y1, d + .03, "frame"); P.box(x1 - t, y0, d - .03, x1, y1, d + .03, "frame"); P.box(x0 + t, y0, d - .03, x1 - t, y0 + t, d + .03, "frame"); P.box(x0 + t, y1 - t, d - .03, x1 - t, y1, d + .03, "frame"); G.push([x0 + t, y0 + t, x1 - t, y1 - t, d]); };
  const place = P => P.at(h.m[0], y, h.m[1], turn), fixed = place(pen(zone("frames" + h.level, false, h.level), F)), glass = []; h.turn = turn; h.outw = outw;
  const mover = (type, make, extra) => { const g = new T.Group(), c = new Collector(), P = new Pen(c, extra.zone || z, F), G = []; P.models = []; make(P, G); c.build(g); g.position.set(h.m[0], y, h.m[1]); g.rotation.y = -turn * Math.PI / 180; g.traverse(m => { m.matrixAutoUpdate = true; }); const o = {type, h, group: g, inner: g, glass: G, layer: F, at: 0, ...extra}; H.moving.push(o); H.group.add(g); return o; };
  if (h.look === "window") { const n = Math.max(1, Math.round(w / 1.35)), d = outw * .1; for (let i = 0; i < n; i++) pane(fixed, glass, -w / 2 + i * w / n, -w / 2 + (i + 1) * w / n, h.sill, HEAD, d); if (h.sill) fixed.box(-w / 2 - .03, h.sill - .03, outw > 0 ? .2 : -.28, w / 2 + .03, h.sill, outw > 0 ? .28 : -.2, "graphite"); }
  if (h.look === "slide") { const n = Math.max(2, Math.round(w / 1.5)), W = w / n; h.wide = W; for (let i = 0; i < n - 1; i++) pane(fixed, glass, -w / 2 + i * W, -w / 2 + (i + 1) * W, 0, HEAD, outw * .06); h.gap = w / 2 - W / 2; mover("slide", (P, G) => { pane(P, G, w / 2 - W - .04, w / 2, 0, HEAD, outw * .14, .055); P.box(w / 2 - W + .02, .9, outw * .14 + .03, w / 2 - W + .05, 1.3, outw * .14 + .06, "steel"); P.box(w / 2 - W + .02, .9, outw * .14 - .06, w / 2 - W + .05, 1.3, outw * .14 - .03, "steel"); }, {zone: zone("frames" + h.level, false, h.level), slide: -W + .08}); }
  if (h.look === "leaf" || h.look === "front") { const front = h.look === "front", key = front ? "dark_wood" : "veneer"; fixed.on(F, z); const J = place(pen(z, F)); for (const s of [-1, 1]) for (const d of front ? [] : [-1, 1]) J.box(s < 0 ? -w / 2 - .06 : w / 2, 0, d > 0 ? .062 : -.075, s < 0 ? -w / 2 : w / 2 + .06, HEAD, d > 0 ? .075 : -.062, "skirting");
    if (front && w > 1) { fixed.box(-w / 2, 0, outw * .1 - .05, -w / 2 + .05, HEAD, outw * .1 + .05, "frame"); fixed.box(w / 2 - .05, 0, outw * .1 - .05, w / 2, HEAD, outw * .1 + .05, "frame"); }
    const e = front ? .05 : .01, L = w - 2 * e; const o = mover("leaf", P => { P.box(0, .01, -.022, L, HEAD - .01, .022, key, {grain: "y"}); if (front) { for (let i = 1; i < 7; i++) P.box(0, i * HEAD / 7, outw * .022 - .002, L, i * HEAD / 7 + .012, outw * .022 + .003, "iron"); P.box(L - .12, .5, outw * .06 - .015, L - .09, 1.8, outw * .06 + .015, "steel"); P.box(L - .12, .6, Math.min(0, outw * .06), L - .09, .62, Math.max(0, outw * .06), "steel"); P.box(L - .12, 1.68, Math.min(0, outw * .06), L - .09, 1.7, Math.max(0, outw * .06), "steel"); } for (const s of [-1, 1]) if (!front || s !== outw) { P.box(L - .19, 1, s * .05 - .008, L - .06, 1.02, s * .05 + .008, "iron"); P.box(L - .075, .995, Math.min(s * .022, s * .055), L - .06, 1.025, Math.max(s * .022, s * .055), "iron"); } }, {zone: front ? zone(`wall0${h.n[1] < -.5 ? "north" : h.n[1] > .5 ? "south" : h.n[0] < 0 ? "west" : "east"}`, false, 0) : z, swing: 1}); const pivot = new T.Group(); while (o.group.children.length) pivot.add(o.group.children[0]); pivot.position.set(-w / 2 + e, 0, front ? outw * .1 : 0); o.group.add(pivot); o.inner = pivot; }
  if (h.look === "gate") { const n = 5, hh = HEAD / n; H.gate = {h, boards: []}; for (let i = 0; i < n; i++) { const o = mover("board", P => { P.box(-w / 2 + .01, .012, -.02, w / 2 - .01, hh - .004, .02, "cladding", {r: .006, grain: "y"}); P.box(-w / 2 + .01, 0, -.012, w / 2 - .01, hh, .012, "iron"); }, {zone: zone("wall0" + (h.n[1] < -.5 ? "north" : h.n[1] > .5 ? "south" : h.n[0] < 0 ? "west" : "east"), false, 0), i, hh, y}); H.gate.boards.push(o); } for (const s of [-1, 1]) place(pen(z, F)).box(s * (w / 2 + .05) - .03, 0, -.13, s * (w / 2 + .05) + .03, HEAD, -.07, "steel"); }
  h.glass = glass; if (["bed", "living"].includes(h.room.kind) && h.outer && w > 1.4 && h.sill < .5) { place(pen(z, "u" + h.level)).box(-w / 2 - .18, HIGH - .035, -outw * .17 - .02, w / 2 + .18, HIGH - .005, -outw * .17 + .02, "iron"); } if (["bed", "living"].includes(h.room.kind) && h.outer && w > 1.4 && h.sill < .5) for (const s of [-1, 1]) curtain(place(pen(z, F)), place(pen(z, "u" + h.level)), s * (w / 2 + .1), -outw * .17, s, Math.min(.55, w * .16));
}
function curtain(P, U, x, d, s, wide) { const n = 26, pts = []; for (let i = 0; i <= n; i++) { const t = i / n; pts.push([x - s * t * wide, d + .045 * Math.sin(t * wide * 46) * (1 - .15 * Math.sin(t * 9))]); } for (let i = 0; i < n; i++) { const [a, b] = pts[i], [e, f] = pts[i + 1]; for (const [Q, lo, hi] of [[P, .015, HEAD], [U, HEAD, HIGH - .02]]) { Q.quad([a, lo, b], [e, lo, f], [e, hi, f], [a, hi, b], "linen"); Q.quad([e, lo, f], [a, lo, b], [a, hi, b], [e, hi, f], "linen"); } } }

// ---- the balcony: a floor that is a roof for what is below, a railing of glass, and a frame that carries the sun roof
function balcony(H, r, pen, zone, box) {
  const y = r.base, F = "f" + r.level, P = pen(r.zone, F), rooms = H.rooms.filter(q => q.level === r.level && !q.open), [x0, z0, x1, z1] = box(r.poly), free = []; P.poly(r.poly, y - .02, "paving"); H.covers.push({box: [x0, z0, x1, z1], y: y - SLAB});
  r.poly.forEach((a, i) => { const b = r.poly[(i + 1) % r.poly.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], out = [u[1], -u[0]], m = t => [a[0] + u[0] * t + out[0] * .1, a[1] + u[1] * t + out[1] * .1], bare = t => !rooms.some(q => inside(m(t), q.poly)); let s = null; const n = Math.round(l / .1); for (let j = 0; j <= n; j++) { const o = j < n && bare((j + .5) * l / n); if (o && s == null) s = j * l / n; if (!o && s != null) { free.push({a: [a[0] + u[0] * s, a[1] + u[1] * s], l: j * l / n - s, u, out}); s = null; } } });
  const edge = zone("wall1south", false, 1);
  for (const f of free) { const turn = Math.atan2(f.u[1], f.u[0]) * 180 / Math.PI, Q = pen(edge, F).at(f.a[0], y, f.a[1], turn), n = Math.max(1, Math.round(f.l / 1.5)), W = f.l / n, g = []; // out is towards -z of the pen
    Q.box(-.1, -SLAB, -.1, f.l + .1, .05, .0, "render"); Q.box(-.1, .05, -.11, f.l + .1, .075, .01, "graphite"); for (let i = 0; i < n; i++) g.push([i * W + .012, .1, (i + 1) * W - .012, 1.06, -.05]); Q.box(-.05, .075, -.075, f.l + .05, .13, -.025, "steel"); Q.box(-.06, 1.06, -.075, f.l + .06, 1.09, -.025, "steel", {r: .012}); H.rails.push({x: f.a[0], y, z: f.a[1], turn, glass: g, level: r.level, zone: r.zone, layer: F}); H.solids.push({level: r.level, a: f.a, b: [f.a[0] + f.u[0] * f.l, f.a[1] + f.u[1] * f.l]}); }
  const low = H.rooms.filter(q => q.level === r.level - 1 && !q.open), down = H.rooms.find(q => q.level === -1 && q.kind === "terrace" && inside([(x0 + x1) / 2, z1 - .2], q.poly)), gy = down?.base ?? 0, posts = (r.posts || [[x0 + .12, z1 - .14], [x1 - .12, z1 - .14]]).map(p => r.posts ? [p[0] + r.move[0], p[1] + r.move[1]] : p); // the posts below, and the deep beams that let them stand far apart
  { const S = pen(zone("soffit", false, 0), F), b0 = y - SLAB - .2, b1 = y - SLAB + .03; S.box(x0 + .06, b0, z1 - .22, x1 - .06, b1, z1 - .08, "iron"); for (const x of [x0 + .06, x1 - .18]) S.box(x, b0, z0 + OUT, x + .12, b1, z1 - .2, "iron"); }
  for (const [x, z] of posts) if (!low.some(q => inside([x, z], q.poly))) { pen(zone("soffit", false, 0), F).box(x - .07, gy, z - .07, x + .07, y - SLAB, z + .07, "iron", {r: .01}); H.solids.push({level: 0, a: [x - .07, z], b: [x + .07, z]}); }
  if (H.home.sun_roof?.room === r.id || H.home.sunRoofRoom === r.id) { // two bays of thin boards
    const top = 2.62, P2 = pen(r.zone, F), xs = [x0 + .1, (x0 + x1) / 2, x1 - .1], zf = z1 - .1, zb = z0 + OUT + .02, wall = rooms.length ? zb : z0 + .1; for (const x of xs) { if (x !== xs[1]) P2.box(x - .06, y, zf - .06, x + .06, y + top, zf + .06, "iron", {r: .008}); P2.box(x - .06, y + top - .2, wall, x + .06, y + top, zf + .06, "iron"); if (x !== xs[1]) H.solids.push({level: r.level, a: [x - .06, zf], b: [x + .06, zf]}); } P2.box(x0 + .04, y + top - .2, zf - .06, x1 - .04, y + top, zf + .06, "iron"); P2.box(x0 + .04, y + top - .2, wall, x1 - .04, y + top, wall + .1, "iron");
    H.roof = {y: y + top - .1, z0: wall + .12, z1: zf - .08, bays: [[xs[0] + .07, xs[1] - .07], [xs[1] + .07, xs[2] - .07]], zone: r.zone, layer: F, room: r, box: [x0, z0, x1, z1]}; r.beam = {y: y + top - .2, xs, zf, zb: wall};
  }
}

// ---- the rain: a gutter along the edge of each roof, and pipes down to a drain or a barrel
function rain(H, pen, zone, box) {
  H.drains = []; H.barrels = []; const T2 = .07, ground = (x, z) => { const r = H.rooms.find(r => r.level === -1 && inside([x, z], r.poly)); return r ? r.up(x, z) : H.height(x, z); };
  for (const g of H.home.rain || []) { const over = H.rooms.filter(r => g.over.includes(r.id)), level = Math.max(0, ...over.map(r => r.level)), porch = over.find(r => r.kind === "balcony"), done = new Set(); if (!over.length) continue; const [mx, mz] = over[0].move;
    for (const p0 of g.pipes) { let x = p0[0] + mx, z = p0[1] + mz, n, u, a, b, top;
      if (porch) { const q = box(porch.poly); n = [0, 1]; u = [1, 0]; a = [q[0] - .08, q[3]]; b = [q[2] + .08, q[3]]; z = q[3]; top = porch.base - .06; }
      else { let best = null; for (const e of H.loops[level].flat()) { const l = Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]), v = [(e.b[0] - e.a[0]) / l, (e.b[1] - e.a[1]) / l], t = Math.max(0, Math.min(l, (x - e.a[0]) * v[0] + (z - e.a[1]) * v[1])), d = Math.hypot(x - e.a[0] - v[0] * t, z - e.a[1] - v[1] * t); if (!best || d < best.d - .001) best = {d, e, v, t}; }
        u = best.v; n = [u[1], -u[0]]; // the whole side of the house, also where two rooms meet
        const line = H.loops[level].flat().filter(e => { const w = [e.b[0] - e.a[0], e.b[1] - e.a[1]], l = Math.hypot(...w); return (w[0] * u[0] + w[1] * u[1]) / l > .99 && Math.abs((e.a[0] - x) * n[0] + (e.a[1] - z) * n[1]) < .05 && e.r && (level > 0 || over.includes(e.r)); }), t = line.flatMap(e => [e.a, e.b]).map(q => (q[0] - x) * u[0] + (q[1] - z) * u[1]), ends = H.loops[level].flat().filter(e => !line.includes(e) && Math.abs((e.b[0] - e.a[0]) * n[0] + (e.b[1] - e.a[1]) * n[1]) < .01).flatMap(e => [e.a, e.b]).filter(q => Math.abs((q[0] - x) * n[0] + (q[1] - z) * n[1]) < .05).map(q => (q[0] - x) * u[0] + (q[1] - z) * u[1]), far = v => ends.some(q => Math.abs(q - v) < .05) ? .02 : OUT, s0 = Math.min(...t) - far(Math.min(...t)), s1 = Math.max(...t) + far(Math.max(...t)); a = [x + u[0] * s0, z + u[1] * s0]; b = [x + u[0] * s1, z + u[1] * s1]; top = H.base(level) + HIGH + SLAB - .02; }
      const off = porch ? .02 : OUT, R = pen(zone(porch ? "wall1south" : `wall${level}${Math.abs(n[1]) > .7 ? n[1] < 0 ? "north" : "south" : n[0] < 0 ? "west" : "east"}`, false, level), porch ? "f1" : "r" + level), key = [a, b].map(q => q.map(v => v.toFixed(1))).join();
      const turn = Math.atan2(u[1], u[0]) * 180 / Math.PI, at = P => P.at(x, 0, z, turn), t0 = (a[0] - x) * u[0] + (a[1] - z) * u[1], t1 = (b[0] - x) * u[0] + (b[1] - z) * u[1], side = n[0] * -u[1] + n[1] * u[0] > 0 ? 1 : -1, deep = (q0, q1) => side > 0 ? [q0, q1] : [-q1, -q0];
      if (!done.has(key)) { done.add(key); const [d0, d1] = deep(off, off + .115), G = at(R); G.box(t0, top - .1, d0, t1, top - .088, d1, "iron"); const [e0, e1] = deep(off + .103, off + .115); G.box(t0, top - .1, e0, t1, top + .012, e1, "iron"); for (const t of [t0, t1 - .012]) G.box(t, top - .1, d0, t + .012, top + .012, d1, "iron"); for (let t = t0 + .4; t < t1; t += .9) G.box(t, top - .004, d0, t + .02, top + .006, d1, "iron", {shadow: false}); }
      const [p1, p2] = deep(off + .02, off + .02 + T2), foot = ground(x + n[0] * (off + .1), z + n[1] * (off + .1)), barrel = g.to === "barrel", stop = barrel ? foot + 1.02 : foot + .16; // the pipe, one piece for each floor so that it hides with its wall
      for (let k = level; k >= 0; k--) { const hi = k === level ? top - .09 : H.base(k + 1) - SLAB, lo = k ? H.base(k) - SLAB : stop, Q = at(pen(R.zone.id.startsWith("wall") ? zone(R.zone.id.replace(/^wall\d/, "wall" + k), false, k) : R.zone, porch && !k ? "f0" : "f" + k)); Q.box(-T2 / 2, lo, p1, T2 / 2, hi, p2, "iron", {r: .008}); for (let y = lo + .5; y < hi - .2; y += 1.3) { const [c0, c1] = deep(off - .01, off + .03 + T2); Q.box(-T2 / 2 - .012, y, c0, T2 / 2 + .012, y + .03, c1, "graphite"); } }
      if (porch && H.roof) { const Q = at(pen(R.zone, "f1")), hi = H.roof.y + .1; Q.box(-T2 / 2, top, p1, T2 / 2, hi, p2, "iron", {r: .008}); if (!done.has("sun")) { done.add("sun"); const [d0, d1] = deep(0, .1); Q.box(t0, hi - .02, d0, t1, hi, d1, "iron"); const [e0, e1] = deep(.09, .1); Q.box(t0, hi - .02, e0, t1, hi + .07, e1, "iron"); } }
      const Q = at(pen(zone("wall0" + (R.zone.id.slice(5) || "south"), false, 0), "f0")), [s0, s1] = deep(off + .02, off + .2); if (!barrel) { Q.box(-T2 / 2, foot + .09, s0, T2 / 2, foot + .17, s1, "iron", {r: .01}); const [g0, g1] = deep(off + .08, off + .36); Q.box(-.15, foot - .02, g0, .15, foot + .008, g1, "iron"); for (let i = -4; i <= 4; i++) Q.box(i * .03 - .005, foot + .008, side > 0 ? g0 + .02 : g0 + .02, i * .03 + .005, foot + .012, g1 - .02, "steel", {shadow: false}); H.drains.push([x + n[0] * (off + .22), foot + .02, z + n[1] * (off + .22)]); }
      else { const X = x + n[0] * (off + .36), Z = z + n[1] * (off + .36), B = pen(zone("plot", false, 0), "out"); B.lathe(X, foot, Z, [[.27, 0], [.3, .02], [.33, .45], [.3, .92], [.31, .95], [.29, .95], [.28, .9], [0, .9]], "graphite", {n: 32}); for (const y of [.18, .72]) B.ring(X, foot + y, Z, y < .5 ? .318 : .317, .008, "iron", {flat: 1, k: 6}); B.box(X - .02 + n[0] * .3, foot + .16, Z - .02 + n[1] * .3, X + .02 + n[0] * .36, foot + .2, Z + .02 + n[1] * .36, "brass"); const [c0, c1] = deep(off + .02, off + .34); Q.box(-T2 / 2, stop - .02, c0, T2 / 2, stop + .05, c1, "iron", {r: .01}); H.barrels.push([X, foot + .9, Z]); H.solids.push({level: 0, a: [X - .2, Z], b: [X + .2, Z]}); }
    } }
}

// ---- the ground outside
function ground(H, c, pen, zone, box) {
  const [W, D] = H.size, by = H.by, fall = H.outside.fall, pools = [], far = pen(zone("far", false, 0), "out"), rest = pen(zone("plot", false, 0), "out"), band = t => fall ? t.some(p => p[2] > fall.from - 3) && t.some(p => p[2] < fall.to + 3) : false;
  for (const r of H.rooms) if (r.level < 0) for (const q of r.furniture) if (q.kind === "pool") pools.push({r, x0: q.at[0], z0: q.at[1], x1: q.at[0] + q.size[0], z1: q.at[1] + q.size[1]}); H.pools = pools; const hole = pools.map(p => [[p.x0, p.z0], [p.x1, p.z0], [p.x1, p.z1], [p.x0, p.z1]]);
  const E = 260, e0 = .4; far.poly([[-E, -E], [W + E, -E], [W + E, D + E], [-E, D + E]], -.05, "meadow", {holes: [[[e0, e0], [W - e0, e0], [W - e0, D - e0], [e0, D - e0]]], fine: 3.2, where: t => band(t) && t.some(p => p[0] > -40 && p[0] < W + 40) && t.every(p => p[0] > -90 && p[0] < W + 90) || Math.max(...t.map(p => Math.abs(p[2]))) < 120 && t.some(p => p[2] > -10 && p[2] < D + 10) && Math.max(...t.map((p, i) => Math.hypot(p[0] - t[(i + 1) % 3][0], p[2] - t[(i + 1) % 3][2]))) > 26, height: H.height, shadow: false});
  { const y = H.height(0, -5), Y = y - .028; far.poly([[-E, -6.6], [W + E, -6.6], [W + E, -2.3], [-E, -2.3]], Y, "tarmac", {shadow: false}); for (const [a, b] of [[-6.74, -6.6], [-2.3, -2.16]]) far.box(-70, Y - .05, a, W + 70, Y + (a < -5 ? .07 : .03), b, "concrete", {shadow: false}); // the lane
    for (const r of H.rooms) if (r.gate) { const a = r.gate.leaves[0][0] - .4, b = r.gate.posts.at(-1)[0] + .25; far.poly([[a, -2.16], [b, -2.16], [b, .02], [a, .02]], y - .012, "drive", {shadow: false}); } }
  if (H.outside.yard) rest.poly([[0, 0], [W, 0], [W, D], [0, D]], -.03, "lawn", {holes: hole, fine: 1.4, where: band, height: H.height, shadow: false});
  for (const r of H.rooms.filter(r => r.level < 0)) { const P = pen(r.zone, "out"), key = FLOOR[r.kind];
    if (r.flat) { P.poly(r.poly, r.base, key, {holes: hole.filter(h => inside(middle(h), r.poly)), shadow: false}); r.poly.forEach((a, i) => { const b = r.poly[(i + 1) % r.poly.length]; P.quad([b[0], -.15, b[1]], [a[0], -.15, a[1]], [a[0], r.base, a[1]], [b[0], r.base, b[1]], "stone", {shadow: false}); }); }
    else P.poly(r.poly, r.kind === "beds" ? .012 : .004, key, {holes: hole.filter(h => inside(middle(h), r.poly)), fine: 1.2, where: band, height: H.height, shadow: false}); }
  // trees all around, far enough away to be only a background
  for (let i = 0; i < 120; i++) { const a = i / 120 * 6.283 + .06 * chance(i), r = 46 + 60 * chance(i, 2) + (Math.sin(a * 3) > 0 ? 0 : 18), x = W / 2 + Math.cos(a) * r, z = D / 2 + Math.sin(a) * r, s = 7 + 6 * chance(i, 5), h = s * (.95 + .5 * chance(i, 8)), y = H.height(x, z); if (Math.abs(x - W / 2) < W / 2 + 6 && Math.abs(z - D / 2) < D / 2 + 6 || z > -9.5 && z < 0) continue; far.cyl(x, y - .1, y + h * .5, z, .22, "bark", {n: 6, top: .12, shadow: false}); const cards = []; for (let j = 0; j < 150; j++) { const u = chance(i, j) * 6.283, v = Math.acos(1 - 2 * chance(j, i, 1)), q = .5 + .5 * Math.cbrt(chance(j, i, 2)); cards.push([x + Math.cos(u) * Math.sin(v) * s * .46 * q, y + h * .62 + Math.cos(v) * h * .38 * q, z + Math.sin(u) * Math.sin(v) * s * .46 * q, 1.5 + .8 * chance(j), x, y + h * .5, z]); } far.leaves(cards, "leaf_far"); }
}
