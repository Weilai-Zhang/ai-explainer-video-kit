# Notice

- references/style-vertical.md adapts style rules from howoneai/xiaolin-explainer-packaging
  (https://github.com/howoneai/xiaolin-explainer-packaging), MIT License, Copyright (c) 2026 howoneai.
  That project is unofficial and not affiliated with 小Lin说; neither is this one.
- references/script-method.md and scripts/lint_script.py adapt methods from NBrangerF/xiao-lin-shuo-skill
  (https://github.com/NBrangerF/xiao-lin-shuo-skill, MIT) and iart-ai/explainer-video-skills
  (https://github.com/iart-ai/explainer-video-skills, MIT, Copyright (c) 2026 iart.ai).
- The check/render quality gates and the facts table follow ideas from wzwailr/creating-explainer-videos-skill
  (https://github.com/wzwailr/creating-explainer-videos-skill, MIT, Copyright (c) 2026 wzwailr).
- Word-highlight captions and the "text is always rendered by code" layering are our own implementations of ideas
  seen in hongtao520/ht-chalkboard-video and liangdabiao/stem-explainer-video. Those repositories publish no license,
  so no code or text from them is included.
- Fonts are not bundled in the published kit (a local copy may keep OFL fonts in assets/fonts/, see LICENSES.txt there).
  When missing, engine.py and setup_remotion.sh download Bebas Neue / Oswald / Quicksand / Noto Sans SC
  from github.com/google/fonts (SIL Open Font License 1.1) on first run. 优设标题黑 (YouShe) is optional and must be
  downloaded by the user from https://www.uisdc.com/uisdc-first-free-font.
- Voice: edge-tts (LGPL-3.0, installed from PyPI, not bundled) calls Microsoft's online read-aloud service; check that
  service's terms before commercial use. Offline fallback: sherpa-onnx (Apache-2.0) with vits-melo-tts-zh_en (MIT);
  timing: SenseVoice small int8 (FunAudioLLM, model license in its release), both downloaded on first run.
- Engine code (scripts/) and the Remotion renderer (templates/remotion) written for this skill. Remotion is free for
  individuals and companies of up to 3 people (https://www.remotion.dev/license).
