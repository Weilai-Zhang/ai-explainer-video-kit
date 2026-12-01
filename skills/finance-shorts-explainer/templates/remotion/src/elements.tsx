// One component per storyboard element type (Text, Num, Card, Tag, Paper, Line, Arrow, Ring, Bars, Check, Stamp, Prop).
// Coordinates are world px; the parent applies the camera. `vis` = entrance fade, `dk` = dim amount (0..1), `spot` = focused.
import React from "react";
import { PropSvg } from "./props";
import { El, GRADS, Theme, back, clamp, col, ease, fadeOf, fontCss, mix, pyfmt, rgb, xf } from "./lib";

export type Ctx = { t: number; th: Theme; themeName: "dark" | "paper" };
type P = { e: El; a: number; c: Ctx; spot: boolean };

const ANCH: Record<string, number> = { l: 0, m: -50, r: -100, t: 0, b: -100, s: -100 };
const anchorT = (anchor: string) => `${ANCH[anchor[0]] ?? -50}% ${ANCH[anchor[1]] ?? -50}%`;

const gradStyle = (grad: string, size: number): React.CSSProperties => {
  const [c0, c1] = GRADS[grad] ?? GRADS.lime;
  return {
    backgroundImage: `linear-gradient(180deg, ${rgb(c0)} 15%, ${rgb(c1)} 85%)`, WebkitBackgroundClip: "text", backgroundClip: "text",
    color: "transparent", filter: `drop-shadow(0 0 ${Math.max(4, size * 0.07)}px ${rgb(c1, 0.55)})`,
  };
};

const TextEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy, sc] = xf(e, a);
  const markK = e.mark ? (e.enter === "none" ? 1 : ease((c.t - e.t - 0.1) / 0.4)) : 0;
  const mc = Array.isArray(e.mark) ? e.mark : c.th.mark;
  const style: React.CSSProperties = {
    position: "absolute", left: e.x + dx, top: e.y + dy, translate: anchorT(e.anchor), scale: sc, transformOrigin: "center",
    fontSize: e.size, lineHeight: 1, whiteSpace: "nowrap", ...fontCss(e.role),
  };
  // highlighter on a dark scene: full-height bar with dark ink, so the words stay readable
  const darkMark = !!e.mark && c.themeName === "dark";
  const inner: React.CSSProperties = e.grad && !darkMark ? gradStyle(e.grad, e.size) : { color: darkMark ? "rgb(27,26,32)" : rgb(col(e.col, c.th)) };
  if (e.stroke) Object.assign(inner, { WebkitTextStroke: `${e.stroke * 2}px black`, paintOrder: "stroke fill" });
  return (
    <div style={style}>
      {e.mark ? (
        <span style={{ backgroundImage: `linear-gradient(${rgb(mc)}, ${rgb(mc)})`, backgroundRepeat: "no-repeat",
                       backgroundPosition: darkMark ? "0 50%" : "0 78%", backgroundSize: `${markK * 100}% ${darkMark ? 112 : 52}%`,
                       padding: `0 ${e.size * 0.12}px`, borderRadius: darkMark ? e.size * 0.12 : 0 }}>
          <span style={inner}>{e.s}</span>
        </span>
      ) : <span style={inner}>{e.s}</span>}
    </div>
  );
};

const NumEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy, sc] = xf(e, a);
  const k = e.count ? ease((c.t - e.t) / e.count) : 1;
  const s = e.text != null ? e.text : pyfmt(e.fmt, e.start + (e.value - e.start) * k);
  return (
    <div style={{ position: "absolute", left: e.x + dx, top: e.y + dy, translate: anchorT(e.anchor), scale: sc, fontSize: e.size,
                  lineHeight: 1.05, whiteSpace: "nowrap", ...fontCss(e.role), ...gradStyle(e.grad ?? c.th.grad, e.size) }}>{s}</div>
  );
};

const CARD: Record<string, { fill: number[]; line: number[]; ink: number[]; sub: number[] }> = {
  navy: { fill: [20, 26, 46], line: [217, 220, 160], ink: [246, 244, 236], sub: [170, 168, 182] },
  white: { fill: [255, 255, 255], line: [27, 26, 32], ink: [27, 26, 32], sub: [105, 104, 112] },
  cream: { fill: [246, 240, 220], line: [27, 26, 32], ink: [27, 26, 32], sub: [95, 92, 90] },
};

