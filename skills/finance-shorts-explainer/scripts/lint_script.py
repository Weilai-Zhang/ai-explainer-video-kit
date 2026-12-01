#!/usr/bin/env python3
"""Check script.json before voicing it: structure (brief, hidden variable, ending), spoken form,
length, compliance wording, two-sided money examples, number sources.

usage: python3 lint_script.py script.json [--profile generic|general|asic|fca|path.json]
       exit code 1 when there are errors, 2 when the profile cannot be loaded

Compliance rules (banned words, required risk wording, two-sided examples) come from a profile in
<skill>/compliance/. Choose it with --profile, or with "compliance" in script.json's brief; default generic.

Method: references/script-method.md (adapted from NBrangerF/xiao-lin-shuo-skill and
iart-ai/explainer-video-skills, both MIT) and references/script-and-compliance.md.
"""
import json, os, re, sys

CHARS_PER_SEC = 6.3          # measured with tts.py at speed 1.0 (388 chars incl. punctuation -> 61 s of speech)
SCENE_MAX, LINE_MAX = 120, 28
PROFILE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "compliance")
ACRONYMS = {"CFD", "MT4", "MT5", "ETF", "GDP", "CPI", "API", "AI", "K线"}
PACES = {"brisk", "normal", "slow", None}
GAIN = re.compile(r"(赚|盈利|涨了|收益|\+)")
LOSS = re.compile(r"(亏|损失|跌了|少了|−|-)")
NUM = re.compile(r"[0-9]|百分之|[一二三四五六七八九十百千万]+(美元|倍|块|元|%)")


def clean(s): return s.replace("【", "").replace("】", "")


def load_profile(ref, _seen=()):
    """Load a compliance profile by name (compliance/<name>.json) or path; 'extends' merges a parent:
    banned / brand_notes / references are added, rules are overridden key by key, require items are
    replaced by id."""
    path = ref if ref.endswith(".json") else os.path.join(PROFILE_DIR, ref + ".json")
    if not os.path.exists(path):
        names = sorted(f[:-5] for f in os.listdir(PROFILE_DIR) if f.endswith(".json"))
        raise ValueError(f"找不到合规 profile「{ref}」，可选：{', '.join(names)}，或给出 .json 路径")
    if path in _seen: raise ValueError(f"profile 循环继承：{path}")
    d = json.load(open(path, encoding="utf-8"))
    if d.get("extends"):
        base = load_profile(d["extends"], _seen + (path,))
        req = {r["id"]: r for r in base.get("require", [])}
        for r in d.get("require", []): req[r["id"]] = r
        d = {**base, **{k: v for k, v in d.items() if k not in ("extends",)},
             "banned": base.get("banned", []) + [w for w in d.get("banned", []) if w not in base.get("banned", [])],
             "rules": {**base.get("rules", {}), **d.get("rules", {})},
             "require": list(req.values()),
             "brand_notes": base.get("brand_notes", []) + d.get("brand_notes", []),
             "references": base.get("references", []) + d.get("references", [])}
    d.setdefault("name", os.path.basename(path)[:-5])
    return d


def pick_profile(argv, brief):
    if "--profile" in argv:
        i = argv.index("--profile")
        if i + 1 < len(argv): return argv[i + 1]
    return (brief or {}).get("compliance") or "generic"


