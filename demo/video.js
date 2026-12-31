"use strict";

// Keep a playing picture across redraws. A closed or hidden view owns no player.
const films = new Map();
function showFilms(visible) {
  const wanted = new Map();
  for (const [id, places] of visible) {
    const place = places.find(el => caller.contains(el)) || places.find(el => el.closest(".open"));
    if (place) wanted.set(id, place);
  }
  for (const [id, film] of films) if (!wanted.has(id)) {
    films.delete(id);
    film.stop.abort();
    film.node?.remove();
  }
  for (const [id, place] of wanted) {
    if (films.has(id)) films.get(id).place = place;
    else {
      const film = {place, stop: new AbortController()};
      films.set(id, film);
      playFilm(id, film);
    }
  }
}

async function playFilm(id, film) {
  const signal = film.stop.signal;
  let base;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function get(path, mode) {
    const response = await fetch(path, {signal, cache: "no-store", redirect: "error"});
    if (!response.ok) throw Error();
    return response[mode]();
  }
  function show(node) {
    if (signal.aborted) return;
    film.node = node;
    renew();
  }
  try {
    const view = await get("api/video/open/" + encodeURIComponent(id), "json");
    base = "api/video/" + view.key + "/";
    if (signal.aborted) return;
    if (view.hls) {
      const video = document.createElement("video");
      video.muted = video.playsInline = video.autoplay = true;
      const end = new AbortController();
      let url, last = performance.now(), position = -1;
      const finish = () => end.abort();
      signal.addEventListener("abort", finish);
      video.onerror = video.onended = finish;
      video.onpause = () => { if (film.node === video) finish(); };
      video.onwaiting = () => { if (!end.signal.aborted) show(null); };
      video.ontimeupdate = () => {
        if (end.signal.aborted || video.paused || video.readyState < 2 || video.currentTime <= position) return;
        position = video.currentTime;
        last = performance.now();
        if (!film.node) show(video);
      };
      const timer = setInterval(() => {
        if (performance.now() - last > (position < 0 ? 14000 : 4000)) finish();
      }, 500);
      try {
        const index = base + "index.m3u8";
        if (video.canPlayType("application/vnd.apple.mpegurl")) video.src = index;
        else {
          const source = new MediaSource();
          url = URL.createObjectURL(source);
          source.onsourceopen = () => {
            playParts(source, video, index, end.signal, wait).catch(finish);
          };
          video.src = url;
        }
        video.play().catch(finish);
        if (!end.signal.aborted) await new Promise(resolve => end.signal.addEventListener("abort", resolve));
      } catch {
        finish();
      } finally {
        clearInterval(timer);
        signal.removeEventListener("abort", finish);
        video.removeAttribute("src");
        video.load();
        if (url) URL.revokeObjectURL(url);
        show(null);
      }
    }

    // Each JPEG needs a new permission check. Never leave a frozen frame labelled live.
    const canvas = document.createElement("canvas"), ctx = canvas.getContext("2d");
    let count = 0, stale;
    try {
      while (!signal.aborted) {
        const picture = await createImageBitmap(await get(base + "frame", "blob"));
        if (canvas.width !== picture.width || canvas.height !== picture.height) {
          canvas.width = picture.width;
          canvas.height = picture.height;
        }
        ctx.drawImage(picture, 0, 0);
        picture.close();
        if (++count > 1 && !film.node) show(canvas);
        clearTimeout(stale);
        stale = setTimeout(() => show(null), 3000);
        await wait(100);
      }
    } finally {
      clearTimeout(stale);
    }
  } catch {
    // The still picture continues below.
  } finally {
    show(null);
    if (base) fetch(base + "close", {keepalive: true}).catch(() => {});
  }
}

// Home Assistant sends one track of fragmented MP4. Play only complete segments.
async function playParts(source, video, index, signal, wait) {
  async function read(path, mode) {
    const response = await fetch(path, {signal, cache: "no-store", redirect: "error"});
    if (!response.ok) throw Error();
    return response[mode]();
  }
  const master = await read(index, "text");
  const codecs = master.match(/CODECS="([^"]+)"/)?.[1];
  const child = master.match(/^([a-f0-9]+\.m3u8)$/m)?.[1];
  const mime = 'video/mp4; codecs="' + codecs + '"';
  if (!child || !/^(avc[13]|hev1|hvc1)\./.test(codecs) || !MediaSource.isTypeSupported(mime)) throw Error();
  const buffer = source.addSourceBuffer(mime);
  const base = index.slice(0, index.lastIndexOf("/") + 1);
  async function update(change) {
    await new Promise((resolve, reject) => {
      buffer.onupdateend = resolve;
      buffer.onerror = buffer.onabort = reject;
      change();
    });
  }
  async function append(name) {
    const data = await read(base + name, "arrayBuffer");
    await update(() => buffer.appendBuffer(data));
  }
  let init, next;
  while (!signal.aborted) {
    const list = await read(base + child, "text");
    const map = list.match(/#EXT-X-MAP:URI="([a-f0-9]+\.mp4)"/)?.[1];
    const first = Number(list.match(/#EXT-X-MEDIA-SEQUENCE:(\d+)/)?.[1]);
    const pieces = list.match(/^[a-f0-9]+\.m4s$/gm) || [];
    if (!map || !Number.isSafeInteger(first) || init && (init !== map || next < first)) throw Error();
    if (!init) {
      await append(map);
      init = map;
      next = first + Math.max(0, pieces.length - 2);
    }
    while (next < first + pieces.length) {
      await append(pieces[next++ - first]);
      const ranges = buffer.buffered;
      if (!ranges.length) continue;
      const start = ranges.start(ranges.length - 1);
      if (video.currentTime < start) video.currentTime = start;
      if (video.currentTime - ranges.start(0) > 20) await update(() => buffer.remove(0, video.currentTime - 10));
    }
    await wait(1000);
  }
}
