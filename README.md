# Paper Writer Orchestrator

[Review research coverage before drafting](docs/synthesis.md) and export a complete archive of the strategic ML campaign.

[Run theory-driven empirical validation and resolve mathematical conflicts](docs/parallel-validation.md) alongside exploration and Lean verification.

**Choose the manuscript review route.** For a Grand Tensor AI manuscript with no human review, use `--publication-mode ai-only --manuscript-id GTT-001 --manuscript-version v1` with the actual programme ID and release version. Use `--publication-mode human-reviewed` when human review is intended. [Publication settings and examples](docs/publication-statements.md) cover running, polishing, model attribution, the research and verification table and the local review record.

**v0.21.0 supports three paper workflows.** Unmarked workspaces retain the ICLR, ICML and NeurIPS workflow. The [ATMP and CMP workflow](docs/mathematical-physics.md) adds conjecture exploration, independent proof review, optional Lean checks, individual section writers and rendered figure review.

All three tracks support [prior research at intake](docs/prior-work.md). Supply `--idea` and `--instructions` alongside repeatable `--notes` files or directories. For renewal geometry use `--grand-tensor FILE` to pin an edition or `--renewal-geometry` to select the configured monograph. The first live reviewer distinguishes inherited results, consolidation tasks and open research before routing the paper.

