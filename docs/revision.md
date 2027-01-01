# Revise an existing manuscript

Use `revise` when the baseline is approved and the task is editing. It writes a separate candidate, a diff and a record of what changed. A normal `pwo run` can still develop a new manuscript. Revision never starts research, trains models, runs Lean or submits papers.

## An appendix-only change

Run from the repository root. Use new output directories.

~~~sh
python -m pwo revise examples/scoped-revision/main.tex --inspect
python -m pwo revise examples/scoped-revision/main.tex local/revised --plan examples/scoped-revision/plan.json
python -m pwo revise local/revised --verify
~~~

The [example plan](../examples/scoped-revision/plan.json) replaces one sentence. Check `changes.diff` and `changes.md`. Compare `paper/main.tex` against the [original](../examples/scoped-revision/main.tex). The file `revision.json` records the source, assets, authorized scope, changed objects, dependents to recheck and the status of each assessment. A sealed record detects changes relative to the saved digests. Keep a trusted copy of it.

Use a complete, flattened UTF-8 TeX body with explicit local assets. The bundled Nature preamble may load `structure.tex`. PDF, DOCX and multi-file working trees can be assessed through [intake](intake.md). Prepare a flattened copy before editing. Inspect the detected headings, article assets and registry first. The parser recognizes common TeX conventions and orchestrator templates. It cannot expand arbitrary macros or prove that two documents mean the same thing.

## Give the editor a precise scope

Set `track` to `machine-learning`, `mathematical-physics` or `nature-portfolio` and choose one `mode`.

| Mode | What the editor can change |
|---|---|
| `polish` | Language, while preserving formulas, results, proofs, qualifiers and commands. |
| `targeted` | Prose in explicitly named sections. |
| `transitions` | Eligible connecting paragraphs around sections or mathematical steps. |
| `integrate` | Evidence or mathematical content in explicitly named sections. Changes to registered results trigger dependency checks. |
| `figures` | Named artwork and, if sections are opened, existing figure floats. Tables and other text stay fixed. |
| `finalize` | No edits. Create a record for an approved source before packaging. |

Copy the exact section names from `--inspect`. Use `@main` and `@supplement` for groups. Omit `sections` on a polish or transitions pass to leave the abstract and introduction closed and work on the rest. `locked` subtracts sections from that scope. `protected_text` takes verbatim, unique passages. Administrative spans starting with `!` stay closed. Keep titles, metadata, section structure, bibliography and preamble intact. Supply both `sha256` and `assets` from inspection to require the exact approved version, including dependencies, before an edit starts.

Use `changes` with unique, nonoverlapping original `before` strings and replacement `after` strings. Each change names one `section`. For an already edited source use `--candidate revised.tex` instead. The host checks that candidate against the same constraints. Requests to change a scientific qualification need the integration workflow. Check any flags manually, since even a faithful synonym can trigger a conservative check.

### An optional agent pass

~~~json
{
  "track": "mathematical-physics",
  "venue": "ATMP",
  "mode": "transitions",
  "sections": ["identifiability", "discussion"],
  "locked": ["abstract", "introduction"],
  "request": "Clarify why the sign observation is needed. Keep the proof unchanged.",
  "auto_edit": true,
  "skim": true
}
~~~

Save the plan and add `--live` to the revision command for model assistance. This can send manuscript text, notes, evidence and selected artwork to the configured services. `--live --codex-only` confines the calls to Codex. Read the material first. `auto_edit` requests proposed prose edits for polish, targeted or transition work. Ineligible or rejected edits can leave manual work in `unverified`. A separate reviewer compares the two versions and identifies unsupported changes or inaccessible evidence. Retain the original until the candidate has passed the appropriate checks.

The [blind reader](../writing/READER.md) sees a skim of the title, opening, headings, section boundaries and captions without the author's intentions or full proofs. A second reviewer compares that account with the intended contribution and the actual text, tests the scope of each insight and proposes specific connecting passages. Review suggestions never silently rewrite approved text.

