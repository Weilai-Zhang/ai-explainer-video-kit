#!/usr/bin/env python3
"""Unit tests for finance-shorts-explainer's lint_script.py and its compliance profiles.
usage: python3 -m unittest discover -s tests -v"""
import copy, json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "finance-shorts-explainer")
LINT = os.path.join(SKILL, "scripts", "lint_script.py")
EXAMPLE = json.load(open(os.path.join(SKILL, "templates", "cfd_script.json"), encoding="utf-8"))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import lint_script  # noqa: E402


def run(doc, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False); p = f.name
    try:
        r = subprocess.run([sys.executable, LINT, p, *args], capture_output=True, text=True)
        return r.returncode, r.stdout
    finally: os.remove(p)


class Profiles(unittest.TestCase):
    def test_every_profile_loads(self):
        for f in os.listdir(os.path.join(SKILL, "compliance")):
            prof = lint_script.load_profile(f[:-5])
            self.assertEqual(prof["name"], f[:-5])
            for r in prof["require"]:
                self.assertIn(r.get("where", "all"), ("all", "last")); self.assertIn(r["level"], ("error", "warn"))

    def test_extends_merges(self):
        asic = lint_script.load_profile("asic"); base = lint_script.load_profile("generic")
        self.assertTrue(set(base["banned"]) <= set(asic["banned"]))
        self.assertIn("低风险", asic["banned"])
        ids = [r["id"] for r in asic["require"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual({r["id"]: r for r in asic["require"]}["disclaimer"]["level"], "error")

    def test_example_passes_all_profiles(self):
        for name in ("generic", "general", "asic", "fca"):
            code, out = run(EXAMPLE, "--profile", name)
            self.assertEqual(code, 0, f"{name}:\n{out}")
            self.assertIn(f"合规 profile：{name}", out)

    def test_unknown_profile(self):
        self.assertEqual(run(EXAMPLE, "--profile", "nope")[0], 2)


class Rules(unittest.TestCase):
    def doc(self): return copy.deepcopy(EXAMPLE)

    def test_banned_word(self):
        d = self.doc(); d["scenes"][0]["lines"][0]["say"] += "稳赚不赔"
        code, out = run(d); self.assertEqual(code, 1); self.assertIn("稳赚", out)
        self.assertEqual(run(d, "--profile", "general")[0], 0)        # non-finance profile has no banned list

    def test_asic_extra_banned_word(self):
        d = self.doc(); d["scenes"][1]["lines"][0]["say"] += "低风险"
        self.assertEqual(run(d)[0], 0)
        self.assertEqual(run(d, "--profile", "asic")[0], 1)

    def test_missing_risk_warning(self):
        d = self.doc(); d["disclaimer"] = "本视频不构成投资建议"
        d["scenes"][-1]["lines"] = [{"say": "回到开头，答案就是保证金。", "sub": "答案就是【保证金】"}]
        code, out = run(d); self.assertEqual(code, 1); self.assertIn("风险提示", out)

    def test_gain_only_example(self):
        d = self.doc()
        d["scenes"] = [{"id": f"s{i}", "lines": [{"say": "黄金涨了一点，你就赚一百美元。", "sub": "涨了就赚【100美元】"}]} for i in range(6)]
        d["scenes"][-1]["lines"].append({"say": "杠杆产品有风险。", "sub": "杠杆产品有风险"})
        code, out = run(d); self.assertEqual(code, 1); self.assertIn("只有盈利算例", out)
        self.assertNotIn("只有盈利算例", run(d, "--profile", "general")[1])

    def test_disclaimer_levels(self):
        d = self.doc(); d.pop("disclaimer")
        code, out = run(d); self.assertEqual(code, 0); self.assertIn("不构成投资建议", out)   # warn in generic
        self.assertEqual(run(d, "--profile", "asic")[0], 1)                                  # error in asic

    def test_fca_standard_warning(self):
        d = self.doc(); d["scenes"][-1]["lines"][-1] = {"say": "杠杆会放大亏损。", "sub": "杠杆会放大亏损", "tone": "warn"}
        self.assertEqual(run(d)[0], 0)
        code, out = run(d, "--profile", "fca"); self.assertEqual(code, 1); self.assertIn("COBS 22.5", out)

    def test_profile_from_brief(self):
        d = self.doc(); d["brief"]["compliance"] = "asic"
        self.assertIn("合规 profile：asic", run(d)[1])
        self.assertIn("合规 profile：fca", run(d, "--profile", "fca")[1])     # CLI wins

    def test_brand_notes(self):
        d = self.doc(); d["brief"]["brand"] = "Example Broker"
        self.assertIn("品牌内容", run(d, "--profile", "fca")[1])


if __name__ == "__main__":
    unittest.main()
