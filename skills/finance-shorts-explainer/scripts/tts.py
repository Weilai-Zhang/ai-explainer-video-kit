#!/usr/bin/env python3
"""Chinese/English narration for a vertical explainer.

usage: python3 tts.py script.json [--engine edge|melo] [--voice yunxi] [--rate 12] [--pause-scale 1.0] [--out .]

engine=edge (default): Microsoft neural voices through edge-tts (online, free, no key; needs
  speech.platform.bing.com). Lines are read sentence by sentence (a line ending in a comma is merged with the
  next one of the same tone), each with the rate/pitch/volume of its `tone` (see TONES), and the pauses between
  them are placed here: per-line "tone", "beat" (silence before), "pause" (silence after), "rate", "pitch".
  Character times come from the service's word boundaries; SenseVoice re-listens for a clarity score.
  If the service fails, the offline engine below is used.

engine=melo (offline fallback): [--speed 1.0] [--pause 0.35] [--sid 0] [--mode scene|line]

script.json:
  {"scenes": [{"id": "hook", "lines": [{"say": "朗读文本", "sub": "字幕，可用【】标关键词"}]}]}
  Optional per scene: "pace": "brisk" | "normal" | "slow" (x1.05 / x1.0 / x0.95 on --speed).
  `say` defaults to `sub` with 【】 removed. Write numbers in `say` as Chinese words
  (一千美元, 百分之一) so the voice reads them cleanly; `sub` can use digits.

How it works (mode=scene, default):
  1. Every scene's lines are joined into one paragraph and spoken in a single pass, so intonation
     runs across sentences the way a person reads a paragraph (no per-sentence restarts, no glued-on gaps).
     Pauses come from punctuation inside the model (`--pause` scales them).
     Very long scenes are split at sentence ends into takes of <= --max-chars characters
     (this small VITS model slurs on long inputs: ~120 chars is safe, a whole 370-char script is not).
  2. A speech recogniser (SenseVoice) transcribes each take with timestamps; the transcript is aligned
     to the script text to find where every line starts and ends. That gives timing.json for captions
     and keyword-timed animation, and a clarity score per scene (how much of the text the recogniser heard).
  3. Scenes are levelled to the same loudness and written as audio/<i>.wav with a short lead-in and tail.
mode=line keeps the old behaviour (each line synthesised alone), as a fallback.

writes: audio/<i>.wav per scene and timing.json:
  [{"id", "dur", "clarity", "subs": [{"start", "end", "say", "sub", "ct"}]}]   (seconds, scene-relative;
  ct = measured time of every character of `say`, used by engine.py for exact keyword timing)

Models (downloaded on first run from GitHub releases into ~/.cache/fse-tts):
  voice   sherpa-onnx + vits-melo-tts-zh_en (MIT)                                   ~160 MB
  timing  sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09 (SenseVoice)       ~230 MB
If the recogniser cannot be downloaded, timing falls back to a character-count estimate (less exact).
"""
import json, os, sys, tarfile, argparse, difflib, re
import numpy as np

REL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
VOICE = ("vits-melo-tts-zh_en", REL + "tts-models/vits-melo-tts-zh_en.tar.bz2")
ASR = ("sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09",
       REL + "asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09.tar.bz2")
CACHE = os.path.expanduser("~/.cache/fse-tts")
SR = 44100
LEAD, TAIL = 0.18, 0.40          # silence before / after each scene (scene changes read as paragraph breaks)
LINE_GAP = 0.30                  # mode=line only
PUNCT = "，。？！；：、,.?!;:… "


def fetch(name, url, required=True):
    d = os.path.join(CACHE, name)
    if os.path.isdir(d) and os.listdir(d): return d
    os.makedirs(CACHE, exist_ok=True); tb = os.path.join(CACHE, name + ".tar.bz2")
    print(f"downloading {name} ...", flush=True)
    if os.system(f'curl -sfL -m 900 -o "{tb}" "{url}"') != 0 or not os.path.exists(tb):
        if required: sys.exit(f"could not download {url}; put the extracted folder in {CACHE}")
        return None
    with tarfile.open(tb) as t: t.extractall(CACHE)
    os.remove(tb); return d


