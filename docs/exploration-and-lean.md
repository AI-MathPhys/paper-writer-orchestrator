# Explore first, then formalize the mathematics

## What could make this result change the field?

Aim for the novelty and significance of an exceptional conference oral while keeping the argument short. A publishable result is a good starting point. The reviewers look for one discovery that would change what someone can explain, predict or do. An ambitious negative result counts. Decisions are research judgments, with no estimate of acceptance probability.

For example, the [public excerpt](../examples/commuting/inputs/source.md) shows that two policies certified the same number of decisions at different average costs. A stronger question is whether a search policy can ignore a near tie when one first move reaches both contenders. Match discovery histories and change only which moves reach the contenders. If the savings persist without shared access, what else explains them? A third contender that can be excluded cheaply might remove the need to rank the leaders. This is a proposed mechanism. The aggregate data do not establish it.

### Independent research branches

Start with `python -m pwo explore local/pilot --live --allow-agy --rounds 2` after checking the provider accounts and sharing permissions. Use `--codex-only` in place of `--allow-agy` for separate sessions from a single provider. Each [research branch](../skills/paper-branch/SKILL.md) receives the same observations and only its own last two reports. It does substantive work in the first round. Later rounds alternate between attacking and refining the idea.

| Branch | Assignment | Scientific task |
|---|---|---|
| Mechanism | Astra xhigh | Find a sharp condition or a mathematical separation. |
| Rival | Opus 5.6 xhigh | Make the strongest competing explanation succeed in a worked example. |
| Transfer | Gemini Neon high | Identify a new decision and test it with existing data or a computational model. |

The default is three branches. Set `exploration.branches` to 2 for mechanism and rival alone. To explore an existing paper, set `exploration.manuscript` to a plain filename in `inputs/` ending in .tex, .txt or .md. Use up to 150 kB of main text. Only the branches receive the excerpt directly. Keep the numeric observations registered separately. An existing paper's claims are hypotheses for the reviewers to check.

The [synthesis agent](../skills/paper-synthesis/SKILL.md) reads all three reports and the previous synthesis. It must select exactly one CORE argument and account for every other direction as SUPPORT, RIVAL or PARK. It describes the disagreement and proposes one test with a reversal criterion. The triage reviewer chooses the next action. A direction with unfinished analytical work prevents a scientific stop unless it is explicitly parked. Provisional calculations can be wrong. Check them independently before promoting any result.

### How the story can change

The project brief, limitations and evidence stay fixed as constraints. The central question is a working choice. A team can refine its explanation within that question whenever a calculation or observation changes its understanding.

1. The [questioner](../skills/paper-questioner/SKILL.md) gets observations, the current framing and recent questions. It works without seeing the branch reports or votes. It asks one question about an underlying mechanism, one that reframes the objective and one that goes beyond the initial framing. Each must connect back to the evidence and explain what a positive answer would change.
2. An independent [investigator](../skills/paper-investigator/SKILL.md) sees those proposals and the branch calculations. It works through a deduction, counterexample or comparison for each alternative. It orders the three by potential insight, plausibility, cost of a decisive test and relevance. It records a test, a falsifier, risks and a reason for the ranking. Any angle can win.
3. COMPETE means a direction merits a separate attempt, SUPPORT means it can help answer the central question and PARK sets it aside. At most one alternative joins the working question. All remaining ideas stay in the research record. They create no extra experiments, downloads or votes to stop.
4. On the next pass, the rival branch receives the selected alternative, its test and the earlier comparison. The mechanism and transfer branches stay with the working question. The investigator compares the rival's work against the existing explanation before the synthesis agent reconciles the branches. Triage still selects a single next test.

| Decision | What carries into the next round |
|---|---|
| SEED | Start with the highest-ranked eligible question or retain the original framing. Assign the next eligible alternative to the rival branch. |
| HOLD | Keep the working question. Explain why the old alternative can be set aside. A newly ranked candidate may take its place. |
| RETEST | The same challenger keeps its slot. Fresh suggestions wait while the unresolved comparison gets another attempt. |
| PIVOT | Promote only the previously assigned challenger. Explain which changed observation favors it. Stress-test the new framing before drafting. |
| REFRAME | A worked counterexample breaks an essential premise. Only an independent check by the synthesis reviewer can move the team to the previously tested alternative. A rejected argument returns to RETEST. |

For example, the public DAG-Cert excerpt motivates a question about how much work a first-move decision saves even when two moves lead to disjoint sets of outcomes. A different question asks whether pairwise overlap suffices. Suppose three equally plausible winners can be reached by moves {A, B}, {A, C} and {B, C}. Every pair shares a move, yet any given move covers just two of the three winners. The two questions can share one test that varies reachability while holding the information available to the policy fixed. This is a constructed example. The excerpt alone cannot tell us which mechanism drives the reported costs.

