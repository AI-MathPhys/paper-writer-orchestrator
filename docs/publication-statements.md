# Publication statements

The renderer owns these passages. Writers and scientific reviewers work on the evidence, including access restrictions that affect the analysis, preprocessing, quality control and implementation details.

All three tracks link the manuscript to its project. Long GitHub folder links display the folder name. Repository addresses remain visible in print. Keep session totals, round ranges and cycle numbers in the run history and provenance JSON. The final table should identify the models and their contributions in words, including earlier reviews where applicable.

## Paper and review links

Before release, set the public project destination for every paper. Use `--project-url` or `publication.project_url` for an HTTPS folder or repository when the review files live elsewhere. The paper folder can supply this link on its own. With both options configured, distinct destinations appear separately. Grand Tensor manuscripts always include [the programme repository](https://github.com/AI-MathPhys/grand-tensor-theory). Drafts without a project destination get a reminder. The renderer never guesses the project from a code link or a private checkout.

Every track prints [the orchestrator's GitHub URL](https://github.com/AI-MathPhys/paper-writer-orchestrator) in the AI statement or research record. Keep software revisions in the provenance file. Give each paper its own public destination when initializing it or starting a new cycle.

~~~sh
python -m pwo run local/paper --paper-folder-url https://github.com/ORG/REPO/tree/main/papers/PAPER
~~~

Set `publication.paper_folder_url` to the GitHub tree containing the published folder. When independent AI referees have assessed the manuscript, supply their public report with `--report-url` or `publication.report_url`. Check that it covers this manuscript and that each referee formed a judgment without seeing the other reports. The **Independent AI review** row contains one link, **Referee reports (PDF)** for a PDF or **Referee reports** for other formats.

With only a paper folder, the renderer links to the routine scientific assessment at `review/report.md` without claiming independent review. AI-only drafts with no confirmed manuscript review withhold the link. Check the report destination before release. The renderer keeps `verification/README.md` and any `--verification-url` or `publication.verification_url` in the project records. Neither appears in the manuscript. The separate formal verification status still records whether proof checking ran.

## Choose the review route

Choose `--publication-mode ai-only` for a fully AI-written manuscript whose current version has had no human manuscript review or independent human verification of the conclusions. Choose `--publication-mode human-reviewed` when a human will review and take responsibility for the manuscript. Research questions, source material, authorship, manuscript review and formal proof coverage are separate facts. Preserve the actual authors of prior or imported manuscripts.

The choice is available on init, intake, run, the standalone math supervisor and review-tex. New Grand Tensor projects default to the autonomous route described below. For other projects, interactive live or polishing commands ask if a single project has no saved choice. Unattended launches otherwise retain the human review route. A workspace saves explicit choices in project.json. The review-tex command reads a choice from its review configuration or flags without changing the source. A new public version needs an explicit version update. A cycle or polishing pass never increments that number.

~~~sh
python -m pwo init local/gtt --profile mathematical-physics --venue CMP --example --formalization off --publication-mode ai-only --manuscript-id GTT-001 --manuscript-version v1
python -m pwo run local/gtt
python -m pwo verify local/gtt
~~~

This offline test credits no providers. GTT-001 illustrates the identifier convention. Assign the proposal's stable ID to each real project. For an existing live project, use the normal provider and research options alongside the publication flags.

~~~sh
python -m pwo run local/paper --live --allow-agy --until-final --publication-mode ai-only --manuscript-id GTT-001 --manuscript-version v2
python -m pwo intake local/import --profile mathematical-physics --venue ATMP --source paper.tex --goal polish --publication-mode ai-only --manuscript-id GTT-001 --manuscript-version v2
~~~

## Other research programmes

AI-only identifiers can use a programme prefix such as `BED-002`. Set `--programme` and `--ai-byline` (or the corresponding `publication.programme` and `publication.ai_byline` fields) for an accurate public record. The neutral default is Paper Writer Orchestrator at AI-MathPhys. No Grand Tensor link, prior contribution or byline is inferred merely from AI-only mode.

## Grand Tensor AI

A GTT identifier, the Grand Tensor Theory programme name or a project link in the programme repository selects these defaults across ML, mathematical physics and Nature Portfolio. Explicit review settings and custom bylines take precedence. Preserve the original attribution on imported papers.

The title page lists **Grand Tensor AI\*, Aurelien Pelissier** in that order. The asterisk identifies the multi-agent system that generated the paper and links to the page containing *AI generation and scientific provenance*. LaTeX resolves the page number after layout. Use the same ordered names without the asterisk for the PDF Author field and alphaXiv. The spelling matches the verified alphaXiv profile. The disclosure retains the accented spelling Aurélien Pélissier.

For each new submission or version, use the author override in `alphaxiv/metadata.json` beside the manuscript's provenance file. Pass it explicitly when preparing the alphaXiv payload, including when the PDF already has a byline.

~~~json
{"authors": ["Grand Tensor AI", "Aurelien Pelissier"]}
~~~

Supply the actual AI disclosure for that manuscript separately. Preserve the approved title, abstract and disclosure when correcting authorship alone. Generating metadata does not publish a paper. The `ai-only` mode records how the manuscript was generated and reviewed. A human author credit does not establish human review or independent verification.

Use this single paragraph for AI-written Grand Tensor manuscripts where the maintainer formulated the question, oversaw the research and did not review the manuscript. Typeset the first software mention as `the \texttt{paper-writer-orchestrator}`. Print both full repository URLs in parentheses. Keep the contact sentence in the same paragraph. Apply this wording only when it matches the actual roles.

> This manuscript was generated by the `paper-writer-orchestrator` (<https://github.com/AI-MathPhys/paper-writer-orchestrator>) as part of the Grand Tensor Theory programme (<https://github.com/AI-MathPhys/grand-tensor-theory>). Aurélien Pélissier, who maintains the software, formulated the research question and oversaw the research but did not review the manuscript. Questions about this manuscript, Paper Writer Orchestrator or the Grand Tensor Theory programme are welcome and may be addressed to Aurélien Pélissier at <aurelien.pelissier.38@gmail.com>.

Keep the research and review table directly below the paragraph. Credit specific inherited arguments where they appear in the article and in the publication record. Document the scope of review, model overlap, outstanding objections and any earlier drafts in the linked reports.

Set the following fields inside `publication` in project.json. Replace the illustrative links with public, version-specific HTTPS links or omit them to print pending links. Replace the source sentence with precise prior contributions, especially when earlier human work supplied a proof or question.

~~~json
{
  "mode": "ai-only",
  "manuscript_id": "GTT-001",
  "version": "v1",
  "prior_contributions": "The research question and prior mathematical framework came from the Grand Tensor Theory programme.",
  "report_url": "https://example.org/GTT-001/v1/review/report.pdf",
  "archive_url": "https://example.org/GTT-001/v1/"
}
~~~

The autonomous statement replaces the ordinary AI use paragraph, including any custom human-review text. The **Research and review record** follows immediately. Each row groups recorded roles by configured model version. Reports distinguish a shared model from different models and overlapping teams. Provider builds remain unknown when the CLI does not return them. A separate agent session does not establish independence. An advisory verdict remains advisory. No route publishes the manuscript.

### Grand Tensor release sync

The [Grand Tensor Pages workflow](https://github.com/AI-MathPhys/grand-tensor-theory/actions/workflows/website.yml) runs the orchestrator after a release reaches the public repository. This applies to ML, mathematical physics and Nature papers. The workflow checks the deposit, updates `registry.json`, tests the website and builds the catalogue and RSS from that same registry. It commits only a changed registry. A normal publication needs no separate registry edit or build command.

For an authorized first publication or revision, the publishing agent must deliver the exact public files together under `papers/<series>/<paper>/`. Preserve the same manuscript ID across versions. Keep credentials, private delivery logs and pending submissions out of this folder. Use one of these sources of publication evidence.

- **alphaXiv confirmation.** Save only the successful `publish_paper` response fields `status` and `url` in `alphaxiv/result.json` beside the complete submitted `alphaxiv/metadata.json`, `paper/main.pdf` and the project's `provenance.json`. The synchronizer checks the public version, title, abstract, author order and hosted PDF bytes without an API key. Preserve the previous public release while approval is pending.
- **Recorded deposit.** A versioned release such as GTT-QIN-001 can use its existing provenance alone. Record the programme, manuscript ID, title, publication status, ordered authors, public URL, version, release date and PDF digest. The release must confirm submission with a public status, or explicitly record a published result. A completed review or a manuscript draft is insufficient. Keep the latest history entry consistent with the release. HAL deposits use the archived file and checksum from the deposit record.

Only the current paper folder supplies evidence. The synchronizer ignores nested snapshots and creates a missing registry entry only for an ID in a known series. It preserves planning fields and cross-links and rejects conflicting IDs, older versions and mismatched files. An inconsistent batch leaves the registry untouched. Resolve the conflicting release files in the repository rather than resubmitting the paper.

For local diagnostics, `python -m pwo grand-tensor-sync PATH_TO_GRAND_TENSOR` reports pending changes with exit status 1. Add `--write` to update that local registry. The command never pushes, submits a paper or alters an author profile.

### Inspect a version

- For CMP, ATMP and Nature, open `cycles/NNNN/snapshot/round-N/manuscript/`. All tracks place the disclosure before the references. Any appendix begins on a new page after the references, with an introduction explaining its connection to the main argument. Nature retains its data and code statements before the disclosure.
- For ML, the candidate in `snapshot/` is frozen before the panel runs. Open `cycles/NNNN/publication/paper/main.pdf` for the separately typeset post-review copy. The code link stays on page one.
- In the output directory, inspect `provenance.json`, `attribution.tex`, `disclosure.tex`, `verification/README.md` and, when a final scientific review is recorded, `review/report.md`. The record distinguishes the reviewed content hash from the post-review file hashes. For journal articles the review input is the structured article. ML uses the frozen source. These records are local, may contain unpublished findings, and need checking before sharing.
- A polish or finalize import produces separate files in `intake/ai-disclosure/`. A review-tex import uses `ai-disclosure/` under the review output. These files identify the limited scope of the assessment. They do not attribute the original investigation to the editors. Preserve the source byline and reconcile original records separately.

Treat model IDs as evidence of the configured calls in this workflow. Missing historical receipts, external work and human contributions cannot be inferred. Untraced assignments remain unconfirmed. The programme ID and version remain unassigned for drafts until provided. Before release, reconcile these records, review dispositions, verification materials and actual public URLs. No release tag or external upload is created.

## Standard author-reviewed route

| Track | What the reader sees |
| --- | --- |
| NeurIPS, ICLR, ICML | A code link under the author line on page one. The AI use statement precedes references and the supplement. Scientific details appear under Data and experimental details. |
| CMP, ATMP | The AI use statement after the main argument, before appendices and references. |
| Nature Portfolio | Data availability, Code availability and AI use statement after Methods, before references. |

## Project settings

Add a `publication` object to the paper's `project.json`. All fields are optional. Use the paper's own public HTTPS URLs. A missing URL prints `[XXX - will tell you later]`. The renderer never guesses a public URL from a local path or from the orchestrator repository. It accepts plain text and checks the format of links without fetching them.

For ML, the code URL replaces the page-one placeholder independently of the review links.

```json
{
  "publication": {
    "code_url": "https://github.com/ORG/PAPER"
  }
}
```

For Nature, adapt the following example to the project. The access wording is appropriate only when the archive and reconstruction instructions support it.

```json
{
  "publication": {
    "data_intro": "The data supporting this study are archived at",
    "data_url": "https://doi.org/10.0000/EXAMPLE",
    "data_details": "We distribute event-level data wherever the original licences permit redistribution. Where access requires authorization or redistribution is restricted, we provide instructions for obtaining the data from the original providers and reconstructing the harmonized event streams. The source data for the figures and tables are documented in the companion repository listed below.",
    "code_intro": "The analysis and visualization code and experimental protocols are available",
    "code_licence": "an MIT licence",
    "code_url": "https://github.com/ORG/PAPER"
  }
}
```

The renderer places the archive link after `data_intro` and appends `data_details` when supplied. It adds the licence phrase only if `code_licence` is set. The licence belongs to the paper's code. Check the actual licence before including it.

### Lean coverage in Nature papers

Only set `publication.lean_verified` to `true` when **all** mathematical results in the paper and supplement have been formalized and checked in Lean 4, and the repository's `lean/` directory includes verification instructions and the correspondence between results and proofs. This author-supplied flag enables the full verification paragraph. It does not run Lean or establish coverage. The renderer cites the registered `demoura2021lean4` entry by default. Use `publication.lean_reference` for a different registered key. A missing entry blocks that paragraph's build. Partial coverage and running the formalization workflow alone do not enable the statement.

### Author-reviewed AI use in every track

Selecting `human-reviewed` expresses the intent to review a paper. The [default declaration](../pwo/policy.py) leaves details pending until the author supplies the factual paragraph in `publication.ai_use`. Check model identities, contributions and review status against the work done for this version. The renderer supplies the unnumbered heading. Finalization flags an outstanding declaration separately from the scientific assessment.
