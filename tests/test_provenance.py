"""No live providers. Check the AI-only publication path from receipts to PDF."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from pwo import __main__ as cli, agents, demo, mathphys, paper, policy, provenance as p, team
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
        self.assertFalse((side/"alphaxiv/metadata.json").exists())
        self.assertNotIn("Aurelien Pelissier", (side/"attribution.tex").read_text(encoding="utf8"))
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

    def test_grand_tensor_author_defaults_and_explicit_choices(self):
        args = SimpleNamespace(command="init")
        for settings in (dict(manuscript_id="GTT-QIN-002"), dict(programme="Grand Tensor Theory"),
                         dict(project_url=p.GRAND_TENSOR),
                         dict(paper_folder_url=p.GRAND_TENSOR+"/tree/main/papers/next")):
            pub = p.choose(settings, args)
            self.assertTrue(p.enabled(pub))
            self.assertEqual(p.pdf_author(pub=pub), "Grand Tensor AI, Aurelien Pelissier")
            self.assertFalse(p.enabled(p.choose(dict(settings,mode="human-reviewed"), args)))
        for pub in (dict(mode="ai-only", manuscript_id="BED-002"),
                    dict(self.pub, ai_byline="Existing byline")):
            record = p.build(pub, "Example", [], profile="CMP", mode="mixed")
            self.assertNotIn("alphaxiv", record["release"])
            self.assertNotIn("Aurelien Pelissier", p.byline(record))
            self.assertEqual(p.pdf_author(record), "")
        self.assertNotIn("mode",p.choose({"manuscript_id":"GTT-001"},SimpleNamespace(resume=True)))
        self.assertNotIn("mode",p.choose({"manuscript_id":"GTT-001"},SimpleNamespace(review_only=True)))

    def test_imported_and_legacy_ml_candidates_keep_original_byline(self):
        original = dict(self.pub, preserve_byline=True)
        for imported in (False, True):
            folder = self.root/str(imported)
            snap = folder/"snapshot"
            source = snap/"paper/main.tex"
            write(source, r"\author{" + p.byline(pub=original) + "}\n" + paper.ai_use_statement(original))
            write(snap/"paper"/paper.STYLE.name,"Style")
            write(snap/"editorial/input.json",dict(draft=dict(title="Existing study")))
            with patch.object(paper,"compile_pdf"):
                p.finish_ml(folder,self.pub,"fixture",dict(verdict="REVISE"),{},imported)
            output = folder/"publication"
            self.assertNotIn("Aurelien Pelissier",(output/"paper/main.tex").read_text(encoding="utf8"))
            self.assertFalse((output/"alphaxiv/metadata.json").exists())

    def test_grand_tensor_pdf_and_alphaxiv_share_order_not_markup(self):
        expected = ["Grand Tensor AI", "Aurelien Pelissier"]
        for profile in ("CMP", "ATMP", "machine-learning", "nature-portfolio"):
            with self.subTest(profile=profile):
                record = p.build(self.pub, "A study", [], profile=profile, mode="mixed")
                self.assertEqual(record["manuscript"]["human_authors"],expected[1:])
                self.assertEqual(record["review"]["human_status"],"none")
                for current in (None,record):
                    line = p.byline(current,self.pub)
                    self.assertTrue(line.startswith(r"\textbf{Grand Tensor AI}\thanks{"))
                    self.assertIn(r"\pageref*{pwo:provenance}",line)
                    self.assertIn(r"}, \textbf{Aurelien Pelissier}",line)
                    self.assertEqual(p.pdf_author(current,self.pub),", ".join(expected))
                    text = paper.ai_use_statement(self.pub,current)
                    self.assertEqual(text.count(r"\label{pwo:provenance}"),1)
                folder = self.root/profile
                dest = folder/"alphaxiv/metadata.json"
                p.save(folder,record)
                self.assertEqual(read(dest),dict(authors=expected))
                self.assertEqual(record["release"]["sha256"]["alphaxiv/metadata.json"],digest(dest))
                extras = dict(title="A study",abstract="An abstract.",ai_disclosure={"tools":[]})
                write(dest,dict(extras,authors=[]))
                p.save(folder,record)
                self.assertEqual(read(dest),dict(extras,authors=expected))
                self.assertEqual(read(folder/"provenance.json")["release"]["alphaxiv"],dict(authors=expected))

    def test_conference_and_nature_renderers_use_the_shared_author_line(self):
        from pwo import evidence
        from pwo.cycle import SAMPLE
        from pwo.nature import writing
        config = read(SAMPLE/"project.json")
        metrics = evidence.extract(SAMPLE/"inputs",config["metrics"])
        sections = ("abstract", "introduction", "discussion", "supplementary")
        article = dict(title="A result", outline=dict(results=[],methods=[],supplements=[]),
                       sections={s:["Example text."] for s in sections},leads={s:[""] for s in sections})
        for final in (False, True):
            record = p.build(self.pub,"A result",[],profile="machine-learning",mode="fixture") if final else None
            paper.render(self.root, demo.reply("writer"), metrics, config["references"],
                         tables=config["tables"], publication=self.pub, record=record)
            ml = (self.root/"main.tex").read_text(encoding="utf8")
            record = p.build(self.pub,"A result",[],profile="nature-portfolio",mode="example") if final else None
            nature, _ = writing.compose(article, dict(references={}), "", self.pub, record)
            for tex in (ml,nature):
                self.assertEqual(tex.count(r"\thanks{Grand Tensor AI"),1)
                self.assertEqual(tex.count(r"\label{pwo:provenance}"),1)
                self.assertIn("pdfauthor={Grand Tensor AI, Aurelien Pelissier}",tex)
            self.assertIn(r"{\normalsize Grand Tensor AI, Aurelien Pelissier}",nature)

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
        for url in (p.REPO, pub["archive_url"]):
            self.assertIn(r"\url{" + url + "}", tex)
        self.assertIn(r"Independent AI review & \href{https://example.org/v2/report}{Referee reports}", tex)
        self.assertIn(r"\href{mailto:" + p.CONTACT + "}", tex)
        self.assertEqual(record["review"]["open_issues"], ["Domain"])
        self.assertNotIn("Verification records", tex)
        self.assertIn("1 checked declaration",tex)
        self.assertIn("Claude Opus 5.6 (novelty, physics)", tex)
        self.assertNotIn("Gemini 4 Carbon",tex)
        self.assertEqual(tex.count("GPT-6.3 Astra"),3)
        p.save(self.root, record, reports)
        self.assertIn("Check the domain.",(self.root/"review/report.md").read_text(encoding="utf8"))
        self.assertIn("## Outstanding issues\n\n- Domain", (self.root/"review/report.md").read_text(encoding="utf8"))
        self.assertIn("mp_x",(self.root/"verification/README.md").read_text(encoding="utf8"))
        self.assertEqual(record["release"]["sha256"]["disclosure.tex"],digest(self.root/"disclosure.tex"))

    def test_grand_tensor_disclosure_is_one_standard_paragraph(self):
        pub = dict(self.pub, prior_contributions="The investigator supplied the question and two proofs.")
        gtt = r"\href{" + p.GRAND_TENSOR + "}{Grand Tensor Theory}"
        expected = (
            r"{\def\UrlBreaks{\do\/}\def\UrlBigBreaks{\do\/}"
            r"This manuscript was generated by the \texttt{paper-writer-orchestrator} "
            r"(\url{https://github.com/AI-MathPhys/paper-writer-orchestrator}) as part of the "
            r"Grand Tensor Theory programme (\url{https://github.com/AI-MathPhys/grand-tensor-theory}). "
            "Aurélien Pélissier, who maintains the software, formulated the research question and "
            "oversaw the research but did not review the manuscript. Questions about this manuscript, "
            "Paper Writer Orchestrator or the Grand Tensor Theory programme are welcome and may be "
            r"addressed to Aurélien Pélissier at \href{mailto:aurelien.pelissier.38@gmail.com}"
            r"{\nolinkurl{aurelien.pelissier.38@gmail.com}}.}")
        calls = [p.contribution("outline","astra",{},"a"),
                 p.contribution("audit","astra",dict(article=True,lens="rigor"),"b")]
        for profile in ("CMP","ATMP","machine-learning","nature-portfolio"):
            with self.subTest(profile=profile):
                r = p.build(pub,"Title",calls,profile=profile,mode="mixed",reports={"rigor":{}})
                self.assertIn(gtt,p.byline(pub=pub))
                self.assertIn(gtt,p.byline(r))
                prose = p.disclosure(r).split(r"\medskip")[0].strip().split("\n\n")
                self.assertEqual(prose, [r"\section*{AI generation and scientific provenance}\label{pwo:provenance}", expected])
                self.assertEqual(r["manuscript"]["prior_contributions"], pub["prior_contributions"])
                self.assertEqual(r["review"]["model_overlap"], "same-model")
                r["review"]["manuscript_review"] = False
                self.assertIn("Scientific review report & Unconfirmed", p.disclosure(r))
                self.assertIn(expected,p.disclosure(r))
                for mode, imported in (("example",False),("mixed",True)):
                    other = p.build(pub,"Title",[],profile=profile,mode=mode,imported=imported)
                    self.assertNotIn(expected,p.disclosure(other))

    def test_visible_release_links_preserve_status_and_validation(self):
        pub = dict(self.pub, report_url="https://example.org/report", verification_url=policy.PLACEHOLDER,
                   code_url="https://example.org/project_code")
        record = p.build(pub, "Title", [], profile="CMP", mode="codex-only")
        tex = p.disclosure(record)
        self.assertIn("Independent AI review & Unconfirmed", tex)
        self.assertNotIn(pub["report_url"], tex)
        self.assertNotIn("Verification records", tex)
        self.assertIn(r"Reproducibility materials & \url{https://example.org/project_code}", tex)
        record["release"]["verification_url"] = r"https://example.org/}\input{bad}"
        with self.assertRaises(Stop):
            p.disclosure(record)

    def test_paper_folder_links_across_tracks_and_explicit_overrides(self):
        folder = "https://github.com/example/programme/tree/main/papers/one"
        root = folder.replace("/tree/", "/blob/")
        pub = dict(self.pub, paper_folder_url=folder+"/")
        calls = [p.contribution("audit","astra",dict(article=True,lens="rigor"),"a")]
        for profile in ("CMP", "ATMP", "machine-learning", "nature-portfolio"):
            record = p.build(pub, "Title", calls, profile=profile, mode="mixed", reports={"rigor":{}})
            tex = paper.ai_use_statement(pub, record)
            self.assertIn(r"Research programme & \url{" + p.GRAND_TENSOR + "}", tex)
            self.assertIn(r"Project folder & \href{" + folder + "}{one}", tex)
            self.assertEqual(record["release"]["project_url"],folder)
            for key, path in (("report_url","review/report.md"), ("verification_url","verification/README.md")):
                self.assertEqual(record["release"][key], root+"/"+path)
            self.assertIn(r"Scientific review report & \url{" + root+"/review/report.md}", tex)
            self.assertNotIn("Independent AI review", tex)
            self.assertNotIn("/verification/", tex)
            self.assertIn(r"Paper Writer Orchestrator & \url{" + p.REPO + "}", tex)
            referee = dict(pub, report_url=root+"/review/report.pdf")
            record = p.build(referee, "Title", calls, profile=profile, mode="mixed", reports={"rigor":{}})
            tex = paper.ai_use_statement(referee, record)
            self.assertIn(r"Independent AI review & \href{" + referee["report_url"] + r"}{Referee reports (PDF)}\\", tex)
            self.assertEqual(tex.count("/review/report"), 1)
            self.assertNotIn("/verification/", tex)
            self.assertNotIn("Verification records", tex)
            self.assertEqual(record["release"]["verification_url"], root+"/verification/README.md")
        draft = p.build(pub, "Title", [], profile="CMP", mode="example")
        self.assertNotIn("/review/report.md",p.disclosure(draft))
        override = dict(pub, mode="human-reviewed", report_url="https://example.org/report.pdf")
        tex = paper.ai_use_statement(override)
        for url in (p.REPO, override["report_url"]):
            self.assertIn(r"\url{"+url+"}", tex)
        self.assertNotIn("/verification/", tex)
        self.assertNotIn("Verification records", tex)
        self.assertNotIn("/review/report.md", tex)
        self.assertNotIn("Grand Tensor AI", tex)
        for bad in (folder+"/../other", folder+"?token=private", folder.replace("tree","blob"),
                    folder.replace("github.com","github.com.example.org")):
            with self.assertRaises(Stop):
                p.release_links(dict(pub,paper_folder_url=bad))

    def test_release_link_flags_persist_per_project(self):
        folder = "https://github.com/example/paper/tree/main"
        self.cli("init", self.root, "--project-url","https://example.org/lab","--paper-folder-url", folder, "--report-url",
                 "https://example.org/report.pdf", "--verification-url", "https://example.org/checks")
        pub = read(self.root/"project.json")["publication"]
        self.assertEqual(pub["paper_folder_url"],folder)
        self.assertEqual(pub["project_url"],"https://example.org/lab")
        self.assertEqual(pub["report_url"],"https://example.org/report.pdf")
        self.assertEqual(pub["verification_url"],"https://example.org/checks")
        text=paper.ai_use_statement(pub)
        self.assertIn(r"\url{https://example.org/lab}",text)
        self.assertIn(r"\url{"+folder+"}",text)
        self.assertNotIn(p.GRAND_TENSOR,text)

    def test_new_and_legacy_record_headings_stay_out_of_review(self):
        for heading in ("Research and review record", "Research and verification record"):
            self.assertTrue(policy.reserved_heading(heading))
            tex = "\\section*{" + heading + "}\nAdministrative note\n\\appendix\nProof"
            self.assertEqual(policy.review_text(tex), "\\appendix\nProof")

    def test_project_link_and_session_details(self):
        for bad in ("https://example.org/../test","https://example.org/x?token=private",
                    r"https://example.org/}\input{private}","file:///local"):
            with self.assertRaises(Stop):
                p.release_links(dict(project_url=bad))
        pub=dict(self.pub, project_url="https://example.org/public")
        for profile in ("CMP","ATMP","nature-portfolio","machine-learning"):
            calls=[p.contribution("audit","astra",dict(article=True,lens=lens),str(i))
                   for i,lens in enumerate(("prior reviews of rounds 1--18","all 20 sessions","rigor"))]
            record=p.build(pub,"Title",calls,profile=profile,mode="mixed",cycle=72,round_id=20)
            table=p.disclosure(record).split("Research and review record")[1]
            self.assertIn("https://example.org/public",table)
            self.assertIn("rigor",table)
            self.assertIn("GPT-6.3 Astra",table)
            self.assertNotRegex(table,r"sessions|rounds|cycles|1--18")
            self.assertEqual(record["orchestrator"]["round"],20)
            self.assertIn("all 20 sessions",[c["duty"] for c in record["contributions"]])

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
        annotations = subprocess.check_output(["pdfinfo","-url",str(self.root/"main.pdf")], encoding="utf8")
        self.assertIn("Grand Tensor AI",pdf.split("Introduction")[0])
        self.assertIn("Aurelien Pelissier",pdf.split("Introduction")[0])
        self.assertIn("See page 2 for each author", " ".join(pdf.split()))
        info = subprocess.check_output(["pdfinfo",str(self.root/"main.pdf")],encoding="utf8")
        self.assertRegex(info,r"Author:\s+Grand Tensor AI, Aurelien Pelissier")
        self.assertIn("mailto:"+p.CONTACT, annotations)
        self.assertIn(p.CONTACT, "".join(pdf.split()))
        for url in (p.GRAND_TENSOR, p.REPO, pub["archive_url"]):
            self.assertIn(url, "".join(pdf.split()))
            self.assertIn(url, annotations)
        self.assertIn("Independent AI review Referee reports (PDF)", " ".join(pdf.split()))
        self.assertEqual(annotations.count(pub["report_url"]), 1)
        self.assertNotIn(pub["verification_url"], annotations)
        self.assertNotIn("verification records", " ".join(pdf.lower().split()))
        self.assertNotIn("verification_records", "".join(pdf.split()))
        self.assertGreaterEqual(annotations.count(p.GRAND_TENSOR),3)
        self.assertGreaterEqual(annotations.count(p.REPO),2)
        prose = pdf.split("Research and review record")[0]
        self.assertIn("This manuscript was generated by the paper-writer-orchestrator", " ".join(prose.split()))
        for url in (p.REPO,p.GRAND_TENSOR):
            self.assertIn("("+url+")","".join(prose.split()))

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

    def test_gemini_pro_next_aliases_render_as_gemini_4_neon(self):
        from pwo import paper, referees, release
        from pwo.formal import fingerprint
        for alias in ("auto", "gemini-pro-next", "Gemini Pro Next", "gemini-4-neon", "gemini-4-neon-2-xhigh"):
            self.assertEqual(p.model_label(alias), "Gemini 4 Neon")
        self.assertEqual(p.model_label("opus-5.6"), "Claude Opus 5.6")
        # Mixed aliases of Gemini 4 Neon across writing and review still count as same-model overlap.
        same_calls = [
            dict(component="Manuscript preparation", role="abstract", duty="prose", harness="agy",
                 model="auto", effort="", receipt="s1", reused=False, outcome="returned"),
            dict(component="Automated scientific review", role="audit", duty="rigor", harness="agy",
                 model="gemini-pro-next", effort="", receipt="s2", reused=False, outcome="returned"),
        ]
        _, same_overlap = p.model_record(same_calls)
        self.assertEqual(same_overlap, "same-model")
        calls = [
            dict(component="Manuscript preparation", role="abstract", duty="prose", harness="agy",
                 model="auto", effort="", receipt="r1", reused=False, outcome="returned"),
            dict(component="Manuscript preparation", role="introduction", duty="revision", harness="agy",
                 model="gemini-pro-next", effort="", receipt="r2", reused=False, outcome="returned"),
            dict(component="Automated scientific review", role="audit", duty="rigor", harness="agy",
                 model="opus-5.6", effort="xhigh", receipt="r3", reused=False, outcome="returned"),
        ]
        reports = {"rigor": dict(verdict="PASS", findings="Reviewed with Gemini Pro Next and checked.", tasks=[])}
        record = p.build(self.pub, "Title", calls, profile="CMP", mode="mixed", reports=reports)
        tex = p.disclosure(record)
        self.assertIn("Gemini 4 Neon (prose, revision)", tex)
        self.assertIn("Claude Opus 5.6 (rigor)", tex)
        self.assertNotIn("Gemini Pro Next", tex)
        self.assertNotIn("auto (", tex)
        p.save(self.root, record, reports)
        rep = (self.root / "review/report.md").read_text(encoding="utf8")
        self.assertIn("Reviewed with Gemini 4 Neon and checked.", rep)
        self.assertNotIn("Gemini Pro Next", rep)
        # Non-AI-only AI use statement also normalizes Gemini Pro Next.
        ai_stmt = paper.ai_use_statement({"ai_use": "Drafted with Gemini Pro Next under author direction."})
        self.assertIn("Gemini 4 Neon", ai_stmt)
        self.assertNotIn("Gemini Pro Next", ai_stmt)
        # Overview report also normalizes Gemini Pro Next.
        overview = release._overview(
            "Title", "v1", "CMP",
            dict(panel="COMPLETE", action="AUTHOR_REVIEW", prior_assessment={}),
            dict(checks={"audit": dict(status="PASS (Gemini Pro Next)")}, evidence={}),
        )
        self.assertIn("Gemini 4 Neon", overview)
        self.assertNotIn("Gemini Pro Next", overview)
        # Also verify referees.render normalizes model names and report text.
        row = dict(recommendation="Accept", summary="Checked by Gemini Pro Next.",
                   assessment="Solid.", major=[], minor=[], rationale="Ready.")
        astra_row = dict(recommendation="Accept", summary="Independent check.",
                         assessment="Solid.", major=[], minor=[], rationale="Ready.")
        with patch.dict(agents.MODELS, {"neon": ("agy", "auto", "")}):
            panel = dict(
                target_journal="CMP", manuscript_sha256="abc", pending=["opus"],
                reviewers={
                    "neon": dict(model=["agy", "auto", ""], output=fingerprint(row), report=row),
                    "astra-math": dict(model=list(agents.MODELS["astra-math"]),
                                       output=fingerprint(astra_row), report=astra_row),
                },
            )
            out = self.root / "ref_out"
            referees.render(panel, "Title", "v1", out)
        for fn in ("report.md", "report.tex"):
            txt = (out / fn).read_text(encoding="utf8")
            self.assertIn("Gemini 4 Neon", txt)
            self.assertNotIn("Gemini Pro Next", txt)
            self.assertNotRegex(txt, r"\bauto\b")

    @unittest.skipUnless(os.getenv("PWO_TEX_TEST"),"Requires TeX")
    def test_reviewed_record_matches_selected_cycle(self):
        self.cli("init",self.root,"--profile","mathematical-physics","--venue","CMP",
                 "--idea","Which quantities are invariant?", "--formalization","off",
                 "--publication-mode","ai-only","--manuscript-id","GTT-007","--manuscript-version","v2",
                 "--paper-folder-url","https://github.com/example/paper/tree/main")
        def reply(model,prompt,cwd,retry):
            if prompt.startswith("Frozen consolidation"):
                return {key:dict(action="PASS" if "Independent expansion" in prompt else "HOLD",
                                 reason="Fixture only.") for key in json.loads(prompt.splitlines()[-1])["candidates"]}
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
        self.assertEqual({row["configured_id"] for row in record["models"]},
                         {agents.MODELS[model][1] for model in team.MILESTONE_PANEL})
        self.assertTrue(record["review"]["manuscript_review"])
        self.assertTrue(any(c["reused"] and c["role"]=="synthesis" for c in record["contributions"]))
        self.assertEqual(record["release"]["sha256"]["paper/main.pdf"],digest(out/"paper/main.pdf"))
        self.assertEqual(len(record["review"]["automated"]),4)
        self.assertIn("GTT-007",(out/"paper/main.tex").read_text(encoding="utf8"))
        annotations = subprocess.check_output(["pdfinfo","-url",str(out/"paper/main.pdf")], encoding="utf8")
        for filename in ("review/report.md", "verification/README.md"):
            self.assertTrue((out/filename).is_file())
            self.assertEqual(record["release"]["sha256"][filename], digest(out/filename))
        self.assertIn("https://github.com/example/paper/blob/main/review/report.md", annotations)
        self.assertNotIn("/verification/", annotations)
        self.assertFalse(read(out/"paper/layout.json")["overfull"])
        cli.verify(self.root, None)
