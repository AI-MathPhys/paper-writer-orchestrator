# What will readers remember?

Suppose an abstract promises a faster method, while the paper shows a reduction in measurements only on finite maps. A reader who remembers “faster everywhere” has lost two important conditions. A reader who sees only the title and cannot recall a numerical estimate may have missed nothing essential. The audience review compares these readings against the actual result.

## When the panel runs

The panel follows a successful [skim](revision.md) at a major or final editorial milestone. Resolve outstanding editorial objections first. A minor correction skips the panel. See `editorial-schedule.json` for the decision on the current manuscript.

For a [scoped revision](revision.md), set `editorial_stage` to `major` or `final` in the plan and leave `skim` enabled. A live review shares the selected scientific text and available isolated figures with the configured reviewers. Use `--codex-only` to keep all assignments within Codex. In mixed mode Opus handles the neighboring scientist and chair. The other readers use Astra. Separate sessions limit context sharing, but several readers can still share a model family's biases.

## What each reader receives

| Reader ID | Material |
| --- | --- |
| `title` | Title and graphical abstract, when present |
| `figures` | Abstract, numbered main figures and their captions |
| `main` | Main article and its figures, through the end of the main text |
| `statements` | Recognized mathematical statements, definitions and assumptions across the article, with proofs hidden |
| `expert` | Full scientific argument, including proofs, figures and supplement, for a skeptical specialist |
| `adjacent` | Title, abstract, introduction and closing discussion for a scientist in a neighboring field |

Readers work independently. They explain the previous state of knowledge, the result, its consequences and limits, what they would remember and how confident they are. Each supplies a quotation from the assigned text. Only the chair sees the collected answers. The chair checks each account against the manuscript and identifies conflicts, material losses and omissions expected from limited context. A distinctive comparison or obstruction can matter more than a headline number.

## How to read the decision

Open `audience-review.json` beside the current manuscript. Compare the individual `readers` with `assessment.comparisons`. The chair's `recall` and `distinction` describe what survived the reading and what sets this result apart. Check the quoted evidence before acting on the recommendation.

| Diagnosis | Route | Consequence |
| --- | --- | --- |
| `CLEAR` | `KEEP` | Leave the passage alone. |
| `COMMUNICATION` | `EDIT` | Repair a specific break in wording, order or visual explanation. |
| `UNDERUSED` | `CONSOLIDATE` | Bring a specific existing finding or comparison into the argument. |
| `LIMITATION` | `REASSESS` | Reconsider the supported scope or venue. Exploration requires separate authorization. |

Only `EDIT` and `CONSOLIDATE` return required editorial tasks and a `REVISE` status. A venue reassessment or incomplete coverage without required edits is `ADVISORY`. The panel never changes a manuscript, chooses a venue or launches research. A `PASS` covers communication. It cannot establish scientific validity, acceptance prospects or a person's actual recall after a delay.

## Coverage and reproducibility

The review expects flattened TeX in the supported article formats. Custom macros, nonstandard section headings and unmarked appendices can obscure boundaries. Inspect these before sharing material. A paper without recognizable theorem environments has no statements reading. The neighboring reader can use the unheaded opening in the Nature template.

The host can restore embedded vector drawings, convert referenced standalone figures and use isolated crops of supported inline drawings from an existing PDF. It never compiles the source for this review or substitutes whole manuscript pages. Ambiguous or unavailable graphics appear under `views` as `unavailable`. A caption can still be read. Offline, example and fixture runs record `NOT CHECKED`, list `unchecked` graphics and skip all rendering and model requests. Their empty task lists and default `KEEP` carry no review verdict.

The report records a SHA-256 digest of the source and separate fingerprints for each view and delivered image. Unchanged assignments reuse checked receipts under `work/revision-readings`. Long texts are read in bounded parts within the assigned view. A fresh view gets a fresh reading. Keep reports and receipts private because they contain manuscript quotations.