def clean(s):
    # punctuation the lexicon does not know is dropped silently, which removes the pause
    for a, b in (("；", "，"), ("：", "，"), ("、", "，"), ("——", "，"), ("…", "，"), ("·", "，")):
        s = s.replace(a, b)
    s = s.replace("【", "").replace("】", "").strip()
    return s if s and s[-1] in "。？！，" else s + "。"


def resample(a, sr_in, sr_out):
    if sr_in == sr_out: return a.astype(np.float32)
    x = np.arange(0, len(a), sr_in / sr_out)
    return np.interp(x, np.arange(len(a)), a).astype(np.float32)


def norm_chars(s):
    """characters the aligner compares: CJK, letters, digits (lower-cased)"""
    return [c.lower() for c in s if c not in PUNCT and not c.isspace()]


# ------------------------------------------------------------------ recognition + alignment
class Timer:
    def __init__(self, threads):
        import sherpa_onnx
        d = fetch(*ASR, required=False)
        self.rec = None
        if d:
            self.rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=os.path.join(d, "model.int8.onnx"), tokens=os.path.join(d, "tokens.txt"),
                use_itn=False, language="auto", num_threads=threads)

    def transcribe(self, a, sr):
        """[(char, time_s)] for the take; chunks of <= 10 s cut at the quietest point"""
        R = 16000; x = resample(a, sr, R); f = 160
        e = np.array([np.sqrt(np.mean(x[i:i + f] ** 2)) for i in range(0, max(1, len(x) - f), f)])
        es = np.convolve(e, np.ones(15) / 15, "same"); cuts = [0]
        while len(x) - cuts[-1] > 10 * R:
            lo, hi = (cuts[-1] + 5 * R) // f, (cuts[-1] + 10 * R) // f
            cuts.append(int(np.argmin(es[lo:hi]) + lo) * f)
        cuts.append(len(x)); out = []
        for s0, s1 in zip(cuts, cuts[1:]):
            st = self.rec.create_stream(); st.accept_waveform(R, x[s0:s1]); self.rec.decode_stream(st)
            r = st.result
            for tok, ts in zip(r.tokens, r.timestamps):
                for ch in norm_chars(tok.replace("▁", "")):
                    out.append((ch, s0 / R + ts))
        return out


def align_lines(lines, heard, total):
    """start/end per line from recognised chars; returns (spans, clarity)"""
    script = []; owner = []
    for li, s in enumerate(lines):
        for ch in norm_chars(s): script.append(ch); owner.append(li)
    hs = [c for c, _ in heard]
    sm = difflib.SequenceMatcher(None, script, hs, autojunk=False)
    t_of = [None] * len(script)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n): t_of[a + k] = heard[b + k][1]
    matched = sum(1 for t in t_of if t is not None)
    clarity = matched / max(1, len(script))
    # fill unmatched chars by interpolating between matched neighbours
    idx = [i for i, t in enumerate(t_of) if t is not None]
    if not idx: return None, 0.0
    for i in range(len(t_of)):
        if t_of[i] is None:
            prev = max([j for j in idx if j < i], default=None); nxt = min([j for j in idx if j > i], default=None)
            if prev is None: t_of[i] = max(0.0, t_of[nxt] - 0.2 * (nxt - i))
            elif nxt is None: t_of[i] = min(total, t_of[prev] + 0.2 * (i - prev))
            else: t_of[i] = t_of[prev] + (t_of[nxt] - t_of[prev]) * (i - prev) / (nxt - prev)
    spans = []; ctimes = []
    for li in range(len(lines)):
        ks = [i for i, o in enumerate(owner) if o == li]
        if not ks: spans.append(None); ctimes.append(None); continue
        spans.append([t_of[ks[0]], t_of[ks[-1]]])
        # one time per character of the original line; punctuation takes the next spoken char's time
        it = iter([t_of[k] for k in ks]); out = []; pending = 0; last = t_of[ks[0]]
        for c in lines[li]:
            if c in PUNCT or c.isspace(): pending += 1; continue
            last = next(it); out += [last] * (pending + 1); pending = 0
        out += [last] * pending; ctimes.append(out)
    return (spans, ctimes), clarity


