#!/usr/bin/env python3
"""Check every skills/<name>/SKILL.md: frontmatter present, name matches the folder, description
non-empty and ≤ 1024 characters, and every relative path a SKILL.md mentions in backticks exists somewhere inside the skill.
usage: python3 tests/check_skills.py        exit code 1 on any problem"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m: return None
    fm, key = {}, None
    for ln in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_-]+):\s*(.*)$", ln)
        if km:
            key, val = km.group(1), km.group(2).strip()
            fm[key] = "" if val in (">", "|", ">-", "|-") else val.strip('"').strip("'")
        elif key: fm[key] = (fm[key] + " " + ln.strip()).strip()
    return fm


def main():
    errs = []
    for name in sorted(os.listdir(SKILLS)):
        d = os.path.join(SKILLS, name); p = os.path.join(d, "SKILL.md")
        if not os.path.isdir(d): continue
        if not os.path.exists(p): errs.append(f"{name}: 没有 SKILL.md"); continue
        text = open(p, encoding="utf-8").read(); fm = frontmatter(text)
        if fm is None: errs.append(f"{name}: SKILL.md 缺少 --- frontmatter ---"); continue
        if fm.get("name") != name: errs.append(f"{name}: frontmatter name「{fm.get('name')}」与目录名不一致")
        desc = fm.get("description", "")
        if not desc: errs.append(f"{name}: description 为空")
        elif len(desc) > 1024: errs.append(f"{name}: description {len(desc)} 字符，超过 1024")
        # paths like `references/x.md` or `scripts/y.py` written in backticks must exist in the skill
        for ref in sorted(set(re.findall(r"`((?:references|reference|scripts|templates|compliance|assets)/[\w./-]+\.\w+)`", text))):
            # scripts run inside a copied working project (e.g. anything2explainer/template/) also count
            if not any(os.path.join(r, f).endswith(os.sep + ref.replace("/", os.sep)) for r, _, fs in os.walk(d) for f in fs):
                errs.append(f"{name}: SKILL.md 提到的 {ref} 不存在")
        print(f"ok  {name:<26} description {len(desc)} 字符")
    for e in errs: print("错误:", e)
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
