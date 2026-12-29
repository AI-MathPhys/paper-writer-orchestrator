# Nature Portfolio workflow

Choose `--profile nature-portfolio` (alias `nature`) when creating a new workspace. Leave existing machine learning and mathematical physics projects intact. To evaluate one of them for this track, pass its directory as a source to a new workspace. No journal name is required.

## See a complete example locally

Install the repository requirements, Git and pdflatex. From the checkout, run

```sh
python -m pwo init local/ring --profile nature-portfolio --example
python -m pwo run local/ring
python -m pwo feedback local/ring --section figure-2
python -m pwo verify local/ring
```

Open `local/ring/cycles/0001/snapshot/round-1/manuscript/paper/main.pdf`. Waiting sometimes speeds up mixing on a ring. The [example](../pwo/nature/example.py) propagates a finite distribution exactly and illustrates why an alternating pattern can outlast spatial spreading. It uses four figures with sixteen panels, scripted decisions and no model service. The journal in this demonstration is a fixture. It conveys no assessment of originality.

## Start at the appropriate stage

```sh
python -m pwo init local/proposal --profile nature --idea "State the scientific question here."
python -m pwo intake local/proposal --assess-only --live --allow-agy
python -m pwo explore local/proposal --live --allow-agy --experiments --rounds 5
```

For an existing article or results, import documents, local directories, GitHub repositories or numerical summaries with repeatable `--source`. Supply prepared plot arrays separately.

```sh
python -m pwo init local/project --profile nature --source draft.tex --source results.csv --figure-data panels.json
python -m pwo run local/project --review-only --live --allow-agy
python -m pwo consolidate local/project --live --allow-agy
python -m pwo run local/project --live --allow-agy --refresh --autonomous --rounds 6
python -m pwo feedback local/project --section result-1
python -m pwo verify local/project
```

Live mixed runs send imported text, measurements, figure data and reviews to signed-in model services. Use them only with appropriate permissions. `--codex-only` on intake, exploration or a run uses OpenAI alone for advisory work. It cannot authorize a downward tier change or final approval. `--discover` uses a deliberately public `public_query` in project.json. Search results are leads. Check imported metrics and references before drafting. Importing a project directory can reuse its verified bibliography. Final mixed-provider author review requires citations from the registry and a current `--refresh` check.

## How a journal is chosen

This is a research-group policy, independent of publisher rankings or acceptance predictions. The [shortlist](../pwo/nature/selection.py) contains Nature, specialist titles including Nature Computational Science, Nature Machine Intelligence and Nature Physics, and Nature Communications as the floor. The one exception is npj Quantum Information. A contribution is quantum-heavy when removing its quantum information problem or mechanism would undo the advance. A peripheral example does not qualify. Disagreement about that distinction keeps the project in exploration.

The editor, challenger and specialist work independently with the same evidence. Each gives the best current fit, highest credible opportunity, ambitious follow-up, decisive test and falsifier. One credible higher target keeps that opportunity open. Equal-tier ties favour agreement and continuity. Before settling on Nature Communications, a separate reviewer actively looks for a stronger discovery within reach. The same review challenges proposed decreases in tier. Read `selection.md` for the rationale and `selection.json` for the votes, original opportunity and evidence fingerprints.

For example, suppose current evidence fits Nature Communications and one assessor sees a route to Nature Computational Science by demonstrating transfer to a second class of systems. The next round tests that prediction. Running out of rounds, changing a caption, or switching to an easier comparison cannot lower the target. A reduction requires unanimous scientific reasons, a shared measurement with new numerical content since the target was adopted, a falsified premise or a demonstrated boundary, and no veto from the additional reviewer. The software checks votes and fingerprints. Scientific relevance still requires judgement. A unanimous classification of a genuinely quantum-heavy contribution uses the dedicated route.

## What happens when evidence is weak

The [research roles](../profiles/nature-portfolio/roles.md) propose an alternative framing, a mechanistic challenge and an application with a realistic control. The synthesis retains adverse results, deferred ideas, the next protocol and any data requirement in `research.json`. `explore` and `consolidate` stop before drafting. `run` first checks the evidence, then directs figures, writes each section, simulates a first reader and asks for a final scientific audit. That audit can reopen research. A paper can pass scientific screening and still need source data for the figures.

With `run --autonomous`, `iterate --autonomous` or `explore --experiments`, a self-contained numerical investigation runs twice in the isolated JavaScript worker. Its results inform the next round as diagnostics. For data-dependent tests the cycle records what is missing and pauses with `EXPLORE`. Add real evidence to the registered sources and `inputs/panels.json` and run again. Pilots alone cannot lower a target or replace observations. The budget limits model work per invocation. It never relaxes scientific standards. `--full` cannot skip these checks.

## Art direction and data contract

The lab aims for four to six main figures. This count is an editorial preference. The director gives each a distinct question, takeaway and linked result. It chooses two or three rows with one to three panels per row and at least three panels per figure. For instance, a wide overview can sit above two direct comparisons. At least twelve registered panel IDs are needed to draft. Insufficient material sends the project back for evidence. A graphical abstract is optional in the scientific concept and has no required slot in the renderer.