def estimate_lines(lines, total, lead, tail):
    """fallback without a recogniser: time proportional to characters, punctuation counted as a short pause"""
    w = [len(norm_chars(s)) + 1.5 * sum(1 for c in s if c in "，。？！") for s in lines]
    span = total - lead - tail; t = lead; out = []
    for x in w:
        d = span * x / sum(w); out.append([t, t + d - 0.15]); t += d
    return out


def speech_bounds(a, sr, thr_ratio=0.02):
    f = int(sr * 0.01); e = np.array([np.sqrt(np.mean(a[i:i + f] ** 2)) for i in range(0, max(1, len(a) - f), f)])
    thr = max(1e-4, np.percentile(e, 95) * thr_ratio); on = np.where(e > thr)[0]
    if not len(on): return 0, len(a)
    return max(0, on[0] * f - int(0.03 * sr)), min(len(a), (on[-1] + 1) * f + int(0.08 * sr))



# ------------------------------------------------------------------ edge backend (Microsoft neural voices)
# Tone presets: (rate %, pitch Hz, volume %, pause after in s). The Edge read-aloud endpoint ignores custom
# SSML (no emotion styles, no <break>), so expression is made from per-phrase rate/pitch/volume and from
# pauses we place ourselves between phrases.
TONES = {
    "hook":     (+8,  +3, +6, 0.36),   # 开场钩子：快一点、亮一点
    "question": (+2,  +4,  0, 0.48),   # 提问：句尾上扬，后面留悬念
    "explain":  ( 0,   0,  0, 0.26),   # 讲解：平稳
    "punch":    (-7,  -1, +6, 0.50),   # 强调/结论：放慢、压低、加重，后面停一拍
    "warn":     (-9,  -3,  0, 0.36),   # 风险提示：慢、沉
    "light":    (+6,  +2,  0, 0.24),   # 轻松带过
    "aside":    (+4,  -2, -8, 0.22),   # 小声补一句
}
PACE_RATE = {"brisk": +6, "normal": 0, "slow": -5}
VOICES = {"yunxi": "zh-CN-YunxiNeural", "yunyang": "zh-CN-YunyangNeural", "xiaoxiao": "zh-CN-XiaoxiaoNeural",
          "yunjian": "zh-CN-YunjianNeural", "xiaoyi": "zh-CN-XiaoyiNeural", "yunxia": "zh-CN-YunxiaNeural"}


def guess_tone(sc_i, li, n_scenes, text):
    t = text.strip()
    if t.endswith(("？", "?")): return "question"
    if sc_i == 0 and li == 0: return "hook"
    return "explain"


def edge_say(text, voice, rate, pitch, vol, tries=4):
    """-> (audio float32 @SR, [(char, t)]) ; boundaries come from the service (WordBoundary events)"""
    import asyncio, subprocess, time, edge_tts
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")

    async def run():
        c = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%", pitch=f"{pitch:+d}Hz", volume=f"{vol:+d}%",
                                 boundary="WordBoundary", proxy=proxy)
        buf = bytearray(); wb = []
        async for ch in c.stream():
            if ch["type"] == "audio": buf += ch["data"]
            elif ch["type"] == "WordBoundary": wb.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
        return bytes(buf), wb

    for k in range(tries):
        try:
            mp3, wb = asyncio.run(run())
            if mp3: break
        except Exception as e:
            if k == tries - 1: raise
            print(f"  edge retry ({e.__class__.__name__})", flush=True); time.sleep(1.5 * (k + 1))
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                         input=mp3, capture_output=True, check=True).stdout
    a = np.frombuffer(pcm, np.float32).copy()
    heard = []
    for off, dur, w in wb:
        cs = norm_chars(w)
        for i, ch in enumerate(cs): heard.append((ch, off + dur * i / max(1, len(cs))))
    return a, heard


def edge_groups(lines, tones, beats):
    """merge a line into the previous one when that line ends mid-sentence (，) and the tone is the same,
    so a sentence split over two caption lines is still read as one sentence"""
    groups = []
    for li, s in enumerate(lines):
        if groups and lines[li - 1].rstrip()[-1:] in "，,：:" and tones[li] == tones[li - 1] and not beats[li]:
            groups[-1].append(li)
        else: groups.append([li])
    return groups


