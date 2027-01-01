# Editing a paper with the orchestrator

## Where to change the writing rules

| Concern | Edit here | When it applies |
|---|---|---|
| Declarative academic prose | [Academic tone](../writing/TONE.md) | All three tracks, including drafting, polishing, section review and display revisions. Reviewers flag rhetorical questions and offer specific rewrites. Internal research questions remain part of exploration. |
| Voice, scope, narrative, comparisons, typography | [Shared style](../writing/STYLE.md) | Outline, writing and individual reviews |
| What each part needs to accomplish | [Review rubrics](../writing/RUBRICS.md) | Outline and writer see all criteria. Each local reviewer sees its own entry. |
| The scientific question, materials, limitations, approved displays | The paper's [project.json](../examples/commuting/project.json) | One paper only |
| How to draft or evaluate a passage | [Writer](../skills/paper-writer/SKILL.md) and [section reviewer](../skills/paper-section/SKILL.md) | Each role receives its own instructions |
| What can be checked mechanically | [Manuscript checks](../pwo/editorial.py) and [TeX renderer](../pwo/paper.py) | Structure, evidence markers, display placement, width and main page count |
| Agreement across the article | [Chair](../skills/paper-chair/SKILL.md) | After section reviews and independent scientific checks |

Treat the headings in the rubrics as identifiers. You can change the prose beneath them freely. Each new cycle takes a copy of the style and rubrics. Existing snapshots keep their original instructions. The active role skill comes from the current checkout.

## ML article types

[Choose a contribution type and main page budget](ml-articles.md) for new drafts or imported papers. The method defaults below apply to general method papers. Benchmark and evaluation articles explain curation, split design, leakage controls and metrics in the named second section while leaving measured performance in Experiments.

## What earns main-text space

Methods starts from the general problem, gives just enough mathematics to explain the central result and shows what the formulation allows a scientist to understand or do. Put all empirical material in Experiments. Lead with a simulation only when it isolates a mechanism the real cases leave unresolved. Connect two or more distinct real applications, giving the reader the processing, split, training, baseline and ablation choices needed to interpret the findings. Extend the story through additional cases, controls, proofs and reproducibility details in the supplement. Preserve failures that change the conclusion.

In screened drafts the host checks that each of two distinct accepted applications has both method and comparator measurements in a finding or its main displays. It also flags measured results and display markers in Methods. The section and empirical reviewers assess the substance and relevance. An existing manuscript can be reviewed without inventing or registering missing results.

Every prose review, including each finding, Outlook and the supplementary narrative, answers “How is the flow?” and “How could it be improved?” Look in `editorial/index.md` or the individual report's `flow.assessment` and `flow.improvement`. Material problems enter the edit list. A useful suggestion on a passing section does not force a revision. Saved reviews from older versions stay readable.

Follow the [appendix writing guide](../writing/APPENDIX.md) on every track. Write the opening once the supporting argument is complete. In structured ML drafts, including older drafts being regenerated, supply this prose as the top-level string `appendix_intro`. The host places the AI statement and references before the new page that opens the appendix.

Use the [shared framing guide](../writing/FRAMING.md) to connect the introduction, abstract and interpretation across tracks. Start with the agreed thesis when the abstract comes last. Once the text is typeset, the section readers check it against the actual abstract. The literature reviewers compare all three passages in context. A change in scope or a missing implication goes back to the relevant section writer.

Within the introduction, present the field, the challenge, the prior approaches, their limitations and the contribution in that order. The framing reviewer records a supporting passage for each stage in `literature-framing.json`. The orchestrator checks the location of each passage in the introduction. A result announced before the gap requires revision even if a later contribution paragraph repeats it. Nature articles can use an unheaded introduction.

## Review order

