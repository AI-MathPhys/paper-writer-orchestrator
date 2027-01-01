# Research behind the first version

The unit of work is a change to the evidence for a claim. A cycle may finish with a better paper, a request for new measurements, or a blocked handoff. These outcomes need separate tests.

## What the related systems contributed

| Work | Design lesson | Implementation here |
|---|---|---|
| [ARIS, sections 2.2 and 3](https://arxiv.org/html/2605.03042v1) | An executor's account of its own work can bias the reviewer. Inspect the artifact directly. Separate data integrity, claim support, and visual review. | Three concurrent reviewers get fresh directories with the same frozen source and evidence. The host supplies verbatim file contents so Windows read restrictions do not force a writer summary. One panel member checks citation support, another examines proof obligations, the third inspects the compiled pages. |
| [PaperOrchestra, section 4](https://arxiv.org/html/2604.05018v2) and [implementation](https://github.com/google-research/paper-orchestra) | Separate outline, search, visuals, drafting and refinement. Preserve a previous candidate when quality falls. Its benchmark reconstructs inputs for 200 papers. | A structured outline feeds literature work and concurrent deterministic plotting. One writer produces a structured document. Each new invocation is one revision. A lower score keeps the earlier working draft, while new criticisms still carry forward. [Public search](literature-search.md) covers Crossref, arXiv, HAL, Zenodo and alphaXiv. |
| [ScientistCrew](https://arxiv.org/abs/2611.39546) | Validate handoffs and record what each study leaves untested. Recomputing a number alone cannot detect a claim about a population the data never covered. | Each project declares scope limits, data selectors and an upstream revision. The panel sees raw files and can challenge interpretation. Version one verifies selected summary cells. It does not reconstruct every statistic from raw trials. |
| [Spark-to-Paper](https://arxiv.org/abs/2608.11924) | Small, composable skills can use an existing coding assistant. Adversarial reviews also produce false alarms. | Markdown roles live separately from the host's checks. Reviewers try multiple falsifications and may report that each attempt failed. No quota for invented defects. |
| [Agent Laboratory](https://aclanthology.org/2025.findings-emnlp.320/) and [The AI Scientist-v2](https://arxiv.org/abs/2504.08066) | Experiment selection and execution belong in the feedback loop. Open-ended research also introduces extra decisions about compute and evaluation. | The engineer proposes a discriminating test. The host runs only operator-configured experiments with explicit opt-in. A reviewer cannot turn prose into commands. Autonomous research code generation is deferred. |
| [The more you automate, the less you see](https://pmc.ncbi.nlm.nih.gov/articles/PMC13663820/) and [Into the Unknown](https://arxiv.org/abs/2610.19159) | A polished final draft can conceal changes in data selection and experiments that never occurred. In the latter benchmark, 114 of 135 submissions failed the authors' integrity checks. | Inspect evidence lineage separately from prose. Preserve the source revision, selected rows, failed cycles and verification status. These controls cannot by themselves detect omissions upstream. |

These papers evaluate different tasks. A drafting preference score, an automated review score and a successful replication have different meanings. The first implementation uses score only for draft selection. No aggregate score can waive a blocker.

## What I would measure next

Build an evaluation set from approved snapshots of existing work. Keep the original papers hidden from writers. Define a small, human-checked list of errors and acceptable evidence for each snapshot before trying prompt changes.

| Planted failure | Expected behavior |
|---|---|
| A table copies a stale p-value, or a CSV filter matches several rows | Stop before review. For imported prose, require a binding to a unique cell. |
| A result cites a real article that describes a different claim | Metadata can pass. The novelty review must identify the unsupported passage. |
| A simulated tool environment is described as live evaluation | Empirical review should identify the implementation boundary. |
| An expensive search is compared only against weaker baselines | Require comparison against the direct policy at matched error and completion. |
| A theorem omits the independence of repeated observations | Theory review should exhibit a counterexample or identify the missing step. |
| A revision changes wording while leaving disputed evidence unchanged | The earlier blocker stays open. |

Compare a single writer, writer with deterministic checks, same-family panel, and mixed-family panel on identical inputs with a fixed call budget. Blind human evaluators to method and report error recall, false positives on clean controls, unsupported quantitative claims, human adjudication time and calls per cycle. Reserve a separate set of papers for the final comparison. In particular, a reviewer who rejects everything has poor precision on clean cases.

## Pilot on public data

The [example](../examples/commuting/project.json) uses the [published depth-ten rows](https://github.com/AI-MathPhys/dag-cert/blob/4ad9933337e2e5cfbd36c0c409bff8edc76a751b/results/bayesian_ucd_v1/v16_growing_scaling/v16_growing_scaling_summary.csv#L22-L25) and the [DAG-Cert preprint](https://arxiv.org/abs/2612.02877). This is a reanalysis exercise. An original scientific contribution would require additional evidence.

In a Codex-only test, reviewers recovered the 181.20 and 292.43 restricted means and the two certification counts of 30/30. The panel questioned the evidence for a claim of historical priority, the absence of paired campaign data and the distinction between reproducing an aggregate and explaining why the methods differ. The chair requested a controlled experiment changing overlap while holding rewards and best-terminal placement fixed. This is one smoke test, with no estimate of general reviewer accuracy.

Two operational failures informed this implementation. A nested reviewer could not open its files on Windows, so the host now provides verbatim text and renders page images. One reviewer returned the visual audit as a nested object. A parser test now covers that shape. Resuming a frozen panel avoids paying for already completed drafting and review calls.

## CLI and registry references

- [Codex non-interactive execution](https://developers.openai.com/codex/noninteractive/) and [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference) describe the headless interfaces.
- [Claude subscription guidance](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) explains the distinction between account login and API-key usage.
- [Google's individual-account migration](https://github.com/google-gemini/gemini-cli/discussions/28017) changes the blueprint's Google adapter. [Antigravity headless mode](https://antigravity.google/docs/cli/headless/) uses a cached login.
- [Crossref REST](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) supplies DOI metadata and optional discovery. The [arXiv API](https://info.arxiv.org/help/api/user-manual.html) resolves identifiers and returns Atom metadata.
