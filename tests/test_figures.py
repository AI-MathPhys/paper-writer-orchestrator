"""Run with the public example and isolated mock CLIs, without provider accounts."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pwo import agents, demo, evidence, figures, manuscript, paper, team, tiles
from pwo.common import Stop, digest, read, write
from pwo.cycle import SAMPLE, initialize, run


class FigureWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cfg = read(SAMPLE / "project.json")
        self.metrics = evidence.extract(SAMPLE / "inputs", self.cfg["metrics"])
        self.draft = demo.reply("writer")
        self.plan = figures.scripted("figure-director", {})
        self.jobs = figures.jobs(self.plan, self.metrics, [1])

    def test_signed_interval_ticks_expose_zero_and_preserve_short_tail(self):
        for xs in ([-86.95, -60.94, 3.12, 11.15], [-.001, 29], [-7, 7]):
            lo, mid, hi = tiles.axis_ticks(xs)
            self.assertEqual(mid, 0)
            self.assertLessEqual(lo, min(xs))
            self.assertGreaterEqual(hi, max(xs))
            self.assertGreaterEqual(min(-lo, hi)/(hi-lo), .2499)
        self.assertEqual(tiles.axis_ticks([0, 0]), [0, .5, 1])
        self.assertEqual(tiles.axis_ticks([2, 80]), [0, 40, 80])
        self.assertEqual(tiles.axis_ticks([357, 3711]), [0, 2000, 4000])

    def test_placement_and_captionless_opening(self):
        rows = figures.produce(self.root / "visuals", self.draft, self.metrics, {})
        article = figures.attach(self.draft, rows)
        self.assertNotEqual(self.draft, article)
        paper.render(self.root / "paper", article, self.metrics, self.cfg["references"],
                     None, self.cfg["tables"], rows)
        source = (self.root / "paper/main.tex").read_text()
        opening = source.split(r"\end{abstract}")[1].split(r"\section{Introduction}")[0]
        self.assertIn(r"\pwoGraphic{opening}", opening)
        self.assertNotIn(r"\includegraphics", source)
        self.assertFalse((self.root / "paper/opening.pdf").exists())
        self.assertNotIn(r"\caption", opening)
        self.assertNotIn(r"\begin{figure}", opening)
        parsed = manuscript.parse(source)
        self.assertEqual(parsed["graphical"], "opening.pdf")
        self.assertEqual(parsed["opening"]["figure_caption"], "")
        self.assertEqual(len(parsed["figures"]), 1)
        self.assertIn("(b)", parsed["figures"][0][1])
        write(self.root / "visuals/figure-1.pdf", "tampered")
        with self.assertRaisesRegex(Stop, "changed"):
            paper.render(self.root / "paper", article, self.metrics, self.cfg["references"],
                         None, self.cfg["tables"], rows)

    def test_binding_and_caption_mismatch(self):
        plan = self.plan["figures"][0]
        plan["caption"] = "Test (b) before (a)."
        with self.assertRaisesRegex(Stop, "Caption"):
            figures.jobs(self.plan, self.metrics, [1])
        plan["caption"] = "(a) Mean is 99. (b) Mean."
        with self.assertRaisesRegex(Stop, "bound"):
            figures.jobs(self.plan, self.metrics, [1])
        job = self.jobs[1]
        scene = figures.scripted("figure-maker", {"job": job})
        row = scene["panels"][1]["rows"][0]
        row["marker"] = "diamond"
        tiles.validate(scene, job, self.metrics)
        row["low"], row["high"] = row["high"], row["low"]
        with self.assertRaisesRegex(Stop, "interval"):
            tiles.validate(scene, job, self.metrics)
        row["value"] = "invented"
        with self.assertRaisesRegex(Stop, "Unbound"):
            tiles.validate(scene, job, self.metrics)

    def test_invalid_diagram_or_unreadable_type(self):
        job = self.jobs[0]
        scene = figures.scripted("figure-maker", {"job": job})
        scene["panels"][0]["title"] = "X" * 60
        with self.assertRaisesRegex(Stop, "Shorten"):
            tiles.draw(scene, job, self.metrics, self.root)
        scene["panels"][0]["links"] = [[0, 7]]
        with self.assertRaisesRegex(Stop, "Link"):
            tiles.validate(scene, job, self.metrics)

    def test_total_is_a_bound_denominator_and_callout_does_not_repeat_data(self):
        job = self.jobs[1]
        job["keys"].extend(["runs", "runs_joint"])
        scene = figures.scripted("figure-maker", {"job": job})
        first, second = scene["panels"][0]["rows"]
        first["total"], second["total"] = "runs_joint", "runs"
        tiles.validate(scene, job, self.metrics)
        self.metrics["runs"]["display"] = "29"
        with self.assertRaisesRegex(Stop, "denominator"):
            tiles.validate(scene, job, self.metrics)
        job["callout"] = "A repeated {{joint}} and {{leaf}} comparison in [[figure]]."
        result = figures.attach(self.draft, [{"job": j} for j in self.jobs])
        text = str(result["sections"][2])
        self.assertEqual(text.count("{{joint}}"), 1)
        self.assertIn("[[figure-1]]", text)
        self.assertNotIn("A repeated", text)

    def test_one_director_independent_reviews_and_targeted_retry(self):
        calls = []
        def ask(role, folder, context, model, retry=False, *, images=()):
            key = context.get("job", {}).get("id")
            call = (role, model, key)
            calls.append(call)
            if role == "figure-director":
                self.assertIn("draft", context)
            else:
                self.assertNotIn("draft", context)
                self.assertNotIn("prior_visual_feedback", context)
                self.assertNotIn("references", context)
            if role == "figure-reviewer":
                self.assertEqual(len(images), 1)
                self.assertTrue(images[0].is_file())
                self.assertNotIn("prior_scene", context)
                self.assertNotIn("feedback", context)
                if key == "figure-1" and calls.count(call) == 1:
                    return dict(target=key, verdict="REVISE", takeaway="Shorten",
                                edits=[dict(location="a", problem="Dense", action="Shorten")])
            return figures.scripted(role, context)
        with patch("pwo.agents.ask", side_effect=ask):
            rows = figures.produce(self.root / "visuals", self.draft, self.metrics, {}, True)
        self.assertEqual(calls[0], ("figure-director", "astra", None))
        self.assertEqual([r["attempts"] for r in rows], [1, 2])
        self.assertEqual(calls.count(("figure-maker", "astra-max", "opening")), 1)
        self.assertEqual(calls.count(("figure-reviewer", "astra", "figure-1")), 2)
        self.assertEqual(rows[1]["pdf_sha256"], digest(self.root / "visuals/figure-1.pdf"))

    def test_cli_model_and_effort_no_downgrade(self):
        for profile, (_, model, effort) in agents.MODELS.items():
            output = (b'{"type":"item.completed","item":{"type":"agent_message","text":"{}"}}'
                      if agents.family(profile)=="codex" else
                      b'{"event":"result","result":{"status":"SUCCESS","response":"{}"}}'
                      if agents.family(profile)=="agy" else b"{}")
            completed = subprocess.CompletedProcess([], 0, output, b"")
            with patch("pwo.agents.executable", return_value="cli"), \
                    patch("pwo.agents.subprocess.run", return_value=completed) as invoke:
                agents.invoke(profile, "hello", self.root)
                args = invoke.call_args.args[0]
                self.assertEqual(args[args.index("--model")+1], model)
                self.assertEqual(args[args.index("--effort")+1], effort)
        with self.assertRaisesRegex(Stop, "max"):
            agents.ask("figure-maker", self.root, {}, "astra")
        with self.assertRaisesRegex(Stop, "One rendered"):
            agents.ask("figure-reviewer", self.root, {}, "astra")

    def test_mixed_cycle_without_credentials(self):
        # Synthetic science. Only exercise the figure and review routing.
        self.enterContext(patch("pwo.manuscript_review.gate", return_value=[]))
        self.enterContext(patch("pwo.agents.invoke", side_effect=AssertionError("unexpected model call")))
        project = self.root / "workspace"
        initialize(project)
        calls = []
        def respond(role, snap, context, model, *args, **kwargs):
            calls.append((role, model))
            if role.startswith("figure-"):
                return figures.scripted(role, context)
            if role == "math":
                return dict(results=[], open=[])
            if role == "formalizer":
                return dict(kind="blocked", declarations=[], source="", correspondence="test", remaining="test")
            if role == "section":
                return dict(target=context["task"]["target"], verdict="PASS", takeaway="OK", edits=[],
                            flow=dict(assessment="Clear.", improvement="Keep the transition."))
            if role == "risk":
                return dict(assessment="test", desk=[], reviewer=[], blockers=["Example risk"])
            if role == "reader":
                self.assertEqual(context["figure_caption"], "")
                self.assertEqual(kwargs["images"][0].name, "opening.png")
                from pwo.narrative import AXES
                return {**{k: "test" for k in AXES}, "figure_seen": True, "uncertainties": []}
            if role == "alignment":
                from pwo.narrative import AXES
                return dict(axes={k: dict(status="MATCH", reason="test") for k in AXES},
                            edits=[], takeaway="OK")
            return demo.reply(role)
        def compile_pdf(path):
            write(path / "layout.json", {"main_pages": 2})
            return []
        with patch("pwo.agents.auth"), patch("pwo.agents.ask", side_effect=respond), \
                patch("pwo.paper.compile_pdf", side_effect=compile_pdf):
            decision = run(project, live=True, allow_agy=True, full=True)
        for r in ("engineer", "literature", *agents.PANEL, "risk", "chair"):
            self.assertCountEqual([m for role, m in calls if role == r], team.TRIO)
            for model in team.TRIO:
                self.assertTrue((project / "cycles/0001/consultations" / r / (model + ".json")).is_file())
        self.assertEqual([m for role, m in calls if role == "writer"], ["neon", "astra"])
        for pair in (("formalizer", "opus"), ("math", "astra-math"), ("risk", "opus"),
                     ("chair", "opus"), ("figure-maker", "astra-max")):
            self.assertIn(pair, calls)
        self.assertIn("risk", decision["editorial"])
        self.assertIn(("oral-opportunity", "astra"), calls)
        self.assertIn("0001-oral-1", decision["open"])

    def test_execution_uses_registered_command_only(self):
        cfg = dict(self.cfg, experiment_commands=[["trusted", "data"]],
                   experiment_descriptions=["Load summary"])
        def ask(role, snap, packet, model, *args):
            if role == "experiment-plan":
                return dict(plan="Test", gaps=[])
            self.assertEqual(model, "neon")
            self.assertNotIn("trusted", str(packet))
            return dict(implementation="untrusted()", run=[0], rationale="Test")
        with patch("pwo.agents.ask", side_effect=ask) as called:
            result = team.plan_execution(self.root, cfg)
            self.assertEqual(called.call_count, 4)
            self.assertEqual(result["experiment_commands"], [["trusted", "data"]])
