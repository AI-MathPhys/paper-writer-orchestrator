"""Check delivered prompts and the editorial handoff without calling providers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, editorial, figures, nature
from pwo.mathphys import engine, example
from pwo.nature import example as ring


class AcademicTone(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_ml_prompts_and_section_edit(self):
        guide = editorial.guide()
        self.assertNotIn("Open with a concrete question", guide["STYLE"])
        item = dict(style=guide["STYLE"], rubric=editorial.rubric(guide["RUBRICS"], "Discussion"),
                    task=dict(target="discussion", kind="Discussion", content="Does the bound survive dependence?"))
        edit = dict(location=item["task"]["content"], problem="Rhetorical question.",
                    action="It remains unknown whether the bound holds under dependence.")
        reply = dict(target="discussion", verdict="REVISE", takeaway="State the open problem.",
                     flow=dict(assessment="Abrupt transition.", improvement=edit["action"]), edits=[edit])
        with patch.object(agents, "invoke", return_value=reply) as invoke:
            for role in ("outline", "writer", "polish", "layout-writer", "figure-director", "figure-maker",
                         "figure-reviewer", "display-maker", "display-reviewer", "layout"):
                model = "astra-max" if role.endswith("-maker") else "astra"
                kwargs = {}
                if role == "figure-reviewer":
                    page = self.root/"figure.png"
                    page.write_bytes(b"image")
                    kwargs["images"] = (page,)
                agents.ask(role, self.root, dict(guide=guide), model, **kwargs)
                self.assertIn("rhetorical questions", invoke.call_args.args[1], role)
            folder = self.root/"cycles/0001"
            reports = editorial.review_all(folder, "live", "astra", False, False, items={"discussion":item})
            prompt = invoke.call_args.args[1]
            self.assertIn("Require REVISE for rhetorical questions", prompt)
            self.assertIn("declarative replacement", prompt)
            self.assertIn("cited titles", prompt)
        changes = editorial.summarize(folder, reports, dict(takeaway="Local edit.", edits=[]), "live")
        self.assertEqual(changes["discussion"], [edit])

    def test_journal_drafting_and_review_prompts(self):
        with patch.object(agents, "auth"), patch.object(agents, "invoke", return_value={}) as invoke:
            for venue in ("CMP", "ATMP", "Nature"):
                cls = nature.Session if venue == "Nature" else engine.Session
                session = cls(self.root, dict(venue=venue), self.root/venue, live=True, codex_only=True)
                roles = ("write", "balance") if venue == "Nature" else (*engine.WRITERS, "synthesis", "alignment")
                for role in (*roles, "outline", "review", "figure", "figure-review", "display-maker", "display-reviewer"):
                    model = "astra-max" if role == "display-maker" else None
                    session.ask(role, dict(kind="introduction", imported=role=="review"), model=model)
                    prompt = invoke.call_args.args[1]
                    self.assertIn("rhetorical questions", prompt, (venue,role))
                    if role in ("review", "figure-review", "display-reviewer"):
                        self.assertIn("REVISE", prompt)
                        self.assertIn("declarative replacement", prompt)

    def test_examples_keep_questions_in_planning(self):
        for role in ("questioner", "investigator", "branch", "challenge", "reader"):
            self.assertEqual(agents.manuscript_tone(role), "")
        self.assertIn("?", demo.reply("outline")["question"])
        self.assertIn("?", example.QUESTION)
        self.assertIn("?", ring.plan()["figures"][0]["question"])
        self.assertNotIn("?", str(demo.reply("writer")))
        self.assertNotIn("?", figures.scripted("figure-director", {})["supplement_lead"])
        self.assertNotIn("?", str(example.answer("introduction", {})))
        self.assertNotIn("?", str(ring.PASSAGES))
