// What things are made of, and how lamps fall on them.
// The house is divided into places: one for each room, and some outside. A lamp is only in the list of the places it can reach,
// so no light goes through a wall. The ordinary lights of three.js cannot do that, and forty of them would be too slow.
import * as T from "../vendor/three.module.js";

export const MAX = 22;
export const common = {uTime: {value: 0}, uWet: {value: 0}, uCover: {value: [new T.Vector4(), new T.Vector4()]}, uCoverY: {value: new T.Vector2(-99, -99)}, uCaustic: {value: 0}};
const loader = new T.TextureLoader(), textures = new Map(), waiting = new Set();
export const onload = {f: () => {}};

export const left = () => waiting.size;
export function texture(name, colour = false, repeat = true) {
  const k = name + colour; if (textures.has(k)) return textures.get(k);
  waiting.add(k);
  const done = () => { waiting.delete(k); onload.f(waiting.size); };
  const t = loader.load(new URL("../textures/" + name + ".webp", import.meta.url).href, done, undefined, done);
  if (repeat) t.wrapS = t.wrapT = T.RepeatWrapping;
  if (colour) t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 8; textures.set(k, t); return t;
}

// t: picture, s: metres for one picture, c: colour, r: roughness, m: metal, n: how deep the surface is, k: also a picture of the roughness
export const LIST = {
  render: {t: "render", s: 3.2, c: "#ffffff", r: .92, n: .8}, stone: {t: "stone", s: 2.7, c: "#e9e2d8", r: .85, n: 1.2}, cladding: {t: "cladding", s: 1.9, c: "#ffe9d6", g: 1.7, r: .62, n: 1.6}, soffit: {t: "cladding", s: 1.9, c: "#c79a78", r: .6, n: 1.4},
  paint: {t: "paint", s: 2.4, c: "#fbf8f3", r: .9, n: .35}, paint_clay: {t: "paint", s: 2.4, c: "#d3b7a6", r: .9, n: .35}, paint_blue: {t: "paint", s: 2.4, c: "#9fa9b0", r: .9, n: .35}, paint_plum: {t: "paint", s: 2.4, c: "#857a78", r: .9, n: .35}, paint_warm: {t: "paint", s: 2.4, c: "#ddd2c4", r: .9, n: .35}, paint_grey: {t: "paint", s: 2.4, c: "#b9b8b8", r: .9, n: .35}, paint_dark: {t: "paint", s: 2.4, c: "#514e4b", r: .9, n: .35}, ceiling: {c: "#f7f5f1", r: .95},
  oak: {t: "oak", s: 2.1, c: "#fff6ea", r: .62, n: .7, k: 1}, walnut: {t: "walnut", s: 2, c: "#ffffff", r: .7, n: .7, k: 1}, walltiles: {t: "tiles", s: 2.4, c: "#f4efe8", g: 1.45, r: .35, n: .3}, tiles: {t: "tiles", s: 1.6, c: "#f3efe8", r: .42, n: .5}, granite: {t: "granite", s: 3, c: "#ffffff", r: .8, n: .7, k: 1}, concrete: {t: "concrete", s: 3, c: "#ffffff", r: .9, n: .8, k: 1},
  paving: {t: "paving", s: 1.8, c: "#fff8ee", r: .8, n: 1}, drive: {t: "paving", s: 1.8, c: "#8f8c8a", r: .82, n: 1}, lawn: {t: "lawn", s: 2.6, c: "#dfeebb", g: 1.6, r: 1, n: 1.4}, meadow: {t: "lawn", s: 7, c: "#e6e6b0", g: 1.7, r: 1, n: .6}, gravel: {t: "gravel", s: 1.6, c: "#efe4d4", r: 1, n: 1.4}, soil: {t: "drive", s: .7, c: "#5a4536", r: 1, n: 2}, roofing: {t: "gravel", s: 1.3, c: "#8d8a88", r: 1, n: 1.4},
  veneer: {t: "veneer", s: 1.5, c: "#dce3e6", r: .52, n: .3}, dark_wood: {t: "veneer", s: 1.5, c: "#5a5048", r: .5, n: .3}, teak: {t: "veneer", s: .9, c: "#a9a59b", r: .66, n: .6}, bark: {t: "bark", s: .9, c: "#d8cabb", r: 1, n: 1.4}, birch: {t: "bark", s: .8, c: "#ffffff", r: 1, n: .7},
  white: {c: "#efece7", r: .38}, bulb: {c: "#e8c9a0", r: .12}, wicker: {t: "carpet", s: .3, c: "#b89a72", r: .85, n: 2}, cream: {c: "#d9d2c6", r: .45}, graphite: {c: "#343433", r: .48}, iron: {c: "#17181b", r: .5, m: .35}, steel: {c: "#a9adb2", r: .3, m: .95}, brass: {c: "#a58c66", r: .38, m: .8}, quartz: {t: "paint", s: 1.8, c: "#f2efea", r: .16, n: .02}, dark_top: {t: "paint", s: 1.4, c: "#2a2b2f", r: .2, n: .03}, ceramic: {c: "#f4f2ee", r: .12}, black: {c: "#0c0c0e", r: .14}, rubber: {c: "#17171a", r: .85}, plastic: {c: "#dcdad6", r: .5},
  wool: {t: "wool", s: .55, c: "#cfc6b9", r: .95, n: 1}, wool_dark: {t: "wool", s: .55, c: "#6c6f78", r: .95, n: 1}, wool_blue: {t: "wool", s: .55, c: "#6d7685", r: .95, n: 1}, wool_rust: {t: "wool", s: .5, c: "#bb7550", r: .95, n: 1}, linen: {t: "linen", s: .5, c: "#fbf7f0", r: .95, n: .9}, linen_sand: {t: "linen", s: .5, c: "#d5c4ab", r: .95, n: .9}, linen_slate: {t: "linen", s: .5, c: "#77808e", r: .95, n: .9}, outdoor: {t: "linen", s: .35, c: "#e9e3d9", r: .95, n: .8}, leather: {t: "leather", s: .9, c: "#c98a5c", r: .5, n: .8}, leather_dark: {t: "leather", s: .9, c: "#5a4d47", r: .5, n: .8},
  rug: {t: "carpet", s: .7, c: "#e2d8c8", r: 1, n: 1.6}, rug_blue: {t: "carpet", s: .7, c: "#8d96a6", r: 1, n: 1.6}, rug_dark: {t: "carpet", s: .7, c: "#6d655f", r: 1, n: 1.6}, rug_rust: {t: "carpet", s: .7, c: "#b58a6e", r: 1, n: 1.6},
  white_wood: {c: "#e4e0d8", r: .55}, cover_slat: {c: "#8f9a9f", r: .5}, blind: {t: "wool", s: .35, c: "#d9d1c3", r: .95, n: .5}, slat: {t: "veneer", s: 1.5, c: "#7b7361", r: .6, n: .4}, cloth: {t: "wool", s: .3, c: "#3a3a3d", r: .95, n: .6}, carton: {t: "paint", s: 1, c: "#a9835a", r: .85, n: .5}, tape: {c: "#c9b08a", r: .3}, skin: {c: "#b58a6d", r: .62}, hair: {c: "#2c211b", r: .75}, coat_navy: {t: "wool", s: .5, c: "#46505f", r: .95, n: .8}, coat_sand: {t: "wool", s: .5, c: "#b7a489", r: .95, n: .8}, trousers: {t: "linen", s: .5, c: "#4d4b4c", r: .95, n: .7}, tarmac: {t: "drive", s: 2.6, c: "#8a8a8e", r: .95, n: 1},
  paper: {c: "#e8e2d6", r: .8}, car: {c: "#5c6672", r: .3, m: .75, coat: 1}, car_dark: {c: "#101216", r: .08, m: .1}, headlight: {c: "#e6ecf2", r: .1}, taillight: {c: "#7c1712", r: .15}, panel: {c: "#101a33", r: .14, m: .3}, panel_line: {c: "#8f97a3", r: .4, m: .6}, cap: {c: "#3a393d", r: .9}, pooltile: {t: "tiles", s: .8, c: "#a9cfdd", r: .35, n: .6, pool: 1}, skirting: {c: "#f1eee9", r: .5}, frame: {c: "#1b1c1f", r: .42, m: .4},
  grass0: {c: "#4a5a22", r: .8, two: 1, soft: 1}, grass1: {c: "#5b6b2c", r: .8, two: 1, soft: 1}, grass2: {c: "#74793f", r: .8, two: 1, soft: 1}, leaf: {t: "leaves", c: "#ffffff", r: .7, leaf: 1}, leaf_birch: {t: "leaves", c: "#efe9a8", r: .7, leaf: 1}, leaf_hedge: {t: "leaves", c: "#b9bd96", r: .75, leaf: 1}, leaf_olive: {t: "leaves", c: "#cfd6c8", r: .75, leaf: 1}, leaf_cut: {t: "leaves", c: "#8d9683", r: .7, leaf: 1}, leaf_far: {t: "leaves", c: "#9ba088", r: 1, leaf: 1}, under: {c: "#31371f", r: 1}, blade: {c: "#8d8a55", r: .9, two: 1, sway: 1}, bloom_white: {c: "#efe6dc", r: .8, two: 1}, bloom_plum: {c: "#8a5f86", r: .8, two: 1}, bloom_rust: {c: "#c0623c", r: .8, two: 1}, coal: {c: "#1c1a19", r: 1}
};

