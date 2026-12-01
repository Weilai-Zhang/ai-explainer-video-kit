---
name: "finance-shorts-explainer"
description: "竖屏 9:16 财经科普短视频（纯配音、无真人出镜）：隐藏变量式文案方法与检查、中文神经语音配音（edge-tts，带离线备选）、逐字高亮字幕、关键词计时分镜、Remotion 渲染、质检关卡。用于做 CFD、外汇、杠杆、点差等金融概念的抖音、小红书、视频号讲解视频。"
---

# 竖屏财经科普短视频

把一段讲解文案做成 1080×1920 的竖屏短视频：合成中文配音，按台词关键词出画面，深色和白纸场景交替，镜头跟着讲到的那一项走，其余元素压暗虚化，配字幕和音效，响度 -16 LUFS。没有真人出镜，全部是图形讲解。默认用 Remotion 渲染；没有 Node/Chrome 时可退回纯 Python 渲染。

画面规则改编自 howoneai/xiaolin-explainer-packaging，文案方法改编自 NBrangerF/xiao-lin-shuo-skill 和 iart-ai/explainer-video-skills，质检关卡借鉴 wzwailr/creating-explainer-videos-skill（均为 MIT）；逐字高亮字幕和"文字永远由代码生成"的分层原则参考了 ht-chalkboard-video、stem-explainer-video 的思路（未复制代码）。这些都是非官方的风格研究：不用真实创作者的名字、台标、肖像、声音或口头禅。

## 文件在哪

脚本、Remotion 模板和参考文档都在本 skill 目录里（下文记作 `<skill>`）：

- `scripts/engine.py`：分镜编译、关键词计时、审片、音效合成与混音；渲染后端 `remotion`（默认）或 `pil`
- `scripts/tts.py`：配音。默认用 edge-tts（微软神经语音，在线、免费、无需密钥，按每句的 `tone` 调语速语调）；服务不可用时退回离线引擎（sherpa-onnx + MeloTTS 中英模型，`--engine melo`）。合成后用 SenseVoice 语音识别对齐出每句、每个字的时间。离线模型首次运行从 GitHub 下载，共约 390 MB
- `scripts/lint_script.py`：文案检查（brief、隐藏变量是否贯穿、结尾是否回应开头、句长、朗读写法、合规禁用词、盈亏两个方向、数字来源）
- `scripts/setup_remotion.sh`：在工程里建立 `remotion/`（复制模板、下载 OFL 字体、npm install）
- `templates/remotion/`：Remotion 渲染工程（`package.json` `remotion.config.ts` `tsconfig.json` `.gitignore` `src/index.ts` `src/Root.tsx` `src/Scene.tsx` `src/elements.tsx` `src/props.tsx` `src/lib.ts`）
- `references/style-vertical.md`：风格规则、色板、字体、转场、声音电平、字幕、节奏。规划场景前必须读。
- `references/script-method.md`：文案方法（核心问题、隐藏变量、机制链、60 秒结构、财经机制模板、百分制评分表）。写文案前必须读。
- `references/script-and-compliance.md`：say/sub 规则、金融产品合规底线、数字来源表。写文案前必须读。
- `references/engine-api.md`：分镜 API、元素和道具库、两个后端、质检项、常见坑。写分镜时读。
- `templates/cfd_script.json` + `templates/cfd_storyboard.py`：完整示例（CFD 一分钟科普，8 个场景，含 brief）。
- `NOTICE.md`：来源和许可。

开工时把整个 skill 目录复制（或软链接）到工作目录的 `fse/` 下，下面的命令都按 `fse/...` 写：`cp -R <skill> ./fse`（或 `ln -s <skill> ./fse`）。字体不随包附带，`setup_remotion.sh` 和 `engine.py` 会从 github.com/google/fonts 自动下载（OFL 许可）。

## 环境

- Python 3：numpy、Pillow、soundfile、edge-tts、sherpa-onnx（缺包：`pip install numpy pillow soundfile edge-tts sherpa-onnx`，系统 Python 受保护时加 `--break-system-packages` 或用 venv）；ffmpeg。
- Remotion 后端：Node ≥ 20、npm、Chrome（系统 Chrome 优先；没有时 Remotion 自己下载）。
- Remotion 许可：个人和 3 人以内公司免费（含商用）。

