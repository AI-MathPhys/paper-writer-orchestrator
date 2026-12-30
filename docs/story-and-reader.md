# Storyline and first reading

A paper can be technically sound while its opening leads readers toward a secondary result. The orchestrator separates what the evidence supports from what a reader takes away.

## Three calls

1. The [storyline agent](../skills/paper-storyline/SKILL.md) receives a brief and registered evidence before the outline. It identifies the scientific question, existing gap, contribution, insight, decisive evidence, scope and visual. An anchor must exist in the supplied inventory. Its relevance still needs judgment. When auditing an existing paper, the agent gets Methods onward and selected research records. Its framing is an inferred candidate. It has no authority to replace an author's stated goal.
2. The [reader](../skills/paper-reader/SKILL.md) receives only the abstract, introduction and a captionless graphical abstract when supplied, otherwise the first numbered graphic and its caption. Each request runs in a new directory. The first figure is rendered separately so the adjacent results never enter this call. If no figure exists the reader gets no image. A missing or falsely reported image stops the review.
3. The [alignment reviewer](../skills/paper-alignment/SKILL.md) sees the two reports and compares their meanings across seven dimensions. It can identify a reasonable alternative framing. A partial match or conflict generates one to three edits, which remain separate from evidence blockers. The next writing cycle can use them. Agreement does not validate a scientific result.

For a normal cycle, inspect `cycles/0001/narrative/index.md`. The frozen story, reader input and optional graphic live in `snapshot/narrative/`. The feedback directory holds independent reader and alignment JSON reports. Astra high handles the story and the first reading. Opus 5.6 xhigh assesses alignment on a mixed run.

## Audit a paper that already exists

The `review-tex` command reads a local project manifest. It never runs TeX or code from an imported project. Keep material you own or have permission to analyze in an ignored directory such as `local/`. Keep the output separate from the source repositories. Use a fresh output path.

```json
{
  "tex": "manuscript/main.tex",
  "pdf": "manuscript/main.pdf",
  "scope": "Published summary records only. Trial-level outcomes unavailable.",
  "evidence": {
    "control": {"file": "research/results/summary.json", "pointer": "/control"},
    "sensitivity": {"file": "research/results/stress.csv", "where": {"group": "A"}, "column": "error"},
    "assumptions": {"file": "research/assumptions.md"}
  },
  "target_evidence": {
    "abstract": ["control", "sensitivity"],
    "finding-1": ["control"],
    "discussion": ["sensitivity"]
  },
  "review_citations": ["closest_prior_work"]
}
```

Optionally supply `author_intent` as a short scientific question or framing to the storyline agent. The reader never gets that field. Input paths are relative to the manifest. The review records source hashes, selectors, the actual extracted values and the local configuration. A JSON pointer can select a complete subtree. Check the resulting text sizes. Each agent's total input files must fit within 240 kB. Keep input paths, reports and private research out of shared Git history. Do not include credentials.

```sh
python -m pwo review-tex local/review.json local/inspection
python -m pwo review-tex local/review.json local/inspection --resume --live --story-only
python -m pwo review-tex local/review.json local/inspection --resume --live --allow-agy
```

The first command only prepares inputs and images. Inspect `snapshot/narrative/opening.json`, the actual `opening.png` or `figure.png` if present, `snapshot/evidence/`, `snapshot/pages/` and `snapshot/sources.json` before a live run. No model calls occur in preparation. A default live import uses the [mixed model assignments](visual-workflow.md). Use `--codex-only` on both live commands for a reduced Codex review. Only run it with permission to share the material. The second command runs the three narrative calls. The third reuses them and completes the remaining reviews. You may go directly from preparation to the full review. Changes to sources or the configuration require a new output directory.

If every section receives the maximum number of corrections, the report flags the pattern so an editor can check for reviewer bias. Supporting figures are reviewed for their individual scientific purpose. Only the first figure reviewer receives the proposed lead visual.

The full mixed run adds one call for each focused review. Astra, Neon and Opus each review novelty, theory, empirical evidence and reviewer risks, then give independent final recommendations. The main-text panel has selected evidence. Theory reviewers also get recognized proof appendices and empirical reviewers receive rendered main pages. Appendix sections get individual text reviews. Supplementary figure captions may be read in those sections, but only primary figures receive separate images. The host checks citation and proof report coverage for the specified keys. Imported reviews remain advisory.

## Following a scientific pivot

A full live mixed review automatically reopens a scientific pivot with open objections. This can incur further provider calls. The default [numerical loop](autonomous-experiments.md) runs up to three new studies. Use `--rounds 1` for one or `--stop-after-review` for none. A story check, offline verification, editorial changes alone and missing citation checks alone never trigger experiments. For a comparison requiring real observations, supply a pinned numeric table in `local/inspection/research-workspace/` or use a [trusted study catalogue](review-driven-research.md). An unavailable archive produces an evidence request.

To reopen a saved pivot, repeat the third command with `--resume`. The host checks source hashes, the snapshot, the storyline and the model profile, then reconstructs the scientific decision from the reviews. It preserves the original verdict. Read `continuation.json` for the research outcome and report path. No paper files are changed. New measurements need confirmation before manuscript claims change.

To run trusted local studies, place `research.json` and `studies/` in `local/inspection/research-workspace/` after preparation and use the following command. Only use this option for programs you have approved to run locally.

```sh
python -m pwo review-tex local/review.json local/inspection --resume --live --allow-agy --local-runners --rounds 3
```

Registered runs resume verified receipts. When the catalogue is exhausted, remaining rounds can [generate and run Python studies](python-research.md) from reviewer feedback. Set up the optional guest before starting or add `--registered-only`. The same command resumes interrupted research without repeating completed manuscript reviews.

## Reading the outputs

| File | How to use it |
|---|---|
| `narrative/index.md` | Compare the evidence-derived story with a blind first reading. Inspect any disagreements before changing the introduction. |
| `editorial/index.md` | Locate feedback for a single finding, appendix, figure or table. |
| `reviews/` | Read the novelty, theory, empirical and chair reports. Inspect the scope of evidence available to each. |
| `decision.md` | Triage research requests and manuscript revisions separately. |
| `snapshot/sources.json` | Check source files, evidence coverage and measured page count. |

The importer supports single-file English articles with an abstract environment and four leading sections in order. It recognizes Introduction, Methods or Theory, Results or Experiments, and Discussion or Discussion and outlook. Starred sections after Discussion are handled separately. Each results subsection becomes a finding. Bibliographies using inline bibitems support citation selection. The reader uses the opening TeX with comments, introductory floats and labels removed. Resolve custom macros and review embedded text before sharing. The parser is deliberately limited and does not implement general TeX expansion. The importer reconstructs the orchestrator’s own vector drawings from the single source file. For other manuscripts supply each main figure as a standalone PDF within the manuscript directory, using one graphic per figure. The PDF must contain selectable text with a References or Bibliography heading. Main pages are estimated up to that heading, including a shared page when body text is present. Check page boundaries visually. An existing manuscript remains reviewable at any length. The report flags a main text outside 9–10 pages. If it finds no numbered main figure, it also asks for a figure illustrating the central experiment. The opening and supplementary figures do not count.
