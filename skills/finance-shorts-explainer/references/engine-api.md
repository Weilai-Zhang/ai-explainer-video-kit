# 引擎 API（scripts/engine.py）

画布 1080×1920、30fps。坐标是"世界坐标"，镜头决定显示哪一块。
`s.cam(t, x, y, s)` 把世界点 (x, y) 放到屏幕 (540, 735)，也就是安全内容区的中心。
所以缩放 1.0 时，可见内容区是世界 y ∈ [y − 485, y + 485]，x ∈ [x − 540, x + 540]。

## 文件流

```
script.json ──tts.py──▶ audio/<i>.wav + timing.json
storyboard.py + timing.json ──engine.py check──▶ 时长、关键词、音效检查
                            ──engine.py export──▶ remotion/public/story.json + mix.wav（给 Remotion Studio 预览）
                            ──engine.py preview --guides──▶ stills/sheet.jpg（审片）
                            ──engine.py render [--music m.mp3]──▶ final.mp4
```

## 两个渲染后端

| 后端 | 什么时候用 | 说明 |
|---|---|---|
| `remotion`（默认，工程里有 `remotion/` 时自动选） | 正式出片 | 压暗元素同时虚化、卡片 3D 翻入、场景轻微 3D 摇摆、甩镜动态模糊、数字柔光。70 秒约 7 分钟（2 核） |
| `pil`（`--backend pil`） | 没有 Node/Chrome，或要秒出草稿 | 纯 Python，70 秒约 35 秒；效果简化（压暗不虚化，无 3D） |

两个后端读同一份 storyboard。Remotion 工程用 `scripts/setup_remotion.sh <工程目录>` 建立（复制 `templates/remotion`、下载 OFL 字体、npm install）。
Remotion 优先用系统 Chrome（`/usr/bin/google-chrome` 或 macOS 的 Google Chrome），找不到时由 Remotion 自己下载 headless shell；也可用环境变量 `REMOTION_BROWSER` 指定。
在 Studio 里看：`python3 fse/scripts/engine.py storyboard.py export` 后进 `remotion/` 跑 `npx remotion studio`。
Remotion 许可：个人和 3 人以内公司免费（含商用），更大的公司需购买授权。

## Project 和 Scene

```python
from engine import *
def build(P):
    P.title = "一分钟看懂 CFD"     # 顶部常驻标题；某场景 title="" 关掉
    P.brand = None                 # 左上角品牌字，默认空
    P.ai_label = "AI 合成配音"      # 右上角标注，保留
    s = P.scene("hook", theme="dark", trans="cut", title=None)   # 顺序与 script.json 一致
```

| 方法 | 作用 |
|---|---|
| `s.k(word, off=0, n=0, line=None)` | 关键词在旁白里的时刻：优先用 `timing.json` 里实测的逐字时间（`ct`），没有时按字数比例估算。词出现在多句里会警告，用 `line=` 指定 |
| `s.line(i, off)` / `s.end(off)` | 第 i 句开始 / 场景结束 |
| `s.add(el, t=...)` | 加元素，返回元素 |
| `s.cam(t, x, y, s=1.0, dur=0.7)` | 镜头关键帧（第一个是初始位置） |
| `s.focus(t, [ids])` / `s.focus(t, None)` | 只亮这些 id，其余压暗；`None` 全亮。id 为 `"keep"` 的元素永不压暗 |
| `s.kf(label, t)` | 登记审片帧 |
| `s.cap(line, "top")` | 这一句的字幕移到画面上方（图形占满下半部分时） |
| `s.sfx(t, name)` | 额外音效：whoosh swish whip pop kaching marker stamp tick |

## 元素（通用参数）

所有元素：`t`（入场时刻）、`id`、`enter`（`up` `down` `left` `right` `slam` `pop` `fade` `draw` `none`）、`dur`（入场时长）、`until`（退场时刻）、`sfx`（`"auto"`、名字或 `None`）、`fixed=True`（用屏幕坐标、不跟镜头）。