// One place that light can fill. Everything in it shares these numbers.
export class Zone {
  constructor(id, inside, level = 0) {
    this.id = id; this.inside = inside; this.level = level; this.box = new T.Box3(); this.env = 1; this.mats = new Map(); this.n = 0;
    const q = () => Array.from({length: MAX}, () => new T.Vector4());
    this.u = {uP: {value: q()}, uC: {value: q()}, uD: {value: q()}, uW: {value: q()}, uHead: {value: 99}, uN: {value: 0}, uAmb: {value: new T.Color(0, 0, 0)}, uIn: {value: inside ? 1 : 0}};
  }
  clear() { this.n = 0; }
  // gate: the light comes through this opening only, from x, z to x, z.
  // at, reach, colour, kind: 0 a point, 1 both ways, 2 large and soft like a window. dir and cone: where it points, and the cosine of the edge
  add(at, reach, r, g, b, kind = 0, dir = null, cone = -2, gate = null) {
    if (this.n >= MAX) return; const i = this.n++;
    this.u.uP.value[i].set(at.x, at.y, at.z, reach); this.u.uC.value[i].set(r, g, b, kind); if (dir) this.u.uD.value[i].set(dir.x, dir.y, dir.z, cone); else this.u.uD.value[i].set(0, -1, 0, -2);
    if (gate) this.u.uW.value[i].set(...gate); else this.u.uW.value[i].set(0, 0, 0, 0);
  }
  done() { this.u.uN.value = this.n; }
}