1. Use the [storyline and reader workflow](story-and-reader.md). State a question and the defensible answer in one sentence each. Choose a central experimental comparison that will make the answer clear in a numbered figure. Reserve space for at least one such figure in addition to the graphical abstract. Record these in the outline alongside an alternative explanation. The director chooses main figures and tables together after reading the draft.
2. Give one writer responsibility for the voice and the complete argument. The writer uses the registered evidence, acknowledged limitations and outstanding changes for the working draft. The abstract should read as a single argument about the innovation and its implications. Discuss the range of demonstrated applications without reporting individual numbers. In the structured writer output, Introduction requires a `contribution` string after its context and literature. Discussion requires an `outlook` array of one or two short paragraphs. The renderer supplies the headings. Proofs in a supplementary block with multiple results each need a `motivation` string. When migrating an older structured draft, move the relevant paragraphs into these fields. Existing manuscript review accepts the original prose.
3. Freeze the structured manuscript, evidence, layout and guide. Compare a blind first reading against the intended message. Review each target in a new session with only the assigned passage, title, central question, proposed contribution, scope and selected supporting fields. The `supplement-flow` reviewer gets only the supplementary passages in reading order. For a long supplement, marked excerpts preserve the start and end of each section. The reviewer checks whether the supplement establishes its own question, motivates its proofs and interprets each supporting comparison. Up to three targets run concurrently. Reports appear in reading order.
4. Run the independent novelty, theory and empirical reviews on the complete article and evidence. These reviewers never see the outline or section feedback. The empirical reviewer also inspects rendered pages when available. The chair checks remaining conflicts, including whether the abstract promises more than the experiments show.
5. Inspect the [decision rules](../pwo/decision.py). A required edit prevents acceptance and goes to the next writer. A revision that passes the next review clears the editorial concern without a new experiment. Scientific blockers still need the evidence required by the research panel. A manuscript with only editorial changes outstanding receives `REVISE_MANUSCRIPT` when all other checks pass.

## Work on a single part

After a cycle, use the following commands from the orchestrator checkout. The first lists targets, the second prints the existing report and the third requests a new review of just the abstract using your Codex subscription.

```sh
python -m pwo feedback local/pilot
python -m pwo feedback local/pilot --section finding-1
python -m pwo feedback local/pilot --section abstract --live --codex-only
```

For new wording, copy the chosen cycle's `work/writer.json` into the workspace as `draft.json` and edit that copy. Keep the full structured draft so the host can validate it. Only the requested part is passed for review.

```sh
python -m pwo feedback local/pilot --section introduction --draft --live --codex-only
python -m pwo feedback local/pilot --section figures --cycle 0001 --live --codex-only
```

The command checks the frozen tag and uses that cycle's evidence, guide, story and display plan. It prints feedback without altering the decision, archived reports or manuscript. If the evidence or the central argument changes, run a new cycle. Use `run ... --review-only --live` for a complete evaluation of a manually revised draft.

Each report gives the reader's takeaway, a verdict and at most three edits. An edit locates a passage, explains the obstacle for the reader and proposes a specific change. The local review cannot establish citation validity or inspect the finished PDF. It can request evidence or recommend moving, replacing or dropping a display.

| Target | Focus |
|---|---|
| `abstract` | Standalone contribution, domain, insight and proportionate claims, around 150 words |
| `introduction` | Field, open problem, prior approaches, remaining limitations and only then the contribution |
| `methods` | General mathematical framework, assumptions and intuition |
| `finding-N` | Shared setup plus one finding, matched baseline, uncertainty and new insight |
| `discussion` | Interpretation, competing explanations and limitations |
| `outlook` | One or two short forward-looking paragraphs about the most consequential next question |
| `supplement-flow` | Independent reading of the supplement, including definitions, transitions and the role of each result |
| `related-work`, `theory`, `reproducibility` | Dedicated appendix sections, with separate data, preprocessing and quality control subsections |
| `supplement-N` | Each additional appendix section |
| `figures`, `table-N` | Lead figure choice, alternatives and individual table design |

## Displays and page budget