## 工作流

### 0. 先确认（一条消息问完）

- 主题和目标平台（抖音、小红书、视频号）；目标时长（默认 60 秒左右）。
- 品牌：要不要放名字或 Logo？有没有官方素材、色值、要引用的官方数字？没有就不放（`P.brand = None`）。
- 有没有固定的风险提示措辞？有就原样用。
- 背景音乐：有版权清楚的音乐文件就用 `--music`；没有就不加，告诉用户可在剪映里加平台曲库音乐。

### 1. 写文案 `script.json`

先读 `references/script-method.md` 和 `references/script-and-compliance.md`，按顺序：

1. **先写 brief，不写旁白**：核心问题（"为什么明明 Y，却 X？"）、一个隐藏变量、3–6 步机制链、一个贯穿全片的类比、开头钩子关键词、数字来源表（`facts`）。
2. **按 60 秒结构排场景**：钩子 → 重构 → 隐藏变量 → 机制链（配一个贯穿的算例）→ 代价与边界 → 反转结尾（回到开头的问题）+ 风险提示。6–9 个场景，每场景 2–4 句、120 字以内；深色和白纸交替（R2）。每个场景标 `pace`（brisk / normal / slow）。
3. **写旁白**：口语短句，`say` 里数字写汉字，`sub` 用【】标关键词。

```json
{"brief": {"question": "…", "hidden_variable": "…", "hidden_key": "…", "mechanism": ["…"], "analogy": "…",
           "analogy_key": "…", "hook_key": "…", "target_sec": 60, "facts": [{"claim": "…", "type": "example"}]},
 "scenes": [{"id": "hook", "pace": "brisk", "lines": [{"say": "…", "sub": "…【关键词】…"}]}]}
```

```bash
python3 fse/scripts/lint_script.py script.json
```

错误必须改完；提醒逐条判断。再用评分表自评，低于 75 分先改结构（问题 → 变量 → 机制链），最后才改措辞。把 brief 和字幕文本发给用户看一眼再配音；用户不在场就直接继续，交付时说明。

### 2. 配音

```bash
python3 fse/scripts/tts.py script.json            # 默认 edge-tts 云希；离线：--engine melo
```

- edge-tts（默认）：逐句合成，每句按 `tone`（hook / question / explain / punch / warn / light / aside）调语速、音高、音量，句间停顿由脚本放置（行内可写 `beat`、`pause`、`rate`、`pitch` 微调）；`--voice` 换声音，`--rate` 调基础语速（默认 +12%）。
- 离线 melo 引擎：每个场景的几句话合成一段连贯的朗读，语调在句子之间自然衔接，停顿来自标点（`--pause` 调停顿长短，默认 0.35）。场景之间留段落停顿。
- 这个小模型一次读太长会含糊：单次最多 `--max-chars 120` 字，超长的场景会在句号处自动分成几段读。所以写文案时一个场景控制在 2–4 句、120 字以内。
- 合成后自动做语音识别，对齐出每句的起止时间和每个字的时间（`timing.json` 里的 `ct`），分镜里的 `s.k("关键词")` 和逐字高亮字幕都直接用实测时间。
- 输出里每个场景有一个 `clarity`（识别出的文字比例）。低于 0.75 会提示：把那个场景的句子改短、换掉生僻词或英文缩写，再重新生成。
- 语速默认 1.0，再乘以场景的 `pace`（brisk ×1.05、slow ×0.95）：钩子和问题段轻快，机制段放慢。要整体更快，优先删字。
- `--mode line` 是旧的逐句合成，只在连读出问题时临时用。

### 3. 场景表（先写表，再写代码）

读 `references/style-vertical.md`，列表：场景 | 主题 dark/paper | 骨架（版式） | 本期道具和动作 | 镜头路线 | 聚光顺序。检查：

- 每个场景都有本期专属的道具或画法（金条骑在折线上、跷跷板、月亮叠在柱子上），不是只有字和数字。道具库不够时，按 `engine-api.md` 两边各加一个同名道具。
- 每个场景至少一个大主体（宽 ≥ 650px 或被裁切）。
- 画面用的类比和 brief 里的类比一致；相邻场景的版式和动作不重复；转场默认硬切，只在换主题时用 `whip`，`whip` 场景要有 `t=0` 入场的元素。

