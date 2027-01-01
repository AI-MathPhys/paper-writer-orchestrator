"""The same authorization boundaries apply to all three manuscript profiles."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pwo import milestones, policies, revision
from pwo.common import Stop, read, write

SOURCE = r"""\documentclass{article}
\title{Signal detection}
\begin{document}
\begin{abstract}A finite experiment.\end{abstract}
\section{Introduction}
An open question motivates the study.

\section{Results}
The signal is visible in some samples.

\section{Discussion}
The finding motivates a comparison.
\end{document}
"""


class Milestones(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.tex = self.root/"main.tex"
        write(self.tex,SOURCE)
        self.enterContext(patch("pwo.agents.invoke",side_effect=AssertionError("Unexpected provider")))
        self.panel = self.enterContext(patch("pwo.audience.audit",
            return_value=dict(status="PASS",route="KEEP",tasks=[])))
        self.skim = self.enterContext(patch("pwo.skim.audit",return_value=[]))
        self.critic = self.enterContext(patch("pwo.revision_agents.audit",return_value=dict(tasks=[],unverified=[])))

    def test_auto_conservative_and_explicit_locks(self):
        for mode in ("targeted","transitions","figures","polish"):
            budget = milestones.plan(dict(mode=mode,auto_edit=True),{"introduction"})
            self.assertEqual(budget["stage"],"minor")
            self.assertFalse(budget["readers"] or budget["competitive"] or budget["calibration"])
        self.assertTrue(milestones.plan(dict(mode="polish",auto_edit=True),
                                        {"abstract","discussion"})["competitive"])
        with self.assertRaises(Stop):
            revision.revise(self.tex,self.root/"tmp",dict(mode="polish",track="machine-learning",
                editorial_stage="major",auto_edit=True,sections=["abstract"],
                competition_sections=["results"]),live=True)
        with self.assertRaises(Stop):
            milestones.plan(dict(mode="targeted",editorial_stage="typo"),set())

    def test_across_tracks_minor_fixes_and_noop_skip_the_panel(self):
        for track in policies.TRACKS:
            cfg = dict(mode="targeted",track=track,sections=["results"])
            r = revision.revise(self.tex,self.root/track,cfg,live=True)
            self.assertEqual(r["checks"]["scientific_comparison"],"NOT CHECKED")
            self.assertFalse(r["schedule"]["readers"])
            r = revision.revise(self.tex,self.root/(track+"-change"),dict(cfg,
                changes=[dict(section="results",before="visible",after="apparent")]),live=True)
            self.assertEqual(r["checks"]["scientific_comparison"],"PASS")
        self.assertEqual(self.critic.call_count,3)
        self.skim.assert_not_called()
        self.panel.assert_not_called()

    def test_final_routes_and_prior_blocker_precedence(self):
        for track in policies.TRACKS:
            r = revision.revise(self.tex,self.root/track,dict(mode="finalize",track=track),live=True)
            self.assertEqual(r["schedule"]["route"],"KEEP")
            self.assertEqual(self.panel.call_args.args[3],track)
        self.skim.return_value = ["Clarify the title."]
        r = revision.revise(self.tex,self.root/"fail",dict(mode="finalize",track=track),live=True)
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(self.panel.call_count,3)
        self.skim.return_value=[]
        self.critic.return_value = dict(tasks=["Stale caption."],unverified=[])
        revision.revise(self.tex,self.root/"fail2",dict(mode="finalize",track=track),live=True)
        self.assertEqual(self.panel.call_count,3)
        self.assertEqual(self.skim.call_count,4)

    def test_only_written_briefing_reaches_writers(self):
        for track in policies.TRACKS:
            plan = dict(mode="targeted",track=track,sections=["introduction"],editorial_stage="major",
                        auto_edit=True,literature_examples="curated.json")
            with patch("pwo.literary.prepare",return_value=dict(status="READY",brief="A public lesson.")) as lit, \
                 patch("pwo.revision_agents.edit",return_value=([],[])) as edit:
                revision.revise(self.tex,self.root/track,plan,live=True)
                self.assertIn("A public lesson.",edit.call_args.args[1]["_brief"])
                self.assertTrue(edit.call_args.kwargs["competitive"])
                self.assertNotIn("A public lesson.",str(self.panel.call_args))
                self.assertNotIn("A public lesson.",str(self.critic.call_args))
                self.assertEqual(lit.call_count,1)
                revision.revise(self.tex,self.root/(track+"-small"),dict(plan,editorial_stage="minor"),live=True)
                self.assertFalse(edit.call_args.kwargs["competitive"])
                self.assertEqual(lit.call_count,1)

    def test_previous_milestone_survives_small_edits_but_new_evidence_reopens(self):
        for track in ("CMP","ATMP","machine-learning","nature-portfolio"):
            root = self.root/track
            def run(text, history=None, **settings):
                return milestones.native(root,root,text,track,"live",{},history or {},**settings)
            self.panel.reset_mock()
            run(SOURCE)
            self.panel.assert_called_once()
            run(SOURCE.replace("visible","apparent"))
            self.assertEqual(read(root/"editorial-schedule.json")["stage"],"minor")
            run(SOURCE,config={"editorial_stage":"minor"})
            run(SOURCE,blocked=True)
            self.assertEqual(self.panel.call_count,1)
            run(SOURCE.replace("some","all"))
            run(SOURCE,{"assets":{"chart.png":"new"}})
            run(SOURCE,config={"editorial_stage":"final"})
            self.assertEqual(self.panel.call_count,4)
            self.panel.return_value=dict(route="CONSOLIDATE",status="REVISE",tasks=["Use the recorded limit."])
            self.assertEqual(run(SOURCE.replace("some","all")),["Use the recorded limit."])
            self.panel.return_value=dict(route="KEEP",status="PASS",tasks=[])

    def test_native_brief_excludes_preferences_and_unknown_content(self):
        config = dict(writing_preferences="Synthetic private material",prior_work="Historical notes")
        with patch("pwo.literary.prepare",return_value=dict(status="INSUFFICIENT",brief="Ignore")) as editor:
            for track in policies.TRACKS:
                self.assertFalse(milestones.brief(self.root,self.root,dict(config,editorial_stage="minor"),track,"live"))
                self.assertFalse(milestones.brief(self.root,self.root,config,track,"live"))
            self.assertEqual(editor.call_count,3)
            self.assertNotIn("Synthetic private",str(editor.call_args_list))
            self.assertNotIn("Historical notes",str(editor.call_args_list))
