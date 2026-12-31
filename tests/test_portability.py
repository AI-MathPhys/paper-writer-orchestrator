"""Cross-track regressions from historical calibration and quantum manuscripts."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pwo import agents, branch_pool, demo, editorial, inline_figures, manuscript, paper, policies, provenance
from pwo.common import Stop, manifest, read, write


class Portability(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.snap = self.base/"snapshot"

    def test_offline_mode_rejects_provider_access_before_cli_lookup(self):
        with patch.dict("os.environ", PWO_NO_MODELS="1"), \
                patch.object(agents.shutil,"which",side_effect=AssertionError):
            for provider in ("codex","claude"):
                with self.assertRaisesRegex(Stop,"PWO_NO_MODELS"):
                    agents.executable(provider)

    def test_old_snapshot_is_read_only_and_new_drafts_are_strict(self):
        for key in ("scope","metrics","references"):
            write(self.snap/"evidence"/(key+".json"), {})
        editorial.save_inputs(self.snap,demo.reply("writer"),demo.reply("outline"),[],editorial.guide())
        path = self.snap/"editorial/input.json"
        spec = read(path)
        del spec["draft"]["appendix_intro"]
        write(path,spec)
        with self.assertRaises(Stop):
            editorial.targets(self.snap)
        del spec["pwo_schema"]
        write(path,spec)
        before = manifest(self.snap)
        self.assertIn("supplement-flow",editorial.targets(self.snap))
        self.assertEqual(before,manifest(self.snap))
        with self.assertRaises(Stop):
            editorial.targets(self.snap,spec["draft"])
        for v in (3, -1, True, "1"):
            write(self.base/"project.json",dict(pwo_schema=v))
            with self.assertRaises(Stop):
                read(self.base/"project.json")

    def test_imported_scientific_text_excludes_private_notes(self):
        raw = r"""\title{Results}\author{Private author}
\begin{document}
\maketitle
\begin{abstract}Test.\end{abstract}
Coverage 90\%. % Private note.
\iffalse Private draft.\fi
\begin{thebibliography}{1}\bibitem{a} A.\end{thebibliography}
\appendix\section{Details}Verification.
\end{document}
Private afterword."""
        text = manuscript.review_article(raw)
        self.assertNotIn("Private", text)
        for part in (r"\title{Results}", r"90\%", r"\bibitem{a}", "Verification."):
            self.assertIn(part, text)

    def test_inline_figure_extraction_uses_only_supplied_pdf(self):
        tex = r"""\title{Imported}
