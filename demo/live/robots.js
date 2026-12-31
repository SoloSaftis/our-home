// The machines that move: the mower, the vacuum cleaner, the cover of the pool, the blinds. And what warns: smoke alarms.
import * as T from "../vendor/three.module.js";
import {moving} from "./devices.js";
import {inside, middle} from "./shape.js";

const SLATS = 104, LIFT = .02;
const steer = (g, x, z, dir) => { let d = -dir - g.rotation.y; d = Math.atan2(Math.sin(d), Math.cos(d)); g.rotation.y += Math.abs(d) > 2.6 && !g.userData.set ? d : d * .16; g.userData.set = 1; g.position.x = x; g.position.z = z; };

export function machines(H, S) {
  H.robots = {}; H.blinds = []; H.cover = null; const layer = r => r.level < 0 ? "out" : "f" + r.level, put = (g, r) => { g.userData.layer = layer(r); H.group.add(g); return g; }, room = id => H.rooms.find(r => r.id === id);
  const lamp = (P, r, g, id, how) => { const m = new T.MeshBasicMaterial({color: "#000"}), o = new T.Mesh(g.applyMatrix4(P.m), m); put(o, r); H.leds.push({id, m, how}); };
  if (S.mower) { const r = room(S.mower.room), [x, z, turn] = S.mower.dock, y = r.up(x, z), P = H.pen(r.zone, "out").at(x, y, z, turn);
    P.box(-.3, .0, -.42, .3, .035, .36, "iron", {r: .01}); P.box(-.2, .035, .3, .2, .3, .37, "graphite", {r: .02, n: 4}); P.box(-.05, .1, .27, .05, .16, .3, "steel", {r: .004}); P.box(-.02, .3, .32, .02, .34, .36, "iron"); lamp(P, r, new T.PlaneGeometry(.05, .006).translate(0, .24, .2995).rotateY(0), "mower", "robot");
    const g = put(moving(H, r, P => { P.box(-.2, .07, -.31, .2, .23, .27, "graphite", {r: .055, n: 6}); P.box(-.17, .2, -.22, .17, .262, .2, "iron", {r: .03, n: 5}); P.box(-.06, .258, -.02, .06, .268, .1, "plastic", {r: .006}); P.box(-.215, .06, -.335, .215, .13, -.27, "rubber", {r: .025, n: 4}); for (const s of [-1, 1]) { P.tube([[s * .19, .115, .14], [s * .25, .115, .14]], .115, "rubber", {straight: 1, n: 2, k: 28}); P.tube([[s * .25, .115, .14], [s * .256, .115, .14]], .06, "steel", {straight: 1, n: 2, k: 20}); P.tube([[s * .13, .045, -.24], [s * .16, .045, -.24]], .045, "rubber", {straight: 1, n: 2, k: 18}); for (const [a, b] of [[.18, .0]]) P.box(s * a - .02, .085, b, s * a + .02, .1, b + .1, "iron"); } }), r);
    H.robots.mower = {g, r, up: r.up, level: -1}; }
  if (S.vacuum) { const r = room(S.vacuum.room), [x, z, turn] = S.vacuum.dock, P = H.pen(r.zone, layer(r)).at(x + r.move[0], r.base, z + r.move[1], turn);
    P.box(-.17, 0, -.3, .17, .012, .12, "graphite", {r: .005}); P.box(-.15, .012, .1, .15, .34, .24, "white", {r: .03, n: 5}); P.box(-.12, .02, .092, .12, .14, .101, "graphite", {r: .004}); lamp(P, r, new T.PlaneGeometry(.04, .004).rotateY(Math.PI).translate(0, .28, .0995), "vacuum", "robot");
    const g = put(moving(H, r, P => { P.cyl(0, .012, .086, 0, .165, "white", {n: 56}); P.cyl(0, .086, .092, 0, .158, "white", {n: 56, top: .152}); P.cyl(0, .02, .05, 0, .1665, "graphite", {n: 56}); P.cyl(0, .092, .108, .03, .042, "graphite", {n: 32}); P.cyl(0, .0925, .0935, -.07, .012, "steel", {n: 20}); }), r);
    H.robots.vacuum = {g, r, up: () => r.base, level: r.level}; }
  if (S.pool) { const r = room(S.pool.room), q = r?.furniture.find(q => q.kind === "pool"); if (q) { const x0 = q.at[0] + r.move[0], z0 = q.at[1] + r.move[1], L = q.size[0], D = q.size[1], y = r.up(x0, z0), P = H.pen(r.zone, "out");
    const e = x0 + L; P.box(e + .06, y, z0 - .1, e + .5, y + .4, z0 + D + .1, "white_wood", {r: .015}); P.box(e + .03, y + .4, z0 - .13, e + .53, y + .44, z0 + D + .13, "teak", {r: .008, grain: "z"}); // the drum is inside a bench at the end of the pool
    const s = L / SLATS, g = put(moving(H, r, P => { for (let i = 0; i < SLATS; i++) { const k = L - (i + 1) * s < 1.75 ? .24 : .07; P.box(-(i + 1) * s + .004, 0, k, -i * s - .004, .018, D - k, "cover_slat"); }; }), r); g.position.set(e, y - .07 + LIFT, z0); H.cover = {g, n: SLATS, mesh: []}; g.traverse(m => { if (m.isMesh) { H.cover.mesh.push({m, all: (m.geometry.index || m.geometry.attributes.position).count}); m.frustumCulled = false; } }); H.things.set("pool", {x: x0 + L / 2, y: y + .1, z: z0 + D / 2, level: 0, room: r.id}); } }
  for (const b of S.blinds || []) { const r = room(b.room); if (!r) continue; for (const h of H.holes) if (h.outer && h.room === r && h.look !== "front") { const w = h.w - .03, tall = 2.35 - h.sill, P = H.pen(r.zone, layer(r)).at(h.m[0], h.base, h.m[1], h.turn), z = -h.outw * .03; P.box(-w / 2, 2.265, z - .035, w / 2, 2.34, z + .035, "iron", {r: .006});
    const g = put(moving(H, r, P => { P.box(-w / 2 + .015, -1, -.0015, w / 2 - .015, 0, .0015, "blind"); }), r), bar = put(moving(H, r, P => P.box(-w / 2 + .01, -.012, -.009, w / 2 - .01, .012, .009, "iron", {r: .003})), r); for (const o of [g, bar]) { o.position.copy(new T.Vector3(0, 0, z).applyAxisAngle(new T.Vector3(0, 1, 0), -h.turn * Math.PI / 180)).add(new T.Vector3(h.m[0], h.base + 2.27, h.m[1])); o.rotation.y = -h.turn * Math.PI / 180; } H.blinds.push({id: b.id, g, bar, y: h.base + 2.27, tall: tall - .09, at: 0}); if (!H.things.has(b.id)) H.things.set(b.id, {x: h.m[0] - h.n[0] * .1, y: h.base + 2.2, z: h.m[1] - h.n[1] * .1, level: r.level, room: r.id}); } }
  for (const s of S.safety || []) if (s.kind === "smoke") { const r = room(s.room); if (!r) continue; const m = middle(r.poly), p = [[.75, .75], [-.75, .75], [.75, -.75], [0, .9]].map(([a, b]) => [m[0] + a, m[1] + b]).find(p => inside(p, r.poly)) || m, P = H.pen(r.zone, "u" + r.level).at(p[0], r.base + 2.7, p[1], 0); P.cyl(0, -.032, 0, 0, .055, "white", {n: 40, top: .058}); P.cyl(0, -.038, -.032, 0, .04, "plastic", {n: 32}); const g = new T.CircleGeometry(.004, 12).rotateX(Math.PI / 2).translate(.03, -.0385, 0); lamp(P, r, g, s.id, "warn"); }
}

