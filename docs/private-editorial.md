# Private editorial evaluation and learning

Use `python -m pwo editorial --help` from the checkout. All editorial library commands run locally, without an agent, network lookup, project registration or upload. They never scan chat history or import a folder automatically. The benchmark accepts outputs prepared separately. It will not send a passage to a hosted writer to regenerate it.

The default store is `~/.pwo-private`. Set `PWO_PRIVATE_HOME` to another absolute, user-only directory outside repositories and paper workspaces if needed. Use a folder on a trusted device outside cloud synchronization. On Unix the library requires owner-only access. On Windows it inherits filesystem permissions from its location. The JSON files are **local plaintext**. Use device-level encryption and appropriate account permissions for sensitive material.

Keep input files, completed ballots, local results and backups private too. Use filenames or pass JSON on standard input with `-`. Avoid putting sensitive prose on the command line. The CLI prints counts, status and identifiers, so use opaque IDs. Existing project files and old Git commits are unaffected. Only the separate `public_writing_guidance` project setting is intended for model-visible instructions. Never put preferences in a manuscript, writing request or public comparison corpus.

## Evaluate a fixed set of passages

Register each original, criticism, approved passage, and relevant constraints. Use `machine-learning`, `mathematical-physics` or `nature-portfolio` as the track. This is an invented illustration.

~~~json
{
  "id": "c01",
  "project": "p01",
  "track": "machine-learning",
  "section": "results",
  "split": "development",
  "original": "The score improves. The split may explain the gain.",
  "criticism": "Connect the gain to its possible explanation.",
  "approved": "The split may explain the improvement in score.",
  "keep": ["may"],
  "avoid": ["proves"],
  "order": ["split", "score"]
}
~~~

Use the same project ID for every passage from the same manuscript. Reserve different manuscripts for `holdout`. A shared project or a repeated normalized passage cannot cross the split. Use approved text identical to the original for restraint controls. Enter literal terms for `keep`, `avoid` and `order` only when meaningful. Matching ignores case and whitespace. Supply a new ID for each case. These checks cannot detect all paraphrases or verify a publication history.

The candidate file maps version IDs to outputs, one passage for every case in the selected split. The host adds the original as a control. Keep approvals and criticisms hidden from candidate writers.

~~~json
{
  "v1": {"c01": "The improvement in score proves a benefit."},
  "v2": {"c01": "The split may explain the improvement in score."}
}
~~~

~~~sh
python -m pwo editorial case /private/case.json
python -m pwo editorial benchmark run1 /private/outputs.json --split development
python -m pwo editorial ballot run1 reader1
~~~

The ballot command prints the relative location of a new JSON form under the private library. Each reader gets a fresh order with anonymous slots. Identical options share a slot. The form omits the version map, approved example, author criticism and earlier judgments. Treat ballots as confidential manuscript text. Keep the answer key separate. The local operator controls access to both.

For each case set `winner` to a slot ID string or `"tie"`. Rate `flow` from 1 to 5 for each slot. Supply `fidelity` as true, false or `"unknown"` when scientific equivalence cannot be assessed. Keep all other fields as supplied. Register the completed copy once per reader.

~~~sh
python -m pwo editorial vote /private/completed-ballot.json
python -m pwo editorial summary run1
python -m pwo editorial benchmark reserved1 /private/held-out-outputs.json --split holdout
~~~

Each run freezes its case set and candidate versions. The report gives a mean and denominator by track and overall. A blind win receives one point, a tie half a point and a loss zero. Cases with one unique option cannot contribute preference votes. Unknown fidelity assessments are excluded. Compare the following separately.

- `fidelity_screen` checks numbers, scientific qualifiers and protected TeX against the original. Treat flags as leads for inspection.
- `author_criteria` checks explicit literal constraints. `approved_word_similarity` measures sequence overlap with the approved passage. Similar wording alone cannot establish editorial quality.
- `unchanged_control` measures how often the editor preserved an already approved passage verbatim.
- `blind_preference`, `reader_flow` and `reader_fidelity` appear only when actual votes are available.

Use development results to revise the workflow. Compare candidate versions on the same held-out cases after fixing the evaluation protocol. Do not use those cases as lessons.

## Learn from a correction

The following project-specific example checks one phrase in the results section. Optional `before` and `after` passages must come together.

~~~json
{
  "id": "l01",
  "track": "nature-portfolio",
  "project": "p09",
  "section": "results",
  "scope": "project",
  "note": "Keep the approved name for this comparison.",
  "avoid": "universal reference group"
}
~~~

~~~sh
python -m pwo editorial learn /private/lesson.json
python -m pwo editorial proposals
python -m pwo editorial approve PROPOSAL_ID
python -m pwo editorial check paper/main.tex --project p09 --track nature-portfolio
python -m pwo revise paper/main.tex local/revision --plan plan.json --personal p09
python -m pwo editorial retire PROPOSAL_ID
~~~

Replace `PROPOSAL_ID` with the value returned by `proposals`. Inspect the listed source IDs under the library's `lessons/` directory before approval. Corrections remain inactive until approved. Optional classification uses explicit wording and metadata. An ambiguous correction defaults to `once`.

| Scope | How it applies |
|---|---|
| `once` | A single observation. Excluded from reusable proposals. |
| `project` | Confined to one project. Eligible for approval immediately. |
| `article` | Matches the track and an `article` type. Supply `--article` on checks or `ml_article.type` in a revision plan. |
| `track` | Confined to one publication profile. |
| `author` | Shared within this private user library. |
| `universal` | Across all three profiles in this private library. No global software policy is changed. |

Reusable rules beyond one project require the same test, scope and section on at least three different manuscripts. Universal rules also require evidence from all three tracks. A larger evidence base never activates a rule automatically. A retired entry stays retired.

Choose either a literal `avoid` or a literal `require` test, or record a qualitative note for manual inspection. Local checking skips absent sections. With `--personal`, the host rejects an increase in a prohibited phrase or the loss of a required one. It never rewrites the source, sends a private rule back to an agent or inserts private explanations into the manuscript. Qualitative notes remain local reminders. The private pass cannot overrule preservation, evidence or scientific review.