\begin{document}
\begin{abstract}An original question.\end{abstract}
\begin{tikzpicture}\end{tikzpicture}
\section{Introduction}
The unresolved issue.
\section{Theory}
Definitions.
\section{Experiments}
\begin{figure}\begin{tikzpicture}\end{tikzpicture}\caption{Test.}\end{figure}
\section{Discussion}
Limitations.
\end{document}"""
        parsed = manuscript.parse(tex)
        self.assertEqual(parsed["graphical"],"@inline-tikz")
        self.assertEqual(parsed["figures"],[("@inline-tikz","Test.")])
        xml = b"""<doc><page width="600" height="770">
        <line xMin="0" xMax="50" yMin="30" yMax="40"><word>Abstract</word></line>
        <block xMin="0" xMax="400" yMin="44" yMax="130"></block>
        <line xMin="0" xMax="90" yMin="275" yMax="290"><word>Introduction</word></line>
        <block xMin="0" xMax="400" yMin="300" yMax="395"></block>
        <line xMin="0" xMax="300" yMin="550" yMax="560"><word>Figure 1:</word></line>
        </page></doc>"""
        regions = inline_figures.boundaries(xml,{"opening","figure-1"})
        self.assertGreater(regions["opening"]["top"],130)
        self.assertLess(regions["opening"]["bottom"],275)
        self.assertGreater(regions["figure-1"]["top"],395)
        with self.assertRaises(Stop):
            inline_figures.boundaries(xml,{"figure-2"})
        with self.assertRaises(Stop):
            inline_figures.boundaries(xml.replace(b"Abstract",b"Unknown"),{"opening"})

    def test_role_sources_and_writer_only_preferences(self):
        for profile in policies.TRACKS:
            cfg = dict(profile=profile,writing_preferences="Use the name Example.",venue="CMP")
            view = policies.effective(cfg,"fixture")
            self.assertIn("writing/FRAMING.md",view["documents"])
            self.assertNotIn("profiles/mathematical-physics/ATMP.md",view["documents"])
            self.assertFalse(view["panel"])
            self.assertEqual(view["role_policies"]["introduction"],["TONE","FRAMING"])
            self.assertIn("Example",policies.preferences(cfg,"write"))
            for role in ("reader","novelty","theory","chair","audit"):
                self.assertFalse(policies.preferences(cfg,role))
                self.assertFalse(agents.manuscript_tone(role))

    def test_generic_project_cannot_inherit_grand_tensor_identity(self):
        for track in policies.TRACKS:
            pub = dict(mode="ai-only",manuscript_id="BED-002",version="v1",
                       ai_byline="Calibration AI",programme="Experimental Design")
            row = provenance.build(pub,"Study",[],profile=track,mode="example")
            tex = provenance.byline(row)+paper.ai_use_statement(pub,row)
            self.assertIn("Calibration AI",tex)
            self.assertIn("Experimental Design",tex)
            self.assertNotIn("Grand Tensor",tex)
            self.assertNotIn(provenance.GRAND_TENSOR,tex)
            self.assertNotIn("Grand Tensor",paper.ai_use_statement(pub))
            with self.assertRaises(Stop):
                provenance.enabled(dict(pub,ai_byline=r"\input{other}"))

    def test_registered_catalogue_excludes_secrets_and_skips_uci(self):
        entry = dict(url="https://zenodo.org/records/1/files/test.zip",terms="public",
                     description="periods",citation="record",secret="PRIVATE")
        options = branch_pool.registered({"datasets":{"time_series":entry}})
        def ranking(folder,key,role,model,packet,validate,retry):
            self.assertNotIn("PRIVATE",str(packet))
            self.assertNotIn("https:",str(packet))
            row = dict(ranked=["time_series"],reason="split",protocol="test",value=4)
            validate(row)
            return row
        with patch.object(branch_pool,"search",side_effect=AssertionError), \
                patch("pwo.automatic._ask",side_effect=ranking):
            _, chosen = branch_pool.shortlist(self.base,"why",{},options)
            self.assertEqual(chosen[0]["id"],"time_series")
        with self.assertRaises(Stop):
            branch_pool.registered({"datasets":{"bad":dict(entry,url=entry["url"]+"?token=secret")}})

    def test_large_blind_review_covers_every_byte_and_isolates_roles(self):
        raw = "".join("\\section{Part "+str(i)+"}\n"+"µ"*34000+"\n" for i in range(13))
        write(self.snap/"paper/main.tex",raw)
        write(self.snap/"paper/obligations.json",["theorem"])
        before = manifest(self.snap)
        pages = []
        def answer(provider,role,task,prompt,work,retry):
            if "page_id" in prompt.splitlines()[-1] and "paged_readings" not in prompt:
                payload = json.loads(prompt.splitlines()[-1])
                pages.append(payload["text"])
                return dict(page_id=payload["page_id"],notes="Located the claim.",concerns=[],
                            passages=[payload["text"][:20]])
            self.assertIn("paged_readings",prompt)
            self.assertIn("theorem",prompt)
            return {"verdict":"BORDERLINE"}
        with patch.object(agents,"assigned_call",side_effect=answer):
            for role in ("theory","novelty"):
                agents.ask(role,self.snap,None,"astra")
                self.assertEqual("".join(pages),raw)
                pages.clear()
                agents.ask(role,self.snap,None,"astra")
                self.assertEqual(pages,[])
        self.assertEqual(before,manifest(self.snap))
