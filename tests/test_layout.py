"""Exercise the actual PDF renderers with controlled, isolated model responses."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, cycle, demo, figures, layout, narrative, nature
from pwo.common import Stop, digest, read, write
from pwo.mathphys import engine, example, research, supervise, writing
from pwo.nature import example as ring


def issue(page, section, action="tighten"):
    return dict(page=page, section=section, action=action, reason="Crowded last line.",
                instruction="Condense the first paragraph to free one line.")


class Layout(unittest.TestCase):
    def test_supervised_rewrite_can_keep_a_reference_to_an_earlier_proof(self):
        unit = dict(kind="conclusion", claims=[], paragraphs=["The implication of [[step]] is local."])
        target = dict(section=unit, claims={}, references={})
        task = writing.layout_task(target, research.graph(example.CLAIMS), {})
        self.assertEqual(task["claims"], {"step":{"kind":"lemma"}})
        self.assertEqual(target["claims"], {})
        supervise.validate_answer("conclusion", task, {"paragraphs":["This follows locally from [[step]]."]})

    def test_validate_pages_and_targets(self):
        task = dict(pages={3:["result-1"], 4:["result-1","result-2"]})
        for response in (dict(pages=[3],issues=[]), dict(pages=[3,4],issues=[issue(3,"result-2")]),
                         dict(pages=[3,4],issues=[issue(5,"result-1")])):
            with self.assertRaises(Stop):
                layout.validate(response, task)
        self.assertEqual(layout.validate(dict(pages=[3,4],issues=[]),task), [])
        detailed = dict(issue(3, "result-1"), reason="R"*1200, instruction="I"*1200)
        self.assertEqual(len(layout.validate(dict(pages=[3,4],issues=[detailed]), task)), 1)
        too_long = dict(issue(3, "result-1"), reason="R"*1600)
        with self.assertRaisesRegex(Stop, "reason_len=1600"):
            layout.validate(dict(pages=[3,4],issues=[too_long]), task)
        spans = layout.ranges({"abstract":1,"methods":4,"supplementary":11}, 15, 8, ["supplementary"])
        self.assertEqual(spans["methods"],[4,8])

    def test_no_blind_acceptance_of_unrendered_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"paper"
            def preview(state):
                if state["bad"]:
                    raise Stop("invalid TeX")
                return dict(starts={"abstract":1})
            def revise(state,*args):
                state["bad"]=True
                return True
            def inspect(*args):
                return dict(issues=[issue(1,"abstract")], errors=[], warnings=[], page_sha256={1:"a"},
                            pdf_sha256="ok"), {1:None}
            with patch.object(layout,"inspect",inspect):
                selected, pending = layout.refine(path,dict(bad=False),preview,True,revise)
            self.assertFalse(selected["bad"])
            self.assertTrue(pending)
            self.assertEqual(read(path.parent/"layout-review.json")["status"],"invalid-revision")

    def test_cannot_change_scientific_tokens(self):
        with self.assertRaisesRegex(Stop, "Scientific scope"):
            layout.preserve(["At each step every site transferred mass."], ["The walk started at the origin."])
        for token in ("{{paired_results}}", "$q(Tx)$", "[@bound]", "[[theorem]]", "[fig:3]", "0.15"):
            with self.assertRaises(Stop):
                layout.preserve([token], ["Changed"])
        draft = demo.reply("writer")
        before = deepcopy(draft)
        with self.assertRaises(layout.UnsafeEdit):
            layout.ml_edit(draft,"abstract",{},lambda task:dict(paragraphs=["A new {{score}}."]))
        self.assertEqual(draft,before)

    def test_hard_limit_gets_an_edit_even_if_visual_reviewer_misses_it(self):
        record = dict(errors=["Main text occupies 12 pages.", "Graphical abstract must fit on page one"],
                      issues=[], spans={"abstract":[1,1],"methods":[3,8],"finding-1":[9,11]})
        layout.ml_overflow(record,dict(main_pages=12, target_pages=[9,10],
            sections={"methods":dict(words=1800), "finding-1":dict(words=700)}))
        self.assertEqual([i["section"] for i in record["issues"]],["abstract","methods","finding-1"])

    def test_layout_calls_receive_only_the_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            images = (folder/"first.png",folder/"second.png")
            for path in images:
                path.write_bytes(b"png")
            write(folder/"paper/main.tex","UNRELATED")
            def invoke(model, prompt, work, retry):
                self.assertEqual(model,"astra")
                self.assertNotIn("UNRELATED",prompt)
                self.assertEqual(sorted(p.name for p in work.glob("*.png")),["page-001.png","page-002.png"])
                return dict(pages=[1,2],issues=[])
            task=dict(pages={1:["introduction"],2:["methods"]})
            with patch.object(agents,"invoke",side_effect=invoke):
                reply=agents.ask("layout",folder,task,"astra",images=images)
            self.assertEqual(layout.validate(reply,task),[])

    def test_scoped_writer_has_no_other_section_or_proof(self):
        draft = demo.reply("writer")
        source = deepcopy(draft)
        def request(payload):
            self.assertNotIn("sections", payload)
            self.assertNotIn("proofs", payload)
            return dict(paragraphs=["A clearer interpretation. "+payload["previous"][0],
                                    *payload["previous"][1:]])
        self.assertTrue(layout.ml_edit(draft,"finding-1",{},request))
        self.assertNotEqual(draft,source)
        draft["sections"][2]["subsections"][0]["paragraphs"] = source["sections"][2]["subsections"][0]["paragraphs"]
        self.assertEqual(draft,source)

    def test_rollback_stalls_and_review_only(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)/"paper"
            def compile_(candidate):
                write(folder/"main.tex", candidate["text"])
                return dict(starts={"abstract":1})
            def inspect(path, view, judge, tmp):
                text = (folder/"main.tex").read_text()
                issues = [issue(1,"abstract")] * (2 if text=="worse" else 1)
                return dict(issues=issues, errors=[], warnings=[], page_sha256={1:text},pdf_sha256=text), {1:None}
            def run(revise):
                with patch.object(layout,"inspect",inspect):
                    selected, pending = layout.refine(folder,dict(text="best"),compile_,True,revise)
                self.assertEqual(selected["text"],"best")
                self.assertEqual((folder/"main.tex").read_text(),"best")
                self.assertTrue(pending)
                return read(folder.parent/"layout-review.json")
            self.assertEqual(run(None)["status"], "review-only")
            self.assertEqual(run(lambda *a:False)["status"],"no-safe-change")
            def worsen(state,*args):
                state["text"]="worse"
                return True
            self.assertEqual(run(worsen)["status"],"stalled")
            def same_score(state,*args):
                state["text"]+="a"
                return True
            report=run(same_score)
            self.assertEqual(report["status"],"pass-limit")
            self.assertEqual(len(report["passes"]),layout.MAX_PASSES+1)

    def test_parallel_inspect_merges_chunks_deterministically_and_retries_invalid(self):
        import time
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "paper"
            pdf = folder / "main.pdf"
            write(pdf, "pdf-bytes")
            out_tmp = root / "tmp"
            out_tmp.mkdir()

            def fake_pdftoppm(cmd, **kw):
                prefix = Path(cmd[-1])
                for p in range(1, 13):
                    (prefix.parent / f"{prefix.name}-{p:02d}.png").write_bytes(f"png-{p}".encode())

            attempts = {}
            def judge(task, batch):
                pages = list(task["pages"])
                first = pages[0]
                attempts[first] = attempts.get(first, 0) + 1
                # Make later chunks finish earlier to prove deterministic chunk-order merge.
                if first == 1:
                    time.sleep(0.06)
                elif first == 6 and attempts[first] == 1:
                    # Trigger Stop retry on chunk 2 (missing page).
                    return dict(pages=[6], issues=[])
                elif first == 6:
                    time.sleep(0.03)
                target_page = pages[1] if len(pages) > 1 else pages[0]
                sec = task["pages"][target_page][0]
                return dict(pages=pages, issues=[issue(target_page, sec)])

            view = dict(
                starts={"abstract": 1, "s1": 2, "s2": 6, "s3": 11},
                end=12,
                budget=dict(track="mathematical-physics"),
            )
            with patch.object(layout.shutil, "which", return_value="/usr/bin/pdftoppm"), \
                    patch.object(layout.subprocess, "run", side_effect=fake_pdftoppm):
                rec, _ = layout.inspect(folder, view, judge, out_tmp)
            self.assertEqual(rec["reviewed_pages"], list(range(1, 13)))
            self.assertEqual([i["page"] for i in rec["issues"]], [2, 7, 12])
            self.assertEqual(attempts[6], 2)

    def test_parallel_refine_preserves_order_isolates_unsafe_edit_and_score_selection(self):
        import threading, time
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "paper"
            lock = threading.Lock()
            def preview(state):
                write(folder / "main.tex", str(sorted(state.items())))
                return dict(starts={"s1": 1, "s2": 2, "s3": 3})

            def inspect_fn(path, view, judge, tmpdir):
                text = (folder / "main.tex").read_text()
                issues = []
                if "('s1', 'old')" in text:
                    issues.append(issue(1, "s1"))
                if "('s2', 'old')" in text:
                    issues.append(issue(2, "s2"))
                if "('s3', 'old')" in text:
                    issues.append(issue(3, "s3"))
                return dict(issues=issues, errors=[], warnings=[],
                            page_sha256={1: text}, pdf_sha256=text), {1: None, 2: None, 3: None}

            def revise(state, key, feedback, imgs):
                if key == "s1":
                    time.sleep(0.05)
                elif key == "s2":
                    time.sleep(0.02)
                    raise layout.UnsafeEdit("Protected math changed")
                with lock:
                    state[key] = "fixed"
                return True

            init = {"s1": "old", "s2": "old", "s3": "old"}
            with patch.object(layout, "inspect", inspect_fn):
                selected, pending = layout.refine(folder, init, preview, True, revise, parallel_sections=True)
            report = read(folder.parent / "layout-review.json")
            self.assertEqual(report["passes"][0]["changed"], ["s1", "s3"])
            self.assertEqual(report["passes"][0]["rejected"], {"s2": "Protected math changed"})
            self.assertEqual(report["selected"], 1)
            self.assertEqual(selected, {"s1": "fixed", "s2": "old", "s3": "fixed"})
            self.assertEqual(len(pending), 1)
            self.assertIn("s2", pending[0])


@unittest.skipUnless(os.getenv("PWO_TEX_TEST"), "Requires TeX and Poppler")
class Rendered(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"project"
        self.writers = []

    def judge(self,task,images):
        self.assertEqual(len(images),len(task["pages"]))
        self.assertTrue(all(p.read_bytes().startswith(b"\x89PNG") for p in images))
        issues=[]
        if not self.writers:
            for page,owners in task["pages"].items():
                if self.target in owners:
                    issues.append(issue(page,self.target))
                    break
        return dict(pages=list(task["pages"]),issues=issues)

    def checked(self, folder):
        report = read(folder/"layout-review.json")
        self.assertEqual(report["status"],"clear")
        self.assertEqual(report["selected"],1)
        before, after = report["passes"]
        self.assertEqual(before["changed"],[self.target])
        self.assertEqual(self.writers,[self.target])
        self.assertNotEqual(before["page_sha256"],after["page_sha256"])
        self.assertEqual(after["pdf_sha256"],digest(folder/"paper/main.pdf"))
        for stage in (before,after):
            self.assertEqual(stage["reviewed_pages"],list(map(int,stage["page_sha256"])))

    def test_math_revises_only_prose_before_alignment(self):
        self.target = "math-1"
        session = engine.Session(self.root, dict(venue="CMP",example=True), self.root/"work")
        claims = research.graph(example.CLAIMS)
        original = deepcopy(claims)
        opening = "For $T$ and $q$ at $x$, measure $q(Tx)$. Then use $Tx$ as the next input."
        def answer(role,task):
            if "layout_feedback" in task and role=="mathematics":
                self.writers.append(task["target"])
                return dict(paragraphs=[opening,*task["previous"]["paragraphs"][1:]])
            return example.answer(role,task)
        with patch.object(layout,"journal_judge",return_value=self.judge), patch.object(session,"scripted",answer):
            article, _ = writing.build(session,dict(references={}),"Question",claims,self.root,[])
        self.checked(self.root)
        self.assertEqual(claims,original)
        target = read(self.root/"targets.json")
        self.assertEqual(target["math-1"]["section"],article["units"][1])
        self.assertEqual(target["alignment"]["transitions"][0]["opening"],opening)

    def test_nature_recomputes_balance_and_review(self):
        self.target = "methods-1"
        from pwo import __main__ as cli
        with patch("sys.argv",["pwo","init",str(self.root),"--profile","nature","--example"]):
            self.assertEqual(cli.main(),0)
        def answer(session,role,task):
            if "layout_feedback" in task and role=="write":
                self.writers.append(task["kind"])
                paragraphs = list(task["previous"]["paragraphs"])
                paragraphs[0] = paragraphs[0].replace(
                    "We initialised the probability distribution with unit mass at the origin.",
                    "The walk started with unit mass at the origin.")
                return dict(paragraphs=paragraphs)
            return ring.answer(role,task)
        with patch.object(layout,"journal_judge",return_value=self.judge),patch.object(nature.Session,"scripted",answer):
            result=nature.run(self.root)
        folder=Path(result["output"])/"manuscript"
        self.checked(folder)
        article=read(folder/"article.json")
        targets=read(folder/"targets.json")
        self.assertEqual(article["sections"][self.target],targets[self.target]["section"])
        self.assertEqual(article["words"],targets["balance"]["words"])
        self.assertEqual(targets["balance"]["section_budget"]["body_words"],
                         sum(article["words"][k] for k in ("introduction","results","discussion")))

    def test_ml_overlength_is_recoverable_before_freeze(self):
        self.enterContext(patch("pwo.manuscript_review.gate", return_value=[]))
        self.enterContext(patch("pwo.agents.invoke", side_effect=AssertionError("unexpected model call")))
        self.target = "methods"
        cycle.initialize(self.root)
        def ask(role, snap, context, model, *args, **kwargs):
            if role == "layout":
                return self.judge(context, kwargs["images"])
            if role == "layout-writer":
                self.writers.append(context["section"])
                return dict(paragraphs=context["previous"][:-20])
            if role.startswith("figure-"):
                return figures.scripted(role, context)
            if role == "math":
                return dict(results=[],open=[])
            if role == "section":
                return dict(target=context["task"]["target"],verdict="PASS",takeaway="OK",edits=[],
                            flow=dict(assessment="Clear.",improvement="Keep the transition."))
            if role == "reader":
                return {**{k:"OK" for k in narrative.AXES},"figure_seen":True,"uncertainties":[]}
            if role == "alignment":
                return dict(axes={k:dict(status="MATCH",reason="OK") for k in narrative.AXES},
                            edits=[],takeaway="OK")
            data = demo.reply(role)
            if role=="writer":
                data["sections"][1]["paragraphs"] += [
                    "The decision depends on the first action along the path to the best leaf. "*6]*90
            return data
        with patch.object(agents,"auth"),patch.object(agents,"ask",side_effect=ask):
            cycle.run(self.root,live=True,codex_only=True,full=True)
        snap=self.root/"cycles/0001/snapshot"
        self.checked(snap)
        self.assertIn("pages",read(snap/"layout-review.json")["passes"][0]["errors"][0])
        revised = read(snap/"editorial/input.json")["draft"]["sections"][1]
        self.assertEqual(len(revised["paragraphs"]),len(demo.reply("writer")["sections"][1]["paragraphs"])+70)
        self.assertIn(read(snap/"paper/layout.json")["main_pages"],(9,10))
        self.assertFalse(read(snap/"paper/layout.json")["errors"])
