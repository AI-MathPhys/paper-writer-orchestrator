# Explore first, then formalize the mathematics

## What could make this result change the field?

Aim for the novelty and significance of an exceptional conference oral while keeping the argument short. A publishable result is a good starting point. The reviewers look for one discovery that would change what someone can explain, predict or do. An ambitious negative result counts. Decisions are research judgments, with no estimate of acceptance probability.

For example, the [public excerpt](../examples/commuting/inputs/source.md) shows that two policies certified the same number of decisions at different average costs. A stronger question is whether a search policy can ignore a near tie when one first move reaches both contenders. Match discovery histories and change only which moves reach the contenders. If the savings persist without shared access, what else explains them? A third contender that can be excluded cheaply might remove the need to rank the leaders. This is a proposed mechanism. The aggregate data do not establish it.

### A round of exploration

1. [Astra high](../skills/paper-explorer/SKILL.md) writes a research brief of up to 180 words. It states the best supported finding, its strongest rival and an adverse fact. It explains what changed since the previous round.
2. Two [storyline reviewers](../skills/paper-story-pitch/SKILL.md) work independently. Astra high seeks a surprising mechanism, separation or prediction. Gemini Neon high asks whose decisions or capabilities could change. Each proposes a specific result, its payoff, one decisive test and a falsifier. They cite observations separately from their hypotheses.
3. [Claude Fable high](../skills/paper-triage/SKILL.md) tries to rescue an even bigger contribution under the same central question. It ranks the pitches and accounts for earlier ideas. The host opens at most one relevant registered observation per round. Open pitches persist. Retiring one requires an explanation grounded in fresh evidence or a new analytical argument.
4. When a selected test has no fresh measurement, [Astra xhigh](../skills/paper-story-probe/SKILL.md) works through a construction, then attacks the argument, then seeks a sharper boundary. The panel revises its pitches in light of each attempt. These arguments are provisional. They are never counted as measurements or checked proofs.

These roles see the question, selected observations, limitations, titles and research history. Manuscript drafting, individual ablation reviews, figures and statistical reporting checks wait until consolidation. The early novelty assessment is provisional until the separate literature and scientific reviews.

### When can exploration end?

A proposed scientific stop requires agreement from both reviewers and the rescue author, no unresolved pitch and an explanation for every unused observation. A fresh Astra xhigh call tries to defeat the stop using a different approach. One credible counterproposal reopens exploration. The [host checks](../pwo/ambition.py) enforce these conditions and evidence keys. Human judgment is still needed to evaluate whether two proposed approaches differ scientifically and whether a causal argument is valid.

- **DISPERSION** requires having tested a stronger explanation with fresh evidence. The best remaining direction would force a second scientific question even after trying to reconnect it to the main story.
- **MODEL_LIMIT** requires two distinct attempted tests with two observed keys cited by the rescue reviewer and an explanation of the common barrier. Two consecutive analytical attempts blocked by a technical obstruction can support a pause without drafting. An API error, quota, elapsed time or missing dataset never establishes a scientific limit.

| Decision | What happens next |
|---|---|
| EXPLORE | Continue the selected test, challenge a weak stopping argument or work on a stronger direction. Repeat the command to continue from the checkpoint. |
| NEEDS_EVIDENCE | Two consecutive analytical attempts require new data, no selected lead is available and the triage reviewer explains why the remaining ideas all depend on new measurements. The question stays open. Supply the requested observation or execute a registered study. |
| PAUSE | The scientific stop survived challenge, but the observed case did not clear every drafting condition. No manuscript is started. |
| ADVANCE | All four assessments agree on a scientific reason to stop and find exceptional novelty and impact in demonstrated results. A normal run may start drafting. |

An analytical attempt alone cannot authorize drafting. Unchanged evidence after a scientific pivot with unresolved blockers also prevents automatic advancement. The writing roles receive the question and measured results in the paper registry. They get the short argument only if its cited keys are all registered. Hypothetical pitches and probe calculations stay in the exploration records.

### Run and resume

```sh
python -m pwo explore local/pilot --live --allow-agy --rounds 3
python -m pwo run local/pilot --live --allow-agy
```

Check provider accounts and permission to share the project before using the mixed profile. Replace `--allow-agy` with `--codex-only` for separate sessions from one model family. Standalone `explore` never writes a manuscript. A normal `run` screens first. Use `--full` only to explicitly bypass exploration. Resuming a manuscript review and reviewing an operator-supplied draft also bypass the screen.

Each round uses four model calls, plus one for an analytical attempt when needed and one before a proposed stop. A call budget of one to eight rounds per invocation defaults to three. Hitting this limit simply saves the latest decision. A failure leaves every completed round on disk. Inspect `exploration/brief.md`, `exploration/latest.json` and the linked round history. A decision other than EXPLORE is reused until inputs, instructions, prior tasks or configuration change. Histories are separate for each source, brief, central question and provider profile.

