// Runs beside the page: sorts the triangles of the home into a tree, so that a ray finds what it hits after a few steps.
import * as T from "../vendor/three.module.js";
import {CENTER, MeshBVH, MeshBVHUniformStruct, SAH} from "../vendor/three-mesh-bvh.js";
const WIDE = 4095;
onmessage = ({data: {n, pos, nor, uv, tag, fast}}) => {
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(pos, 3)); const x = new Uint32Array(n * 3); for (let i = 0; i < x.length; i++) x[i] = i; g.setIndex(new T.BufferAttribute(x, 1));
  const bvh = new MeshBVH(g, {strategy: fast ? CENTER : SAH, targetLeafSize: 4, maxDepth: 60}), u = new MeshBVHUniformStruct(); u.updateFrom(bvh); const h = Math.ceil(n * 3 / WIDE), a = new Float32Array(WIDE * h * 4), b = new Float32Array(WIDE * h * 4);
  for (let i = 0; i < n * 3; i++) { const v = x[i], q = i * 4; a[q] = pos[v * 3]; a[q + 1] = pos[v * 3 + 1]; a[q + 2] = pos[v * 3 + 2]; a[q + 3] = tag[v / 3 | 0]; let nx = nor[v * 3], ny = nor[v * 3 + 1], nz = nor[v * 3 + 2]; const l = Math.abs(nx) + Math.abs(ny) + Math.abs(nz) || 1; nx /= l; ny /= l; nz /= l; if (ny < 0) { const t = nx; nx = (1 - Math.abs(nz)) * (nx < 0 ? -1 : 1); nz = (1 - Math.abs(t)) * (nz < 0 ? -1 : 1); } b[q] = nx; b[q + 1] = nz; b[q + 2] = uv[v * 2]; b[q + 3] = uv[v * 2 + 1]; }
  const box = u.bvhBounds.image, node = u.bvhContents.image, out = {h, a, b, box: box.data, bw: box.width, node: node.data, nw: node.width}; postMessage(out, [a.buffer, b.buffer, out.box.buffer, out.node.buffer]);
};