const CardEl: React.FC<P> = ({ e, a, c, spot }) => {
  const [dx, dy, sc] = xf(e, a);
  const [x0, y0, x1, y1] = e.box;
  const base = CARD[e.style ?? (c.themeName === "dark" ? "navy" : "white")];
  const st = spot ? CARD.cream : base;
  const tilt = e.enter === "up" || e.enter === "down" ? (1 - ease(a)) * 28 : 0;           // cards fly in with a 3D tilt
  const spotK = spot ? 1 : 0;
  const tcol = e.tcol ?? st.ink;
  return (
    <div style={{
      position: "absolute", left: x0 + dx, top: y0 + dy, width: x1 - x0, height: y1 - y0, borderRadius: e.r,
      background: rgb(st.fill), border: `3px solid ${rgb(st.line)}`, scale: sc * (1 + 0.025 * spotK),
      boxShadow: c.themeName === "dark" ? `0 28px 70px rgba(0,0,0,0.55)` : `0 22px 50px rgba(40,40,60,0.18)`,
      transform: `perspective(1600px) rotateX(${tilt}deg)`, transformOrigin: "50% 100%",
      display: "flex", flexDirection: "column", justifyContent: "center",
      alignItems: e.align === "l" ? "flex-start" : "center", paddingLeft: e.align === "l" ? 56 : 0, boxSizing: "border-box",
    }}>
      {e.title ? <div style={{ fontSize: e.tsize, lineHeight: 1.1, color: rgb(tcol), ...fontCss("title") }}>{e.title}</div> : null}
      {e.body ? <div style={{ fontSize: e.bsize, marginTop: e.tsize * 0.25, color: rgb(st.sub), ...fontCss("body") }}>{e.body}</div> : null}
    </div>
  );
};

const TagEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy, sc] = xf(e, a);
  return (
    <div style={{ position: "absolute", left: e.x + dx, top: e.y + dy, translate: "-50% -50%", scale: sc, whiteSpace: "nowrap",
                  background: rgb(e.col ?? c.th.tag), color: "rgb(27,26,32)", fontSize: e.size, lineHeight: 1,
                  padding: `${e.size * 0.28}px ${e.size * 0.45}px`, borderRadius: e.size * 0.25, rotate: "-2deg",
                  boxShadow: "0 8px 20px rgba(0,0,0,0.25)", ...fontCss("heavy") }}>{e.s}</div>
  );
};

const PaperEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy] = xf(e, a);
  const [x0, y0, x1, y1] = e.box;
  return (
    <div style={{ position: "absolute", left: x0 + dx, top: y0 + dy, width: x1 - x0, height: y1 - y0, background: "rgb(252,252,249)",
                  boxShadow: "16px 20px 0 rgba(0,0,0,0.18)", padding: "60px 70px", boxSizing: "border-box" }}>
      {e.head ? <div style={{ fontSize: e.size * 1.25, borderBottom: "4px solid rgb(27,26,32)", paddingBottom: 14, marginBottom: e.size * 0.8,
                              color: "rgb(27,26,32)", ...fontCss("title") }}>{e.head}</div> : null}
      {e.lines.map((ln: string, i: number) => {
        const marks = (e.marks as [number, number, number, number | null][]).filter((m) => m[0] === i && c.t >= m[1]);
        const parts: React.ReactNode[] = [];
        if (!marks.length) parts.push(ln);
        else {
          const [, mt, c0, c1] = marks[0]; const k = ease((c.t - mt) / 0.45);
          parts.push(ln.slice(0, c0));
          parts.push(<span key="m" style={{ backgroundImage: `linear-gradient(${rgb(c.th.mark)}, ${rgb(c.th.mark)})`, backgroundRepeat: "no-repeat",
                                            backgroundSize: `${k * 100}% 100%` }}>{c1 == null ? ln.slice(c0) : ln.slice(c0, c1)}</span>);
          if (c1 != null) parts.push(ln.slice(c1));
        }
        return <div key={i} style={{ fontSize: e.size, lineHeight: e.lh, color: "rgb(40,40,48)", ...fontCss("body") }}>{parts}</div>;
      })}
    </div>
  );
};