def main():
    args = [a for i, a in enumerate(sys.argv[1:], 1) if a != "--profile" and sys.argv[i - 1] != "--profile"]
    path = args[0] if args else "script.json"
    d = json.load(open(path, encoding="utf-8")); scenes = d.get("scenes", [])
    errs, warns = [], []
    b = d.get("brief")
    try: prof = load_profile(pick_profile(sys.argv, b))
    except ValueError as e:
        print("错误:", e); sys.exit(2)
    banned, rules = prof.get("banned", []), prof.get("rules", {})
    if not b:
        errs.append("缺少 brief：先写核心问题、隐藏变量、机制链、类比、结尾（见 references/script-method.md）")
        b = {}
    else:
        for k, why in (("question", "核心问题"), ("hidden_variable", "隐藏变量"), ("mechanism", "机制链"), ("analogy", "类比")):
            if not b.get(k): errs.append(f"brief.{k} 为空（{why}）")
        q = b.get("question", "")
        if q and not re.search(r"(为什么|为何|怎么|凭什么|\?|？)", q):
            warns.append(f"brief.question 不像一个因果问题：「{q}」——改成“为什么明明 Y，却 X？”")
        m = b.get("mechanism") or []
        if m and not 3 <= len(m) <= 6: warns.append(f"机制链有 {len(m)} 步，建议 3–6 步")
    if not 6 <= len(scenes) <= 9: warns.append(f"场景数 {len(scenes)}，60 秒短视频建议 6–9 个")

    says_all = []
    for i, sc in enumerate(scenes):
        says = [clean(ln.get("say") or ln.get("sub", "")) for ln in sc.get("lines", [])]
        subs = [ln.get("sub") or ln.get("say", "") for ln in sc.get("lines", [])]
        says_all.append(" ".join(says))
        n = sum(len(s) for s in says)
        if n > SCENE_MAX: errs.append(f"场景 {i} {sc.get('id','')}：{n} 字 > {SCENE_MAX}，配音会含糊，拆成两个场景或删字")
        if sc.get("pace") not in PACES: errs.append(f"场景 {i}: pace 只能是 brisk / normal / slow")
        for j, (say, sub) in enumerate(zip(says, subs)):
            tag = f"场景 {i} 第 {j+1} 句"
            if len(say) > LINE_MAX: warns.append(f"{tag} {len(say)} 字，口语一句建议 ≤ {LINE_MAX} 字：「{say}」")
            for w in re.findall(r"[A-Za-z][A-Za-z0-9]*", say):
                if w.upper() not in ACRONYMS: warns.append(f"{tag} 朗读文本里有英文「{w}」，确认读法或改中文")
            if re.search(r"[0-9%$]", say): warns.append(f"{tag} 朗读文本里有阿拉伯数字或符号，改成汉字读法（say 字段）：「{say}」")
            for w in banned:
                if w in say or w in sub: errs.append(f"{tag} 含合规禁用词「{w}」")
            a = set(clean(sub)) - set("，。？！：；、 【】"); c = set(say) - set("，。？！：；、 ")
            if a and len(a & c) / len(a) < 0.45: warns.append(f"{tag} 字幕和朗读差别很大，确认是同一句话：「{sub}」/「{say}」")

    text = "".join(says_all)
    est = len(text) / CHARS_PER_SEC + 0.6 * len(scenes)
    tgt = b.get("target_sec", 60)
    if est > tgt * 1.15: warns.append(f"预计 {est:.0f} 秒，比目标 {tgt} 秒长，先删字（不要加速）")
    # two-sided money examples
    gains = [s for s in says_all if GAIN.search(s) and NUM.search(s)]
    losses = [s for s in says_all if LOSS.search(s) and NUM.search(s)]
    if rules.get("two_sided_examples") and gains and not losses:
        errs.append("只有盈利算例没有亏损算例：同一个数字两个方向都要算")
    # profile requirements: "last" = last scene (say + sub + every field) + top-level disclaimer; "all" = whole script
    disc = d.get("disclaimer") or ""
    if disc:
        for w in banned:
            if w in disc: errs.append(f"disclaimer 含合规禁用词「{w}」")
    last = (says_all[-1] + json.dumps(scenes[-1], ensure_ascii=False)) if scenes else ""
    every = json.dumps(scenes, ensure_ascii=False)
    for r in prof.get("require", []):
        hay = (last if r.get("where", "all") == "last" else every) + "\n" + disc
        if not re.search(r["pattern"], hay, re.S):
            (errs if r.get("level") == "error" else warns).append(r.get("hint") or f"缺少 {r['id']}")
    if b.get("brand"):
        for n in prof.get("brand_notes", []): warns.append("品牌内容：" + n)
    # hidden variable carried through; ending returns to the hook; one analogy
    hk = b.get("hidden_key")
    if hk:
        k = sum(1 for s in says_all if hk in s)
        if k < 3: warns.append(f"隐藏变量「{hk}」只在 {k} 个场景出现，建议贯穿 ≥ 3 个场景")
    else: warns.append("brief.hidden_key 未填：写隐藏变量的关键词，用来检查它是否贯穿全片")
    hook = b.get("hook_key")
    if hook:
        if not any(hook in s for s in says_all[-2:]): warns.append(f"结尾没有回到开头的「{hook}」：最后两个场景里回应开头的问题")
    else: warns.append("brief.hook_key 未填：写开头钩子的关键词，用来检查结尾是否回应")
    ak = b.get("analogy_key")
    if ak and sum(1 for s in says_all if ak in s) < 2: warns.append(f"类比「{b.get('analogy')}」只出现一次，台词里至少再用一次")
    # numbers need a source or an 'example' label
    if NUM.search(text) and not b.get("facts"):
        warns.append("文案里有数字，但 brief.facts 为空：每个数字标明是举例（example）还是有来源（sourced + source + checked）")
    for f in b.get("facts", []) or []:
        if f.get("type") == "sourced" and not (f.get("source") and f.get("checked")):
            errs.append(f"facts「{f.get('claim')}」标为 sourced，但缺 source 或 checked 日期")

    print(f"{len(scenes)} 个场景，{len(text)} 字，预计约 {est:.0f} 秒（目标 {tgt} 秒）｜合规 profile：{prof['name']}")
    for e in errs: print("错误:", e)
    for w in warns: print("提醒:", w)
    if not errs and not warns: print("通过")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
