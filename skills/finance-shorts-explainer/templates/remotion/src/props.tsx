// Vector prop library. Same names and arguments as PROPS in scripts/engine.py.
// Each prop draws around (0, 0) in its own units; the caller positions and scales it.
import React from "react";
import { BLUE, GOLD, RED, YELLOW, back, clamp, ease, fontCss, rgb } from "./lib";

export type PropCtx = { t: number; a: number; sceneT: number; themeBg: readonly number[] };
type PropFn = (args: any, c: PropCtx) => React.ReactNode;

const ink = "rgb(40,30,20)";

const coins: PropFn = ({ n = 3, col = GOLD }, c) => {
  const k = n > 3 ? Math.min(n, Math.max(1, Math.floor(n * clamp(c.t / 0.8 + 0.05)))) : n;
  const dark = col.map((v: number) => Math.round(v * 0.75)), edge = col.map((v: number) => Math.round(v * 0.6));
  return (
    <>
      {Array.from({ length: k }).map((_, j) => (
        <g key={j} transform={`translate(0 ${-j * 24})`}>
          <ellipse cx={0} cy={0} rx={80} ry={24} fill={rgb(dark)} />
          <ellipse cx={0} cy={-6} rx={80} ry={24} fill={rgb(col)} stroke={rgb(edge)} strokeWidth={3} />
        </g>
      ))}
    </>
  );
};

const goldbar: PropFn = ({ face = null }) => (
  <>
    <polygon points="-150,70 150,70 108,-70 -108,-70" fill={rgb(GOLD)} />
    <polygon points="-108,-70 108,-70 90,-44 -90,-44" fill="rgb(255,222,130)" />
    <polygon points="150,70 108,-70 90,-44 124,70" fill="rgb(205,140,30)" />
    {face ? (
      <>
        <circle cx={-44} cy={7} r={9} fill={ink} />
        <circle cx={44} cy={7} r={9} fill={ink} />
        {face === "happy" ? <path d="M -24 22 Q 0 46 24 22" stroke={ink} strokeWidth={6} fill="none" strokeLinecap="round" />
          : <path d="M -22 50 Q 0 30 22 50" stroke={ink} strokeWidth={6} fill="none" strokeLinecap="round" />}
      </>
    ) : (
      <text x={0} y={14} textAnchor="middle" dominantBaseline="middle" fontSize={64} fill="rgb(120,80,10)" style={fontCss("heavy")}>Au</text>
    )}
  </>
);

const warning: PropFn = () => (
  <>
    <polygon points="0,-170 -195,150 195,150" fill={rgb(YELLOW)} stroke="rgb(27,26,32)" strokeWidth={10} strokeLinejoin="round" />
    <text x={0} y={52} textAnchor="middle" dominantBaseline="middle" fontSize={200} fill="rgb(27,26,32)" style={fontCss("heavy")}>!</text>
  </>
);

const moon: PropFn = (_a, c) => {
  const id = `m${Math.round(c.t * 1000)}`;
  return (
    <>
      <defs><mask id={id}><rect x={-60} y={-60} width={120} height={120} fill="white" /><circle cx={22} cy={-17} r={34} fill="black" /></mask></defs>
      <circle cx={0} cy={0} r={40} fill={rgb(YELLOW)} mask={`url(#${id})`} />
    </>
  );
};

const building: PropFn = ({ col = [150, 170, 220] }) => {
  const win = col.map((v: number) => Math.round(v + (255 - v) * 0.6));
  return (
    <>
      <polygon points="-140,-90 0,-180 140,-90" fill="rgb(200,205,220)" />
      <rect x={-120} y={-90} width={240} height={220} fill={rgb(col)} />
      {[-60, 0, 60].map((x) => <rect key={x} x={x - 16} y={-50} width={32} height={150} fill={rgb(win)} />)}
    </>
  );
};