Use `tables` to group quantities by scientific question. Each table has a caption, an optional one-based `finding` number and either a list of `keys` or a `columns` list and `rows` mapping. The first header describes the row labels. Each remaining cell names a registered metric, a pair such as `{"ratio":["completed","total"]}` for a fraction, or `{"interval":["lower","upper"]}` for bounds. A chart similarly takes keys, caption and optional finding number. Omit the legacy chart for automatic display selection. The [example](../examples/commuting/project.json) places completion, mean cost and uncertainty side by side. The director can put this table in the supplement so readers see the cost comparison and its uncertainty together in the main figure.

The host splits comparisons after four numeric columns, repeats the row names, and fits at most twelve rows per explicit table. If tables are omitted the host groups metrics into twelve-row tables. In the default workflow these are candidates. The director sees all candidates alongside the draft. Its choices are saved in `snapshot/visuals/placement.json`. It can promote any eligible subset, including none. Each chosen table has a finding and a lookup purpose. The host adds its reference to an existing comparison when possible. Unselected tables and any supporting figures move after the main bibliography. The director introduces the question and groups longer sets of supporting displays into connected subsections. Benchmark audit tables remain supplementary. The evidence check replays the placement order and compares every cell with the original values. Table entries and captions use 10 pt type. Narrow displays use natural width. For slight overflow, LaTeX uses `resizebox` only up to a width of 103% of the line. Larger displays fail with a request to shorten labels or split columns.

## Manuscript format

The research target is an ICLR, ICML or NeurIPS spotlight or oral. The same working format applies to all three. The renderer uses the unmodified style from the [official NeurIPS 2026 template](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) in preprint mode. The [shared review scope](../skills/paper-scope.md) sets the scientific bar and editorial exclusions.

Copy `main.tex` and `neurips_2026.sty` from the snapshot's paper directory and run `pdflatex -no-shell-escape main.tex` until cross-references settle. No external artwork, bibliography database, shell escape or separate appendix source is required. The preamble stores each reviewed vector drawing in a named block. Edit the figure scene and regenerate for label changes. The archived previews and review records stay outside the manuscript dependencies. Numeric references follow the first occurrence of each citation key, including references first cited in the supplement. References precede the supplement. The checklist is omitted.

The main text includes the graphical abstract, tables and figures. After Discussion the renderer flushes floats and records the number of printed pages. References start on a fresh page. A 9- or 10-page body meets the length requirement. Longer bodies stop the build for shortening. Shorter bodies remain reviewable and require substantive revision before final readiness. The short public example deliberately exercises this path. Avoid padding, invented experiments or smaller type. An abstract outside 130–170 words produces a warning.

The host places the [project code link](publication-statements.md) on page one and appends the AI use statement. It omits separate availability and reproducibility statements. The draft's Reproducibility field remains the source for the scientific appendix Data and experimental details. Continue to audit actual methodology, claims, provenance, statistical evidence, implementation and reproducibility.

## Sources of the guidance

The repository uses its own instructions. No external skill installer, third-party code or model service is needed to load them. This keeps each review scoped and makes paper-specific choices explicit.

- [Hermes research paper writing](https://hermes-agent.nousresearch.com/docs/user-guide/skills/optional/research/research-research-paper-writing) and its [drafting reference](https://github.com/NousResearch/hermes-agent/blob/main/optional-skills/research/research-paper-writing/references/phase5-paper-drafting.md) informed section-specific context, draft refinement and independent visual and claim checks.
- [ML paper writing](https://github.com/davila7/claude-code-templates/blob/main/cli-tool/components/skills/ai-research/ml-paper-writing/SKILL.md) informed the contribution sentence, early figure planning, verified citations and feedback on individual parts.
- [Nature figure](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-figure) informed the question behind each display, evidence selection, uncertainty and checks at final size.
- [Figures4papers](https://github.com/ChenLiu-1996/figures4papers/tree/main/scientific-figure-making) informed the preference for restrained, legible vector plots with clear grouping. This renderer uses TeX for its simple chart. It does not bundle the upstream Python or R plotting libraries.
