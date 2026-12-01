"""CFD 一分钟科普 — storyboard for templates/cfd_script.json.
Hidden variable: 保证金. One analogy: 撬棍. The ending returns to the hook's 1% vs 10%."""
from engine import *


def wavy(x0, y0, x1, y1, n=36, amp=16, ph=0.0):
    return [(x0 + (x1 - x0) * j / n, y0 + (y1 - y0) * j / n + amp * math.sin(j * 0.85 + ph) * (1 - j / n)) for j in range(n + 1)]


def build(P):
    P.title = "一分钟看懂 CFD"

    # 0 ── hook: 1% vs 10% (dark) ─────────────────────────────────
    s = P.scene("hook", theme="dark", title="")
    s.cam(0, 540, 700, 1.0)
    s.add(Num(290, 560, text="1%", size=300, grad="gold", id="p1"), t=s.k("百分之一"))
    s.add(Prop("goldbar", 290, 820, 0.8, id="p1", sfx=None), t=s.k("百分之一") + 0.1)
    s.add(Arrow((470, 560), (600, 560), col=YELLOW, id="up"), t=s.k("保证金", line=0) - 0.2)
    s.add(Num(800, 560, text="+10%", size=240, grad="mint", id="up", money=True), t=s.k("百分之十", line=0))
    s.add(Tag(800, 760, "保证金", size=48, id="up"), t=s.k("百分之十", line=0) + 0.2)
    s.cam(s.line(1) - 0.1, 540, 780, 1.0)
    s.focus(s.line(1), ["dn"])
    s.add(Num(800, 960, text="−10%", size=240, grad="red", id="dn"), t=s.k("亏掉"))
    s.cam(s.line(2) - 0.1, 540, 1620, 1.0)
    s.focus(s.line(2), ["ttl"])
    s.add(Text(540, 1520, "保证金", size=230, grad="lime", id="ttl", enter="slam", sfx="stamp"), t=s.k("保证金", line=2))
    s.add(Text(540, 1740, "一分钟看懂 CFD", size=84, col="ink", id="ttl", enter="up", sfx="whoosh"), t=s.k("CFD", line=2))
    s.kf("1-10", s.line(1) - 0.3).kf("minus", s.line(2) - 0.3).kf("title", s.end(-0.2))

    # 1 ── what: agree on the price difference (paper) ────────────
    s = P.scene("what", theme="paper", trans="whip")
    s.cam(0, 540, 700, 1.0)
    s.add(Text(540, 580, "CFD", size=330, role="num", grad="ink", id="cfd", enter="slam"), t=0.0)
    s.add(Tag(540, 800, "差价合约 Contract for Difference", size=44, id="cfd"), t=s.k("差价合约"))
    s.cam(s.line(1) - 0.1, 540, 1260, 1.0)
    s.add(Prop("goldbar", 270, 1180, 0.85, id="gold"), t=s.k("黄金本身"))
    s.add(Prop("cross", 270, 1180, 1.0, id="gold", sfx="marker", enter="none"), t=s.k("黄金本身") + 0.5)
    s.add(Text(270, 1360, "不买黄金", size=52, col=(105, 104, 112), id="gold"), t=s.k("黄金本身"))
    s.add(Prop("building", 820, 1200, 1.0, id="deal"), t=s.k("交易商"))
    s.add(Text(820, 1400, "交易商", size=52, id="deal"), t=s.k("交易商"))
    s.add(Arrow((440, 1150), (660, 1150), col=(27, 26, 32), id="deal"), t=s.k("约定") - 0.2)
    s.add(Arrow((660, 1240), (440, 1240), col=(27, 26, 32), id="deal", sfx=None), t=s.k("约定"))
    s.add(Text(550, 1060, "约定", size=76, mark=True, id="deal", enter="pop", sfx="marker"), t=s.k("约定"))
    s.focus(s.k("交易商"), ["deal"])
    s.cam(s.line(2) - 0.1, 540, 1960, 1.0)
    s.focus(s.line(2), None)
    s.add(Card((50, 1690, 1030, 2250), "", style="white", id="ch"), t=s.line(2))
    s.add(Line(wavy(130, 2150, 830, 1810, amp=26), col=BLUE, width=12, id="ch", dur=1.0), t=s.k("开仓"))
    s.add(Text(130, 2210, "开仓", size=40, col=(105, 104, 112), role="bold", anchor="lm", id="ch"), t=s.k("开仓"))
    s.add(Text(830, 1750, "平仓", size=40, col=(105, 104, 112), role="bold", id="ch"), t=s.k("平仓"))
    s.add(Arrow((930, 2150), (930, 1825), col=RED, width=12, id="gap"), t=s.k("价格差") - 0.3)
    s.add(Arrow((930, 1825), (930, 2150), col=RED, width=12, id="gap", sfx=None), t=s.k("价格差") - 0.3)
    s.add(Text(790, 2010, "价格差", size=88, col=RED, mark=True, id="gap", enter="pop"), t=s.k("价格差"))
    s.kf("cfd", s.line(1) - 0.3).kf("deal", s.line(2) - 0.3).kf("diff", s.end(-0.2))

    # 2 ── long or short; the wrong side loses the difference (dark) ─
    s = P.scene("direction", theme="dark", trans="whip")
    s.cam(0, 540, 710, 1.05)
    s.add(Card((40, 420, 1040, 1000), "买入做多", "看涨", tsize=110, bsize=50, tcol=GREEN, align="l", id="long"), t=0.05)
    s.add(Line(wavy(560, 900, 960, 520, n=20, amp=22), col=GREEN, width=16, id="long", dur=0.9), t=s.k("买入做多"))
    s.focus(s.k("买入做多"), ["long"])
    s.cam(s.k("卖出做空") - 0.35, 540, 1390, 1.05)
    s.add(Card((40, 1100, 1040, 1680), "卖出做空", "看跌", tsize=110, bsize=50, tcol=RED, align="l", id="short"), t=s.k("卖出做空") - 0.3)
    s.add(Line(wavy(560, 1200, 960, 1580, n=20, amp=22), col=RED, width=16, id="short", dur=0.9), t=s.k("卖出做空"))
    s.focus(s.k("卖出做空"), ["short"])
    s.cam(s.line(1) - 0.1, 540, 1050, 0.7)
    s.focus(s.k("方向错了"), ["warn"])
    s.add(Prop("person", 330, 1010, 1.5, face="worried", id="warn"), t=s.k("方向错了"))
    s.add(Stamp(700, 1090, "亏的也是差价", size=96, id="warn"), t=s.k("亏的也是差价"))
    s.kf("long", s.k("卖出做空") - 0.4).kf("short", s.line(1) - 0.3).kf("wrong", s.end(-0.2))

    # 3 ── leverage: only margin, a 10x position (dark) ───────────
    s = P.scene("lever", theme="dark")
    s.cam(0, 600, 860, 1.0)
    t_drop = s.k("一千美元") + 0.1
    s.add(Prop("seesaw", 720, 1060, 1.0, t_drop=t_drop, t_tilt=t_drop + 0.6, id="saw", enter="fade", sfx="whoosh"), t=0.05)
    s.sfx(t_drop + 0.4, "stamp")
    s.add(Text(560, 520, "只交一部分", size=110, grad="white", id="part", enter="slam", until=s.k("十倍杠杆") - 0.25), t=s.k("保证金", line=0))
    s.cam(s.line(1) - 0.1, 620, 900, 1.04)
    s.add(Tag(310, 1300, "保证金 $1,000", size=50, id="t1", col=(190, 214, 255)), t=s.k("一千美元"))
    s.add(Tag(860, 1300, "仓位 $10,000", size=50, id="t2"), t=s.k("一万美元"))
    s.add(Num(560, 520, text="×10", size=280, grad="red", id="x10"), t=s.k("十倍杠杆"))
    s.kf("margin", s.line(1) - 0.3).kf("x10", s.end(-0.2))

    # 4 ── the math, both directions (paper) ──────────────────────
    s = P.scene("math", theme="paper", trans="whip")
    s.cam(0, 540, 640, 1.0)
    s.add(Card((40, 150, 1040, 720), "", style="white", id="chart", sfx="whoosh"), t=0.05)
    s.add(Prop("axes", 0, 0, 1.0, x0=170, x1=980, ys=[300, 480, 660], labels=["2,020", "2,000", "1,980"], enter="fade", sfx=None, id="chart"), t=0.15)
    s.add(Tag(540, 910, "盈亏按 $10,000 整个仓位算", size=50, id="base", until=s.k("赚一百") - 0.25), t=s.k("一万美元"))
    s.add(Line(wavy(190, 480, 900, 300, amp=12), col=GREEN, width=12, rider=("goldbar", {"face": "happy"}), id="up", dur=1.6), t=s.k("黄金涨"))
    s.add(Num(300, 910, text="+$100", size=190, grad="mint", money=True, id="up"), t=s.k("赚一百"))
    s.add(Tag(790, 910, "保证金 +10%", size=54, id="up"), t=s.k("百分之十", line=1))
    s.focus(s.line(1), ["up", "chart"])
    s.add(Line(wavy(190, 480, 900, 660, amp=12, ph=2.0), col=RED, width=12, rider=("goldbar", {"face": "sad"}), id="dn", dur=1.6), t=s.k("跌百分之一"))
    s.add(Num(300, 910, text="−$100", size=190, grad="red", id="dn", enter="slam"), t=s.k("亏一百"))
    s.add(Tag(790, 910, "保证金 −10%", size=54, id="dn", col=(255, 196, 186)), t=s.k("少了"))
    for e in s.els:
        if e.id == "up" and isinstance(e, (Num, Tag)): e.until = s.k("亏一百") - 0.25
    s.focus(s.line(2), ["dn", "chart"])
    s.focus(s.subs[2]["end"] - 0.3, None)
    s.add(Stamp(580, 420, "两个方向都放大", size=80, rot=-7, fill=(255, 255, 255)), t=s.subs[2]["end"] - 0.3)
    s.kf("base", s.line(1) - 0.3).kf("up", s.line(2) - 0.3).kf("down", s.end(-0.2))

    # 5 ── costs on top (dark) ────────────────────────────────────
    s = P.scene("cost", theme="dark", trans="whip")
    s.cam(0, 540, 700, 1.0)
    s.add(Text(540, 480, "交易成本", size=150, grad="lime", id="hd", enter="slam", until=s.k("点差") - 0.1), t=0.0)
    s.add(Text(540, 630, "还没算进去", size=56, col="sub", role="bold", id="hd", until=s.k("点差") - 0.1), t=s.k("交易成本"))
    for j, (a_, b_, kw) in enumerate([("点差", "买价和卖价之间的差", "点差"), ("隔夜利息", "持仓过夜要收或付", "隔夜利息"), ("佣金", "部分产品会收", "佣金")]):
        y0 = 820 + j * 260
        s.add(Card((60, y0, 1020, y0 + 220), a_, b_, tsize=84, bsize=42, align="l", id=f"c{j}", enter="left"), t=s.k(kw))
    s.cam(s.k("点差") - 0.15, 540, 1190, 1.0)
    s.cam(s.line(1) - 0.1, 540, 1800, 1.0)
    s.focus(s.line(1), ["c1", "bars"])
    s.add(Bars(150, 2200, [(f"{d}天", 50 + d * 46, RED) for d in (1, 2, 3, 4, 5)], bw=110, gap=60, size=36, id="bars"), t=s.k("拿得越久"))
    for j in range(5):
        s.add(Prop("moon", 205 + j * 170, 2200 - (50 + (j + 1) * 46) - 70, 0.8, sfx="tick", id="bars"), t=s.k("拿得越久") + 0.22 * j + 0.4)
    s.kf("cards", s.line(1) - 0.3).kf("swap", s.end(-0.2))

    # 6 ── four lines to hold (paper) ─────────────────────────────
    s = P.scene("rules", theme="paper", trans="whip")
    s.cam(0, 540, 780, 1.0)
    s.add(Num(1010, 820, text="4", size=900, grad="gold", id="four", enter="slam", sfx="stamp"), t=s.k("四条线"))
    s.add(Card((60, 360, 900, 1240), "", style="white", id="note", sfx="whoosh"), t=0.05)
    s.add(Check(140, 500, ["设止损", "控仓位", "别满仓", "只用输得起的钱"],
                [s.k("设止损"), s.k("控仓位"), s.k("别满仓"), s.k("输得起")], size=74, gap=210, id="note"), t=0.15)
    for kw in ("设止损", "控仓位", "别满仓", "输得起"): s.sfx(s.k(kw), "tick")
    s.kf("list", s.end(-0.2))

    # 7 ── back to the hook + risk warning (dark) ─────────────────
    s = P.scene("outro", theme="dark", trans="whip")
    s.cam(0, 540, 700, 1.0)
    s.add(Num(290, 540, text="1%", size=260, grad="gold", id="q"), t=0.05)
    s.add(Arrow((460, 540), (600, 540), col=YELLOW, id="q"), t=s.k("百分之十") - 0.3)
    s.add(Num(810, 540, text="10%", size=260, grad="lime", id="q"), t=s.k("百分之十"))
    s.add(Text(540, 800, "撬动的是整个仓位", size=78, col="ink", mark=True, id="a", enter="pop", sfx="marker"), t=s.k("整个仓位"))
    s.cam(s.line(2) - 0.1, 540, 1320, 1.0)
    s.focus(s.line(2), ["w"])
    s.add(Prop("warning", 540, 1130, 0.85, id="w", enter="slam", sfx="stamp"), t=s.line(2))
    s.add(Text(540, 1420, "亏损会被迅速放大", size=70, role="heavy", col=RED, id="w"), t=s.k("亏损"))
    s.add(Text(540, 1540, "本视频仅供教育参考，不构成投资建议", size=36, role="body", col="sub", id="w"), t=s.line(2) + 0.3)   # on screen ≥ 2 s
    s.kf("answer", s.line(2) - 0.3).kf("end", s.end(-0.5))