Set `exploration.headline` in [project.json](../examples/commuting/project.json) to the metric IDs for a two-minute research talk. Include the strongest baseline and relevant negative results. Add `exploration.context` for units and endpoint definitions. Define `exploration.leads` with distinct keys and CSV filters or JSON pointers. Without an explicit headline, the host shows all registered metrics. Promote a lead into `metrics` and the headline and remove it from `leads` before using it as paper evidence.

For a new study, register reviewed commands and descriptions as described in the [experiment workflow](visual-workflow.md#assigned-models). Then use `python -m pwo explore local/pilot --live --allow-agy --experiments`. The three planners and Gemini implementer receive the previous selection when available. They may only select registered jobs. The host runs them before screening. Include the resulting metric in the headline or as a relevant lead so the panel can assess it. Repeating the invocation with this flag requests another execution.

## One proof library per paper

New workspaces include a small pinned Lean 4 project in `lean/`. An existing Git checkout with its own Lake project can be selected instead. The example uses Lean core only. Keep each research project's own pinned dependencies. A proof configuration is either the `lean` object in `project.json` or a separate JSON file. Paths are relative to that configuration file.

```json
{
  "repository": ".",
  "lean_root": "lean",
  "imports": ["Paper"],
  "context": "Work in the namespace Paper. Give explicit hypotheses.",
  "bindings": {},
  "sync": true,
  "check": false,
  "limit": 0
}
```

A generated draft and each newly imported flattened article get a local inventory and ledger in `snapshot/formal/`. A live generated draft with a configured library asks the [formalizer](../skills/paper-formalizer/SKILL.md) for one proposal per open item, prioritizing named results. Set `limit` to cap calls. Zero means all open items. The formalizer uses Claude Fable 5.2 high. Reduced Codex-only runs inventory the mathematics without requesting proposals. It sees the statement, short nearby text, context, import names, mapping and any supplied `diagnostics` keyed by label. Include relevant definitions in context. Existing-article review and operator-draft review make no formalizer calls. Standalone commands use the explicit flags below.

```sh
python -m pwo formalize main.tex audit
python -m pwo formalize main.tex audit --config project.json --live --limit 2
python -m pwo adopt-lean main.tex project.json audit/proposals/HASH.json Paper.Reach
python -m pwo formalize main.tex audit --config project.json --check --sync
```

1. **Inventory.** Review the named results, definitions, remarks and standalone mathematical displays from both main text and appendices. Use stable labels. Expand custom theorem macros and multi-file inputs first. A regex inventory cannot discover all inline or prose claims. The writer is instructed to register every result and the theory reviewer checks for omissions.
2. **Propose.** Read each inert JSON proposal. The agent may supply a proof, partial lemma, counterexample, notation classification or explicit blocker. The standalone command reuses cached proposals for unchanged tasks in the same output folder. Supply compiler messages under `diagnostics` to guide another attempt. No generated module runs automatically.
3. **Adopt.** After inspecting the code, replace HASH with the reviewed filename. Adoption creates a new Lean module without overwriting an existing file, registers its imports and declarations, and records partial scope. It does not execute code or stage a Git commit. A counterexample must remain separate from proof credit for the original claim.
4. **Check.** Run only on a trusted checkout. Lake builds the imports, then Lean checks every declaration and prints its axioms. Missing entries, `sorryAx`, custom axioms and any foundations outside `propext`, `Quot.sound` and `Classical.choice` block verification. Set `check` to true for automatic checking during live draft cycles. Unchecked entries remain open.
5. **Match the statement.** Compare assumptions, quantifiers, conclusion and scope with the mathematical text. For an equivalent result change the binding's `scope` to `exact` and rerun the check. After independent review, record `reviewer`, a specific `reason` and copy the new row's `review_sha256` into `reviewed_sha256`. Check again. This is a recorded attestation, not a machine proof of translation. A scope of `notation` requires a reviewed display with no declarations. A named result cannot take that shortcut.
6. **Maintain.** `--sync` updates `lean/pwo/coverage.json` in the paper repository. Store the reviewed modules and configuration alongside it in version control. Removed bindings appear under `retired`. Edited statements become stale. Changes to nearby source, context, imports, declarations or the Lean tree invalidate the equivalence review. The workspace never pushes, merges, or deletes proof modules. A proposal, partial result or unchecked entry cannot authorize submission.

For a manual binding use the following shape. Copy `statement_sha256` from the inventory's `sha256`. Start with partial scope when coverage is uncertain.

```json
{
  "thm:reach": {
    "statement_sha256": "hash from inventory",
    "scope": "partial",
    "declarations": ["Paper.reach"],
    "reason": "Covers the deterministic implication. Existence still needs a proof."
  }
}
```

An article can still be drafted and reviewed with mathematical work outstanding. Open items block the final acceptance recommendation. The scripted example exercises the local inventory with no subscription calls or dependency downloads.
