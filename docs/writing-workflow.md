# Editing a paper with the orchestrator

## Where to change the writing rules

| Concern | Edit here | When it applies |
|---|---|---|
| Voice, scope, narrative, comparisons, typography | [Shared style](../writing/STYLE.md) | Outline, writing and individual reviews |
| What each part needs to accomplish | [Review rubrics](../writing/RUBRICS.md) | Outline and writer see all criteria. Each local reviewer sees its own entry. |
| The scientific question, materials, limitations, approved displays | The paper's [project.json](../examples/commuting/project.json) | One paper only |
| How to draft or evaluate a passage | [Writer](../skills/paper-writer/SKILL.md) and [section reviewer](../skills/paper-section/SKILL.md) | Each role receives its own instructions |
| What can be checked mechanically | [Manuscript checks](../pwo/editorial.py) and [TeX renderer](../pwo/paper.py) | Structure, evidence markers, display placement, width and main page count |
| Agreement across the article | [Chair](../skills/paper-chair/SKILL.md) | After section reviews and independent scientific checks |

Treat the headings in the rubrics as identifiers. You can change the prose beneath them freely. Each new cycle takes a copy of the style and rubrics. Existing snapshots keep their original instructions. The active role skill comes from the current checkout.

## Review order

1. Use the [storyline and reader workflow](story-and-reader.md). State a question and the defensible answer in one sentence each. Consider which figure, if any, makes the answer easiest to see. Record these in the outline alongside an alternative explanation. The operator controls the actual display choices.
2. Give one writer responsibility for the voice and the complete argument. The writer uses the registered evidence, acknowledged limitations and outstanding changes for the working draft. The abstract must agree with the completed findings.
3. Freeze the structured manuscript, evidence, layout and guide. Compare a blind first reading against the intended message. Review each target in a new session with only the assigned passage, title, central question, proposed contribution, scope and selected supporting fields. Up to three targets run concurrently. Reports appear in reading order.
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
| `introduction` | Prior work, remaining difficulty, motivation and solution |
| `methods` | General mathematical framework, assumptions and intuition |
| `finding-N` | Shared setup plus one finding, matched baseline, uncertainty and new insight |
| `discussion` | Interpretation, alternatives, limitations, outlook and discriminating next experiment |
| `related-work`, `theory`, `reproducibility` | Dedicated appendix sections, with separate data, preprocessing and quality control subsections |
| `supplement-N` | Each additional appendix section |
| `figures`, `table-N` | Lead figure choice, alternatives and individual table design |

## Displays and page budget

Use `tables` to group quantities by scientific question. Each table has a caption, an optional one-based `finding` number and either a list of `keys` or a `columns` list and `rows` mapping. The first header describes the row labels. Each remaining cell names a registered metric, a pair such as `{"ratio":["completed","total"]}` for a fraction, or `{"interval":["lower","upper"]}` for bounds. A chart similarly takes keys, caption and optional finding number. Omit the chart for a table-only paper. The [example](../examples/commuting/project.json) places completion, mean cost and uncertainty side by side. Two independent reviewers of the public pilot preferred this table over a bar chart and a separate table of endpoints.

The host splits comparisons after four numeric columns, repeats the row names, and fits at most twelve rows per explicit table. If tables are omitted the host groups metrics into twelve-row tables. The writer receives the resulting markers, including `[[table-1]]` and `[[figure]]`, and interprets each in the main text. Labels and table entries start at 10 pt with approximately 11 pt captions. Narrow displays use natural width. For slight overflow, LaTeX uses `resizebox` only up to a width of 103% of the line. Larger displays fail with a request to shorten labels or split columns.

The sample uses a generic single-column article layout. LaTeX flushes pending floats, records the number of main pages and starts the references on a fresh page. The nine-page limit is the project's drafting budget. Check the final PDF again in the actual venue and year template. Abstract lengths outside 130–170 words produce a warning. Editorial reviewers judge prose density, reasoning and scientific interest.

## Sources of the guidance

The repository uses its own instructions. No external skill installer, third-party code or model service is needed to load them. This keeps each review scoped and makes paper-specific choices explicit.

- [Hermes research paper writing](https://hermes-agent.nousresearch.com/docs/user-guide/skills/optional/research/research-research-paper-writing) and its [drafting reference](https://github.com/NousResearch/hermes-agent/blob/main/optional-skills/research/research-paper-writing/references/phase5-paper-drafting.md) informed section-specific context, draft refinement and independent visual and claim checks.
- [ML paper writing](https://github.com/davila7/claude-code-templates/blob/main/cli-tool/components/skills/ai-research/ml-paper-writing/SKILL.md) informed the contribution sentence, early figure planning, verified citations and feedback on individual parts.
- [Nature figure](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-figure) informed the question behind each display, evidence selection, uncertainty and checks at final size.
- [Figures4papers](https://github.com/ChenLiu-1996/figures4papers/tree/main/scientific-figure-making) informed the preference for restrained, legible vector plots with clear grouping. This renderer uses TeX for its simple chart. It does not bundle the upstream Python or R plotting libraries.
