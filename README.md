# Paper Writer Orchestrator

**Evidence-first research workflows for AI-assisted scientific writing, verification and review.**

[![Offline tests](https://github.com/AI-MathPhys/paper-writer-orchestrator/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/AI-MathPhys/paper-writer-orchestrator/actions/workflows/test.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE) [![Citation](https://img.shields.io/badge/Citation-CFF-3775A9)](CITATION.cff)

Paper Writer Orchestrator (`pwo`) is a local Python framework for coordinating research planning, computational studies, mathematical verification, manuscript preparation and independent review. It is designed for researchers who want to use AI agents while preserving the connection between scientific claims and the evidence underlying them.

Start from a research question, an experiment archive, a collection of notes, a GitHub repository or an existing manuscript. The orchestrator identifies the appropriate next stage, maintains a record of evidence and decisions, and either advances the work, requests a targeted revision or returns to research when the evidence is insufficient.

The project is developed within [AI-MathPhys](https://github.com/AI-MathPhys), alongside scientific software and reproducibility work in [AI-SysBio](https://github.com/AI-SysBio). Version 0.36.0 is a research prototype. Human scientific review, independent replication and responsibility for publication remain essential.

For [Grand Tensor AI](https://ai-mathphys.github.io/grand-tensor-theory/), the [publication synchronizer](docs/publication-statements.md#grand-tensor-release-sync) updates the public catalogue and RSS feed from confirmed deposits across all three tracks.

**[Quick start](#quick-start-no-model-account-required) · [Publication profiles](#supported-publication-profiles) · [Workflow](#how-it-works) · [Verification](#evidence-and-verification) · [Documentation](#documentation)**

## What's new in 0.36

[Changes from 0.31 through 0.36](docs/changes-0.36.md) · [Earlier milestones](docs/changes-0.30.md)

All three tracks now distinguish small corrections from major editorial decisions. Preserve successful prose through [blind comparisons](docs/competition.md), study [comparable papers](docs/literary.md) and test what [independent readers](docs/audience.md) understand from different parts of the article. Set `editorial_stage` to `minor` in a revision plan for a local correction, or use `auto` for the default schedule.

The [private editorial library](docs/private-editorial.md) evaluates versioned outputs on development and held-out examples. It can also check approved personal rules locally. It has no automatic access to your writing history. Keep private material outside project files. Use `public_writing_guidance` for project instructions intended for providers.

Start from an approved TeX manuscript and [revise only selected passages](docs/revision.md). Follow a changed theorem or measurement to its dependent claims, compare updated figures with approved artwork, and check whether a reader can recover the argument while skimming. Each profile has its own guidance for evidence and exposition. The [finalization workflow](docs/finalization.md) can build the exact deliverable, check supplied venue constraints and package a source archive.

Try an appendix-only edit offline in a fresh directory.

~~~sh
python -m pwo revise examples/scoped-revision/main.tex --inspect
python -m pwo revise examples/scoped-revision/main.tex local/revised --plan examples/scoped-revision/plan.json
python -m pwo revise local/revised --verify
~~~

Inspect `local/revised/changes.diff` and `local/revised/changes.md`. A successful preservation check leaves unevaluated science and compilation visibly marked as **NOT CHECKED**.

## Existing projects

All three profiles now share [writing policies and versioned workspaces](docs/portability.md), a [scientific inventory and supplement budget](docs/synthesis.md), [research supervision](docs/supervision.md) and [revision-aware referee reports](docs/referees.md). A submission recommendation and an impact rating are recorded separately. Every new frozen draft carries its policy sources. Existing snapshots remain readable without migrating their contents.

Inspect a project, check a standalone paper for repeated material or verify a completed review locally.

~~~sh
python -m pwo policies local/first --role introduction
python -m pwo inventory paper/main.tex --track machine-learning
python -m pwo release paper/main.tex review/v1 --verify
~~~

The inventory covers scientific sections, proofs and displays. Its automated overlap flags are leads for review. A live panel requires an explicit request. No command submits a manuscript.

## Inspect a verified offline example

The [release-check demonstration](examples/release-check/) includes an actual [rendered PDF](examples/release-check/artifacts/paper.pdf), [evidence ledger](examples/release-check/artifacts/ledger.jsonl), [verification report](examples/release-check/artifacts/verification.json) and [reproduction script](examples/release-check/reproduce.py). The original snapshot passed verification; an unregistered numerical claim and a modified copy of the frozen manuscript were independently checked and rejected. The scripted scientific review retained a blocker and returned `PIVOT_TO_RESEARCH`, demonstrating that compiling a paper does not itself establish its scientific claims. This is a publicly attributed teaching fixture, with no live model calls or claim of independent scientific validation.

```sh
python examples/release-check/reproduce.py local/public-demo-output
```

Run this after installing the offline prerequisites below. The output directory must not already exist.

## Quick start (no model account required)

The repository includes a small, scripted teaching example using publicly attributed measurements. It exercises the actual local evidence extraction, manuscript rendering, Git snapshot and verification machinery without sending anything to an AI provider.

**Requirements:** Python 3.10+, Git, a working `pdflatex` installation (standard AMS packages, Times fonts, geometry and environ), and Poppler (`pdftotext`, PDF/image rendering). On Debian, the offline integration tests use `texlive-latex-base`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended` and Poppler. The mathematical-physics profile additionally uses Latin Modern and TikZ; see its [setup instructions](docs/mathematical-physics.md#start-here).

```sh
git clone https://github.com/AI-MathPhys/paper-writer-orchestrator.git
cd paper-writer-orchestrator
python -m pip install -r requirements.txt
python -m pwo init local/example
python -m pwo run local/example --full
python -m pwo verify local/example
```

The `--full` override intentionally exercises the paper pipeline on the fixture rather than waiting for additional research. The scripted review returns `PIVOT_TO_RESEARCH`, not acceptance. Inspect `local/example/state.md` and `local/example/cycles/0001/snapshot/paper/main.pdf` for the manuscript and accompanying evidence record. To exercise the research-first path separately, initialize a fresh example and use `python -m pwo explore local/example2 --rounds 5` after initialization; the fixture reports `NEEDS_EVIDENCE` rather than inventing a stronger result.

The [public example measurements](examples/commuting/inputs/benchmark.csv) and [source attribution](examples/commuting/inputs/source.md) are included. The following illustration and [numbered result figure](docs/assets/figure-1.png) are examples of the live figure workflow, not outputs of a new AI call during the offline demo.

![Example graphical abstract illustrating a research question](docs/assets/graphical-abstract.png)

## Supported publication profiles

Profiles select research, article structure, typesetting and review conventions; they are **working targets**, not assurances of journal acceptance or complete compliance with a venue's current author instructions. Always validate the actual venue, year, article type and disclosure rules before submission.

| Profile | Current targets | Manuscript and review format |
|---|---|---|
| `machine-learning` (default) | ICLR, ICML, NeurIPS | Conference-oriented LaTeX in a shared NeurIPS preprint layout; 9–10 main-page working target; methods, experiments, figures/tables, references and supplement. Includes novelty, theory and empirical review. |
| `nature-portfolio` (alias `nature`) | Nature, Nature Communications, Nature specialist journals and a dedicated npj Quantum Information route | Journal-oriented article with Introduction, Results, Discussion, Methods, supplementary information and planned multi-panel figures. Selects a journal-specific scientific scope and word-count budget. |
| `mathematical-physics` | Communications in Mathematical Physics (CMP), Advances in Theoretical and Mathematical Physics (ATMP) | Theorem- and proof-oriented LaTeX, mathematical exploration, conjecture and counterexample review, optional Lean formalization, numerical checks and rendered figures. |

<details>
<summary>Nature specialist targets in the current shortlist</summary>

Nature Computational Science, Nature Machine Intelligence, Nature Physics, Nature Methods, Nature Materials, Nature Electronics, Nature Photonics, Nature Nanotechnology, Nature Astronomy, Nature Energy, Nature Climate Change, Nature Sustainability, Nature Chemistry, Nature Neuroscience, Nature Biotechnology, Nature Biomedical Engineering and Nature Geoscience. Nature and Nature Communications are also included. The quantum-information route uses npj Quantum Information when that subject is central to the contribution.

See the [implemented shortlist](pwo/nature/selection.py) and [Nature profile guide](docs/nature-portfolio.md). The journal-fit procedure is an internal scientific planning policy; it has no affiliation with or endorsement from the publishers.
</details>

Try the other profiles without model accounts, using fresh workspaces:

```sh
python -m pwo init local/nature --profile nature-portfolio --example
python -m pwo run local/nature
python -m pwo verify local/nature

python -m pwo init local/math --profile mathematical-physics --venue CMP --example
python -m pwo run local/math
python -m pwo verify local/math
```

See the [Nature Portfolio](docs/nature-portfolio.md), [mathematical physics](docs/mathematical-physics.md) and [section budgets](docs/section-budgets.md) guides for full examples and limitations.

## How it works

```mermaid
flowchart TD
    A[Question, notes, results or manuscript] --> B[Local intake and scope assessment]
    B --> C[Plan and explore competing hypotheses]
    C --> D[Consolidate and freeze measured evidence]
    D --> E{Sufficient evidence?}
    E -- No --> C
    E -- Yes --> F[Evidence-bound draft and visual production]
    F --> G[Local checks and frozen Git snapshot]
    G --> H[Independent scientific and editorial reviews]
    H --> I{Review outcome}
    I -- More evidence needed --> C
    I -- Revision needed --> F
    I -- Ready for author review --> J[Human review and publication decision]
```

1. **Intake:** distinguish an idea, pilot, mature study, draft and near-final manuscript. Select a specific next action rather than treating every input as ready for writing. An existing article can enter a focused editorial review without being rewritten.
2. **Exploration:** investigate the leading hypothesis, competing explanations, transfer to other settings and decisive falsification tests. Research can stop without producing a paper; unsupported results and missing data stay open.
3. **Consolidation:** design matched comparisons, ablations, independent replications and negative controls; retain the complete evidence history. Where applicable, numerical investigations and formal proof checks proceed separately.
4. **Preparation:** build a coherent LaTeX manuscript around frozen metrics, references and selected figures. A figure-maker receives a local brief and declared measurements; a separate reviewer examines the rendered result. The system records the provenance and limits of the data shown.
5. **Review:** evaluate novelty, theory, empirical support and editorial quality. Reviews are isolated from each other's initial responses, and scientific objections can return a project to research. Provider separation is recorded; multiple sessions of a single model are not independent scientific validation.
6. **Decision:** preserve the frozen candidate, the reports and the unresolved issues. An internal `ACCEPT_FOR_SUBMISSION` decision is advisory, not journal acceptance. The software never submits a paper.

The detailed ML strategy and [research coverage reconciliation](docs/synthesis.md) workflows preserve excluded and unsuccessful findings rather than silently losing them. [Theory-driven empirical validation](docs/parallel-validation.md) separates a hypothesis, its mathematical validity and its experimental support.

## Evidence and verification

Final consolidation checks the continuity of every section on all three tracks. Each reader receives the section as rendered in TeX, including proofs and captions, with the preceding and following passages. A series of disconnected statements that obscures an inference returns a specific revision task and a quotation to the writer. Brief definitions and individual short sentences are fine. The report in `prose-review.json` is tied to the manuscript. A revision triggers another reading of the changed passages and affected neighbors. Unchanged assignments reuse verified receipts.

For existing manuscripts, `pwo.prose.propose` takes named passages and their context. Validate each suggestion with `pwo.prose.restore` before editorial integration. This helper protects standard math spans, common formal environments and citation anchors in supported input. It is not a general TeX parser. Review the scientific meaning separately and check the final source against the claim record.

When revising against the same sources, the framing reviewers check their outstanding objections first. New optional polish stays advisory. A missing repair, material regression or scientific misrepresentation can still block release. Changing the set of sources starts a fresh assessment.

After the public literature audit passes, two independent section reviews revisit the introduction and discussion. They check how the nearest prior results affect the motivating gap, novelty, limitations and outlook. Each cites a passage from its own section. A material mismatch returns a section-specific task to the revision cycle before release. The reviewers also handle the unheaded Nature opening and mathematical papers with an integrated conclusion. Their reports are in `literature-framing.json` beside the audit. Any change to the manuscript or its source comparisons triggers fresh checks.

For existing TeX manuscripts, `pwo.framing.assess` accepts the passing audit and an optional `drafts` mapping of introduction and discussion to their original text. This produces proposed paragraphs for editorial integration. The writer's proposals cannot approve a release. Run the literature and framing checks again on the revised manuscript before obtaining the final referee reports.

Live manuscript consolidation checks every cited work, including appendix citations, across all profiles. Use a DOI (including a Zenodo paper version), an arXiv ID, or a versioned native alphaXiv or HAL ID. A DOI record alone cannot establish access. The reader tries to locate an arXiv copy. Set the registry entry's `public_url` to an arXiv abstract page or a direct open paper on an approved scholarly host (PMLR, NeurIPS, ACL, CVF, OpenReview or Berkeley Digital Collections). Private notes can establish attribution internally. Credit their contributors and supply self-contained proofs in the manuscript.

The check retrieves public PDFs by identifier or approved URL, checks title and author, and records the edition and checksum. A separate reviewer checks coverage of closest alternatives, foundations, adjacent work and recent developments. Missing evidence or a material gap requires revision. See `literature-audit.json` beside the manuscript coverage record. This is a coverage assessment, not a proof of priority or a substitute for checking the cited passage. Offline examples and fixtures make no access claims.

[Public literature discovery](docs/literature-search.md) checks **Crossref, arXiv, HAL, Zenodo and alphaXiv** together across all three tracks. Set `public_query` in the project for a focused live search. A live `--refresh` can also use public terms from verified reference titles. Set `public_query` to `false` to disable discovery. The novelty review and the introduction and discussion writers use the same search evidence.

Record additional manual searches in `work/literature/searches.json` as an array of objects with `query`, `finding` and `keys` (a list of cited keys). Only send public search terms to external indexes. The reviewer reads this record to distinguish a missing comparison from an optional lead. It does not search the web. The supervised mathematical physics reader can scout additional preprints when `_discover` is true in `work/literature/links.json`.

The orchestrator combines model-assisted interpretation with deterministic checks performed by the host program. It does not treat plausible generated text or agreement between model reviewers as proof.

| Mechanism | What it checks |
|---|---|
| Versioned evidence | Source revision, declared inputs, parameter settings, selection rules, raw/displayed values and file fingerprints. |
| Numerical bindings | CSV selectors must resolve uniquely, JSON pointers must resolve, and values must be finite. Unknown metric and citation keys and unbound raw numbers in structured manuscript text are rejected. |
| Artifact consistency | Frozen inputs, rendered tables, snapshot hashes and layout checks help identify changed or mismatched release artifacts. |
| Citation records | Public metadata can be refreshed. Check the cited passage against the scientific claim. |
| Theory | Proof inventories, optional Lean 4 checking and axiom inspection distinguish machine-checked declarations from still-open mathematical statements. |
| Independent review | Isolated reviews, claim traces, competing explanations and decision records make disagreements visible; human evaluation of science remains essential. |

For a structured manuscript, `project.json` declares values that the writer may cite:

```json
{
  "metrics": {
    "cost": {
      "file": "summary.csv",
      "where": {"method": "paired", "regime": "rare"},
      "column": "mean_cost", "digits": 2, "label": "Paired cost (steps)"
    },
    "coverage": {
      "file": "results.json", "pointer": "/audit/coverage",
      "digits": 3, "label": "Observed coverage"
    }
  }
}
```

The writer uses `{{cost}}` for the registered measurement and `[@paper_key]` for a registered citation. The host resolves the actual values, captures its inputs and assembles the formatted manuscript. A manually imported article is reviewed as supplied; it does not receive an automatic guarantee that every claim has a machine-checkable binding.

### Inspect and reproduce a candidate

```sh
python -m pwo verify local/example --cycle 0001
python -m pwo feedback local/example
python -m pwo feedback local/example --section abstract
```

| Workspace path | Contents |
|---|---|
| `ledger.jsonl` | Source revision, raw/rounded metrics, selectors and evidence fingerprints. |
| [`research-archive/`](docs/research-archive.md) | Private scientific history across all tracks, including earlier claims, failures, experiment records and scope decisions. |
| [Potential companion papers](docs/companions.md) | Test a possible connection early and preserve independent questions without expanding the main paper. |
| [Manuscript coverage](docs/retrospective.md#after-the-final-render) | Check omitted results, proposed companion papers and actual manuscript passages before release. |
| [Journal referee reports](docs/referees.md) | Collect three independent recommendations for the same manuscript and target journal. |
| `cycles/0001/snapshot/` | Frozen candidate paper, figures, bibliography, input data and bindings. |
| `cycles/0001/gates.json` | Snapshot hashes and typesetting checks. |
| `cycles/0001/reviews/` | Scientific review reports and attempted falsifications. |
| `cycles/0001/decision.md` | Decision rationale, blockers and next steps. |
| `state.md` | Current outcome and working draft. |

The table describes the standard ML workspace; journal profiles have additional track-specific records. See [research coverage](docs/synthesis.md), [math-physics outcomes](docs/mathematical-physics.md#inspect-an-outcome) and [Nature](docs/nature-portfolio.md) for additional paths.

## Use it with your own research

Create a new workspace alongside the original research, not inside it. Local intake does not call a model by default (a GitHub URL still requests a network read).

```sh
python -m pwo intake local/idea --idea "Can equal forecast errors lead to different inventory decisions?"
python -m pwo intake local/study --source ../research --goal consolidate
python -m pwo intake local/review --source paper.pdf --goal finalize
python -m pwo intake local/edit --source manuscript.tex --source summary.json --goal polish
```

Inspect `intake/report.md`, then follow the recommended route. [Intake](docs/intake.md) supports local files, notes and directories, PDF, DOCX, TeX, numerical summaries and GitHub URLs. For a structured writing cycle, review the project configuration, source inputs, metric and reference registries and explicit limitations. Flatten multi-file LaTeX projects for the dedicated single-document `review-tex` command. See [prior research intake](docs/prior-work.md) for repeatable notes and inherited work.

### Live model-assisted mode

For an existing manuscript on any of the three tracks, [choose a goal and resume from the last checkpoint](docs/manuscript-goals.md). Use `run --live --goal auto` to let the editor choose when to explore, consolidate and finalize. Use `--goal finalize` to restrict work to editorial corrections and renewed review.

Live workflows use signed-in **OpenAI Codex, Anthropic Claude Code and Google Antigravity** CLIs. They can use independently assigned reviewers from multiple model families. Check installed versions, access, subscription limits and model availability before starting. There is no automatic paid API fallback.

```sh
python -m pwo doctor
python -m pwo intake local/review --live --codex-only --assess-only
```

The Codex-only option is for a narrower advisory assessment. For an authorized live mixed-provider cycle on a configured workspace:

```sh
python -m pwo run local/study --live --allow-agy --refresh
python -m pwo verify local/study
```

`--live` explicitly permits sending selected workspace material to the configured providers; check confidentiality and data-use permissions first. `--refresh` verifies registered metadata and can seed a [public literature search](docs/literature-search.md). `--discover` requests a public search and also permits the ML outline's public terms. Configure provider roles and review scope in [model assignments](docs/visual-workflow.md#assigned-models); [the CLI authentication and provider controls in the current technical workflow notes](https://github.com/AI-MathPhys/paper-writer-orchestrator/blob/d156dbe43aa710ad79b8273dac0a37ee67a3681c/README.md#use-signed-in-clis) explain settings, pause/resume and usage limitations.

### Optional experiments and formalization

The ordinary offline workflow executes no model-generated research code. Registered external experiments use operator-configured executables and require explicit live experiment authorization. The separate [Python research](docs/python-research.md) and [autonomous experiment](docs/autonomous-experiments.md) workflows can implement and run bounded studies under their documented authorization and isolation rules. Never run untrusted native code with your own permissions merely because an agent recommends it. Lean checks apply to the declared statements and formal environment, not every result described in the manuscript.

## Limitations and responsible use

- A passed check means a particular declared relationship or condition was checked; it does not demonstrate scientific truth, unbiased data, absence of an upstream error or reproducibility of an unrecorded experiment.
- Different providers may share training data and failure modes. Review agreement does not replace a human expert, independent replication or formal proof.
- Use authorized datasets and model services only. Isolated directories and hashes protect routine workflow integrity but are not a general security sandbox for hostile code.
- Local Git tags and recorded hashes support auditing but are not immutable third-party attestations. Review all evidence and rendered output before publication.
- Working publication profiles and editorial recommendations do not supersede venue-specific policies. Preserve actual human contributions, declare AI involvement accurately and use only publication routes that permit the actual authorship and level of review. See [publication statements](docs/publication-statements.md) for the standard author-reviewed route and clearly identified unreviewed exploratory records.
- The system never submits a manuscript, claims journal acceptance or validates every scientific finding automatically.

## Documentation

| Topic | Guide |
|---|---|
| Start with a question, archive or manuscript | [Intake](docs/intake.md) · [Prior work](docs/prior-work.md) |
| Revise and deliver an existing article | [Scoped revision](docs/revision.md) · [Finalization](docs/finalization.md) |
| Set the level of review | [Milestones](docs/changes-0.36.md) · [Independent readings](docs/audience.md) · [Competitive revision](docs/competition.md) |
| Evaluate editorial quality | [Private benchmarks and learning](docs/private-editorial.md) · [Comparable publications](docs/literary.md) |
| Select a learning-paper structure and design comparisons | [ML article types](docs/ml-articles.md) |
| Research and experimental scope | [Exploration and Lean](docs/exploration-and-lean.md) · [Strategy](docs/strategy.md) · [Consolidation](docs/consolidation.md) · [Research coverage](docs/synthesis.md) · [Parallel validation](docs/parallel-validation.md) |
| Publication profiles and writing | [ML workflow](docs/writing-workflow.md) · [Nature](docs/nature-portfolio.md) · [Mathematical physics](docs/mathematical-physics.md) · [Section budgets](docs/section-budgets.md) |
| Figures, review and presentation | [Visual workflow](docs/visual-workflow.md) · [Style](writing/STYLE.md) · [Figure guide](writing/FIGURES.md) · [Review rubrics](writing/RUBRICS.md) |
| Verification and disclosure | [Lean resources](docs/lean-resources.md) · [Publication statements](docs/publication-statements.md) · [Research and review scope](skills/paper-scope.md) |
| Examples and tests | [ML teaching example](examples/commuting/project.json) · [Quantum-stopping example](examples/quantum-stopping/README.md) · [Tests](tests/test_orchestrator.py) |

## License and citation

The original project software and documentation are released under the [MIT License](LICENSE). Third-party materials, including the bundled conference style file and attributed example data, retain their respective rights and terms; see [third-party notices](THIRD_PARTY_NOTICES.md).

If you use Paper Writer Orchestrator in research, please cite the software and record the exact Git revision or release used. The [citation metadata](CITATION.cff) is provided for reference managers. Cite the underlying datasets, scientific articles and other software separately when applicable.

## Tests and contributions

```sh
python -m unittest discover -s tests -v
```

Set `PWO_NO_MODELS=1` before testing to block provider execution, including in signed-in environments. Set `PWO_TEX_TEST=1` to include the real two-cycle LaTeX integration and main-text page limit tests. CI exercises offline fixtures without provider credentials. Reports of reproducibility failures are especially useful: include the commit, Python version, profile, exact command and a minimal **non-confidential** example. Do not attach private manuscripts, access tokens or unpublished data to public issues.

The project is maintained by [Aurélien Pélissier](https://www.aurelienpelissier.com/research/) within [AI-MathPhys](https://github.com/AI-MathPhys). Related projects in [AI-SysBio](https://github.com/AI-SysBio) develop reproducible computational and biological software.
