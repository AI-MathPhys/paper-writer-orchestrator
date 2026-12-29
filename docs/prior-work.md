# Start with existing research

Supply a question or proposal with `--idea`, explicit author guidance with `--instructions`, and the project to be assessed with `--source`. Existing papers, large monographs and collections of notes belong in `--notes`. Repeat it for each local file or directory. The distinction matters when the intended paper is an idea and a mature manuscript in the archive already proves a related result.

```sh
python -m pwo intake local/study --idea "When does the estimator stop improving?" --instructions "Keep the existing baseline. Check whether the new guarantee survives distribution shift." --notes notes/theory --notes notes/pilots.pdf
python -m pwo notes local/study "shifted distribution confidence interval"
python -m pwo intake local/study --live --codex-only --assess-only
```

The first two commands are local. Use the appropriate profile at creation. The same options work for machine learning, mathematical physics and the Nature Portfolio.

## Renewal geometry

Use the Grand Tensor monograph before branching or planning a new paper. Select a particular edition with `--grand-tensor PATH`. For a series of projects, point `PWO_GRAND_TENSOR` at a file or a directory and use `--renewal-geometry`. A directory selects the largest numeric version matching either `Renewal_Grand_Tensor_Monograph_V<number>.tex` or the programme archive name `Grand_Tensor_Monograph_V<number>.tex`. The fallback search directory is `~/Documents/GitHub/renewal-geometry-private/manuscripts/summarized_notes`. Verify the edition in `.pwo-notes/documents.json`. Existing projects retain the imported snapshot.

```sh
python -m pwo init local/geometry --profile mathematical-physics --venue CMP --idea "What changes when an observer retains a private record?" --renewal-geometry --notes-query "conditional record reset" --notes notes/extensions
python -m pwo notes local/geometry "retained history"
python -m pwo intake local/geometry --live --codex-only --assess-only
```

Mentioning renewal geometry or the Grand Tensor in the idea or author instructions also triggers local lookup. Use the explicit switch when the relationship is implicit. Automatic discovery alone does not authorize transmission. For an automatically discovered file, inspect matches locally and supply `--share-notes` on the first live intake. Selecting the file explicitly, or requesting the configured edition with `--renewal-geometry`, includes excerpts in live review. If the selected monograph is missing, specify its location. The review cannot infer which results appear in an unavailable source.

## What reaches the agents

1. The importer indexes readable Markdown, text, RST, TeX, PDF, DOCX and DOC files in the selected folders. It skips hidden paths, linked directory entries, common secret and build paths, and duplicate content. It uses the ordinary document extractors for PDF and Word with a 24 MB limit per such file. Plain text and TeX use overlapping passages throughout each file. The SQLite build must support FTS5.
2. The search uses the idea, primary source and repeatable `--notes-query` terms. It includes adjacent passages around the strongest match. The local index covers the collection, while the review samples up to twelve initial passages. The reviewer can request up to three alternative searches for a second set of up to twelve passages. Local `pwo notes` searches are read-only and do not change the review.
3. The [prior-work reviewer](../skills/paper-prior-work/SKILL.md) runs through signed-in Codex before the live routing decision. It identifies inherited results, work to consolidate and open directions worth exploring. Each inherited or consolidation item must cite retrieved passage IDs. The reviewer compares assumptions, public and private records, evidence, proof scope and evaluation conditions. A new investigation can be open even if the motivating example is settled.
4. The orchestrator validates passage IDs and hands the compact assessment to research agents. The ML intake can plan or validate measured results, the mathematical physics intake can direct proof work, and Nature journal selection can consider the proposed advance. The assessment is provisional. Search can miss synonyms and a valid passage ID does not prove a claim. Independently check proofs and published literature.

## Audit and privacy

Inspect `.pwo-notes/report.md` after live review. It lists claims and actions with document names and line ranges. PDF and Word lines refer to extracted text. `documents.json` records hashes and extraction failures, `matches.json` contains the first selection and `reviewed-passages.json` contains the evidence available for the final assessment. The initial local inventory alone makes no scientific judgment.

The index, retrieved text and local review files are ignored by the paper workspace's Git configuration. Keep this folder available for subsequent runs. The author instructions, compact conclusions and provenance identifiers can appear in project configurations and snapshots and travel to the selected downstream agents. Live Codex calls use locally saved session history. Only select material appropriate for that workflow. A note never authorizes execution, network access, an external citation or an unverified measurement. A different archive or edition requires a new intake workspace.