const HEAD = `uniform vec4 uP[${MAX}];uniform vec4 uC[${MAX}];uniform vec4 uD[${MAX}];uniform vec4 uW[${MAX}];uniform float uHead;uniform int uN;uniform vec3 uAmb;uniform float uIn;uniform float uTime;uniform float uWet;uniform vec4 uCover[2];uniform vec2 uCoverY;uniform float uCaustic;varying vec3 vAt;varying vec3 vUpN;
float under(vec3 p){float s=1.;for(int i=0;i<2;i++){float y=i==0?uCoverY.x:uCoverY.y;if(p.y<y){vec2 a=p.xz-uCover[i].xy,b=uCover[i].zw-p.xz;float d=min(min(a.x,a.y),min(b.x,b.y));s*=1.-.5*smoothstep(-.7,1.6,d);}}return s;}
float cau(vec2 p){float t=uTime*.55;vec2 i=p;float c=1.;for(int n=0;n<3;n++){float q=t*(1.-.35*float(n));i=p+vec2(cos(q-i.x)+sin(q+i.y),sin(q-i.y)+cos(q+i.x));c+=1./length(vec2(p.x/(sin(i.x+q)/.05),p.y/(cos(i.y+q)/.05)));}c/=3.;c=1.17-pow(c,1.4);return pow(abs(c),8.);}`;
const LAMPS = `
{ for(int i=0;i<uN;i++){ vec3 d=uP[i].xyz-vAt; float r2=dot(d,d),R=uP[i].w; if(r2>=R*R) continue; float r=sqrt(r2); d/=r; float k=r2/(R*R),f=(1.-k*k); f=f*f/(r2+(uC[i].w>1.5?1.8:.12));
 float kind=uC[i].w; if(uD[i].w>-1.5){ float a=dot(-d,uD[i].xyz); if(kind>.5&&kind<1.5) a=abs(a); f*=smoothstep(uD[i].w,uD[i].w+.45*(1.-uD[i].w),a); if(f<=0.) continue; }
 vec4 g=uW[i]; if(g.x!=g.z||g.y!=g.w){ vec2 e=g.zw-g.xy,o=uP[i].xz-g.xy,q=vAt.xz-uP[i].xz; float den=e.x*q.y-e.y*q.x; if(abs(den)<1e-5) continue; float t=(o.x*e.y-o.y*e.x)/den; if(t<0.||t>1.) continue; float s=dot(o+t*q,e)/dot(e,e),w=(.05+.25*(1.-t))/length(e),y=uP[i].y+t*(vAt.y-uP[i].y); f*=smoothstep(-w,w,s)*smoothstep(-w,w,1.-s)*smoothstep(-.04,.12,uHead-y); if(f<=0.) continue; }
 vec3 L=normalize((viewMatrix*vec4(d,0.)).xyz);
 if(kind>1.5){ float w=saturate(dot(geometryNormal,L)*.62+.38); reflectedLight.directDiffuse+=uC[i].rgb*f*w*BRDF_Lambert(material.diffuseContribution); }
 else { directLight.color=uC[i].rgb*f; directLight.direction=L; directLight.visible=true; RE_Direct(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight); } }
irradiance+=uAmb*(.8+.2*vUpN.y); }`;