Read `exploration/questions.md` for the rankings, `exploration/branches.md` for the investigations and `exploration/brief.md` for the next action. The host validates coverage, the assigned rival ID, the chosen question and changed measurement keys. It relies on research judgment for scientific relevance. An empirical pivot without changed evidence becomes RETEST. The analytical route requires the rival’s construction, the investigator’s explanation of the contradiction and a separate check under the original assumptions. That check is provisional and cannot replace a Lean proof or establish an empirical result.

A new alternative or change of focus precludes immediate consolidation. Once the rival has made an attempt, work that genuinely needs data can wait for evidence. The round history keeps every proposal and decision. The two most recent batches help the questioner avoid repetition.

### Finding real-world applications

After synthesis the [applications agent](../skills/paper-applications/SKILL.md) asks where the result could change a real decision. It explores an immediately feasible use, a current practical problem and an unexpected transfer to a different field. Each proposal names an actor, the decision, the prediction, available data, withheld outcomes, a competitive baseline and a failure condition. Add specific source descriptions or public references to the optional `application_sources` list in `project.json`. The agents cannot browse. Suggested sources and claims about current practice require verification.

The [reviewer](../skills/paper-application-review/SKILL.md) selects a PRIMARY application and optionally a CONTRAST that tests a different assumption. It can PARK any or all proposals, with reasons. An ordinary round always runs both roles, including with two branches or a parked transfer branch. Selected studies feed triage, the next transfer investigation and experiment planning. They can request catalogued datasets through the [shared download budget](#public-data-and-computational-scope). A fresh round must explore at least one new setting.

Inspect `exploration/applications.md` and `applications.json`. To revisit just this question after an earlier exploration run, use `python -m pwo applications local/pilot --live --allow-agy` or repeat the same `--codex-only` profile used for exploration. The two calls use the saved thesis and current measurements, leaving the scientific verdict and round number intact. Repeating an unchanged focused review reuses it. The next investigation can use its recommendations.

Declare completed comparisons under `application_studies` in `project.json`. For example, an entry for a retrospective workflow study could look like this.

```json
{
  "application_studies": {
    "workflow_choice": {
      "setting": "Workflow replacement",
      "decision": "Replace the incumbent under a fixed evaluation budget",
      "source": "Archived workflow score matrix and held-out task IDs",
      "outcome": "selective_regret",
      "baseline": "paired_regret"
    }
  }
}
```

Use the actual source and distinct measured method and comparator keys from the headline. Automatic drafting requires FIT comparisons in at least two distinct real applications and a STRONG assessment of their combined contribution. The reviewer assigns a common `application` ID to comparisons of the same underlying decision. The host groups repeated IDs and equivalent setting names, ignoring capitalization, punctuation and spacing. Extra conditions, datasets, seeds, metrics and ablations for one use case still count once. A rigorous negative result can count. Duplicate pairs, unsupported predictions, synthetic examples and a download alone cannot qualify. The host verifies the metric bindings. The reviewer judges scientific fit and depends on accurate provenance. The writing roles receive accepted comparisons, never the speculative proposals. The explicit `--full` override still skips exploration.

### A round of exploration

After the branches and their synthesis, the following calls challenge the proposed story.

1. [Astra high](../skills/paper-explorer/SKILL.md) writes a research brief of up to 180 words. It states the best supported finding, its strongest rival and an adverse fact. It explains what changed since the previous round.
2. Two [storyline reviewers](../skills/paper-story-pitch/SKILL.md) work independently. Astra high seeks a surprising mechanism, separation or prediction. Gemini Neon high asks whose decisions or capabilities could change. Each proposes a specific result, its payoff, one decisive test and a falsifier. They cite observations separately from their hypotheses.
3. [Claude Opus 5.6 xhigh](../skills/paper-triage/SKILL.md) tries to rescue an even bigger contribution under the same central question. It ranks the pitches and accounts for earlier ideas. The host opens at most one relevant registered observation per round. Open pitches persist. Retiring one requires an explanation grounded in fresh evidence or a new analytical argument.
4. When a selected test has no fresh measurement, [Astra xhigh](../skills/paper-story-probe/SKILL.md) works through a construction, then attacks the argument, then seeks a sharper boundary. The panel revises its pitches in light of each attempt. These arguments are provisional. They are never counted as measurements or checked proofs.

These roles see the question, selected observations, limitations, titles and research history. Manuscript drafting, individual ablation reviews, figures and statistical reporting checks wait until consolidation. The early novelty assessment is provisional until the separate literature and scientific reviews.

### Testing the strongest claim

The [oral opportunity reviewer](../skills/paper-oral-opportunity/SKILL.md) asks what would change a decision, prediction or explanation enough to matter to the field. It compares the best theoretical or conceptual result with the evidence for that exact result. It considers a transfer, a mechanism or boundary, and a consequential application. It chooses one test within the working story or explains why the remaining ideas would not improve it.

For example, a construction might show that optimizing two decisions together changes which measurement to buy. Two real applications might show that a cheaper measurement often suffices while never observing the joint advantage. A strong next test would fix the menu, prices and decision rules on development tasks, then compare on independent tasks against separately optimized choices with the best possible tie breaking. A robust null could locate a boundary on the theory. Selecting only favorable test tasks would invalidate the comparison.

| Stage | How the assessment affects the workflow |
|---|---|
| Automatic live intake of a developed project | A promising research test can redirect consolidation, polishing or finalization to exploration. If the intake has no registered observations, the team plans the first measurement. Explicit editorial goals keep their scope. |
| Exploration | Inspect `exploration/oral-opportunity.json` and `exploration/brief.md`. The selected extension can override a proposed stop or prevent a configured benchmark study from starting prematurely. It goes to the next research branches, application search and experiment planners. |
| Full manuscript review | The chairs receive a separate assessment in `reviews/oral-opportunity.json`. An open test produces a scientific pivot even with three positive votes. It becomes the first task and a tracked objection. Imported reviews remain advisory. |

The host checks the evidence identifiers and retains open opportunities across rounds. Resolving an archived comparison requires a new measurement in a directly relevant, accepted method and baseline pair, or a targeted pilot on the pinned table. Both positive and negative evidence can change the direction. The reviewer still has to judge scientific relevance. A different score, simulated result or rewrite cannot substitute for the missing comparison. The ordinary confirmation, application, formalization and review requirements remain in force.

| Route | Next action |
|---|---|
| LEAD | Open the named observation already in the project. |
| ANALYSIS | Attempt a construction, counterexample or sharper result before writing. |
| SIMULATION | Test a mechanism in a controlled numerical pilot when authorized. |
| TABLE | Use the supplied numeric table for a pilot when its schema supports the comparison. |
| ARCHIVE | Pursue an existing data source through the application search. Keep access and preprocessing requirements visible. |
| NONE | No further high-impact opportunity identified. The usual stop and drafting checks still apply. |

With `run --live --allow-agy --auto-research --autonomous`, a pre-draft SIMULATION or TABLE pilot uses the [isolated numerical workflow](autonomous-experiments.md). Each exploration round can run at most one selected pilot. The next round reads its outcome and limitations. The protocol, program, implementation audit, frozen seed, raw rows and result stay under `exploration/pilots/`. An unchanged target with the same inputs reuses its checked records. Pilot values stay out of the manuscript evidence registry. Confirm the finding independently. With no executable study, the system preserves the exact comparison for the next round.

### When can exploration end?

A proposed scientific stop requires agreement from both reviewers and the rescue author, no unresolved pitch and an explanation for every unused observation. A fresh Astra xhigh call tries to defeat the stop using a different approach. One credible counterproposal reopens exploration. The [host checks](../pwo/ambition.py) enforce these conditions and evidence keys. Human judgment is still needed to evaluate whether two proposed approaches differ scientifically and whether a causal argument is valid.

- **DISPERSION** requires having tested a stronger explanation with fresh evidence. The best remaining direction would force a second scientific question even after trying to reconnect it to the main story.
- **MODEL_LIMIT** requires two distinct attempted tests with two observed keys cited by the rescue reviewer and an explanation of the common barrier. Two consecutive analytical attempts blocked by a technical obstruction can support a pause without drafting. An API error, quota, elapsed time or missing dataset never establishes a scientific limit.

| Decision | What happens next |
|---|---|
| EXPLORE | Continue the selected test, challenge a weak stopping argument or work on a stronger direction. Repeat the command to continue from the checkpoint. |
| NEEDS_EVIDENCE | Two analytical attempts need data, no selected lead is available and triage explains the barrier. Alternatively, the scientific case is ready but still needs a selected real-world comparison. The question stays open. |
| PAUSE | The scientific stop survived challenge, but the observed case did not clear every drafting condition. No manuscript is started. |
| ADVANCE | All four assessments agree on a scientific reason to stop and find exceptional novelty and impact in demonstrated results. The application evidence also meets the depth criterion. A normal run starts [consolidation](consolidation.md) or drafts if confirmation and reassessment have both passed. |

An analytical attempt alone cannot authorize drafting. Unchanged evidence after a scientific pivot with unresolved blockers also prevents automatic advancement. The writing roles receive the question and measured results in the paper registry. They get the short argument only if its cited keys are all registered. Hypothetical pitches and probe calculations stay in the exploration records.

### Run and resume

```sh
python -m pwo explore local/pilot --live --allow-agy --rounds 3
python -m pwo run local/pilot --live --allow-agy
```

Check provider accounts and permission to share the project before using the mixed profile. Replace `--allow-agy` with `--codex-only` for separate sessions from one model family. Standalone `explore` never writes a manuscript. A normal `run` screens first. Use `--full` only to explicitly bypass exploration. Resuming a manuscript review and reviewing an operator-supplied draft also bypass the screen.

Each fresh round uses twelve calls by default or eleven with two branches. An analytical attempt adds one call when needed, and a proposed stop adds a final challenge. The budget of one to 24 rounds per invocation defaults to three. Hitting this limit simply saves progress. Completed branches, question proposals, investigations and syntheses are cached independently by input and provider profile so a failed sibling can be retried. Inspect `exploration/latest.json` and the linked round history. A decision other than EXPLORE is reused until inputs, instructions, prior tasks or configuration change. Histories are separate for each source, brief, original question and provider profile. Existing v0.6 histories resume with their last synthesis as the working question.

Set `exploration.headline` in [project.json](../examples/commuting/project.json) to the metric IDs for a two-minute research talk. Include the strongest baseline and relevant negative results. Add `exploration.context` for units and endpoint definitions. Define `exploration.leads` with distinct keys and CSV filters or JSON pointers. Without an explicit headline, the host shows all registered metrics. Promote a lead into `metrics` and the headline and remove it from `leads` before using it as paper evidence.

For a new study, register reviewed commands and descriptions as described in the [experiment workflow](visual-workflow.md#assigned-models). Then use `python -m pwo explore local/pilot --live --allow-agy --experiments`. The three planners and Gemini implementer receive the previous selection when available. They may only select registered jobs. The host runs them before screening. Include the resulting metric in the headline or as a relevant lead so the panel can assess it. Repeating the invocation with this flag requests another execution.

### Public data and computational scope

Use [existing data](../skills/research-data.md), literature supplements, archived logs, simulations or mathematical examples. Never ask a person to acquire new measurements, run a physical experiment, recruit participants or validate in a lab. A high-value gated dataset may justify a request for local authentication or a manual download. Keep secrets in local credential management and out of project files and prompts.

For an automatic download, add a `datasets` object to `project.json`. Each entry needs a short `description`, a direct public HTTPS `url`, a `citation` and applicable reuse `terms`. A lowercase `sha256` pin is optional. Use a small sufficient subset when possible. Only register files whose terms permit the intended use. The host supplies descriptions, citations and terms to the branch agents. A PUBLIC selection of a known ID triggers automatic acquisition on a live run. A new source without a catalog ID stays a research suggestion. To collect one directly, run `python -m pwo collect local/pilot dataset_id`.

The [downloader](../pwo/datasets.py) accepts direct files on the listed public data hosts. It rejects credentials, query strings and redirects. It never executes or unpacks a download. Every project in the checkout shares a cache in `local/public-data/`, a SQLite transfer ledger and a cumulative 100,000,000,000-byte download ceiling. Failed partial transfers count. Reuse of an intact cached URL costs zero bytes. Disk space can impose a lower limit. The ceiling applies to the host downloader. Separately authorized experiment programs and manually provided files are outside the downloader.

Read receipts and transfer failures in `exploration/latest.json` under `datasets`. A cached dataset is input material. To make evidence available, analyze it offline and register the resulting metrics. A missing source or failed transfer does not establish a model limit.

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

A generated draft and each newly imported flattened article get a local inventory and ledger in `snapshot/formal/`. A live generated draft with a configured library asks the [formalizer](../skills/paper-formalizer/SKILL.md) for one proposal per open item, prioritizing named results. Set `limit` to cap calls. Zero means all open items. The formalizer uses Claude Opus 5.6 xhigh. Reduced Codex-only runs inventory the mathematics without requesting proposals. It sees the statement, short nearby text, context, import names, mapping and any supplied `diagnostics` keyed by label. Include relevant definitions in context. Existing-article review and operator-draft review make no formalizer calls. Standalone commands use the explicit flags below.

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

### Large Lean reviews

Formalization, repair and coverage agents accept up to 520,000 UTF-8 bytes of compact JSON in a single task. The review sees the exact checked declarations, active source, diagnostics, and proof obligations without a second layer of JSON escaping. Only kernel-checked theorem bodies may be hidden by the existing interface extractor. Compilation still uses the entire source. The unrelated 240 kB editorial limit is unchanged.

Resume interrupted jobs with `verify-theory PROJECT --live --lean-only` after upgrading. Existing receipts are reused. A task beyond the proof budget stops before the provider call with its byte count. Split that proof into smaller modules before retrying. A formatting retry cannot repair an oversized input.
