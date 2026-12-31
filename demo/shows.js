// Light shows: a colour for each lamp at any moment. The same time always gives the same colour, so all phones look alike.
const SHOWS = (() => {
  const wave = (t, s, p = 0) => .5 + .5 * Math.sin(t / s * 2 * Math.PI + p);
  const noise = (i, t) => { const f = n => { const q = Math.sin(n * 127.1 + i * 311.7) * 43758.5453; return q - Math.floor(q); }, k = Math.floor(t), u = t - k, w = u * u * (3 - 2 * u); return f(k) * (1 - w) + f(k + 1) * w; };
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const along = (list, k) => { k = (k % 1 + 1) % 1 * list.length; const i = Math.floor(k); return mix(list[i % list.length], list[(i + 1) % list.length], k - i); };
  const C = {ember: [1, .33, .06], gold: [1, .66, .25], rose: [1, .28, .34], plum: [.5, .16, .75], navy: [.07, .14, .6], sea: [.05, .42, .85], ice: [.5, .82, 1], white: [1, .93, .82], violet: [.42, .2, 1], pink: [1, .2, .62], red: [1, .1, .08]};
  const DRAW = { // lamp number, seconds → [colour, strength 0 to 1]
    candle: (i, t) => [mix(C.ember, C.gold, .45 + .3 * noise(i, t * 5)), .42 + .4 * noise(i + 9, t * 7)],
    fire: (i, t) => [mix(C.red, C.gold, .15 + .75 * noise(i, t * 3.2)), .35 + .65 * noise(i + 5, t * 5)],
    sunset: (i, t) => [along([C.gold, C.ember, C.rose, C.plum], t / 70 + i * .09), .75],
    ocean: (i, t) => [mix(C.navy, C.ice, .1 + .62 * wave(t, 7, i * 1.3) * wave(t, 11, i)), .55 + .35 * wave(t, 7, i * 1.3)],
    polar: (i, t) => [along([C.violet, C.sea, C.ice, C.pink], t / 32 + i * .17), .4 + .6 * wave(t, 9, i * 2)],
    stars: (i, t) => { const s = Math.max(0, noise(i, t * 1.1) - .72) * 3.4; return [mix(C.navy, C.white, Math.min(1, s)), .3 + .7 * Math.min(1, s)]; },
    cinema: (i, t) => [mix(C.navy, C.plum, wave(t, 18, i)), .28],
    party: (i, t) => { const beat = Math.exp(-3.2 * (t * 1.8 % 1)); return [along([C.pink, C.gold, C.sea, C.violet, C.ember], Math.floor(t * .9) * .2 + i * .31), .45 + .55 * beat]; }
  };
  const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255);
  const warm = [1, .72, .4];
  // What a lamp looks like now: null when it is off
  function lamp(S, room, l, t) {
    const v = S.lights[l.id]; if (!v?.on) return null;
    const on = S.shows?.on[room.id]; if (S.demo && on && l.color && DRAW[on.id]) return DRAW[on.id](room.lights.indexOf(l), t);
    return [v.color ? hex(v.color) : warm, (v.bri ?? 80) / 100];
  }
  return {lamp, css: c => "#" + c.map(v => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0")).join(""), strip: id => Array.from({length: 9}, (_, i) => { const [c, k] = DRAW[id](i, 3 + i * 3.7); return c.map(v => v * (.35 + .65 * k)); }), known: id => !!DRAW[id]};
})();