const cloth = new Map(); // one base for each material, then one copy for each place
function base(key) {
  if (cloth.has(key)) return cloth.get(key); const q = LIST[key]; if (!q) throw Error("No material " + key);
  const o = {shadowSide: T.DoubleSide, color: q.c, roughness: q.r ?? .8, metalness: q.m ?? 0};
  if (q.t) { o.map = texture(q.t, true, !q.leaf); if (q.n) { o.normalMap = texture(q.t + "-n", false, !q.leaf); o.normalScale = new T.Vector2(q.n, q.n); } if (q.k) o.roughnessMap = texture(q.t + "-r"); }
  if (q.leaf) Object.assign(o, {alphaTest: .42, alphaToCoverage: true, side: T.DoubleSide}); if (q.two) o.side = T.DoubleSide;
  const m = q.coat ? new T.MeshPhysicalMaterial({...o, clearcoat: 1, clearcoatRoughness: .06}) : new T.MeshStandardMaterial(o); if (q.g) m.color.multiplyScalar(q.g); m.name = key; m.userData.q = q; cloth.set(key, m); return m;
}

export function dress(m, zone, {sway = false, pool = false, leaf = false, flat = false} = {}) { // adds the lamps of a place to any material of three.js
  const tag = [sway, pool, leaf, flat].map(Number).join("");
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, zone.u, common);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vAt;varying vec3 vUpN;uniform float uTime;")
      .replace("#include <project_vertex>", `${sway ? "{vec3 o=(modelMatrix*vec4(transformed,1.)).xyz;float q=max(0.,o.y-.6)*.006;transformed.x+=sin(uTime*1.1+o.x*.7+o.z*.4)*q;transformed.z+=cos(uTime*.9+o.z*.8)*q;}" : ""}
#include <project_vertex>
{vec4 w=vec4(transformed,1.);vec3 n=objectNormal;
#ifdef USE_INSTANCING
w=instanceMatrix*w;n=mat3(instanceMatrix)*n;
#endif
vAt=(modelMatrix*w).xyz;vUpN=normalize(mat3(modelMatrix)*n);}`);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\n" + HEAD)
      .replace("#include <roughnessmap_fragment>", `#include <roughnessmap_fragment>
if(uIn<.5&&uWet>0.){float w=uWet*(.35+.65*smoothstep(.4,.9,vUpN.y))*smoothstep(.45,.95,under(vAt));diffuseColor.rgb*=1.-.38*w;roughnessFactor=mix(roughnessFactor,min(roughnessFactor,.3),w*.75);}
${LIST[m.name]?.t === "lawn" ? "{float b=sin(vAt.x*.31+1.3*sin(vAt.z*.13))*sin(vAt.z*.27+vAt.x*.05);diffuseColor.rgb*=1.+.10*b;float st=smoothstep(-.12,.12,sin(vAt.x*3.14159/1.1));diffuseColor.rgb*=.95+.10*st;}" : ""}`)
      .replace("#include <lights_fragment_begin>", "#include <lights_fragment_begin>" + LAMPS)
      .replace("#include <lights_fragment_maps>", "#include <lights_fragment_maps>\n#if defined( USE_ENVMAP )\nif(uIn<.5){float o2=under(vAt);irradiance*=o2;radiance*=o2;}\n#endif");
    if (leaf) s.fragmentShader = s.fragmentShader.replace("#include <lights_fragment_end>", "#include <lights_fragment_end>\nreflectedLight.indirectSpecular*=.12;reflectedLight.directSpecular*=.25;").replace("#include <normal_fragment_begin>", "vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;float faceDirection=1.;").replace("#include <normal_fragment_maps>", "");
    if (pool) s.fragmentShader = s.fragmentShader.replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\nif(vAt.y<0.){float c=cau(vAt.xz*2.4+vAt.y*1.7);totalEmissiveRadiance+=diffuseColor.rgb*c*uCaustic;}");
  };
  m.customProgramCacheKey = () => "home" + tag + (LIST[m.name]?.t === "lawn" ? "L" : ""); return m;
}

export function material(key, zone) {
  if (zone.mats.has(key)) return zone.mats.get(key); const b = base(key), m = b.clone(), q = b.userData.q; m.name = key;
  if (zone.inside) { m.envMap = zone.envMap || null; m.envMapIntensity = zone.env; }
  dress(m, zone, {sway: !!(q.leaf || q.sway) && !zone.inside, pool: !!q.pool, leaf: !!(q.leaf || q.soft)}); zone.mats.set(key, m); return m;
}
export function model(m, zone, tint) { // a material that came with a model
  const k = "model:" + m.uuid + (tint || ""); if (zone.mats.has(k)) return zone.mats.get(k); const c = m.clone(); c.name = "model"; if (tint) c.color.multiply(new T.Color(tint));
  if (zone.inside) { c.envMap = zone.envMap || null; c.envMapIntensity = zone.env; } dress(c, zone); zone.mats.set(k, c); return c;
}
export const scaleOf = key => LIST[key]?.s || 1;
export const isLeaf = key => !!LIST[key]?.leaf;
