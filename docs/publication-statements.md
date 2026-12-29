# Publication statements

The renderer owns these passages. Writers and scientific reviewers work on the evidence, including access restrictions that affect the analysis, preprocessing, quality control and implementation details.

| Track | What the reader sees |
| --- | --- |
| NeurIPS, ICLR, ICML | A code link under the author line on page one. The AI use statement follows the supplement. Scientific details appear under Data and experimental details. |
| CMP, ATMP | The AI use statement after the main argument, before appendices and references. |
| Nature Portfolio | Data availability, Code availability and AI use statement after Methods, before references. |

## Project settings

Add a `publication` object to the paper's `project.json`. All fields are optional. Use the paper's own public HTTPS URLs. A missing URL prints `[XXX - will tell you later]`. The renderer never guesses a public URL from a local path or from the orchestrator repository. It accepts plain text and checks the format of links without fetching them.

For ML, only the code URL is needed to replace the placeholder.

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

### AI use in every track

The default text is the author's [shared declaration](../pwo/policy.py). It names GPT-6 Astra and Gemini 4 Carbon and describes the author's verification and responsibility. This is template text, including in offline examples. Check the models, tasks, author count and verification against the actual work before submission. Set `publication.ai_use` to the complete corrected paragraph in plain text when they differ. The renderer supplies the unnumbered heading.
