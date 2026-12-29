# Visual production and model assignments

The [figure style guide](../writing/FIGURES.md) defines the house style. Change it when a visual preference should carry across papers. Keep individual results, units, uncertainty definitions, scope and venue constraints with the project. The [figure director](../skills/paper-figure-director/SKILL.md) reads the whole structured draft after writing and owns the visual sequence, captions and references in the text. Its reasoning and briefs are in `snapshot/visuals/plan.json`.

## A public example

The captionless opening from the DAG-Cert example explains how one move reaches every possible winner.

![Three connected conceptual panels](assets/graphical-abstract.png)

The numbered result separates the completion counts from the effort required to certify the move.

![Two tiled panels comparing certification and search effort](assets/figure-1.png)

Both graphics were generated through the live Astra workflow with the [public measurements](../examples/commuting/inputs/benchmark.csv). The article text is a scripted teaching example.

## From a draft to figures

1. The director allocates space across tables, a captionless conceptual opening and up to four numbered figures across the article and supplement. Reserve at least one numbered main figure for the central experimental finding. Usually one or two suffice. When a table duplicates a visual comparison, keep the figure and put the exact values in the supplement. A main table is useful when the reader needs those values to assess the claim. Each proposed figure must explain the visual insight that a table would conceal. With multiple main figures, each uses at most two panels in a single row. More than two main figures require an explicit rationale. See `snapshot/visuals/placement.json` for table decisions, deferred displays and the prose connecting them. The opening never displaces Figure 1 in the numbering.
2. For each asset, a fresh [maker](../skills/paper-figure-maker/SKILL.md) receives only its local brief, nearby text, style and assigned measurements. It specifies the diagrams, topology, series, labels and markers in JSON. The host checks these instructions, resolves values from the evidence ledger, embeds the vector text and renders the PDF. No model-generated code executes.
3. A separate [reviewer](../skills/paper-figure-reviewer/SKILL.md) inspects one actual rendered PNG with its caption, claim and evidence. It has no maker transcript. A correction returns to that figure alone, with up to three production attempts. Unresolved edits enter the decision and the next director's brief. Invalid graphics block assembly.
4. The host places the unnumbered opening directly under the written abstract and checks that it stays on page one. The blind reader sees that opening graphic without the director's plan. If absent, an imported article can instead supply its first numbered figure. The final panel still checks the compiled article.

The NeurIPS template uses a 5.5-inch column. Figure text is 9 pt and titles are 9.5 pt next to a 10 pt caption. The renderer outlines glyphs and embeds the reviewed paths in the manuscript. The standalone previews remain in the visual review directory. A print-width check rejects overlong labels. The first renderer supports three small node-and-arrow diagrams for the opening and one to four tiles of labelled bars, dots or interval plots per numbered figure. A bar row can bind a denominator using `total`. A panel accepts up to five series. Negative bars, reversed intervals and unbound measurements are rejected. Equal unit strings share a scale within a figure. Verify experimental comparability separately. The renderer does not infer unit conversions or the statistical meaning of an interval.

## Run just the figures

```sh
python -m pip install -r requirements.txt
python -m pwo init local/demo
python -m pwo figures local/demo local/preview
python -m pwo figures local/demo local/production --live
python -m pwo figures local/demo local/production --live --recheck local/production/attempts/figure-1-1/scene.json --note "Use aligned rows and direct labels."
```

The first preview uses scripted responses. Live production uses the signed-in Codex CLI and the public demo by default. For a custom workspace pass `--draft path/to/draft.json` and `--live` to the initial and subsequent calls. The input is the structured writer format. For example, use `cycles/0001/work/writer.json`. Keep draft and metric inputs unchanged during individual corrections. Omit `--note` to re-render a saved scene and ask for a fresh independent review. Check the PDF, PNG and per-figure review JSON, then the overall `index.json`. The standalone command never edits a frozen article.

During a full cycle figures are enabled by default. The ordinary editorial target `figures` evaluates the whole set. Use `python -m pwo feedback local/demo --section opening` or `--section figure-1` for an individual saved review. Add `--live` for a new review without changing the snapshot. Legacy projects with a manually configured `chart` use the older chart path. Remove that key and include its metrics in the table registry for the new director. `visuals: false` explicitly disables new visual production. A draft without a numbered main figure can still be reviewed. The decision requests a revision to illustrate the central experiment.

## Assigned models

