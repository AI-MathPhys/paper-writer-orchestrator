# Independent journal referee reports

Use this optional final step after freezing an ML, mathematical physics or Nature manuscript. Each referee assesses the scientific argument, its significance for the venue and the revisions they consider necessary. They recommend acceptance, minor revision, major revision or rejection. Keep disagreements visible and respond to outstanding concerns separately. The authors decide when to submit.

Save a target with `--target-journal "Quantum"` in the AI-only publication settings. The target appears in the research and review table. When no explicit target is saved, the journal profiles use the selected Nature journal, the mathematical physics editor's recommendation or the configured CMP or ATMP venue. This label leaves the writing profile unchanged.

Use the public address of the compiled `report.pdf` as the manuscript's [referee report URL](publication-statements.md#paper-and-review-links). The **Independent AI review** row should link only to those reports. Before releasing the paper, check that the link opens the reports for the correct scientific text.

## Requesting reports

Run from the orchestrator checkout with the three signed-in providers available. Use a new output folder for each version. The existing `python -m pwo.referees` command also accepts these arguments.

~~~sh
python -m pwo release paper/main.tex review/new-panel --live --bundle \
  --target-journal "Quantum" --version "GTT-QIN-001 v4" \
  --title "Optimal reset times and the quadratic cost of quantum memory"
python -m pwo release paper/main.tex review/new-panel --verify
cd review/new-panel
pdflatex -no-shell-escape -halt-on-error report.tex
pdflatex -no-shell-escape -halt-on-error report.tex
~~~

The command accepts the TeX file, its directory, a manuscript output folder, a frozen snapshot or a numbered cycle with a recorded round. Supply a specific file if there are several candidates. Put the reports outside the frozen snapshot.

The `--live` command shares the scientific LaTeX with Claude Opus, ChatGPT through Codex and Gemini Neon. Check for sensitive material first. The reader omits the standard one-line author field and the orchestrator disclosure before the embedded bibliography. It does not guarantee anonymity. The referees receive the same scientific source in separate sessions. Each referee sees only their own observations. They can read embedded figure code and captions. Separate figure and layout reviews cover the rendered graphics.

Use `--allow-partial` only for a clearly labelled interim report with two completed reviews. The missing model has no recommendation.

## Evidence and earlier supervision

| Option | Effect |
| --- | --- |
| `--evidence PATH` | Hash an additional file or directory locally. Its contents stay private. |
| `--include FILE` | Explicitly share this UTF-8 scientific text with every referee. Use it for essential calculations or tables. Exclude previous reviews and personal information. |
| `--decision PATH` | Attach a local supervisor assessment to the overview. The reviewed manuscript and files must match the saved hashes. |
| `--bundle` | Copy the article, adjacent compiled PDF if available, local stylesheet and referenced figures into `paper/`. Check the assets and their redistribution rights before sharing. |

For a generated `paper/main.tex`, the release tracks the enclosing output's `evidence/`, `proofs/`, `formal/` and accompanying scientific audit records when present. Use `--evidence` for work elsewhere. The release records hashes of private inputs without copying them. The command looks for a matching ML cycle or journal snapshot's `decision.json` automatically. Use `--decision` for compact consolidation's `latest.json` or to require a particular matching assessment. An earlier objection or stale check stays visible even if every referee recommends acceptance.

## Large papers and revisions

Small manuscripts use one call per referee. Above 210,000 UTF-8 bytes each referee reads the scientific material in bounded parts. The complete main argument stays in the final assessment when it fits. The reader prefers section boundaries and keeps every character. It records notes, concerns and verbatim source excerpts before forming an assessment across sections. If necessary, the same reviewer reconciles groups of previous readings. The records establish input coverage. They cannot establish that every inference was understood or checked.

Keep the adjacent hidden `.referee-receipts/` cache private. Rerun the live command in a new sibling output folder after an edit. The cache reuses matching readings for each individual reviewer. A change to the bound paper, figures, evidence or included text requires a fresh final assessment. A changed journal or reading assignment invalidates the corresponding part readings too. An interrupted reviewer can resume after provider access returns.

## Release verification

For exact-source compilation, visual inspection and a ZIP handoff, use the separate [finalization workflow](finalization.md). The ordinary panel preserves the paper as supplied.

The output contains `report.md`, `report.tex`, `referees.json`, `overview.md` and `release.json`. The latter records exact input and report hashes and the panel's completeness. Running `--verify` with the same optional evidence, shared files and decision checks the package offline. Repeat options in the same order. For an interim report also specify `--allow-partial`. A changed report, manuscript, dependency or supporting record fails verification. Legacy reports without a release manifest remain readable. They require a new panel to establish this record.

The release check detects drift against the supplied package. It does not authenticate authorship, confirm that an adjacent PDF was rendered from the manuscript or replace scientific replication. An optional later compilation of `report.tex` produces a local report PDF outside the original checksums. Nothing is uploaded to a journal or repository.