export function drive(H, S, t, dt, quick) { // everything goes to where the home says it is; true when something big has moved
  let moved = false; const go = (v, w, s) => quick ? w : v + Math.max(-s * dt, Math.min(s * dt, w - v));
  for (const k of ["mower", "vacuum"]) { const b = H.robots?.[k], s = S[k]; if (!b || !s) continue;
    if (!S.demo) {
      const hide = s.state !== "docked";
      if (!!b.g.userData.off !== hide) { b.g.userData.off = hide; b.g.visible = !hide; moved = true; }
      if (hide) { H.things.delete(k); continue; }
    }
    const p = s.track, [mx, mz] = b.r.move; let i = 0; while (i < p.length - 2 && t > p[i + 1][0]) i++; const a = p[i], e = p[i + 1]; if (["docked", "charging"].includes(s.state) || !e) { const parked = !["paused", "waiting"].includes(s.state), [x, z, turn] = parked ? s.dock : [a[1], a[2]]; b.g.position.x = x + mx; b.g.position.z = z + mz; if (parked) b.g.rotation.y = -(turn + 180) * Math.PI / 180; b.g.userData.set = 0; } else { const f = Math.max(0, Math.min(1, (t - a[0]) / (e[0] - a[0] || 1))), x = a[1] + (e[1] - a[1]) * f + mx, z = a[2] + (e[2] - a[2]) * f + mz, far = Math.hypot(e[1] - a[1], e[2] - a[2]) > .02; if (far) steer(b.g, x, z, Math.atan2(e[1] - a[1], -(e[2] - a[2]))); else { b.g.position.x = x; b.g.position.z = z; } }
    b.g.position.y = b.up(b.g.position.x, b.g.position.z) + (k === "vacuum" ? .004 : 0); if (k === "mower" && (H.mowed = (H.mowed || 0) + 1) % 12 === 0) moved = "small"; H.things.set(k, {x: b.g.position.x, y: b.g.position.y + .15, z: b.g.position.z, level: Math.max(0, b.level), room: b.r.id}); }
  if (H.cover && S.pool) { const c = H.cover, w = S.pool.cover == null ? 0 : 1 - S.pool.cover, was = c.at; c.at = !S.demo || c.at === undefined ? w : go(c.at, w, .03); const n = Math.round(c.at * c.n); if (n !== c.shown) { c.shown = n; for (const {m, all} of c.mesh) m.geometry.setDrawRange(0, all / c.n * n); c.g.userData.off = !n; c.g.visible = !!n; } if (was !== c.at) moved = true; }
  for (const b of H.blinds || []) { const s = S.blinds?.find(q => q.id === b.id); if (!s) continue; const was = b.k; b.k = b.k === undefined ? s.shut / 100 : go(b.k, s.to / 100, .05); if (was === b.k) continue; b.g.scale.y = Math.max(.001, b.k * b.tall); b.bar.position.y = b.y - b.k * b.tall - .006; moved = true; }
  return moved;
}
