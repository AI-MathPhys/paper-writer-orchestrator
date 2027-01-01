# Learn from comparable public papers

The editor studies how published papers explain an argument for a similar readership. Its brief goes to the writing team. An analogy supplies no scientific evidence, author credit, citation or venue requirement.

## Choose the evidence

For a native draft, set `literature_examples` in `project.json` to an array or a project-relative path such as `"public/examples.json"`. For [scoped revision](revision.md), put the same field in the plan and resolve the path from the plan directory. Use `auto_edit`, `--live` and a major or final editorial stage for a substantial prose edit. Setting `editorial_stage` to `"minor"` skips this assignment.

The file contains a JSON array of up to 128 published works. This single synthetic entry illustrates the format. It cannot support a brief by itself.

~~~json
[
  {
    "public": true,
    "id": "doi:10.1234/fake.1",
    "title": "Measuring drift in synthetic populations",
    "authors": ["Ada Sample"],
    "year": 2001,
    "venue": "ICML",
    "audience": "Machine learning researchers",
    "contribution_type": "method",
    "pages": {
      "1": "Measuring drift in synthetic populations by Ada Sample. Introduction. Drift can obscure a comparison. However, existing approaches require observations from the same population.",
      "3": "Definition 1 specifies the matched population. Results. Figure 1 compares two estimators on that population.",
      "6": "Limitations. The matching condition restricts the populations covered by this study. This enables a narrower comparison."
    }
  }
]
~~~

Use real public text you can share, with positive page numbers, an opening page identifying the title and at least one author, and enough body text to inspect the argument. Supply at least two pages and 300 characters per work. Include the actual audience and contribution type. For a DOI record the optional `public_url` accepts a matching public arXiv copy or an approved scholarly PDF. Otherwise the report links to the DOI. A published conference paper without a DOI can use its direct HTTPS proceedings PDF URL as `id` on PMLR, NeurIPS, ACL Anthology or CVF Open Access. Keep labels, notes and private instructions outside the page text.

`public: true` is the curator's attestation. The host checks identifiers, byline and text, without independently resolving the DOI or authenticating the supplied transcription. A preprint identifier alone is insufficient. When reading an arXiv copy of a DOI-registered work, the editor can assess only the supplied edition.

Omit the field on a native project to consider previously acquired public papers from its own reference registry. The live editor compares each entry against `references.lock.json`, checks the local PDF receipt and digest under `work/literature/cache`, then extracts and identifies the pages again. This path requires `pdftotext`. Calibration never downloads papers or searches personal files, earlier drafts or notes. An explicit corpus replaces the automatic pool.

## Read the record

The host ranks distinct papers in the target venue and its peer group. It uses readership, contribution labels and topic overlap to prioritize up to 20 candidates. A live Codex editor receives the target and short, located text windows. It selects five to ten papers whose actual arguments suit the assignment. Its six questions concern introduction structure, formalism, result placement, use of figures or tables, limitations and importance. It sees text references to displays only. A lesson requires support in the same category from at least two selected works.

Inspect `literature-brief.json` in the writing or revision output. The report separates fit justifications and source locations from suggested edits. Page offsets count characters in whitespace-normalized text. Each lesson names its supporting paper codes. Missing categories stay unsupported. The writer receives the brief alone. If fewer than five papers fit, or no repeated pattern survives, the status is `INSUFFICIENT` and the brief stays empty. Writing can proceed.

The host rejects common embedded commands, unregistered source codes and reuse of eight consecutive words from a supplied window. Review the analogies before applying them. A short sample can miss important context. The private cache under `work/literature/editor` binds each live answer to the model, task, target, source fingerprints and exact page windows. Unchanged inputs reuse that answer across cycles. Keep these local artifacts private.

Offline, fixture and example runs make no provider calls. An explicit corpus with matching audience and contribution labels can produce literal cue counts and separate track guidance. These counts describe the supplied pages only. They make no judgment about the argument. The default audiences and contribution labels are shown below. The current assignment may refine them.

| Track | Audience | Contribution |
|---|---|---|
| Machine learning | Machine learning researchers | `method` or the configured ML article type |
| Mathematical physics | Mathematical physics researchers | `theory` |
| Nature Portfolio | Scientists in related fields | `discovery` |