def run_edge(a, script, sf):
    voice = VOICES.get(a.voice, a.voice)
    timer = None
    if a.verify:
        try: timer = Timer(max(1, os.cpu_count() or 2))
        except Exception: timer = None
    os.makedirs(os.path.join(a.out, "audio"), exist_ok=True)
    timing = []; target_rms = None; n_sc = len(script["scenes"])
    base = int(round((a.speed - 1.0) * 100)) + a.rate
    for i, sc in enumerate(script["scenes"]):
        L = sc["lines"]
        subs_txt = [ln.get("sub") or ln["say"] for ln in L]
        says = [clean(ln.get("say") or ln.get("sub")) for ln in L]
        tones = [ln.get("tone") or guess_tone(i, j, n_sc, says[j]) for j, ln in enumerate(L)]
        beats = [float(ln.get("beat", 0)) for ln in L]
        pr = PACE_RATE.get(sc.get("pace") or "normal", 0)
        parts = [np.zeros(int(LEAD * SR), np.float32)]; t = LEAD
        spans = [None] * len(L); chartimes = [None] * len(L); hits = []
        groups = edge_groups(says, tones, beats)
        for gi, g in enumerate(groups):
            if beats[g[0]]:
                parts.append(np.zeros(int(beats[g[0]] * SR), np.float32)); t += beats[g[0]]
            tone = TONES.get(tones[g[0]], TONES["explain"]); ln0 = L[g[0]]
            rate = base + pr + tone[0] + int(ln0.get("rate", 0)); pitch = tone[1] + int(ln0.get("pitch", 0))
            text = "".join(says[j] for j in g)
            v, heard = edge_say(text, voice, rate, pitch, tone[2])
            b0, b1 = speech_bounds(v, SR); v = v[b0:b1]; dur = len(v) / SR
            heard = [(c, max(0.0, x - b0 / SR)) for c, x in heard]
            res, _ = align_lines([says[j] for j in g], heard, dur)
            sp, ct = res if res else (estimate_lines([says[j] for j in g], dur, 0, 0), [None] * len(g))
            for n, j in enumerate(g):
                s0, s1 = sp[n]; spans[j] = [t + max(0.0, s0 - 0.05), t + min(dur, s1 + 0.25)]
                if ct[n]: chartimes[j] = [round(t + x, 3) for x in ct[n]]
            if timer is not None and timer.rec is not None:
                _, cl = align_lines([says[j] for j in g], timer.transcribe(v, SR), dur)
                hits.append((cl, sum(len(norm_chars(says[j])) for j in g)))
            parts.append(v); t += dur
            if gi < len(groups) - 1:
                last = g[-1]; gap = L[last].get("pause")
                if gap is None:
                    gap = TONES.get(tones[last], TONES["explain"])[3]
                    if says[last].endswith("？"): gap = max(gap, 0.42)
                gap = float(gap) * a.pause_scale
                parts.append(np.zeros(int(gap * SR), np.float32)); t += gap
        parts.append(np.zeros(int(TAIL * SR), np.float32)); audio = np.concatenate(parts)
        clarity = round(sum(c * n for c, n in hits) / max(1, sum(n for _, n in hits)), 3) if hits else None
        for j in range(1, len(spans)):
            spans[j][0] = max(spans[j][0], spans[j - 1][0] + 0.05)
            spans[j - 1][1] = min(spans[j - 1][1], max(spans[j][0] - 0.02, spans[j - 1][0] + 0.2))
        rms = float(np.sqrt(np.mean(audio[np.abs(audio) > 0.01] ** 2))) if np.any(np.abs(audio) > 0.01) else 0.1
        target_rms = target_rms or rms
        audio = np.clip(audio * (target_rms / rms), -1, 1).astype(np.float32)
        sf.write(os.path.join(a.out, "audio", f"{i}.wav"), audio, SR)
        subs = []
        for (s0, s1), say, sub, ct, tn in zip(spans, says, subs_txt, chartimes, tones):
            d_ = {"start": round(s0, 3), "end": round(s1, 3), "say": say, "sub": sub, "tone": tn}
            if ct: d_["ct"] = [max(round(s0, 3), x) for x in ct]
            subs.append(d_)
        timing.append({"id": sc.get("id", str(i)), "dur": round(len(audio) / SR, 3), "clarity": clarity,
                       "engine": "edge:" + voice, "subs": subs})
        warn = "  <- check pronunciation" if clarity is not None and clarity < 0.75 else ""
        print(f"{i} {sc.get('id',''):<10} {len(audio)/SR:5.2f}s  clarity={clarity}  tones={'/'.join(tones)}{warn}", flush=True)
    json.dump(timing, open(os.path.join(a.out, "timing.json"), "w"), ensure_ascii=False, indent=1)
    print("total", round(sum(x["dur"] for x in timing), 2), "s  voice", voice)


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("--out", default=".")
    ap.add_argument("--speed", type=float, default=1.0, help="1.0 = natural; 1.05 for a brisker read")
    ap.add_argument("--pause", type=float, default=0.35, help="punctuation pause scale inside a take (model default 0.2)")
    ap.add_argument("--sid", type=int, default=0); ap.add_argument("--mode", choices=["scene", "line"], default="scene")
    ap.add_argument("--max-chars", type=int, default=120, help="longest single take; longer scenes split at sentence ends")
    ap.add_argument("--engine", choices=["edge", "melo"], default="edge",
                    help="edge = Microsoft neural voices via edge-tts (online, natural); melo = offline fallback")
    ap.add_argument("--voice", default="yunxi", help="edge voice: yunxi | yunyang | xiaoxiao | yunjian | xiaoyi | full name")
    ap.add_argument("--rate", type=int, default=12, help="edge base rate in %% (short videos read a little faster)")
    ap.add_argument("--pause-scale", type=float, default=1.0, help="edge: scale every placed pause")
    ap.add_argument("--no-verify", dest="verify", action="store_false", help="edge: skip the recogniser clarity check")
    a = ap.parse_args()
    if a.engine == "edge":
        try:
            import edge_tts, soundfile as sf  # noqa
        except ImportError:
            os.system(f"{sys.executable} -m pip install -q --break-system-packages edge-tts soundfile sherpa-onnx")
            import soundfile as sf
        try:
            return run_edge(a, json.load(open(a.script)), sf)
        except Exception as e:
            print(f"edge backend failed ({e.__class__.__name__}: {e}); falling back to the offline voice", flush=True)
    try:
        import sherpa_onnx, soundfile as sf
    except ImportError:
        os.system(f"{sys.executable} -m pip install -q --break-system-packages sherpa-onnx soundfile")
        import sherpa_onnx, soundfile as sf
    threads = max(1, os.cpu_count() or 2)
    d = fetch(*VOICE) + "/"
    tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=d + "model.onnx", lexicon=d + "lexicon.txt",
                                                       tokens=d + "tokens.txt", dict_dir=d + "dict"),
            num_threads=threads),
        rule_fsts=f"{d}date.fst,{d}phone.fst,{d}number.fst",
        max_num_sentences=1000, silence_scale=a.pause))

    PACE = {"brisk": 1.05, "normal": 1.0, "slow": 0.95}
    cur_pace = [1.0]

    def speak(text):
        g = tts.generate(text, sid=a.sid, speed=a.speed * cur_pace[0])
        return resample(np.asarray(g.samples, np.float32), g.sample_rate, SR)

    timer = Timer(threads) if a.mode == "scene" else None
    if timer is not None and timer.rec is None:
        print("warning: recogniser unavailable; line timing is estimated from character counts")
    script = json.load(open(a.script))
    os.makedirs(os.path.join(a.out, "audio"), exist_ok=True)
    timing = []; target_rms = None
    for i, sc in enumerate(script["scenes"]):
        cur_pace[0] = PACE.get(sc.get("pace") or "normal", 1.0)
        subs_txt = [ln.get("sub") or ln["say"] for ln in sc["lines"]]
        says = [clean(ln.get("say") or ln.get("sub")) for ln in sc["lines"]]
        if a.mode == "line":
            parts = [np.zeros(int(LEAD * SR), np.float32)]; t = LEAD; spans = []
            for s in says:
                v = speak(s); b0, b1 = speech_bounds(v, SR); v = v[b0:b1]
                spans.append([t, t + len(v) / SR]); parts += [v, np.zeros(int(LINE_GAP * SR), np.float32)]; t += len(v) / SR + LINE_GAP
            parts.append(np.zeros(int(TAIL * SR), np.float32)); audio = np.concatenate(parts); clarity = None
            chartimes = [None] * len(says)
        else:
            # group lines into takes of <= max_chars, each take spoken in one pass
            takes, cur = [], []
            for li, s in enumerate(says):
                if cur and sum(len(says[j]) for j in cur) + len(s) > a.max_chars: takes.append(cur); cur = []
                cur.append(li)
            if cur: takes.append(cur)
            parts = [np.zeros(int(LEAD * SR), np.float32)]; t = LEAD; spans = [None] * len(says); hits = []; chartimes = [None] * len(says)
            for k, take in enumerate(takes):
                v = speak("".join(says[j] for j in take)); b0, b1 = speech_bounds(v, SR); v = v[b0:b1]
                dur = len(v) / SR
                sp = ct = None
                if timer is not None and timer.rec is not None:
                    heard = timer.transcribe(v, SR)
                    res, cl = align_lines([says[j] for j in take], heard, dur)
                    if res: sp, ct = res
                    hits.append((cl, sum(len(norm_chars(says[j])) for j in take)))
                if sp is None: sp = estimate_lines([says[j] for j in take], dur, 0.0, 0.0)
                for n, (j, (s0, s1)) in enumerate(zip(take, sp)):
                    spans[j] = [t + max(0.0, s0 - 0.06), t + min(dur, s1 + 0.22)]
                    if ct and ct[n]: chartimes[j] = [round(t + x, 3) for x in ct[n]]
                parts.append(v); t += dur
                if k < len(takes) - 1: parts.append(np.zeros(int(0.3 * SR), np.float32)); t += 0.3
            parts.append(np.zeros(int(TAIL * SR), np.float32)); audio = np.concatenate(parts)
            clarity = round(sum(c * n for c, n in hits) / max(1, sum(n for _, n in hits)), 3) if hits else None
            # keep line spans ordered and non-overlapping
            for j in range(1, len(spans)):
                spans[j][0] = max(spans[j][0], spans[j - 1][0] + 0.05)
                spans[j - 1][1] = min(spans[j - 1][1], max(spans[j][0] - 0.02, spans[j - 1][0] + 0.2))
        # level every scene to the same speech loudness
        rms = float(np.sqrt(np.mean(audio[np.abs(audio) > 0.01] ** 2))) if np.any(np.abs(audio) > 0.01) else 0.1
        target_rms = target_rms or rms
        audio = np.clip(audio * (target_rms / rms), -1, 1).astype(np.float32)
        sf.write(os.path.join(a.out, "audio", f"{i}.wav"), audio, SR)
        subs = []
        for (s0, s1), say, sub, ct in zip(spans, says, subs_txt, chartimes):
            d_ = {"start": round(s0, 3), "end": round(s1, 3), "say": say, "sub": sub}
            if ct: d_["ct"] = [max(round(s0, 3), x) for x in ct]     # time of every char of `say` (keyword timing)
            subs.append(d_)
        timing.append({"id": sc.get("id", str(i)), "dur": round(len(audio) / SR, 3), "clarity": clarity, "subs": subs})
        warn = "  <- check: the recogniser missed a lot; shorten or reword this scene" if clarity is not None and clarity < 0.75 else ""
        print(f"{i} {sc.get('id',''):<10} {len(audio)/SR:5.2f}s  clarity={clarity}{warn}", flush=True)
    json.dump(timing, open(os.path.join(a.out, "timing.json"), "w"), ensure_ascii=False, indent=1)
    print("total", round(sum(x["dur"] for x in timing), 2), "s")


if __name__ == "__main__":
    main()
