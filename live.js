"use strict"; // The picture becomes the running house, but only when somebody asks for it. On a small screen the demo opens as its own page.
document.getElementById("live").addEventListener("click", e => {
  if (e.ctrlKey || e.metaKey || e.shiftKey || innerWidth < 900) return;
  e.preventDefault(); const f = document.createElement("iframe"); f.src = "demo/"; f.title = "Willow House, the live demo"; f.className = "running"; f.allow = "fullscreen"; e.currentTarget.replaceWith(f); f.focus();
});