const person: PropFn = ({ col = [255, 214, 120], face = "happy" }) => {
  const body = col.map((v: number) => Math.round(v * 0.85));
  return (
    <>
      <rect x={-90} y={40} width={180} height={160} rx={70} fill={rgb(body)} />
      <circle cx={0} cy={-40} r={80} fill={rgb(col)} />
      <circle cx={-30} cy={-46} r={9} fill={ink} /><circle cx={30} cy={-46} r={9} fill={ink} />
      {face === "happy" && <path d="M -26 -20 Q 0 4 26 -20" stroke={ink} strokeWidth={6} fill="none" strokeLinecap="round" />}
      {face === "worried" && (
        <>
          <path d="M -22 8 Q 0 -10 22 8" stroke={ink} strokeWidth={6} fill="none" strokeLinecap="round" />
          <path d="M 83 -112 Q 70 -90 83 -78 Q 96 -90 83 -112 Z" fill={rgb(BLUE)} />
        </>
      )}
      {face === "wow" && <circle cx={0} cy={-14} r={14} fill={ink} />}
    </>
  );
};

const cross: PropFn = (_a, c) => {
  const k = ease(c.t / 0.35), k2 = clamp((k - 0.5) * 2);
  return (
    <g stroke={rgb(RED)} strokeWidth={14} strokeLinecap="round">
      <line x1={-120} y1={-90} x2={-120 + 240 * k} y2={-90 + 180 * k} />
      {k > 0.5 && <line x1={120} y1={-90} x2={120 - 240 * k2} y2={-90 + 180 * k2} />}
    </g>
  );
};

const seesaw: PropFn = ({ t_drop, t_tilt, small = "$1,000", big = "$10,000" }, c) => {
  const tt = c.sceneT;
  const dk = ease((tt - t_drop) / 0.45), tk = tt > t_tilt ? back(ease((tt - t_tilt) / 0.8)) : 0;
  const ang = 11 - 22 * tk; // degrees; SVG rotate is clockwise: +11 = heavy box side down, -11 = weight side down
  return (
    <>
      <polygon points="0,6 -95,170 95,170" fill="rgb(120,118,130)" />
      <line x1={-900} y1={172} x2={600} y2={172} stroke="rgb(90,88,100)" strokeWidth={6} />
      <g transform={`rotate(${ang})`}>
        <rect x={-720} y={-34} width={1050} height={34} rx={6} fill="rgb(196,150,100)" />
        <rect x={110} y={-284} width={210} height={250} rx={8} fill={rgb(GOLD)} />
        <text x={215} y={-159} textAnchor="middle" dominantBaseline="middle" fontSize={62} fill="rgb(60,40,10)" style={fontCss("num")}>{big}</text>
        {tt > t_drop - 0.6 && (
          <g transform={`translate(-620 ${-34 - 95 - (1 - dk) * 600})`}>
            <circle r={95} fill={rgb(BLUE)} />
            <text textAnchor="middle" dominantBaseline="middle" fontSize={52} fill="white" style={fontCss("num")}>{small}</text>
          </g>
        )}
      </g>
    </>
  );
};

// grid lines in WORLD coordinates (place the prop at 0, 0, scale 1)
const axes: PropFn = ({ x0, x1, ys, labels }) => (
  <>
    {ys.map((y: number, i: number) => (
      <g key={i}>
        <line x1={x0} y1={y} x2={x1} y2={y} stroke="rgb(210,210,214)" strokeWidth={3} />
        <text x={x0 - 18} y={y} textAnchor="end" dominantBaseline="middle" fontSize={36} fill="rgb(120,120,128)" style={fontCss("din")}>{labels[i]}</text>
      </g>
    ))}
  </>
);

export const PROPS: Record<string, PropFn> = { coins, goldbar, warning, moon, building, person, cross, seesaw, axes };

export const PropSvg: React.FC<{ name: string; args: any; x: number; y: number; scale: number; ctx: PropCtx; style?: React.CSSProperties }> =
  ({ name, args, x, y, scale, ctx, style }) => {
    const fn = PROPS[name];
    if (!fn) throw new Error(`unknown prop ${name}`);
    return (
      <svg width={1} height={1} style={{ position: "absolute", left: 0, top: 0, overflow: "visible", ...style }}>
        <g transform={`translate(${x} ${y}) scale(${scale})`}>{fn(args, ctx)}</g>
      </svg>
    );
  };
