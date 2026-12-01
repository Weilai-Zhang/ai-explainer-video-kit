import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Element } from "./elements";
import { SceneData, Story, THEMES, W, YELLOW, camAt, clamp, ease, fontCss, litAt, rgb, rng } from "./lib";

// ---------------------------------------------------------------- captions: karaoke chunks built by engine.py
// Each chunk is one line; the character being spoken pops, spoken characters are bright, the rest wait dimmed.
type Chunk = { chars: [string, boolean, number][]; t0: number; t1: number };

const Captions: React.FC<{ sc: SceneData; t: number; y: number }> = ({ sc, t, y }) => {
  let cur: Chunk | null = null, line = -1;
  sc.subs.forEach((s: any, n: number) => { for (const c of (s.chunks ?? []) as Chunk[]) if (t >= c.t0 && t < c.t1) { cur = c; line = n; } });
  if (!cur) return null;
  const ch = cur as Chunk;
  const k = clamp((t - ch.t0) / 0.12);
  const top = (sc as any).cap_place?.[String(line)] === "top";
  const size = 68;
  return (
    <div style={{ position: "absolute", left: 0, width: W, textAlign: "center", top: (top ? 330 : y) - size * 0.92, fontSize: size, lineHeight: 1.1,
                  whiteSpace: "nowrap", opacity: k, WebkitTextStroke: "14px rgb(10,10,14)", paintOrder: "stroke fill", ...fontCss("title") }}>
      {ch.chars.map(([c, hl, ts], j) => {
        const spoken = t >= ts;
        const pop = spoken ? 1 + 0.16 * Math.exp(-(t - ts) / 0.11) : 1;
        // waiting characters keep their solid outline and only change fill, so they stay readable on light scenes too
        const fill = hl ? (spoken ? rgb(YELLOW) : "rgb(176,150,70)") : (spoken ? "white" : "rgb(150,150,158)");
        return <span key={j} style={{ display: "inline-block", scale: pop, color: fill }}>{c}</span>;
      })}
    </div>
  );
};

// ---------------------------------------------------------------- background
const Background: React.FC<{ sc: SceneData; cam: [number, number, number]; cy: number }> = ({ sc, cam, cy }) => {
  const th = THEMES[sc.theme];
  const blocks = useMemo(() => {
    if (!th.blocks) return [];
    const r = rng(sc.seed);
    const shapes = [["c", -120, 1520, 260], ["r", 840, 120, 380], ["c", 1120, 980, 200], ["r", -160, 400, 260]] as const;
    const order = [0, 1, 2, 3].sort(() => r() - 0.5).slice(0, 3);
    const cols = [...th.blocks].sort(() => r() - 0.5);
    return order.map((i, j) => ({ s: shapes[i], c: cols[j] }));
  }, [sc.seed, th.blocks]);
  const px = -(cam[0] - W / 2) * 0.15, py = -(cam[1] - cy) * 0.15;
  return (
    <AbsoluteFill style={{ background: rgb(th.bg) }}>
      {blocks.map(({ s, c }, i) => {
        const [kind, x, y, z] = s;
        return kind === "c"
          ? <div key={i} style={{ position: "absolute", left: x + px - z, top: y + py - z, width: 2 * z, height: 2 * z, borderRadius: "50%", background: rgb(c, 0.55), filter: "blur(1px)" }} />
          : <div key={i} style={{ position: "absolute", left: x + px, top: y + py, width: z, height: z * 1.1, background: rgb(c, 0.5), rotate: "16deg", filter: "blur(1px)" }} />;
      })}
      <svg width={W} height={1920} style={{ position: "absolute", inset: 0, opacity: sc.theme === "dark" ? 0.09 : 0.06, mixBlendMode: "overlay" }}>
        <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} stitchTiles="stitch" /></filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>
      {sc.theme === "dark" ? <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 40%, transparent 45%, rgba(0,0,0,0.45) 100%)" }} /> : null}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- chrome: top fade band, title pill, optional brand / label
const Chrome: React.FC<{ story: Story; sc: SceneData }> = ({ story, sc }) => {
  const th = THEMES[sc.theme];
  const title = sc.title ?? story.title;
  const dark = sc.theme === "dark";
  return (
    <>
      <div style={{ position: "absolute", left: 0, top: 0, width: W, height: story.content_top + 40,
                    background: `linear-gradient(${rgb(th.bg)} 0%, ${rgb(th.bg)} ${((story.content_top - 50) / (story.content_top + 40)) * 100}%, ${rgb(th.bg, 0)} 100%)` }} />
      {title ? (
        <div style={{ position: "absolute", left: W / 2, top: 172, translate: "-50% -50%", padding: "14px 34px", borderRadius: 43, whiteSpace: "nowrap",
                      background: dark ? rgb(YELLOW) : "rgb(27,26,32)", color: dark ? "rgb(27,26,32)" : rgb(YELLOW), fontSize: 54, lineHeight: 1.05, ...fontCss("title") }}>{title}</div>
      ) : null}
      {story.ai_label ? <div style={{ position: "absolute", right: 40, top: 56, fontSize: 26, color: rgb(th.sub), ...fontCss("body") }}>{story.ai_label}</div> : null}
      {story.brand ? <div style={{ position: "absolute", left: 40, top: 52, fontSize: 30, color: rgb(th.ink, 0.8), ...fontCss("bold") }}>{story.brand}</div> : null}
    </>
  );
};

// ---------------------------------------------------------------- scene
export const Scene: React.FC<{ story: Story; sc: SceneData }> = ({ story, sc }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const t = frame / fps;
  const th = THEMES[sc.theme];
  const cy = story.content_cy;
  const cam = camAt(sc, t);
  const [cx, cyw, s] = cam;
  const whip = sc.trans === "whip" && t < 0.32 ? 1 - ease(t / 0.32) : 0;
  const sway = sc.title === "" ? 0 : 1;
  const c = { t, th, themeName: sc.theme };
  const world = sc.els.filter((e) => !e.fixed), fixed = sc.els.filter((e) => e.fixed);
  const draw = (e: (typeof sc.els)[number], i: number) => {
    const [dk, spot] = litAt(sc, e, t);
    return <Element key={i} e={e} c={c} dk={dk} spot={spot} />;
  };
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Background sc={sc} cam={cam} cy={cy} />
      <AbsoluteFill style={{ perspective: 2400, perspectiveOrigin: `50% ${cy}px` }}>
        <div style={{
          position: "absolute", left: 0, top: 0, width: W, height: 1920, transformOrigin: `50% ${cy}px`,
          transform: `rotateX(${(0.5 * Math.sin(t * 0.9) * sway).toFixed(3)}deg) rotateY(${(0.6 * Math.sin(t * 0.7 + 1) * sway).toFixed(3)}deg)`,
          filter: whip > 0.02 ? `blur(${(whip * 10).toFixed(1)}px)` : undefined,
        }}>
          <div style={{ position: "absolute", left: 0, top: 0, transformOrigin: "0 0", transform: `translate(${W / 2 - cx * s}px, ${cy - cyw * s}px) scale(${s})` }}>
            {world.map(draw)}
          </div>
        </div>
      </AbsoluteFill>
      {fixed.map(draw)}
      <Chrome story={story} sc={sc} />
      <Captions sc={sc} t={t} y={story.caption_y} />
      <AbsoluteFill style={{ background: rgb(th.bg), opacity: 1 - ease(t / 0.12), pointerEvents: "none" }} />
    </AbsoluteFill>
  );
};