For a live mathematical physics project, [supervised exploration](docs/mathematical-physics.md#supervised-exploration) adds an independent scientific challenge, stagnation detection and per-agent timing reports. A [scope editor](docs/mathematical-physics.md#choosing-when-to-write) decides whether to pursue a specific test, draft a compact paper or pause on a persistent obstacle. It assesses journal fit separately. Compact drafts have two focused repair passes. [Public-source reading](docs/mathematical-physics.md#reading-public-sources) supplies page-linked evidence for theorem comparisons.

The [Nature Portfolio workflow](docs/nature-portfolio.md) selects a journal, challenges the scientific ceiling, and plans four to six multirow figures. It protects ambitious targets across cycles and routes quantum-heavy contributions to npj Quantum Information.

All Nature targets use the Atlas template and [section-specific writing and review instructions](profiles/nature-portfolio/sections.md). The outline groups the figures into three to five findings, develops a longer Discussion and places detailed Methods before a self-contained supplement.

```sh
python -m pwo init local/nature --profile nature-portfolio --example
python -m pwo run local/nature
python -m pwo verify local/nature
```

For a mathematical physics example run

```sh
python -m pwo init local/journal --profile mathematical-physics --venue CMP --example
python -m pwo run local/journal
```

See the [eight-paper reading notes](docs/mathphys-sample.md) and [journal instructions](profiles/mathematical-physics/writing.md) for how the planner chooses sections and figures.

## Machine learning profile

Aim for a spotlight or oral contribution. Work can start with a question, an experimental record or an existing manuscript. Each paper has its own Git workspace.

Live mixed ML runs and [imported manuscript reviews](docs/story-and-reader.md) automatically return to [bounded exploration](docs/autonomous-experiments.md) on a scientific pivot. When a trusted [study catalogue](docs/review-driven-research.md) is exhausted, the team can [write, audit and run new Python experiments](docs/python-research.md) using the latest panel feedback. Install the optional guest once and pin a split table for real-data studies. Native programs require explicit `--local-runners` authorization. Use `--registered-only` for catalogue work alone or `--stop-after-review` to skip exploration. An archive comparison with missing data stays open.

The [writer](skills/paper-writer/SKILL.md) gives the abstract a single qualitative argument, closes the introduction with **Our contribution.** and ends Discussion with a brief **Outlook.** A separate reader evaluates the supplement on its own. The [display director](skills/paper-figure-director/SKILL.md) reserves space for at least one numbered figure in Experiments, separate from the graphical abstract. Main tables are optional. When a figure makes the finding clear, the director can put the exact values in a supplementary table.

Every role follows the [shared research and review scope](skills/paper-scope.md). Reviewers focus on the scientific advance, its strongest rival explanations, evidence and communication. They ignore author counts, affiliations, email details, availability statements and AI use declarations. They still check how the study was conducted and whether the reported evidence supports its conclusions.

The [section budgets](docs/section-budgets.md) explain how each track allocates space. Inspect `section-budget.json` beside the snapshot PDF for measured lengths and editorial guidance. The ML track plans around rendered pages, Nature uses journal-specific word counts, and CMP and ATMP protect the central proofs.

Live writing runs [review rendered pages](docs/section-budgets.md#review-the-rendered-pages) before freezing the paper. Writers revise individual passages. The [figure director](skills/paper-display-director/SKILL.md) coordinates repairs to figures, tables and captions across all three tracks. Each affected display gets its own maker and an independent reviewer who checks the recompiled page. See `layout-review.json` one level above the paper directory for page coverage, assignments, changes, rejected edits and outstanding issues.

A generated ML paper needs only `main.tex` and `neurips_2026.sty`. The [writing workflow](docs/writing-workflow.md#manuscript-format) covers the 9–10 page target, embedded figures and numeric citations. See [publication statements](docs/publication-statements.md) for the first-page code link, Nature archive and licence fields, and the AI use text shared by all tracks.

## Start with what you have

Give [project intake](docs/intake.md) a question, proposal, manuscript, results folder or GitHub repository. It estimates how far the research has progressed and chooses a first action. You can specify the scope independently. A finished paper can go straight to a polish pass, and a mature study can start consolidation.

```sh
python -m pwo intake local/idea --idea "Can equal forecast errors lead to different inventory decisions?"
python -m pwo intake local/study --source examples/commuting
python -m pwo intake local/article --source draft.pdf --goal polish
```

Each example creates a new workspace. Read `intake/report.md` inside it for the provisional route. To ask the intake agent alone, run `python -m pwo intake local/article --live --codex-only --assess-only`. To start the assigned team, use `python -m pwo intake local/article --live --allow-agy`. Live calls share selected research material with the chosen providers. The original files stay unchanged. Bare `init` still creates the public teaching example.

[Figures and model assignments](docs/visual-workflow.md) · [Visual style](writing/FIGURES.md) · [Storyline and reader](docs/story-and-reader.md) · [Writing workflow](docs/writing-workflow.md) · [Style](writing/STYLE.md) · [Rubrics](writing/RUBRICS.md) · [Research and design notes](docs/research.md) · [Example project](examples/commuting/project.json) · [Role skills](skills) · [Tests](tests/test_orchestrator.py)

```mermaid
flowchart TD
  IN[Idea, manuscript, results or repository] --> I0{Project stage and author goal}
  I0 -->|Plan| I1[First decisive test]
  I1 -->|Measurements available| A[Question and measured results]
  I0 -->|Explore| A
  I0 -->|Consolidate| P
  I0 -->|Polish| I2[Review individual sections and suggest revisions]
  I0 -->|Finalize| I3[Check consistency and remaining risks]
  A --> M0[Mechanism]
  A --> RR[Competing explanation]
  A --> TT[Transfer with existing data]
  A --> QQ[Questioner explores three new angles]
  QQ --> IQ[Investigate, rank and compare with the working story]
  M0 --> IQ
  RR --> IQ
  TT --> IQ
  IQ --> B0[One thesis, rival explanations and decisive test]
  IQ -. One challenger next round .-> RR
  B0 --> AP[Three practical applications]
  AP --> AR[Review relevance and measured comparisons]
  AR --> X[Short argument and rival explanation]
  X --> O[Compare the signature claim with measured support]
  O --> W[Independent novelty and impact pitches]
  W --> Y{Can a stronger result fit this story?}
  Y -->|Yes| T1[Open a measurement or attack the prediction]
  T1 --> A
  Y -->|New data required| Z[Save the decisive test and retain open ideas]
  Z -->|New evidence| A
  Y -->|Dispersion or model limit| C1{Can another reviewer overturn the stop?}
  C1 -->|Yes| T1
  C1 -->|No, case too weak| Z1[Pause without drafting]
  C1 -->|No, strong supported case| AP1{Real-world evidence sufficient?}
  AP1 -->|No| Z
  AP1 -->|Yes| B{Confirmation complete for this question?}
  Z -->|Confirmation gap only| P[Freeze evaluation plan and organize code]
  B -->|No| P
  P --> J1[Run matched benchmarks and ablations]
  J1 --> J2[Replay jobs and analyze independent units]
  J2 --> J3{Independent confirmation review}
  J3 -->|Repair design or implementation| P
  J3 -->|Weak claim or new boundary| A
  J3 -->|Supported, reassess measured results| A
  B -->|Yes| C[Freeze evidence for writing]
  C --> S[Evidence-based storyline]
  S --> D[Outline]
  D --> E[Literature and source support]
  D --> F[Plan displays from bound metrics]
  E --> G[Write sections]
  F --> G
  G --> FV[Choose main tables and figures, then organize the supplement]
  FV --> FA[Individual makers and visual reviewers]
  FA --> PF[Lean inventory and formalizer]
  PF --> H{Evidence + PDF checks}
  H -->|Failure| I[Block and retain diagnostics]
  H -->|Pass| T[Tag Git snapshot]
  T --> R[Blind reading of the opening]
  R --> V[Compare first impression with intended message]
  S --> V
  V --> U[Separate reviews of sections, findings and displays]
  U --> J[Blind scientific panel]
  J --> K[Novelty and citations]
  J --> L[Theory and counterexamples]
  J --> M[Data and rendered pages]
  K --> N[Chair and decision rules]
  L --> N
  M --> N
  U --> N
  N -->|Editorial changes| G
  N -->|Pivot| A
  N -->|Ready| O[Human decision]
```

## Decide whether to draft

The ML workflow asks [what could turn the strongest claim into an oral-level result](docs/exploration-and-lean.md#testing-the-strongest-claim) during automatic intake of mature projects, each exploration round and full manuscript review. A feasible, consequential test of the same question takes priority over consolidation or polishing. Two useful applications can still leave the signature effect untested. Read `exploration/brief.md` for the best-supported claim, stronger prediction, fair comparison and result that would rule it out.

Use `python -m pwo run local/pilot --live --allow-agy --auto-research --autonomous --rounds 3` to authorize bounded numerical pilots even before the first draft. An empirical question without the required archive stays open. Explicit requests for polishing or finalization retain their scope.

A promising story leads to a [confirmation study](docs/consolidation.md). The team freezes a common protocol, organizes the code, runs the full benchmark grid and checks reproducibility. A weak result reopens exploration. A design flaw calls for repair. Even a supported result returns to the scientific panel before drafting.

The central question stays provisional. A questioner explores a deeper mechanism, a different framing and a wildcard. A separate investigator works through all three and ranks them. The team pursues one working question and assigns at most one challenger to the rival branch. See [how the story can change](docs/exploration-and-lean.md#how-the-story-can-change) and open `exploration/questions.md` for the ranked ideas, worked examples and reasons for each decision. A [two-round DAG-Cert example](docs/creative-exploration-example.md) shows how a counterexample sharpened the original question.

Three independent research branches work in parallel on a mechanism, a rival explanation and a transfer to a different setting. A separate reviewer chooses one central thesis, explains where each direction fits and identifies the result that would change the story. See `exploration/branches.md` and the [research workflow](docs/exploration-and-lean.md).

Early exploration includes an [applications agent and reviewer](docs/exploration-and-lean.md#finding-real-world-applications). They propose a feasible study, a current practical decision and a surprising transfer to another domain. Inspect `exploration/applications.md` to see which applications test the thesis and which ones the reviewer set aside. Automatic drafting requires a positive assessment of two distinct, measured real applications. Repeated splits and datasets for the same use case count once.

Continuous research after manuscript review also [searches for applications and runs prepared comparisons in parallel](docs/continuous-research.md#applications-outside-the-original-table). The team can select another table for the next Python study. Its input digest stays attached to the experiment for replay. See `research/applications/latest.json` for the cross-domain findings and the next tests.

For leads that still need data, [run three to five application studies alongside the main campaign](docs/branch-pool.md). The pool searches public archives, checks the split, prepares numeric tables, runs new experiments and obtains independent reviews. It proposes replacements as workers finish. Use `python -m pwo branches PROJECT --status` to distinguish ongoing work from queued ideas, interrupted branches and measured results.

For a mature ML campaign, [run a strategic review](docs/strategy.md) to decide whether the next experiment justifies delaying consolidation. Four briefs and three independent votes test the case for an oral, protect a coherent spotlight contribution and set aside separate paper ideas. Use `python -m pwo strategy PROJECT --live --allow-agy` for a review and append `--follow` for autonomous, evidence-gated research.

Applied strategic exploration also queues independent mathematical reconstruction and iterative Lean formalization as results appear. Opus repairs failed proofs and extends partial proofs using local compiler diagnostics and Astra's statement review. Inspect both with `python -m pwo verify-theory PROJECT --status`. See [verification during exploration](docs/strategy.md#verification-during-exploration) for the compiler requirements, stopping criteria and restart commands.

For [reuse of existing Lean work and Mathlib](docs/lean-resources.md), run `python -m pwo lean-index PROJECT --github` before starting the proof workers. Narrow the search with repeated `--repo` options or use local AI-MathPhys checkouts. An optional pinned Mathlib build adds probability mass functions, real-valued finite sums and arithmetic tactics. Existing Std histories are preserved.

If the paper moved after its initial review, [link its working directory](docs/strategy.md#keep-a-revised-paper-connected) with `--paper-root PAPER_DIRECTORY`. Each strategic hearing checks the manuscript, supplement and recorded research history again and saves the reviewed source hashes.

Aim for dozens of inexpensive pilots across systems. The [autonomous loop](docs/autonomous-experiments.md) tracks a target of 24 systems and preserves failed predictions. After a scientific pivot, mixed ML research [continues while viable new tests remain](docs/continuous-research.md). Omit `--rounds` for ongoing work or set it to an explicit budget of 1–24 new studies. Monitor `research/progress.json` and create `research/PAUSE` to pause between studies. The [writing workflow](docs/writing-workflow.md) keeps the framework and capabilities in Methods and the applications in Experiments. Each prose review reports how the passage flows and what to change or preserve.

The team prioritizes existing literature, public datasets, simulations and offline replay. Live projects may [collect public data](docs/exploration-and-lean.md#public-data-and-computational-scope) from their catalog automatically within a shared 100 GB limit. No new physical experiments are requested.

Start with `python -m pwo explore local/example` after initialization. The goal is a single result with the novelty and impact of an outstanding oral presentation. Independent storyline reviewers propose what would make the paper much more consequential, who would benefit and how to prove them wrong. The team pursues one question at a time. If the decisive data are missing, it tries constructions and counterexamples before asking for a measurement.

Read [the exploration rules](docs/exploration-and-lean.md) and `exploration/brief.md`. A normal `run` only starts writing after the panel documents a scientific reason to stop, a fresh reviewer fails to reopen the question and all reviewers see a strong case in the observed results. Reaching the round budget simply saves progress. Standalone `explore` never drafts.

New projects include a dedicated Lean library. The formalizer proposes proofs for review, tracks statement changes and records checked declarations. Open mathematical items block final acceptance. See [exploration and Lean verification](docs/exploration-and-lean.md) for the commands, call budgets and adoption workflow.

## Visual workflow

[See the worked example and model assignments](docs/visual-workflow.md). The director reads the draft and plans captions and placement. Each graphic is made in its own GPT-6.3 Astra max session and independently reviewed from a rendered image. The opening is unnumbered and captionless. Result panels have tinted title strips, colored letters and evidence-bound marks.

![Example of a captionless graphical abstract](docs/assets/graphical-abstract.png)

## Test the argument

The storyline agent picks the question and decisive comparison before outlining. An isolated reader gets only the abstract, introduction and graphical abstract, or the first numbered figure when no opening graphic exists. A separate call compares the two reports and identifies up to three changes. Open `cycles/0001/narrative/index.md` after a run.

Already have a manuscript? [Review an existing TeX article and PDF](docs/story-and-reader.md#audit-a-paper-that-already-exists) without rewriting them. Prepare the inputs offline, then choose a three-call first reading or a full section and scientific review. Mixed imports use the assigned providers. Add `--codex-only` for an explicitly reduced review. Check confidentiality before sharing research materials.

## Run the public example

Use Python 3.10+, Git, pdfLaTeX with the standard AMS packages, Times fonts, geometry and environ. On Debian the CI job uses texlive-latex-base, texlive-latex-recommended, texlive-latex-extra and texlive-fonts-recommended. Poppler renders the preview images. Existing-paper review also needs `pdftotext`. Install Matplotlib for vector figures. Run from this checkout.

```sh
python -m pip install -r requirements.txt
python -m pwo init local/example
python -m pwo explore local/example --rounds 5
python -m pwo consolidate local/example
python -m pwo run local/example --full
python -m pwo verify local/example
```

The scripted example returns `NEEDS_EVIDENCE` because the summary cannot explain what caused the difference in cost. Try `python -m pwo consolidate local/example` for a separate demonstration of 60 matched jobs with a bundled synthetic classifier. The explicit `--full` override skips exploration and consolidation to exercise the paper pipeline. The resulting review returns `PIVOT_TO_RESEARCH`. These commands make no model calls. Extraction, LaTeX compilation, Git tags and decisions run locally. Read `local/example/state.md` and open `local/example/cycles/0001/snapshot/paper/main.pdf`. The [public input](examples/commuting/inputs/benchmark.csv) is a four-row extract of DAG-Cert, attributed in the [source note](examples/commuting/inputs/source.md).

## Review one section at a time

Keep the house style in [STYLE.md](writing/STYLE.md), local review criteria in [RUBRICS.md](writing/RUBRICS.md) and scientific details in the project's `project.json`. The host supplies these directly to the roles. See the [writing workflow](docs/writing-workflow.md) for the manuscript structure, single-section revision loop, table layouts and sources of the guidance.

```sh
python -m pwo feedback local/example
python -m pwo feedback local/example --section abstract
python -m pwo feedback local/example --section outlook
python -m pwo feedback local/example --section supplement-flow
```

These commands list targets and read a saved review. For a fresh review of one passage, add `--live --codex-only`. Add `--draft` to use a revised workspace `draft.json` with the same frozen evidence and display plan. Single-section checks print the result and leave the prior decision intact.

## Use signed-in CLIs

Run the orchestrator under the same user account you used to sign in. The CLIs retain their own credentials across terminal restarts. Keep the same home directory and Claude configuration directory. No login command belongs in a startup script. See [Claude authentication](https://code.claude.com/docs/en/authentication) and [Antigravity sign-in](https://antigravity.google/docs/install/?tab=cli).

Run `python -m pwo doctor` from the checkout to check all three saved sessions without sending a paper. If one has expired or been revoked, sign in again for that service only.

| Service | Check the session | Sign in when needed |
|---|---|---|
| Codex | `codex login status` | `codex login` |
| Claude Code | `claude auth status` | `claude auth login` |
| Antigravity | `agy login --status` | `agy login` |

On Windows, reopen PowerShell after installing Antigravity so it reads the updated PATH. The orchestrator also checks `%LOCALAPPDATA%\agy\bin\agy.exe`. An older terminal can run `& "$env:LOCALAPPDATA\agy\bin\agy.exe" login --status` directly. A missing executable is an installation or PATH issue. Avoid copying tokens into a repository or shell profile.

```sh
python -m pwo doctor
python -m pwo init local/pilot
python -m pwo explore local/pilot --live --codex-only
```

The reduced exercise uses signed-in Codex. It skips Claude formalization and final risk assessment, Gemini experiments and the three-model consultations. It cannot issue an acceptance recommendation. Start a fresh workspace for an independent mixed review.

The [mixed workflow](docs/visual-workflow.md#assigned-models) uses **Astra and Neon** to draft the paper. **Astra, Neon and Opus** review the science independently and each weighs in on the final decision. All three must support advancement. Each track keeps its own scientific checks. In ML, novelty, theory and empirical evidence each receive three reviews, followed by three risk assessments and three final recommendations. A fresh figure plan takes one call plus separate maker and reviewer calls per graphic. Check confidentiality and subscription terms before enabling a live project.

```sh
python -m pwo run local/pilot --live --allow-agy --refresh
```

**Selective Gemini use.** Run `python -m pwo providers --selective-gemini` once per checkout. Check the setting with `python -m pwo providers`. Use `--live --allow-agy` for mixed workflows that can call Gemini. This setting persists in `local/gemini-selective`. It applies only to this orchestrator checkout. Standalone Antigravity sessions have their own settings.

- **Creative research directions.** Neon proposes new questions, applications and replacement branches. In strategic review it proposes ambitious directions at the opening or after a reframe. In mathematical physics it explores unexpected connections. For Nature it proposes a real-world application.
- **Independent scientific assessment.** Astra, Neon and Opus vote independently at every strategy hearing. Each receives the same evidence without seeing the other votes. Neon also reviews completed confirmation studies and the blind novelty, theory and empirical assessments of full ML manuscripts. Mathematical physics uses one novelty assessment per readiness or final review, and Nature uses one overall assessment per gate. Repeated manuscript sections stay with the regular team.

Astra and Opus handle all other work, including routine panels, funding reviews, experiment design and code, proof checking, Lean, drafting, figures, risk and chair decisions. Large eligible assessments can still require several evidence pages or retries. Selective mode limits assignments, with no fixed token budget.

**To pause Gemini completely**, run `python -m pwo providers --pause-gemini` in the orchestrator checkout, then start the mixed workflow with `--live`. The pause persists in the ignored file `local/gemini-paused` and takes precedence over `--allow-agy`. It leaves account logins and other checkouts unchanged.

While paused, Codex handles drafting and experiment implementation. Claude performs independent mathematical reconstruction and Lean work. Both providers review the science and must agree to consolidate. Previously recorded reviews retain their original authors. The two-provider workflow still runs the mixed scientific checks.

Run `python -m pwo providers --resume-gemini` to restore the default team. Restart active controllers after changing the setting. A pause blocks future Gemini launches and retries in updated controllers. It cannot cancel a request already sent. For the three-provider workflow, include `--allow-agy` again.

- A normal run can finish with an open research question and no paper. Repeat the command to continue `EXPLORE`. Run `python -m pwo verify local/pilot` once there is a tagged cycle.
- `--live` authorizes sending that workspace's research materials to the configured model services. Check each project's confidentiality constraints first. Inputs are copied locally and included in model context. The host does not push project data to a remote.
- `--refresh` looks up declared identifiers with Crossref or arXiv and requires an exact metadata match. Without it, the host checks cached metadata and withholds acceptance. Network failure stops the cycle. `--discover` separately sends public search terms to Crossref. Results are leads, never automatically admitted citations.
- `--allow-agy` enables Gemini Neon through Antigravity for mixed work. Verify your Antigravity account first. Google's migration for individual Gemini CLI accounts is covered in the [adapter notes](docs/research.md#cli-and-registry-references).
- The host removes common model API keys and cloud overrides in child environments and checks the saved CLI logins. There is no API fallback. A successful status check does not guarantee access to a specific model, quota or billing plan. Check those separately.
- Agent calls have a one-hour deadline. A timeout allows one follow-up on the same provider for up to another hour. Claude stays on Opus 5.6 at xhigh effort. The other providers use medium effort for this follow-up. Codex saves local session history so the driver can resume the exact interrupted thread. Each assignment starts a fresh thread. Only context already saved by Codex can be recovered. With no usable thread ID, the driver supplies the original assignment and any available public partial answer. Claude and Gemini use this fallback. A second timeout or malformed answer fails the call. The supervisor may retry the checkpoint from validated receipts.
- The mathematical physics monitor records timeout recoveries in `events.jsonl` and `calls.csv`. Each timing covers the initial attempt and its recovery. A returned response still needs to pass the usual checks. Session IDs stay out of the monitoring log.
- `--retry` retries one quota-related CLI failure after a randomized 15–30 minute delay. Experiment and rendering timeouts are independent.
- `--resume` continues interrupted section or panel reviews at the latest unchanged local tag. Repeat the original provider flags, for example `python -m pwo run local/pilot --live --codex-only --resume`. It revalidates completed reports. If the failure happened before the tag, correct the cause and start another cycle.

## Adapt to your research

Use [intake](docs/intake.md) to create a **new** workspace alongside the original research. For a full writing cycle, review the generated configuration and complete the evidence and citation registries. Keep credentials and private datasets out of the workspace.

1. Set `brief`, `source` (prefer a repository URL pinned to a commit), `parameters` and `limitations`. Include what was not measured. Put source excerpts and supporting materials in `inputs/` and name them in `support_files`. Use plain filenames, with no subdirectories.
2. Review the exploration headline and leads and configure the paper’s Lean repository. Define `metrics` using lowercase IDs. Each CSV filter must match exactly one row. JSON selectors use a slash-separated JSON pointer. Precision is the number of decimal places to display. Use `tables` to group counts, estimates and intervals. The optional `chart` specifies two to eight nonnegative estimates in common units.
3. Register references with DOI or modern arXiv identifiers, title, ordered authors, year and venue, following the example. Include citable passages with locators in `support_files`. The host generates the inline numeric bibliography. A successful lookup establishes metadata, while the novelty reviewer judges source support.
4. Run a cycle. Inspect the decision before the next invocation. Add evidence to address the open findings. The working draft and prior decision feed the next plan.

Example metric declarations inside `project.json` follow this format.

```json
{
  "metrics": {
    "cost": {
      "file": "summary.csv", "where": {"method": "paired", "regime": "rare"},
      "column": "mean_cost", "digits": 2, "label": "Paired cost (steps)"
    },
    "coverage": {
      "file": "results.json", "pointer": "/audit/coverage",
      "digits": 3, "label": "Observed coverage"
    }
  }
}
```

The writer returns structured sections. `{{cost}}` binds a value and `[@paper_key]` binds a citation. The host rejects raw digits in ordinary manuscript text, unknown keys and unreferenced registry entries. For directed articles, the host attaches selected display references after drafting. Manual chart configurations use explicit `[[figure]]` and `[[table-1]]` markers. The [writer contract](skills/paper-writer/SKILL.md) documents optional theorem and lemma blocks. Use `--live --review-only` to supply your own structured `draft.json` in place of the writer. The separate `review-tex` command handles existing single-file articles. Flatten multi-file LaTeX projects first.

### Experiment boundary

Add `experiment_descriptions` with one non-secret description per registered command. Three planners assess the experiment. Gemini Neon proposes an implementation and selects the registered jobs. The operator specifies the actual executables in `experiment_commands`, for example `[["python", "export_results.py"]]`. Only `--live --allow-agy --experiments` runs them, from the workspace, before evidence capture. The script must write the declared files in `inputs/`. This executes local code with your permissions. Use reviewed workspaces and programs. The host never evaluates an agent reply as code or a shell command.

### Run several papers

```sh
python -m pwo run local/paper-a local/paper-b --jobs 2 --live --codex-only
```

Each initialized project gets a research decision and at most one full cycle. The default is one project at a time. Each active project can launch three concurrent reviewers. A lock prevents overlapping runs on the same workspace. A failed project leaves diagnostics and does not cancel others. Exit status is zero for completed cycles, including a pivot or editorial revision, and nonzero for a blocked workflow.

## Inspect the record

| Path inside a paper workspace | Purpose |
|---|---|
| `ledger.jsonl` | Evidence captures with source revision, parameters, raw values, displayed values, selection rules and hashes. A capture can precede a failed draft. |
| `cycles/0001/work/` | Plans, literature leads and role outputs, excluded from the blind panel inputs. |
| `cycles/0001/snapshot/` | Frozen paper, chart, references, bindings, proof IDs, registered metadata and raw inputs. |
| `cycles/0001/gates.json` | Snapshot hashes and typesetting warnings. Use `python -m pwo verify local/pilot --cycle 0001` to compare against Git. |
| `cycles/0001/narrative/index.md` | Storyline, reader reconstruction, seven comparisons and targeted edits. |
| `cycles/0001/editorial/index.md` | Independent section feedback in reading order, display recommendations and a final coherence check. |
| `cycles/0001/snapshot/paper/layout.json` | Main text page count after placing figures and tables. |
| `cycles/0001/reviews/` | Three structured reports, with claim traces and attempted falsifications. |
| `cycles/0001/decision.md` | Chair rationale, unresolved issues and up to three next tasks. |
| `state.md` | Latest outcome and link to the working draft. A score regression retains the previous draft. |

The driver requires all scientific reviews to pass, all three chairs to agree, refreshed reference records, no score regression and no outstanding blocker or editorial correction. Closing an earlier objection requires all three chairs to identify the same changed raw file and explain why it resolves the issue. The host checks the file change. `ACCEPT_FOR_SUBMISSION` is internal advice. The software never submits a paper.

### Boundaries of this version

The NeurIPS preprint layout supports multiple grouped results tables, a graphical abstract and usually one or two main result figures with a total of up to four across the article and supplement, simple mathematical displays and up to 240 kB of input text per call. The empirical reviewer receives up to twelve rendered pages when Poppler is available. Independent directories and file hashes isolate ordinary workflow state. They do not constitute a security sandbox for untrusted programs. A Git tag records an exact candidate but someone with local repository access can change it. The system checks declared quantities and reviewer responses. It cannot prove every prose claim, peer-review a field autonomously or validate an entire Lean development.

## Tests

```sh
python -m unittest discover -s tests -v
```

Set `PWO_TEX_TEST=1` to include real two-cycle integration and main-text page limit tests. CI uses the offline fixtures and never needs provider credentials.
