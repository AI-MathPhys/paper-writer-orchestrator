# Explore first, then formalize the mathematics

## Is there a paper here?

Run `python -m pwo explore local/pilot --live --codex-only` for a research decision without a manuscript. A normal `run` starts with the same screen. It continues to writing only after **ADVANCE**. Use `--full` to explicitly skip the screen. Resume and operator-draft reviews already have a manuscript, so they bypass it.

The [explorer](../skills/paper-explorer/SKILL.md) gets the question, selected high-level results, limitations, reference titles and the last decision. The [reviewer](../skills/paper-triage/SKILL.md) sees the same observations and a short argument. The explorer must supply a rival explanation, an adverse fact and a testable claim. The reviewer identifies the one outcome most likely to overturn that claim. Neither role receives the manuscript, raw files, plots or the editing guide. Astra high explores and Fable high reviews on mixed runs.

| Decision | What happens |
|---|---|
| ADVANCE | Hand the brief and scoped evidence to the storyline role. A complete run still requires editorial and scientific review. |
| EXPLORE | Open one unseen, registered result and require the explorer to explain how it changes the interpretation. |
| NEEDS_EVIDENCE | Stop with a proposed test and reversal criterion. A project with open research blockers and unchanged prior evidence cannot advance automatically in live mode. |
| PIVOT | Stop. Reconsider the question or the design. |

The first pass cannot advance past an available lead without looking at another result. A request to explore with no selected lead stops for evidence. Each additional round must include a fresh selector and cite its key. This checks provenance. It cannot establish that the model interpreted the values correctly. A strong negative result can warrant a paper. There is no requirement that the proposed method win.

Read `exploration/brief.md` and the linked records. The default limit is three rounds per invocation, adjustable via `--rounds 1` through `--rounds 8`. Each fresh round costs two model calls. An unfinished EXPLORE decision continues on the next invocation. A terminal decision is reused until the inputs, project configuration, prior research tasks, mode or role instructions change. `--live --allow-agy --experiments` executes the registered commands selected by Gemini Neon before screening. A model cannot invent a shell command. No experiment is launched by default.

In [project.json](../examples/commuting/project.json), set `exploration.headline` to the metric IDs you would show in a two-minute research talk. Include the strongest baseline and any negative result necessary for interpretation. Add `exploration.context` for units, censoring and the meaning of the endpoint. Define `exploration.leads` with the same CSV filters or JSON pointers as metrics, with distinct keys and selectors. If omitted, every registered metric is visible from the start. Leads are exploratory. Promote a lead to `metrics` and remove it from `leads` before quoting it in a paper. Only ordinary bound metrics enter final numerical claims.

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