The [milestone schedule](changes-0.36.md) defaults to `auto`. Routine transition and targeted edits skip additional readers. Use `skim: true` to request a skim on a small change. Major and final revisions add [independent readings](audience.md) after a successful skim. Use `skim: false` to disable both. For automatic prose editing at these milestones see [competitive revision](competition.md) and [public comparison papers](literary.md). A separate [personal check](private-editorial.md) can apply approved rules locally.

## Retain evidence through revisions

Use `previous` to name the preceding revision folder relative to the plan. Pass its `paper/main.tex` as the new source. The host verifies the prior seal, track, exact file set and registered claims. Explicit locks, protected quotations, artwork preferences, venue, style and ML article settings carry forward. To reset locks give a written reason in `replace_locks` and restate all locks that must remain. Earlier replacement files and notes are never replayed.

`claims.json` and `previous-claims.json` identify labelled results, proofs, tables and figures. Give important results stable TeX labels. Unlabelled objects use content-derived identities, so a substantive edit may require an explicit successor. Register prose findings and indirect mentions in `claims`, then supply the complete updated set in `revised_claims` if it changes. For example, this record is valid for the teaching article.

~~~json
{
  "claims": {
    "direction": {
      "quote": "The displacements $-2$ and $2$ produce the same squared reading of $4$.",
      "depends": ["prop:sign"],
      "assumptions": "The observation is a squared displacement.",
      "limits": "Two displacements on a line.",
      "mentions": ["A sign observation resolves this ambiguity."],
      "evidence": ["Worked example in the appendix"]
    }
  }
}
~~~

Use exact quotations and identify actual evidence versions. Changed results, proofs, assumptions or registered evidence mark dependent claims for rechecking, including transitive dependencies. `impact.affected` lists locations to inspect. Native drafts record the graph in `revision-index.json` when the full source is available. A missing baseline or an unlabelled paraphrase can limit automatic comparisons.

For `integrate`, a live editor can classify supplied `notes` by ID. Each needs a `source` and `text` containing the complete supported TeX fragment. The editor can insert an approved fragment at a unique anchor, replace overlapping material, retain an existing result, defer an unresolved issue or recommend archiving. It cannot invent a new proof. Provide `evidence` for independent review. An offline integration can use exact `changes` or a candidate. Removed scientific objects require `dispositions` keyed by old ID with an `action` and `reason`. Use `archive`, `companion`, `withdraw`, `merge` or `supersede`. The last two also require `into` naming an existing successor. Review all flagged dependents before accepting a stronger conclusion.

## Preserve figures

Use `artwork` keyed by the original filename or an embedded ID from inspection. Replacement paths are relative to the plan.

~~~json
{
  "mode": "figures",
  "track": "nature-portfolio",
  "artwork": {
    "figures/comparison.pdf": {
      "lock": "appearance",
      "replacement": "corrected.pdf",
      "source": "Re-export from the approved analysis with corrected label",
      "vector": true,
      "editable_regions": [[0.04, 0.01, 0.35, 0.1]]
    }
  }
}
~~~

A `file` lock is the default. An `appearance` lock compares the rendering outside approved regions. Use `none` for an authorized redesign. Supply `style` and `caption` to guide a live figure comparison. For a coordinate map, set `map.operation` to `projection` or `refit`. Provide `method` and `before` and `after` coordinate dictionaries keyed by point ID. A frozen projection permits changes only to listed `changed` IDs. A refit requires an unlocked layout and a `reason`. See [figure and printed-page checks](finalization.md#figure-replacements).

## Package the exact source

For the trusted teaching example with TeX and Poppler installed, continue with the following commands.

~~~sh
python -m pwo release local/revised/paper/main.tex local/handoff --finalize --trust-source --revision-record local/revised/revision.json
python -m pwo release local/revised/paper/main.tex local/handoff --verify
~~~

Compiling TeX executes code. Omit `--trust-source` for a source-only handoff. A preservation pass leaves scientific assessment independent. A complete release also needs appropriate review evidence, a visual assessment and dated venue rules. Review [finalization](finalization.md) and the individual statuses before sharing a bundle. Keep private working files and reviewer inputs outside the deliverable.
