// Shared helpers: types, themes, easing, timing. Mirrors scripts/engine.py so both backends agree.
import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

export type RGB = [number, number, number];
export type El = { type: string; t: number; id: string | null; enter: string; dur: number; until: number | null; fixed: boolean; [k: string]: any };
export type Sub = { start: number; end: number; say: string; sub: string };
export type SceneData = {
  name: string; theme: "dark" | "paper"; trans: string; title: string | null; dur: number; start: number; frames: number;
  subs: Sub[]; seed: number; cams: [number, number, number, number, number][]; focuses: [number, string[] | null][];
  els: El[]; kfs: [string, number][];
};
export type Story = {
  fps: number; width: number; height: number; frames: number; title: string | null; brand: string | null; ai_label: string | null;
  content_cy: number; content_top: number; content_bottom: number; caption_y: number; scenes: SceneData[];
};

export const W = 1080, H = 1920;

export const THEMES = {
  dark: { bg: [27, 26, 32], ink: [246, 244, 236], sub: [165, 162, 176], card: [20, 26, 46], edge: [217, 220, 160], lit: [246, 240, 220],
          tag: [227, 236, 152], mark: [255, 226, 77], blocks: [[63, 138, 134], [139, 154, 60], [91, 106, 158], [74, 120, 200]], grad: "lime" },
  paper: { bg: [244, 244, 241], ink: [27, 26, 32], sub: [105, 104, 112], card: [255, 255, 255], edge: [27, 26, 32], lit: [255, 248, 205],
           tag: [227, 236, 152], mark: [255, 240, 106], blocks: null, grad: "ink" },
} as const;
export type Theme = (typeof THEMES)["dark"] | (typeof THEMES)["paper"];

export const GRADS: Record<string, [RGB, RGB]> = {
  lime: [[253, 254, 232], [217, 228, 126]], gold: [[255, 238, 176], [240, 178, 50]], red: [[255, 196, 186], [236, 78, 68]],
  mint: [[224, 255, 238], [60, 196, 136]], white: [[255, 255, 255], [214, 216, 228]], sky: [[226, 240, 255], [96, 156, 240]],
  ink: [[60, 60, 72], [20, 20, 26]],
};
export const RED: RGB = [238, 86, 74], GREEN: RGB = [52, 190, 128], BLUE: RGB = [96, 150, 240], GOLD: RGB = [240, 178, 50], YELLOW: RGB = [255, 226, 77];

export const rgb = (c: readonly number[], a = 1) => (a >= 1 ? `rgb(${c[0]},${c[1]},${c[2]})` : `rgba(${c[0]},${c[1]},${c[2]},${a})`);
export const col = (c: any, th: Theme, fallback: keyof Theme = "ink"): readonly number[] =>
  c == null ? (th[fallback] as any) : typeof c === "string" ? ((th as any)[c] ?? th.ink) : c;
export const mix = (a: readonly number[], b: readonly number[], k: number): RGB => [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * k)) as RGB;

export const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const ease = (x: number) => { x = clamp(x); return x * x * (3 - 2 * x); };
export const back = (k: number) => { k = clamp(k); const c1 = 1.7, c3 = c1 + 1; return 1 + c3 * (k - 1) ** 3 + c1 * (k - 1) ** 2; };

// entrance offset in world units, like El.xf in engine.py
export const xf = (e: El, a: number): [number, number, number] => {
  switch (e.enter) {
    case "up": return [0, (1 - back(a)) * 90, 1];
    case "down": return [0, -(1 - back(a)) * 90, 1];
    case "left": return [-(1 - back(a)) * 160, 0, 1];
    case "right": return [(1 - back(a)) * 160, 0, 1];
    case "slam": return [0, 0, 1 + 0.55 * (1 - ease(a))];
    case "pop": return [0, 0, Math.max(0.02, back(a))];
    default: return [0, 0, 1];
  }
};
export const fadeOf = (e: El, a: number) => (e.enter === "draw" || e.enter === "none" ? 1 : clamp(a / 0.35));

// focus / dim, like Scene.lit_at
export const litAt = (sc: SceneData, el: El, t: number): [number, boolean] => {
  let state: string[] | null | undefined = undefined, prev: string[] | null | undefined = undefined, tc: number | null = null;
  for (const [t0, ids] of sc.focuses) if (t >= t0) { prev = state; state = ids; tc = t0; }
  if (tc === null) return [0, false];
  const dimmed = (st: string[] | null | undefined) => (st == null || (el.id != null && st.includes(el.id)) || el.id === "keep" ? 0 : 1);
  const dk = dimmed(prev) + (dimmed(state) - dimmed(prev)) * ease((t - tc) / 0.25);
  return [dk, state != null && el.id != null && state.includes(el.id)];
};

export const camAt = (sc: SceneData, t: number): [number, number, number] => {
  let x = W / 2, y = 735, s = 1;
  if (sc.cams.length) {
    [, x, y, s] = sc.cams[0];
    for (const [t0, x1, y1, s1, d] of sc.cams.slice(1)) {
      if (t < t0) break;
      const k = ease((t - t0) / d);
      x += (x1 - x) * k; y += (y1 - y) * k; s += (s1 - s) * k;
    }
  }
  s *= 1 + (0.012 * Math.min(t, 4)) / 4;
  if (sc.trans === "whip" && t < 0.32) x += (950 * (1 - ease(t / 0.32))) / s;
  return [x, y, s];
};

// python "{:,.0f}" style formats
export const pyfmt = (fmt: string, v: number) =>
  fmt.replace(/\{:(,?)(?:\.(\d+))?f?\}/, (_m, comma: string, dec: string) => {
    const d = dec ? parseInt(dec, 10) : 0;
    return v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: comma === "," });
  });

export const FONT: Record<string, { family: string; weight: number }> = {
  title: { family: "NotoSC", weight: 900 }, heavy: { family: "NotoSC", weight: 900 }, bold: { family: "NotoSC", weight: 700 },
  body: { family: "NotoSC", weight: 500 }, num: { family: "Bebas", weight: 400 }, din: { family: "Oswald", weight: 700 },
  en: { family: "Quicksand", weight: 700 },
};
export const fontCss = (role: string) => {
  const f = FONT[role] ?? FONT.body;
  return { fontFamily: `${f.family}, "Noto Sans CJK SC", "PingFang SC", sans-serif`, fontWeight: f.weight };
};

let fontsLoaded: Promise<unknown> | null = null;
export const loadFonts = () => {
  if (!fontsLoaded) {
    fontsLoaded = Promise.all([
      loadFont({ family: "NotoSC", url: staticFile("fonts/NotoSansSC.ttf"), weight: "100 900" }),
      loadFont({ family: "Bebas", url: staticFile("fonts/Bebas.ttf") }),
      loadFont({ family: "Oswald", url: staticFile("fonts/Oswald.ttf"), weight: "200 700" }),
      loadFont({ family: "Quicksand", url: staticFile("fonts/Quicksand.ttf"), weight: "300 700" }),
    ]);
  }
  return fontsLoaded;
};

// deterministic random for background blocks
export const rng = (seed: number) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
