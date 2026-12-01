#!/usr/bin/env python3
"""Write a timing.json for script.json without calling any TTS service, so CI (or a storyboard draft)
can run `engine.py check` and `preview --backend pil` offline. Times are proportional to character
count; there is no audio and clarity is null. Never use this for a real render.

usage: python3 tests/fake_timing.py script.json [out_dir]
"""
import json, os, sys

CPS, LEAD, TAIL, GAP = 6.3, 0.25, 0.45, 0.3


def clean(s): return s.replace("【", "").replace("】", "")


def main():
    src = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(src))
    d = json.load(open(src, encoding="utf-8")); timing = []
    for i, sc in enumerate(d["scenes"]):
        t, subs = LEAD, []
        for ln in sc["lines"]:
            say = clean(ln.get("say") or ln.get("sub", "")); sub = ln.get("sub") or say
            t += float(ln.get("beat", 0)); dur = max(0.8, len(say) / CPS)
            subs.append({"start": round(t, 3), "end": round(t + dur, 3), "say": say, "sub": sub, "tone": ln.get("tone")})
            t += dur + float(ln.get("pause", GAP))
        timing.append({"id": sc.get("id", str(i)), "dur": round(t - GAP + TAIL, 3), "clarity": None, "engine": "fake", "subs": subs})
    os.makedirs(out, exist_ok=True)
    json.dump(timing, open(os.path.join(out, "timing.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote {os.path.join(out, 'timing.json')}: {len(timing)} scenes, {sum(x['dur'] for x in timing):.1f}s (fake, no audio)")


if __name__ == "__main__":
    main()