| 元素 | 参数 |
|---|---|
| `Text(x, y, s, size, col, role, anchor, stroke, mark, grad)` | `role`: title heavy bold body num din en；`mark=True` 荧光笔；`grad="lime"` 渐变 |
| `Num(x, y, value=, text=, fmt, size, grad, count, start, money)` | `value` 滚动计数，`money=True` 用 kaching 音效 |
| `Card(box, title, body, style, tsize, bsize, tcol, align, icon)` | `style`: navy white cream；被 focus 时变奶油聚光 |
| `Tag(x, y, s, size, col)` | 柠檬标签，一帧最多 2 个 |
| `Paper(box, lines, size, head, marks=[(line, t, c0, c1)])` | 白纸原文页，荧光笔按字符区间 |
| `Line(pts, col, width, dot, rider)` | 描线；`rider(f, x, y, vis)` 画在线头 |
| `Arrow(p0, p1, col, width, headlen)` | 描线箭头 |
| `Ring(x, y, rx, ry, col)` | 手绘圈注 |
| `Bars(x0, base, [(label, value_px, col)], bw, gap, fmt)` | 逐根长出 |
| `Check(x, y, items, times, size, gap)` | 清单逐条打勾 |
| `Stamp(x, y, s, size, col, rot, fill)` | 斜盖章 |
| `Prop(name, x, y, scale, **args)` | 道具库里的具名道具，例：`Prop("goldbar", 290, 1930, 0.9, face="happy")` |

`Line(rider=("goldbar", {"face": "happy", "scale": 0.42, "lift": 52}))`：道具骑在线头上。

道具库（两个后端同名同参，Python 在 `engine.py` 的 `PROPS`，Remotion 在 `src/props.tsx`）：

| 名字 | 参数 | 画什么 |
|---|---|---|
| `coins` | `n=3`, `col` | 一摞金币，n>3 时逐个堆高 |
| `goldbar` | `face=None/"happy"/"sad"` | 金条，可带表情 |
| `warning` | — | 黄色警示三角 |
| `moon` | — | 月牙（过夜） |
| `building` | `col` | 机构/交易商 |
| `person` | `col`, `face="happy"/"worried"/"wow"` | 圆头小人 |
| `cross` | — | 红色划叉动画 |
| `seesaw` | `t_drop`, `t_tilt`, `small`, `big` | 杠杆跷跷板：小砝码落下，压起大箱子（时间为场景秒） |
| `axes` | `x0`, `x1`, `ys`, `labels` | 图表横向网格线（世界坐标，Prop 放在 0,0） |

新增道具：两边各加一份同名实现（Python 函数进 `PROPS`；TSX 函数进 `src/props.tsx` 的 `PROPS`），参数名保持一致。
只在 PIL 后端用时，`Prop` 也可以直接传 Python 函数 `fn(f, x, y, s, vis, t, a)`。

## 质检（check / render）

`engine.py storyboard.py check` 依次检查，错误会让 `render` 拒绝执行（`--force` 跳过）：

| 检查 | 级别 |
|---|---|
| `lint_script.py` 的全部结果（brief、隐藏变量、合规词、盈亏两个方向、数字来源……） | 按 lint |
| timing.json 和 script.json 文字不一致（改了文案没重配） | 错误 |
| 元素在场景结束后才入场 | 错误 |
| 场景配音清晰度 < 0.75 | 提醒 |
| 平均每句 < 1.8 秒 | 提醒 |
| 某段字幕停留 < 0.45 秒 | 提醒 |
| 审片帧同屏 Tag > 2 | 提醒 |
| whip 场景开头 0.15 秒内没有元素 | 提醒 |

`render` 完成后写 `qc.json`：时长、尺寸、响度、真峰值、各场景清晰度、错误、提醒、`human_listen: pending`。

## 常见坑

- 关键词在多句出现：`s.k("差价")` 会命中"差价合约"。看 `check` 的警告，加 `line=`。
- 镜头移走后，上方旧元素会滑到顶部标题下面；引擎有顶部渐隐带，但大标题最好加 `until=`。
- 两个元素同一位置交替出现（+$100 / −$100）：给前一个设 `until=` 为后一个入场前 0.25 秒。
- `Bars` 的 value 是世界像素高度，不是数据值；自己换算。
- `whip` 转场的头 0.3 秒画面在甩动：场景里至少放一个 `t=0` 入场的元素，否则会甩出一块空白底。
- 静帧没问题不代表视频没问题：整片后从成片抽 4–5 帧再看一遍；字幕刚出现的 0.12 秒在淡入，抽帧避开。
- 深色场景上的 `Text(mark=True)` 自动改成整行高亮 + 深色字；不要在深色场景给白字加半高荧光笔。