The [routing table](../pwo/team.py) and [CLI adapter](../pwo/agents.py) pin the model and effort. Inspect `python -m pwo doctor` before a live run. Installed binaries and account status do not guarantee access to every model. Every CLI must support the requested model and effort flags. Failed calls block the workflow. There is no silent downgrade or paid API fallback.

| Work | Assignment |
|---|---|
| Assess project maturity and choose the first workflow | GPT-6.3 Astra high |
| Polish existing prose after section feedback | Gemini Neon high |
| Parallel mechanism, rival and transfer branches | GPT-6.3 Astra xhigh, Claude Fable 5.2 high and Gemini Neon high, respectively |
| Creative questions and independent investigation | GPT-6.3 Astra high proposes and Claude Fable 5.2 high investigates and ranks |
| Reconcile branches into one research question | GPT-6.3 Astra high |
| Creative application proposals and independent relevance review | GPT-6.3 Astra high proposes and Gemini Neon high reviews |
| Short scientific argument | GPT-6.3 Astra high |
| Strongest untested claim and feasible oral-level extension | Fresh GPT-6.3 Astra high assessment at mature automatic intake, before the storyline pitches and before final recommendations |
| Independent storyline pitches | GPT-6.3 Astra high for novelty and Gemini Neon high for impact |
| Rescue pitch and choice of next test | Claude Fable 5.2 high |
| Analytical attempts and final challenge to stopping | GPT-6.3 Astra xhigh |
| Research plan, experiment plan, literature, novelty | Independent GPT-6.3 Astra high, Gemini Neon high and Claude Fable 5.2 high |
| Consolidation protocol, implementation and code cleanup | Gemini Neon high reconciles the three experiment plans and supplies reviewable files |
| Confirmation review | Astra, Neon and Fable independently assess the matched study and reproduction report |
| Experiment implementation and job selection | Gemini Neon high |
| Mathematical exploration and theorem development | GPT-6.3 Astra xhigh |
| Lean proposals | Claude Fable 5.2 high |
| Storyline, outline, blind reader | GPT-6.3 Astra high |
| Manuscript drafting | Gemini Neon high and GPT-6.3 Astra high each write a complete pass |
| Figure director and captions | GPT-6.3 Astra high |
| Each graphical abstract and numbered figure | GPT-6.3 Astra max |
| Individual figure review | Fresh GPT-6.3 Astra high |
| Alignment and focused section reviews | Claude Fable 5.2 high |
| Scientific review, desk and reviewer risks, final recommendations | GPT-6.3 Astra high, Gemini Neon high and Claude Fable 5.2 high |

In ML, Neon writes the initial article and Astra coauthors the complete second pass using the draft and the same evidence. Fable supplies an additional scientific perspective independent of both writers. Each scientific review starts in a fresh session without other votes or the planning discussion.

Inspect `consultations/<role>/<model>.json` for individual responses. Each of novelty, theory and empirical evidence contributes one score out of ten. The host keeps the lowest score, the most cautious verdict and every blocker in that discipline. All three empirical reviewers receive the rendered pages. Each chair sees the combined reviews and `reviews/risk.json` and returns an independent recommendation. A single research objection can reopen exploration. The next plan includes up to three tasks, taking one from each dissenting chair before any second choices. See `decision.md` for the votes. The host also checks evidence, citations, editorial issues and formalization. These recommendations do not predict publication probabilities.

Full live runs use `--live --allow-agy` after checking all three accounts, permission to share research, and billing. `--codex-only` explicitly requests a reduced advisory exercise. It skips mixed consultations, risk assessment and Lean generation and cannot recommend acceptance. The figure maker stays at max. Standalone live formalization uses Claude. Story-only import uses Astra and Claude unless explicitly reduced. Older Codex-only imports require `--codex-only` on resume.

When `--experiments` is requested, register an argument vector per experiment in `experiment_commands` and a matching non-secret description in `experiment_descriptions`. The planning group evaluates the question. Gemini proposes implementation text and selects existing experiment indices. Only registered commands run, under the local host, before the evidence screen. Unregistered source stays in `experiment-work/implementation.json` for inspection. The ordinary drafting phase never authorizes shell commands through a model reply.

CLI references for [Astra](https://developers.openai.com/api/docs/guides/latest-model), [Gemini models](https://antigravity.google/docs/business/models/), [Antigravity options](https://antigravity.google/docs/cheatsheet/?tab=cli) and [Fable](https://platform.claude.com/docs/en/models/fable-5-2/overview).