const headOf = (pts: number[][], k: number): [number, number[]] => {
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const L = cum[cum.length - 1] * k;
  for (let i = 1; i < pts.length; i++) if (cum[i] >= L) {
    const u = (L - cum[i - 1]) / (cum[i] - cum[i - 1] || 1);
    return [i, [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u]];
  }
  return [pts.length - 1, pts[pts.length - 1]];
};

const LineEl: React.FC<P> = ({ e, a, c }) => {
  const k = e.enter === "draw" ? a : 1;
  const [i, hp] = headOf(e.pts, k);
  const pts = [...e.pts.slice(0, i), hp];
  const color = rgb(col(e.col, c.th));
  return (
    <>
      <svg width={1} height={1} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={color} strokeWidth={e.width} strokeLinejoin="round" strokeLinecap="round"
                  style={{ filter: `drop-shadow(0 0 10px ${color})` }} />
        {e.dot ? <circle cx={hp[0]} cy={hp[1]} r={e.width * 1.3} fill={color} /> : null}
      </svg>
      {e.rider_spec ? (() => {
        const { scale = 0.42, lift = 52, ...args } = e.rider_spec.args;
        return <PropSvg name={e.rider_spec.name} args={args} x={hp[0]} y={hp[1] - lift} scale={scale} ctx={{ t: c.t - e.t, a, sceneT: c.t, themeBg: c.th.bg }} />;
      })() : null}
    </>
  );
};

const ArrowEl: React.FC<P> = ({ e, a, c }) => {
  const k = e.enter === "draw" ? a : 1;
  const [x0, y0] = e.p0, [x1, y1] = e.p1;
  const xe = x0 + (x1 - x0) * k, ye = y0 + (y1 - y0) * k, ang = Math.atan2(y1 - y0, x1 - x0), hl = e.hl;
  const color = rgb(col(e.col, c.th));
  return (
    <svg width={1} height={1} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
      <line x1={x0} y1={y0} x2={xe} y2={ye} stroke={color} strokeWidth={e.width} strokeLinecap="round" />
      {k > 0.5 ? <polygon fill={color} points={[[xe, ye], [xe - hl * Math.cos(ang - 0.45), ye - hl * Math.sin(ang - 0.45)],
                                                  [xe - hl * Math.cos(ang + 0.45), ye - hl * Math.sin(ang + 0.45)]].map((p) => p.join(",")).join(" ")} /> : null}
    </svg>
  );
};

const RingEl: React.FC<P> = ({ e, a, c }) => {
  const k = e.enter === "draw" ? a : 1, n = Math.floor(60 * k * 1.08);
  const pts = Array.from({ length: n + 1 }, (_, j) => [e.x + e.rx * (1 + 0.04 * Math.sin(j * 0.3)) * Math.cos(-2 + j * 0.11), e.y + e.ry * Math.sin(-2 + j * 0.11)]);
  return (
    <svg width={1} height={1} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
      <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={rgb(col(e.col, c.th))} strokeWidth={e.width} strokeLinecap="round" />
    </svg>
  );
};

const BarsEl: React.FC<P> = ({ e, c }) => (
  <>
    {e.items.map(([lab, v, cl]: [string, number, number[]], j: number) => {
      if (c.t < e.t + j * e.st) return null;
      const k = back(ease((c.t - e.t - j * e.st) / 0.7)), x = e.x0 + j * (e.bw + e.gap);
      return (
        <React.Fragment key={j}>
          <div style={{ position: "absolute", left: x, top: e.base - v * k, width: e.bw, height: v * k, background: rgb(cl), borderRadius: "12px 12px 0 0",
                        boxShadow: `0 0 30px ${rgb(cl, 0.35)}` }} />
          <div style={{ position: "absolute", left: x + e.bw / 2, top: e.base + 50, translate: "-50% -50%", fontSize: e.size, whiteSpace: "nowrap", color: rgb(c.th.sub), ...fontCss("bold") }}>{lab}</div>
          {e.fmt ? <div style={{ position: "absolute", left: x + e.bw / 2, top: e.base - v * k - 46, translate: "-50% -50%", fontSize: e.size * 1.1,
                                  color: rgb(c.th.ink), ...fontCss("heavy") }}>{e.fmt[j]}</div> : null}
        </React.Fragment>
      );
    })}
  </>
);

const CheckEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy] = xf(e, a);
  return (
    <>
      {e.items.map((s: string, j: number) => {
        const y = e.y + j * e.gap + dy, tk = ease((c.t - e.times[j]) / 0.3);
        return (
          <React.Fragment key={j}>
            <div style={{ position: "absolute", left: e.x + dx, top: y - 42, width: 84, height: 84, boxSizing: "border-box", borderRadius: 14,
                          border: `6px solid ${rgb(c.th.ink)}`, background: tk > 0 ? rgb(e.col, tk) : "transparent", scale: 1 + 0.2 * Math.sin(Math.PI * tk) }} />
            {tk > 0 ? (
              <svg width={1} height={1} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
                <polyline points={`${e.x + dx + 18},${y} ${e.x + dx + 38},${y + 22} ${e.x + dx + 70},${y - 24}`} fill="none" stroke="white"
                          strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - tk} />
              </svg>
            ) : null}
            <div style={{ position: "absolute", left: e.x + dx + 130, top: y, translate: "0 -50%", fontSize: e.size, whiteSpace: "nowrap",
                          color: rgb(mix(c.th.sub, c.th.ink, Math.max(0.35, tk))), ...fontCss("title") }}>{s}</div>
          </React.Fragment>
        );
      })}
    </>
  );
};

const StampEl: React.FC<P> = ({ e, a }) => {
  const [dx, dy, sc] = xf(e, a);
  return (
    <div style={{ position: "absolute", left: e.x + dx, top: e.y + dy, translate: "-50% -50%", rotate: `${-e.rot}deg`, scale: sc,
                  border: `9px solid ${rgb(e.col)}`, borderRadius: 18, padding: "14px 30px", whiteSpace: "nowrap",
                  background: e.fill ? rgb(e.fill) : "transparent", color: rgb(e.col), fontSize: e.size, lineHeight: 1.1,
                  boxShadow: e.fill ? "0 14px 40px rgba(0,0,0,0.25)" : undefined, ...fontCss("title") }}>{e.s}</div>
  );
};

const PropEl: React.FC<P> = ({ e, a, c }) => {
  const [dx, dy, sc] = xf(e, a);
  return <PropSvg name={e.name} args={e.args} x={e.x + dx} y={e.y + dy} scale={e.scale * sc} ctx={{ t: c.t - e.t, a, sceneT: c.t, themeBg: c.th.bg }}
                  style={{ filter: c.themeName === "dark" ? "drop-shadow(0 18px 30px rgba(0,0,0,0.5))" : "drop-shadow(0 12px 18px rgba(40,40,60,0.18))" }} />;
};

const MAP: Record<string, React.FC<P>> = { Text: TextEl, Num: NumEl, Card: CardEl, Tag: TagEl, Paper: PaperEl, Line: LineEl, Arrow: ArrowEl,
                                            Ring: RingEl, Bars: BarsEl, Check: CheckEl, Stamp: StampEl, Prop: PropEl };

// one element with its entrance, exit and focus treatment
export const Element: React.FC<{ e: El; c: Ctx; dk: number; spot: boolean }> = ({ e, c, dk, spot }) => {
  const C = MAP[e.type];
  if (!C) throw new Error(`no renderer for ${e.type}`);
  if (c.t < e.t) return null;
  if (e.until != null && c.t > e.until + 0.25) return null;
  const a = e.dur ? clamp((c.t - e.t) / e.dur) : 1;
  let vis = fadeOf(e, a);
  if (e.until != null && c.t > e.until) vis *= 1 - ease((c.t - e.until) / 0.25);
  const opacity = vis * (1 - 0.62 * dk);
  if (opacity <= 0.005) return null;
  return (
    <div style={{ position: "absolute", left: 0, top: 0, opacity, filter: dk > 0.01 ? `blur(${(dk * 7).toFixed(2)}px)` : undefined }}>
      <C e={e} a={a} c={c} spot={spot} />
    </div>
  );
};
