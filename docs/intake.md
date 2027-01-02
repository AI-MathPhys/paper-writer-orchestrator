# Start a project at the right stage

For an approved TeX source and a known editing request, use [scoped revision](revision.md) directly. This path preserves the existing manuscript, records the change in a fresh folder and leaves research inactive. Intake remains useful for deciding which stage fits unfamiliar material.

A paper can be ready for language editing while its experimental claims still need verification. The [intake agent](../skills/paper-intake/SKILL.md) answers two questions separately. How far has the research progressed? What help does the author want now? The host validates the recommendation and starts one bounded piece of work.

## Bring the material you have

Run from this checkout with Python 3.10+ and Git. Each line creates a separate workspace. Pick a new location outside the original project. You can also use `init` with the same input flags. Bare `init` installs the teaching example.

```sh
python -m pwo intake local/question --idea "Can equal forecast errors lead to different inventory decisions?"
python -m pwo intake local/proposal --source proposal.docx
python -m pwo intake local/pilot --source notes.md --source results.csv
python -m pwo intake local/study --source ../research --goal consolidate
python -m pwo intake local/review --source paper.pdf --goal finalize
python -m pwo intake local/edit --source manuscript.tex --source summary.json --goal polish
python -m pwo intake local/repository --source https://github.com/OWNER/REPOSITORY
```

By default, local inspection looks at document structure, measured values and the variation in methods and splits. No model runs. A GitHub URL requests a network read even in this mode. Open `intake/report.md` and check the selected files. The initial route is provisional. A paper with all the expected headings may still need major scientific work.

## Select the next step

Explicit live goals on a complete imported paper use the [shared manuscript loop](manuscript-goals.md). Its research and editorial decisions are saved in `research/goals/`. The table below describes the initial assessment and the native workflows.

Use the same workspace again without input flags. The goal defaults to `auto` for a new import and persists on subsequent runs. Pass `--goal auto` to lift an earlier override.

```sh
python -m pwo intake local/review --live --codex-only --assess-only
python -m pwo intake local/review --live --codex-only
python -m pwo intake local/review --goal polish --live --allow-agy
```

The first command asks Astra high for an assessment. The second reuses that assessment and runs the selected work with Codex. The third changes the goal and switches to the [assigned mixed team](visual-workflow.md#assigned-models). It gets a fresh assessment. You can go straight to live dispatch on the initial import. Check provider access with `python -m pwo doctor` and choose a profile authorized for the research. Live dispatch can involve many calls, including one per manuscript section.

| Typical starting material | Stage | First action in the full workflow |
|---|---|---|
| An open question | IDEA | **plan** asks three research planners to frame the problem and a first test. |
| An approach or design | PROPOSAL | **plan** asks three experiment planners for a discriminating comparison. |
| Initial measurements | PILOT | **explore** starts [one research round](exploration-and-lean.md), with creative questions, competing explanations and practical transfers. |
| A developed study | STUDY | **consolidate** starts [confirmation planning](consolidation.md), including matched comparisons, ablations, replication and code review. Automatic live intake checks first for a [stronger coherent research opportunity](exploration-and-lean.md#testing-the-strongest-claim). |
| A working manuscript | DRAFT | **polish** reviews the existing sections and proposes edits for those marked for revision. |
| A substantially complete article | FINAL | **finalize** reviews the argument and sections, checks the 9–10 main-page target when measurable and requests independent desk and reviewer risk assessments from Astra, Neon and Opus. |

With `--goal`, the author can ask for a different action. For example, a complete article can enter consolidation directly. When the only input is an idea and the goal is final review, the host records `NEEDS_MANUSCRIPT` and stops. Evidence-based exploration without usable observations goes to planning. A mature draft can seed a confirmation plan from its claims, with missing measurements flagged. Intake never authorizes a benchmark run, release or submission.

`--codex-only` is an advisory profile. Planning uses one model, consolidation produces a plan, and finalization omits the independent Claude risk check. In either profile `--assess-only` stops before the first downstream action.

## Understand the output

- `intake/report.md` gives the reason, working question, evidence, gaps and links to completed work. `intake/decision.json` also records the author's goal, recommended and effective routes, provisional thesis, strongest rival and what could change the conclusion.
- `intake/sources.json` records original names, hashes, selected measurement locations, import notices and GitHub revisions. `inputs/` holds the imported text and result summaries. A number in a paragraph remains a reported claim. A CSV or JSON value can be traced back to a location, which still leaves its scientific validity to be checked.
- `intake/<profile>/<goal>/` holds the assessment, initial plan or editorial reports. Identical completed requests reuse the saved work. For further research use the ordinary `explore` and `consolidate` commands. Their reports live in `exploration/brief.md` and `consolidation/report.md`. Confirm trusted code separately before [executing a study](consolidation.md).
- `project.json` starts with the question, limitations and selected observations. The host preserves manual changes. Before a full writing cycle, [complete the experiment and citation registries](../README.md#adapt-to-your-research). A matching pair of project and reference registries can supply bibliographic metadata. Imported execution commands are always excluded.
- A new import is a snapshot. Reopening it checks the saved inputs for changes. Use a new output directory to assess a changed source and preserve earlier reports.

## Manuscripts and repositories

Text PDFs require `pdftotext`. Supply OCR text for scans. DOCX uses Word body paragraphs, and legacy DOC requires `antiword`. Plain text, Markdown, reStructuredText and TeX are read directly. The importer does not expand TeX includes. Use a compiled text PDF or flattened source for a multi-file article.

The reviewer separates recognized headings, findings and appendices. Unstructured text receives one prose review. The blind reader sees only the abstract and introduction when both are available. Long passages can be excerpted. Polish writes `reviewed-sections.md` and individual change records separately. It rejects ambiguous or overlapping substitutions and changes to protected numeric, citation and math tokens. Check meaning, equations and references in the original before adopting edits. Finalization leaves prose intact and inventories recognized formal statements for a TeX source. For rendered figures, page images and a deeper scientific panel, use [the existing TeX and PDF review](story-and-reader.md#audit-a-paper-that-already-exists).

GitHub import accepts an HTTPS repository root. It reads the default branch at a recorded commit using the GitHub CLI when available or public API access. Use a signed-in `gh` with repository access for private projects, or give a local checkout. No imported scripts are run. Directory scans prioritize up to 12 eligible artifacts per source and inventory up to 80 code filenames. They skip hidden directories, links and common secret filenames. Review the selection before sharing private work. Use explicit files for a narrower import.

Each file can be up to 24 MB. For CSV summaries, include a header and at most 20,000 rows. Columns such as dataset, method, seed and split should identify rows uniquely. Supported values include accuracy, loss, cost, runtime and F1. JSON summaries can supply named numeric fields. Up to 16 unambiguous measurements per result file are proposed for intake. Check the complete benchmark grid separately during consolidation.