Astra high handles global design. Each figure has its own Astra max production call, local renderer and separate Astra high image review. A revision request can trigger two more production attempts. Remaining edits block readiness. Each `paper/figure-N/` contains PDF, SVG, PNG, the design, image review and a source-data CSV. Lowercase panel letters follow row order. The renderer reserves space for legends, uses line patterns and markers as well as colour, and checks label bounds. The 183 mm working width and small print labels follow the [Nature panel guide](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/). See the [Nature formatting guide](https://www.nature.com/nature/for-authors/formatting-guide) for grouping related panels. Useful examples include a [computational comparison](https://www.nature.com/articles/s43588-025-00836-3), [network dynamics](https://www.nature.com/articles/s41467-025-58276-6) and [quantum gate calibration](https://www.nature.com/articles/s41534-025-00983-5).

These two entries illustrate the JSON format. The offline example produces a complete `inputs/panels.json`.

```json
{
  "transfer": {
    "source": "illustrative observations",
    "description": "Held-out error against the matched baseline",
    "xlabel": "Training size",
    "ylabel": "Error (%)",
    "x": [100, 200, 400],
    "series": {"Model": [9, 6, 4], "Control": [10, 9, 8]},
    "bounds": {"Model": [[8, 5, 3], [10, 7, 5]], "Control": [[9, 8, 7], [11, 10, 9]]},
    "uncertainty": "Range across training seeds"
  },
  "map": {
    "source": "illustrative grid",
    "description": "Occupancy at two times",
    "xlabel": "Site",
    "ylabel": "Time (s)",
    "x": [0, 1],
    "y": [0, 1],
    "grid": [[1, 0], [0.5, 0.5]],
    "scale": "Probability mass"
  }
}
```

Use strictly increasing numeric coordinates. Each series has one value per x. Intervals require a definition and paired bounds for every series. Grid rows correspond to y. Lines, grouped bars, scatterplots and heatmaps are supported. Keep arrays small enough for the 240 kB per-call limit. The director sees summaries and evenly spaced samples. Each maker and reviewer receives the assigned arrays. Source labels are user declarations. Inspect the CSV and the source computations before submission.

## Writing and review

In mixed runs, Astra starts the abstract and Discussion and Neon starts the other sections. Both models write each passage before the section review. Astra, Neon and Fable independently assess the evidence and the completed paper, including each part of a long supplement. Inspect `evidence-audit.json` and `final-audit.json` for the individual assessments. A request for further research takes priority over revision, and every reviewer must pass the paper before it can advance.

Every Nature Portfolio target, including npj Quantum Information, uses the same [Atlas layout](https://github.com/Aurelien-Pelissier/tn-atlas-latex). The [style file](../profiles/nature-portfolio/structure.tex) is a local copy of the upstream file at Git blob `49e45f1ff55cd2a86282b86bfc6be14b10843420`. The [article template](../profiles/nature-portfolio/main.tex.in) adapts the active style branch of upstream main.tex at blob `ba729d043c1f90cab7720e5213a7aaab4b8316e0`. It removes the original manuscript, author identity, project links, notation and fallback styling. No network access is needed for rendering. Set the optional plain-text `author` field in project.json for the title block. The author field defaults to empty on real projects.

The template uses an A4 page with a 170 mm text block. The renderer scales vector plates to that width. The centred abstract uses the original drop cap, followed by an unheaded introduction. Citations are superscript numbers in order of first use. References precede the supplementary title, guide, contents and lettered parts. The renderer inserts [data, code and AI use statements](publication-statements.md) between Methods and references. Install the LaTeX packages for graphics, fonts, captions, natbib, lettrine and titling. The upstream style uses XCharter when present and Charter otherwise.

The [section rubrics](../profiles/nature-portfolio/sections.md) control both drafting and feedback. The four author manuscripts inform rhetorical structure only. No manuscript files or personal metadata are bundled.

| Reference | Results subsections | Lesson for the agents |
| --- | ---: | --- |
| Differential Renewal Networks | 3 | Introduce the framework, test the mechanism under controlled conditions and use applications to probe its limits. |
| MOSAIC | 4 | Connect a shared construction to distinct scientific questions across applications. |
| Renewal QEC | 5 | Develop a decision problem through a mechanism, its boundary and the consequences for observations. |
| Temporal Network Atlas | 6 | Carry one principle through prediction, controls and decisions under uncertainty. Use a guide and contents to orient readers in a long supplement. |

The writing preference for three to five Results subsections takes priority over the six-part Atlas example. The outline assigns each figure once, in order. For example, one finding can combine the finite-time observation in Fig. 3 and the explanation in Fig. 4. The per-finding writer places each callout at the supporting claim. Optional short run-in headings can distinguish applications within a finding.

The Results writers draft first. The introduction uses the completed findings to connect prior work to the scientific gap. Discussion interprets those findings, makes limitations consequential, develops tests and ends with an ambitious possibility grounded in the evidence. Its integrated outlook has no two-paragraph cap. Separate Methods writers describe the actual data, processing, implementation and evaluation. Each supplementary part has its own writer and reviewer. The opening guide follows the completed parts. The abstract is drafted last.

The [journal-specific section budgets](section-budgets.md#nature-portfolio) reserve most of the main narrative for Results. Counts guide the review. A Discussion shorter than three paragraphs still prompts a request for interpretation, limitations and future directions. Methods have a separate allocation and can be longer than Results.

Read `manuscript/outline.json` for the scientific plan, `article.json` for the text and word counts, and `reviews.json` for individual reviews. Run `python -m pwo feedback local/project` to list targets including `result-1`, `methods-1`, `supplementary-1` and `balance`. The balance review examines transitions and relative emphasis. A long article may receive separate final audits of the main argument and extended parts. Any scientific objection takes precedence over editorial revisions. Very large individual sections still need to fit the provider input limit.

For imported articles, `--review-only` recognises unnumbered TeX headings and common extracted PDF headings. Plain-text heading recognition is heuristic. Source text is preferable for unusual layouts. Imported manuscripts retain their existing structure during review. The Atlas style is applied when producing a new manuscript.
