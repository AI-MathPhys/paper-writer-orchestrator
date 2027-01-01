# Compare revisions of important passages

Use a [scoped revision](revision.md) to compare alternative wording for an approved manuscript. The same process works for machine learning, mathematical physics and Nature Portfolio papers.

Inspect the paper first. Copy exact section names into a JSON plan such as `plan.json`.

~~~json
{
  "track": "mathematical-physics",
  "mode": "polish",
  "editorial_stage": "major",
  "auto_edit": true,
  "sections": ["abstract", "introduction", "discussion"],
  "competition_sections": ["abstract", "discussion"],
  "request": "Make clear why a squared reading loses the sign. Retain the limits of the argument."
}
~~~

~~~sh
python -m pwo revise main.tex --inspect
python -m pwo revise main.tex local/revised --plan plan.json --live
python -m pwo revise local/revised --verify
~~~

Live revision shares manuscript material with the configured providers. Add `--codex-only` to the second command to keep every call within Codex. Use a fresh output directory and keep it private.

## Choose where to compare

The example compares the abstract and discussion. The introduction gets an ordinary editing pass. Omit `competition_sections` for the default selection of open main-text abstracts, introductions, discussions, outlooks and conclusions. The override accepts exact open section names, including custom headings. It cannot open locked material. Check `sections` carefully because a default polish leaves the abstract and introduction closed.

Competition runs only during live automatic `polish` or `targeted` editing at a major or final editorial stage. A broad polish can qualify automatically. Set `editorial_stage` to `major` or `final` to request the comparison explicitly. Use `minor` for local fixes. Offline checks, transitions, figure changes and research integration skip this process.

## How a passage earns a change

1. Astra and Opus independently draft alternatives in fresh sessions. Writers get the same original passages, nearby text and editing guidance, with different editorial assignments. Under `--codex-only` two Astra sessions handle the assignments. This gives a single model family's perspective.
2. The host checks TeX placeholders, scientific qualifiers and numeric content. It keeps the original if a draft is unsafe or the three versions are indistinguishable.
3. A fresh Astra session compares shuffled versions A, B and C without author labels, writer guidance or an indication of which is the original. A change needs a material reader benefit, evidence quoted from each version, an explicit recommendation to change and no reported regressions. A tie retains the source.
4. A separate session compares each prospective winner with the source and its context. The reviewer receives no judgment or rival draft. In mixed mode the reviewer comes from the other writer's provider family. Uncertainty or changed meaning vetoes the edit. The full revision still undergoes its usual preservation and scientific checks.

The host groups up to 24 passages and 40,000 encoded source bytes per batch across sections. Each batch needs two drafting assignments, at most one comparison and only the fidelity reviews needed for prospective changes. Other checks such as the whole-manuscript review run separately.

Inspect `competition.json` alongside `changes.diff` and `changes.md`. The receipt records provider families, section offsets, fingerprints, the hidden order after judging, decisions and supporting review details. Unsafe drafts, incomplete reviews and fidelity vetoes retain the source and appear in `unverified`. A successful comparison establishes an editorial preference within the supplied evidence. It cannot verify the underlying science.
