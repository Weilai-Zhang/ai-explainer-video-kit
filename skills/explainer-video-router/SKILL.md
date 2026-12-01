---
name: explainer-video-router
description: "AI 讲解视频总入口：从一个主题或一篇文章做出带配音、字幕、动画的讲解视频时先读这里，按画幅、时长、题材和授权条件选对本包里的 skill（竖屏财经短视频、横屏长科普、拼贴风短讲解、3D 字幕、手写片头），并说明 0→1 的完整流程。触发词：做讲解视频、科普视频、explainer video、短视频脚本到成片、AI 视频制作。"
---

# AI 讲解视频总入口（explainer-video-router）

本包里的 skill 都是「从主题生成讲解动画」：文字、数字、图形全部由代码渲染，配音由 TTS 合成。它们**不剪辑**现成的实拍素材（`camera-3d-captions` 例外：它给已有的真人口播加 3D 字幕）。

## 1. 先选 skill（问清这三件事再动手）

先问用户：**画幅**（竖屏 9:16 / 横屏 16:9）、**时长**、**用途是否商用**。然后按下表选：

| 需求 | 用这个 skill | 引擎 | 时长 / 画幅 | 商用 |
|---|---|---|---|---|
| 金融概念（CFD、外汇、杠杆、点差…）竖屏短视频，抖音 / 小红书 / 视频号 | `finance-shorts-explainer` | Python + Remotion | 45–75 秒 · 1080×1920 | 可（Remotion 对 3 人以上公司收费） |
| 任意主题的深度科普，黑底 MG 风格，可中可英 | `anything2explainer` | Remotion，多 agent 并行 | 2–8 分钟 · 1280×720 | **仅非商业**；商用须先获作者授权 |
| 「天天见却没注意过」的事物史，拼贴风 | `vox-explainer` | HyperFrames（HTML + GSAP） | 60–90 秒 | 可（Apache-2.0）；不得用 Vox 标识 |
| 已有真人口播视频，想加环绕人物的 3D 字幕 | `camera-3d-captions` | HyperFrames | 依素材 | 可（Apache-2.0） |
| 手写字片头、照片转油画、短视频重绘 | `p5-paint-animation` | p5.js + Node | 片段 | 可（Apache-2.0） |

拿不准时：竖屏 + 一分钟左右 → `finance-shorts-explainer`（不是金融题材时把 `brief.compliance` 设为 `general`，关闭金融合规检查，其余流程照用）；横屏 + 几分钟 → `anything2explainer`。

选定后，**读那个 skill 的 SKILL.md 并照它的流程走**；本文件只负责分流和补充跨 skill 的经验。

## 2. 从 0 到 1 的通用流程

每个 skill 的细节不同，但都按这个顺序，前一步不过关不进下一步：

1. **选题与 brief**：一个具体的问题（"为什么明明 Y，却 X？"），一个贯穿全片的变量或例子，一个类比。
2. **调研与事实表**：画面和配音里每个数字、年份、人名都要有来源，或明确标「示例」。
3. **文案**：先写旁白再做画面；口语短句；结尾回到开头的问题。给用户确认后再配音（改一个字就要重新对时间轴）。
4. **配音与时间轴**：TTS 合成，按词或字对齐出时间；字幕与画面入场都用实测时间。
5. **分镜**：一句话对应一个画面动作；每个镜头一个主角；写清入场时刻、镜头运动、收尾停留。
6. **样片**：先渲前 10–30 秒给用户看风格、字号、语速，再做全片。
7. **渲染与质检**：抽帧逐张看（安全区、主体大小、字幕是否压图、数字是否与文案一致），再完整试听一遍。
8. **交付**：成片 + 配音来源 + 事实出处 + 已知问题；发布时用平台的 AI 内容声明。

## 3. 跨 skill 可以互相借的东西

- 做 `finance-shorts-explainer` 时，可以参考 `anything2explainer/reference/narration-guidance.zh.md`（口播 13 条原则 + 起飞前检查表）和 `anything2explainer/reference/composition-and-light.md`、`anything2explainer/examples/contrast/`（主角尺寸、光跟主角、正反例）。**只借思路、自己重写**，不要把 anything2explainer 的代码或原文复制进其他 skill，因为它是非商业许可。
- `vox-explainer/references/motion-continuity.md` 和 `velocity-matched-transitions.md` 讲转场速度匹配，思路对 Remotion 也适用。
- `p5-paint-animation` 的手写字可以做任何片子的片头，导出 mp4 后当素材叠进去。

## 4. 必须遵守

- 金融产品内容：盈亏两个方向都要算、片尾有风险提示、不承诺收益（详见 `finance-shorts-explainer/references/script-and-compliance.md`）。这不是法律意见，以所在地监管和公司合规为准。
- 不用真实创作者的名字、台标、肖像、声音或口头禅；不说成某位创作者的作品。
- 使用 TTS 或识别 API 前，告诉用户服务商、会发送什么数据、是否要密钥和费用。
- `anything2explainer` 用于商业用途前，提醒用户需先取得作者授权（见其 LICENSE）。