### 4. 写分镜 `storyboard.py`

照 `templates/cfd_storyboard.py` 写，API 见 `references/engine-api.md`。要点：

- 入场时刻全部用 `s.k("关键词")` 对齐台词，不写死秒数（场景开头的元素除外）。
- 讲到哪一项就 `s.focus(t, [id])`，镜头 `s.cam` 跟过去；每 2–4 秒动一次镜头。
- 图形只放在屏幕 y 250–1220 之内（`cam` 把内容区中心对准屏幕 y 735）。
- 道具一律用具名道具 `Prop("名字", ...)`，这样两个后端都能画。
- 每个场景用 `s.kf()` 登记 2–4 张审片帧，放在每句结束前 0.3 秒。
- 字幕是逐字高亮的短句（自动按标点和关键词切，数字不和单位拆开）。某句话出现时图形占满下半部分，就用 `s.cap(句号, "top")` 把这句字幕移到上方。

```bash
bash fse/scripts/setup_remotion.sh .                  # 第一次：建立 remotion/
python3 fse/scripts/engine.py storyboard.py check      # 文案检查 + 质检关卡
```

`check` 会同时跑文案检查和质检关卡：配音和文案是否一致（改了文案没重配会报错）、每场景配音清晰度、平均句长、字幕停留时间、同屏标签数、whip 转场开头是否空白、元素是否晚于场景结束。错误必须修；`render` 在有错误时会拒绝渲染（`--force` 可强制）。

### 5. 审片（最少 2 轮）

```bash
python3 fse/scripts/engine.py storyboard.py preview --guides --cols 6
```

用 Read 打开 `stills/sheet.jpg`。红色半透明区域是禁区（顶部标题区、字幕和平台区、右侧按钮栏）。逐张检查：

1. 没有图形压进红色区域（右侧栏里只能有装饰性的裁切大字）。
2. 主体够大，四周没有大片空白；当前讲到的项最亮最清楚，其余压暗虚化。
3. 一帧最多 2 个 Tag；没有方框字、没有溢出卡片或换成竖排的字；深色场景上没有白字压在黄色荧光笔上。
4. 字幕短句断在标点或关键词边界上，不把一个词、数字和单位、英文缩写拆开；字幕没压住关键图形（压住了就用 `s.cap`）。
5. 数字、单位与文案一致；亏损方向和盈利方向一样醒目；道具的物理动作合理（如跷跷板哪边重哪边下沉）。
6. 深色和白纸交替。

改完重跑 `preview`，直到全部通过。草稿阶段要更快时可加 `--backend pil`，但定稿审片用 Remotion。

### 6. 整片

```bash
python3 fse/scripts/engine.py storyboard.py render --out final.mp4 [--music music.mp3]
```

Remotion 渲染画面，引擎再把响度标准化后的混音（人声 -20 dBFS、合成音效、音乐自动避让）合回去，成片 -16 LUFS。70 秒在 2 核机器上约 7 分钟，在前台跑并给足超时。渲完自动写 `qc.json`（时长、尺寸、响度、真峰值、各场景清晰度、错误和提醒）。再从成片抽 5–6 帧看一遍，至少包括一个白纸场景的字幕和一个 whip 转场开头（静帧没问题不代表视频没问题；字幕刚出现的 0.12 秒在淡入，抽帧避开）。

### 7. 交付

- 发送 mp4；用户有连接的文件夹时同时写回该文件夹。
- 一句话说明：用的是合成配音、`qc.json` 的结论、有没有背景音乐、需要人工确认的事实或措辞。
- 人工试听是发布前的最后一关（`qc.json` 里 `human_listen` 为 pending）：提醒用户完整听一遍，尤其数字、英文缩写和停顿。

## 使用边界

- 画面默认不加 AI 水印；发布时用平台自带的 AI 内容声明。
- 不用真实创作者的名字、台标、肖像或声音；不要把成片说成某位创作者的作品。
- 不放没有来源的数据；品牌、点差、平台功能只用用户提供的官方素材和数字。
- 如果以后加 AI 生成的画面：文字、数字、字幕永远由代码渲染，不交给图像或视频模型；只有"运动本身就是知识点"的镜头才用 AI 视频。
- 不写收益承诺、喊单或只讲盈利的算例。