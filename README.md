# AI Explainer Video Kit · AI 讲解视频 skill 包

[![CI](https://github.com/Weilai-Zhang/ai-explainer-video-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/Weilai-Zhang/ai-explainer-video-kit/actions/workflows/ci.yml)

**给一个主题，让 AI agent 从文案、配音、分镜一路做到成片。** 这是一组可以装进 [Claude Code](https://claude.com/claude-code) / Codex 等 agent 的 skill，覆盖竖屏财经短视频、横屏长科普、拼贴风短讲解、3D 字幕和手写片头。画面全部由代码渲染（Remotion / HyperFrames / p5.js），配音用 TTS 合成，不依赖视频生成模型。

> 这些 skill 做的是「从零生成讲解动画」，不是剪辑你已有的实拍素材（`camera-3d-captions` 例外：它给已有的真人口播加 3D 字幕）。

[English summary](#english)

## 包含的 skill

| Skill | 做什么 | 引擎 | 来源 · 许可 |
|---|---|---|---|
| [`explainer-video-router`](skills/explainer-video-router/) | 总入口：按画幅、时长、题材、是否商用选对 skill，给出 0→1 通用流程 | — | 本仓库 · MIT |
| [`finance-shorts-explainer`](skills/finance-shorts-explainer/) | 9:16 竖屏财经科普（CFD、外汇、杠杆、点差…）：隐藏变量式文案 + 自动检查、edge-tts 配音、逐字高亮字幕、关键词计时分镜、按地区切换的合规 profile（通用 / ASIC / FCA / 非金融）、响度标准化 | Python + Remotion（可退回纯 Python） | 本仓库 · MIT |
| [`anything2explainer`](skills/anything2explainer/) | 16:9 横屏 2–8 分钟任意主题科普，黑底 MG 风格，多 agent 并行构建 + 量化质检，中英文 | Remotion | [Vincentwei1021/anything2explainer](https://github.com/Vincentwei1021/anything2explainer) · **PolyForm Noncommercial** |
| [`vox-explainer`](skills/vox-explainer/) | 60–90 秒拼贴风「藏在眼皮底下」的事物史，带转场接缝检查 | HyperFrames | [heygen-com/hyperframes-community-skills](https://github.com/heygen-com/hyperframes-community-skills) · Apache-2.0 |
| [`camera-3d-captions`](skills/camera-3d-captions/) | 真人口播 + 3D 空间字幕（文字绕人、藏到人身后、运镜） | HyperFrames | 同上 · Apache-2.0 |
| [`p5-paint-animation`](skills/p5-paint-animation/) | 手写字动画、照片转绘画、短视频逐帧重绘 | p5.js + Node | 同上 · Apache-2.0 |

## ⚠️ 许可证，先读这个

- **`anything2explainer` 只能非商业使用。** 用它做公司、客户或任何带商业目的的视频，需要先取得原作者 Vincent Wei 的授权。它在本包里原样收录，许可证见 [`skills/anything2explainer/LICENSE`](skills/anything2explainer/LICENSE)。
- HyperFrames 的三个 skill 是 Apache-2.0，可以商用；`vox-explainer` 是「Vox 风格」设计词汇，不得使用 Vox 的标识或暗示合作。
- `finance-shorts-explainer` 与 `explainer-video-router` 是 MIT。
- 渲染引擎 Remotion 对个人和 3 人以内公司免费，更大的公司需购买授权（[remotion.dev/license](https://www.remotion.dev/license)）。
- 完整清单见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。

## 安装

### 方式一：`npx skills`（推荐，按需选装）

```bash
# 列出全部 skill
npx skills add Weilai-Zhang/ai-explainer-video-kit --list
# 全部安装
npx skills add Weilai-Zhang/ai-explainer-video-kit --all
# 只装一个
npx skills add Weilai-Zhang/ai-explainer-video-kit --skill finance-shorts-explainer
```

### 方式二：clone + 安装脚本

```bash
git clone https://github.com/Weilai-Zhang/ai-explainer-video-kit.git
cd ai-explainer-video-kit
./install.sh            # 软链接到 ~/.claude/skills
./install.sh --codex    # 或装到 ~/.codex/skills；--all 两个都装；--copy 改为复制
```

装好后重启 agent，直接说「帮我做一条讲解 CFD 杠杆的竖屏短视频」或「Make an explainer video about vector databases」即可触发。

### 依赖

| 用到哪个 skill | 需要 |
|---|---|
| 全部 | ffmpeg |
| `finance-shorts-explainer` | Python 3（numpy、Pillow、soundfile、edge-tts、sherpa-onnx）；Remotion 后端另需 Node ≥ 20 与 Chrome（没有时用 `--backend pil` 纯 Python 渲染） |
| `anything2explainer` | Node ≥ 18、Python 3（edge-tts、numpy、pillow、scipy）；英文配音另需 kokoro + espeak-ng。详见其 README |
| `vox-explainer` / `camera-3d-captions` / `p5-paint-animation` | Node 22+；首次运行由 `npx` 下载 HyperFrames CLI 或 Chromium（约 500 MB） |

## 怎么选

| 你想做 | 用 |
|---|---|
| 抖音 / 小红书 / 视频号的一分钟金融概念讲解 | `finance-shorts-explainer` |
| B 站 / YouTube 的几分钟深度科普（非商业） | `anything2explainer` |
| 一分钟「为什么 X 到处都是」的拼贴风短片 | `vox-explainer` |
| 给真人口播加炫的 3D 字幕 | `camera-3d-captions` |
| 手写片头、把照片画成油画 | `p5-paint-animation` |

不确定就让 agent 先读 `explainer-video-router`。

## 从 0 到 1 的流程（所有 skill 共通）

选题与 brief → 调研与事实表 → 文案（给你确认）→ TTS 配音与逐字时间轴 → 分镜 → 前 10–30 秒样片（给你确认）→ 全片渲染 → 抽帧 + 试听质检 → 交付（附配音来源、事实出处、已知问题）。

## 使用边界

- 金融内容：盈亏两个方向都要算、片尾留风险提示、不承诺收益、不喊单。`finance-shorts-explainer` 用 `brief.compliance` 选合规 profile（`generic` / `asic` / `fca` / `general`），规则是根据公开指引整理的检查项，不是法律意见。
- 不冒用真实创作者的名字、台标、肖像、声音或口头禅。
- 合成配音的成片发布时，请用平台自带的 AI 生成内容声明。

## 开发与测试

每次推送和 PR 都会跑 [CI](.github/workflows/ci.yml)：检查每个 `SKILL.md` 的 frontmatter 和文中引用的文件路径；跑合规 profile 的单元测试；用假时间轴（`tests/fake_timing.py`，不调用 TTS）对 CFD 示例跑 `engine.py check` 和 PIL 预览，预览拼图作为构建产物上传；对 Remotion 模板做 TypeScript 类型检查。本地运行：

```bash
python3 tests/check_skills.py
python3 -m unittest discover -s tests -v
```

## 致谢

感谢 [Vincent Wei](https://github.com/Vincentwei1021) 的 anything2explainer，以及 [HeyGen HyperFrames](https://github.com/heygen-com/hyperframes) 社区的 skill 作者们。`finance-shorts-explainer` 借鉴的其他开源项目列在它的 [`NOTICE.md`](skills/finance-shorts-explainer/NOTICE.md)。

---

## English

**AI Explainer Video Kit** bundles agent skills that take a topic from script to finished explainer video: script method and lint, TTS narration with word-level timing, keyword-timed storyboards, code-rendered motion graphics (Remotion, HyperFrames, p5.js), and QC gates. Skills: `explainer-video-router` (start here), `finance-shorts-explainer` (9:16 finance shorts, MIT), `anything2explainer` (16:9 2–8 min explainers, **PolyForm Noncommercial — commercial use needs the author's permission**), and `vox-explainer`, `camera-3d-captions`, `p5-paint-animation` from HyperFrames community skills (Apache-2.0). These skills generate animated explainers; they do not edit existing footage.

Install: `npx skills add Weilai-Zhang/ai-explainer-video-kit --all`, or clone and run `./install.sh`. See `THIRD_PARTY_NOTICES.md` for licenses.
