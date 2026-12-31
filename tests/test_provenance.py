"""No live providers. Check the AI-only publication path from receipts to PDF."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli, demo, mathphys, paper, policy, provenance as p
from pwo.common import Stop, digest, read, write
from pwo.mathphys import engine, example, render


class Disclosure(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()/"paper"
        self.pub = dict(mode="ai-only", manuscript_id="GTT-001", version="v2")

    def cli(self, *args):
        with patch("sys.argv", ["pwo", *map(str,args)]):
            self.assertEqual(cli.main(), 0)

    def test_series_identifier_and_legacy_identifier(self):
        for key in ("GTT-QIN-001","GTT-001"):
            self.assertTrue(p.enabled(dict(self.pub,manuscript_id=key)))
        for key in ("GTT-QIN-01","GTT-QIN/001","GTT-abc-001","GTT-QIN-001-v2"):
            with self.assertRaises(Stop):
                p.enabled(dict(self.pub,manuscript_id=key))

    def test_polish_is_explicit_and_preserves_sources(self):
        source = self.root.parent/"source.tex"
        source.write_text(r"\section{Introduction}What can a measurement tell us?",encoding="utf8")
        old = digest(source)
        self.cli("intake", self.root, "--profile", "mathematical-physics", "--venue", "CMP",
                 "--goal", "polish", "--source", source, "--publication-mode", "ai-only",
                 "--manuscript-id", "GTT-001", "--manuscript-version", "v2")
        self.assertEqual(digest(source), old)
        self.assertEqual(read(self.root/"project.json")["publication"], self.pub)
        side = self.root/"intake/ai-disclosure"
        self.assertTrue(read(side/"provenance.json")["manuscript"]["imported"])
        self.assertIn("Original generation", (side/"disclosure.tex").read_text(encoding="utf8"))
        self.assertFalse((side/"review/report.md").exists())

    def test_first_live_or_polish_choice_and_noninteractive_fallback(self):
        args = SimpleNamespace(goal="polish")
        with patch("sys.stdin.isatty",return_value=True), patch("sys.stdout.isatty",return_value=True):
            with patch("builtins.input",return_value="ai-only") as ask:
                self.assertEqual(p.choose({}, args)["mode"],"ai-only")
                self.assertEqual(p.choose(self.pub, args),self.pub)
                ask.assert_called_once()
            with patch("builtins.input",side_effect=EOFError):
                self.assertFalse(p.enabled(p.choose({}, args)))

    def test_recorded_ml_calls_exclude_chats_and_prompts(self):
        cycle = self.root/"cycles/0004"
        trace = cycle/"work/model-calls"
        trace.mkdir(parents=True)
        p.log_ml(cycle/"snapshot/visuals","figure-maker","astra-max",{"prompt":"private"}, {"text":"reply"})
        p.log_ml(cycle/"snapshot","writer","neon",{"prompt":"private"}, {"text":"reply"})
        p.log_ml(cycle/"snapshot","writer","astra",{"draft_to_revise":{}}, {"text":"reply"})
        rows = [read(v) for v in trace.glob("*.json")]
        self.assertEqual({r["duty"] for r in rows},{"figure-maker","prose","revision"})
        self.assertNotIn("private",str(rows))
        self.assertNotIn("reply",str(rows))

    def test_no_hardcoded_models_or_unearned_checks(self):
        record = p.build(self.pub, "Title", [p.contribution("outline","astra",{},"a")],
                         profile="CMP",mode="example")
        tex = p.disclosure(record)
        for s in ("Scripted example", "Not run", "GTT-001", "provisional"):
            self.assertIn(s,tex)
        for s in ("Astra", "Opus", "Neon", "author reviewed"):
            self.assertNotIn(s,tex)
        self.assertNotIn("Grand Tensor AI",paper.ai_use_statement({}))
        self.assertNotIn("Grand Tensor AI",paper.ai_use_statement(dict(mode="human-reviewed")))
        self.assertNotIn("scientific provenance",policy.review_text(tex))
        for config in [dict(self.pub,version="cycle-3"),dict(self.pub,manuscript_id="bad")]:
            with self.assertRaises(Stop):
                p.enabled(config)
        with self.assertRaises(Stop):
            render.article(dict(byline=dict(author="Existing author"),publication=self.pub), {}, {})

    def test_mixed_calls_and_machine_evidence(self):
        tasks = [("branch","astra-math",{}),("outline","astra",{}), ("abstract","neon",{}),
                 ("mathematics","astra",dict(previous={})), ("audit","astra-math",dict(lens="rigor",article=True)),
                 ("audit","opus",dict(lens="physics",article=True)), ("audit","opus",dict(lens="novelty",article=True))]
        calls = [p.contribution(r,m,t,str(i)) for i,(r,m,t) in enumerate(tasks)]
        pub = dict(self.pub, report_url="https://example.org/v2/report",archive_url="https://example.org/v2/materials")
        f = self.root/"coverage.json"
        write(f,dict(toolchain="leanprover/lean4:v4.37.1",claims={"x":dict(status="verified",axioms=[]),
                                                       "y":dict(status="context")}, pending=[]))
        reports = {"rigor":dict(verdict="REVISE", findings="Check the domain.", tasks=["Domain"])}
        record = p.build(pub,"Paper",calls+calls,profile="ATMP",mode="mixed",reports=reports,
                         coverage=p.lean_record(f),tasks=["Domain"])
        self.assertEqual(len(record["contributions"]),len(calls))
        self.assertEqual(record["review"]["model_overlap"],"overlapping models")
        tex = p.disclosure(record)
        for url in (p.REPO, pub["report_url"], pub["archive_url"], "mailto:" + p.CONTACT):
            self.assertIn(r"\url{" + url + "}", tex)
        self.assertNotIn(r"\href{",tex)
        self.assertIn("Verification records & Link pending",tex)
        self.assertIn("1 checked declaration",tex)
        self.assertIn("Claude Opus 5.6 (novelty, physics)", tex)
        self.assertNotIn("Gemini 4 Carbon",tex)
        self.assertEqual(tex.count("GPT-6.3 Astra"),3)
        p.save(self.root, record, reports)
        self.assertIn("Check the domain.",(self.root/"review/report.md").read_text(encoding="utf8"))
        self.assertIn("mp_x",(self.root/"verification/README.md").read_text(encoding="utf8"))
        self.assertEqual(record["release"]["sha256"]["disclosure.tex"],digest(self.root/"disclosure.tex"))

    def test_visible_release_links_preserve_status_and_validation(self):
        pub = dict(self.pub, report_url="https://example.org/report", verification_url=policy.PLACEHOLDER,
                   code_url="https://example.org/project_code")
        record = p.build(pub, "Title", [], profile="CMP", mode="codex-only")
        tex = p.disclosure(record)
        self.assertIn("Scientific review report & Unconfirmed", tex)
        self.assertNotIn(pub["report_url"], tex)
        self.assertIn("Verification records & Link pending", tex)
        self.assertIn(r"Reproducibility materials & \url{https://example.org/project_code}", tex)
        record["release"]["verification_url"] = r"https://example.org/}\input{bad}"
        with self.assertRaises(Stop):
            p.disclosure(record)

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"), "Requires TeX and Poppler")
    def test_full_urls_survive_table_wrapping_in_pdf(self):
        base = "https://example.org/grand_tensor_theory/GTT-001/releases/v2/"
        pub = dict(self.pub, report_url=base+"review/scientific_review_report.pdf",
                   verification_url=base+"verification/verification_records/",
                   archive_url=base+"reproducibility/source_materials/")
        calls = [p.contribution("audit","astra",dict(article=True,lens="rigor"),"test")]
        record = p.build(pub, "Title", calls, profile="CMP", mode="codex-only", reports={"rigor":{}})
        article = dict(title="Title", abstract="Example.", publication=pub, provenance=record, figures=[],
                       units=[dict(kind="introduction",heading="Introduction",paragraphs=["Example."])])
        render.compile_paper(self.root, article, {}, {})
        self.assertFalse(read(self.root/"layout.json")["overfull"])
        pdf = subprocess.check_output(["pdftotext","-raw",str(self.root/"main.pdf"),"-"],encoding="utf8")
        for url in (p.REPO, "mailto:"+p.CONTACT, pub["report_url"], pub["verification_url"], pub["archive_url"]):
            self.assertIn(url, "".join(pdf.split()))

    def test_codex_only_and_cached_results(self):
        cfg = dict(venue="CMP",publication=self.pub)
        with patch("pwo.agents.auth"),patch("pwo.agents.invoke",return_value={"ok":True}) as invoke:
            for cached in (False,True):
                s = engine.Session(self.root,cfg,self.root/"work",live=True,codex_only=True)
                s.ask("abstract",{},model="neon")
                s.ask("audit",dict(article=True,lens="physics"),model="opus")
                self.assertTrue(all(row["reused"]==cached for row in s.contributions))
                models, overlap = p.model_record(s.contributions)
                self.assertEqual(overlap,"same-model")
                self.assertEqual([m["configured_id"] for m in models],["gpt-6.3-astra"])
            self.assertEqual(invoke.call_count,2)

    def test_ml_panel_claim_trace_and_objections(self):
        reports = {role:demo.reply(role) for role in ("theory","novelty","empirical")}
        calls = [p.contribution(role,"astra",{},role) for role in (*reports,"writer")]
        record = p.build(self.pub,"ML article",calls,profile="machine-learning",mode="codex-only",reports=reports)
        p.save(self.root,record,reports)
        report = (self.root/"review/report.md").read_text(encoding="utf8")
        for response in reports.values():
            self.assertIn(response["claims"][0]["evidence"],report)
            self.assertIn(response["challenges"][0],report)
        self.assertIn("same-model", report)

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"Requires TeX")
    def test_reviewed_record_matches_selected_cycle(self):
        self.cli("init",self.root,"--profile","mathematical-physics","--venue","CMP",
                 "--idea","Which quantities are invariant?", "--formalization","off",
                 "--publication-mode","ai-only","--manuscript-id","GTT-007","--manuscript-version","v2")
        def reply(model,prompt,cwd,retry):
            if prompt.startswith(("Independent retrospective","Reconcile the independent retrospective")):
                return dict(brief="Retain the invariant.",
                            reviews={k:dict(finding="pair",placement="retained",reason="Same invariant.")
                                     for k in json.loads(prompt.splitlines()[-1])["sources"]})
            role = prompt.split("\nYour role is ")[1].splitlines()[0]
            return example.answer(role,json.loads(prompt.splitlines()[-1]))
        with patch("pwo.agents.auth"), patch("pwo.agents.invoke",side_effect=reply):
            mathphys.run(self.root,"consolidate",live=True,allow_agy=True)
            result = mathphys.run(self.root,live=True,allow_agy=True)
        out = Path(result["output"])/"manuscript"
        record = read(out/"provenance.json")
        self.assertEqual(record["orchestrator"]["cycle"],"0002")
        self.assertEqual(record["orchestrator"]["verdict"],result["verdict"])
        self.assertEqual(record["manuscript"]["version"],"v2")
        self.assertEqual(len(record["models"]),3)
        self.assertTrue(record["review"]["manuscript_review"])
        self.assertTrue(any(c["reused"] and c["role"]=="synthesis" for c in record["contributions"]))
        self.assertEqual(record["release"]["sha256"]["paper/main.pdf"],digest(out/"paper/main.pdf"))
        self.assertEqual(len(record["review"]["automated"]),4)
        self.assertIn("GTT-007",(out/"paper/main.tex").read_text(encoding="utf8"))
        self.assertFalse(read(out/"paper/layout.json")["overfull"])
        cli.verify(self.root, None)
