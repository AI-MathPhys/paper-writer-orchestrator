# Independent journal referee reports

Use this optional final step after freezing a single-file manuscript. Internal checks and scope decisions stay in their own records. The public report gives each referee space to assess the complete argument, discuss its significance for the intended journal, identify specific changes and explain an independent recommendation.

Save a target with `--target-journal "Quantum"` in the AI-only publication settings. The target appears in the research and verification table. When no explicit target is saved, the journal profiles use the selected Nature journal, the mathematical physics editor's recommendation or the configured CMP or ATMP venue. This label leaves the writing profile unchanged.

Pass `--allow-partial` only for a clearly marked interim report with two completed reviews. The missing model has no recommendation. Use a new sibling output folder when completing the panel.

## Requesting reports

Run from the orchestrator checkout with the three signed-in providers available. Use a new output folder for each version.

~~~sh
python -m pwo.referees paper/main.tex review/new-panel --live \
  --target-journal "Quantum" --version "GTT-QIN-001 v4" \
  --title "Optimal reset times and the quadratic cost of quantum memory"
cd review/new-panel
pdflatex -no-shell-escape -halt-on-error report.tex
pdflatex -no-shell-escape -halt-on-error report.tex
~~~

The command shares the LaTeX with Claude Opus, ChatGPT through Codex and Gemini Neon. Review the file for sensitive material before sending it. The reader omits the standard one-line author field and the orchestrator disclosure before the embedded bibliography. It does not guarantee anonymity. It reads embedded figure code and cannot inspect external files. The reviewers get identical instructions and scientific text in separate sessions. They receive no earlier votes, technical reports or drafting history.

Each reviewer may recommend acceptance, minor revision, major revision or rejection. Keep disagreement visible. Give a separate author response to outstanding concerns. No reviewer acts on behalf of the journal. An automated recommendation has no effect on submission status.

The output contains `report.md`, `report.tex` and `referees.json`. Keep the adjacent hidden receipt cache private. If a provider is paused or unavailable the panel remains incomplete. Rerun the same command after restoring access to reuse valid completed reports. The cache binds the prompt, journal, scientific text and model. Never substitute a prior technical check or another model for a missing vote.
