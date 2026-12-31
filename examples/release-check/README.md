# Offline release-check demonstration

A small, reproducible **software fixture**, not a new research publication. It exercises the real Paper Writer Orchestrator renderer, deterministic input bindings, Git snapshot verification, PDF layout checks and decision handling. It uses scripted role responses: no live model provider, model credentials, original research experiment or unpublished workspace is needed. The anonymous byline is a template placeholder, and the PDF itself discloses the scripted mode. Neither a human scientific review nor an independent model-family review has been claimed.

## Inspect the public evidence

The included [verification report](artifacts/verification.json) was generated with the actual software at [source commit `643c23f`](https://github.com/AI-MathPhys/paper-writer-orchestrator/tree/643c23fb2bd954972e11f58fffc29d3f26586b63), using Python 3.12, pdfLaTeX and Poppler. It records the environment, source data, check outcomes and SHA-256 hashes of the exported artifacts.

| Artifact | What to inspect |
|---|---|
| [Rendered PDF](artifacts/paper.pdf) | A five-page teaching manuscript of a published aggregate comparison, with an explicit fixture-use statement. |
| [Evidence ledger](artifacts/ledger.jsonl) and [metrics](artifacts/metrics.json) | Exact source, row selections, raw and displayed values, rounding and input hash. |
| [Manuscript bindings](artifacts/bindings.json) | Links from rendered numerical claims to the registered metrics. |
| [Snapshot gates](artifacts/gates.json) and [layout](artifacts/layout.json) | Actual captured file hashes, structural checks and length warning (the short fixture intentionally does not meet the normal manuscript page target). |
| [Example configuration](artifacts/project.json) | Public source, assumptions, declared metrics and the honest publication-use disclosure. |
| [Empirical review](artifacts/empirical-review.json) and [decision](artifacts/decision.md) | Scripted `REJECT`, with a stronger comparison still needed, and the recorded `PIVOT_TO_RESEARCH` outcome. |

The two policies in the fixture both completed 30 of 30 published campaigns. Their reported means are 181.20 and 292.43 evaluations. The extracted aggregate comparison does **not** establish that structural overlap caused that difference. The scripted workflow therefore retains the blocker instead of treating a compiled PDF as evidence of scientific validity.

Two separate deterministic negative checks are included in `verification.json`:

- The deliberately injected sentence `The asserted gain was {{not_registered}}.` is rejected by the renderer with `Unbound metric not_registered`.
- A copy of the frozen TeX is edited by appending a comment; the actual `pwo verify` command returns exit status 1, `Hash comparison failed`. The original snapshot passed verification and remains unchanged.

## Rebuild on your machine

Follow the repository's [offline prerequisites](../../README.md#quick-start-no-model-account-required), including Python, Git, pdfLaTeX and Poppler. Then run the demonstration from the repository root or invoke the script by its path:

```bash
python -m pip install -r requirements.txt
python examples/release-check/reproduce.py local/public-demo-output
```

The script uses a fresh temporary workspace, runs `pwo init`, `pwo run --full` and `pwo verify` without `--live`, checks both failure cases, and writes only the chosen output directory. The output directory must not exist. Inspect its `verification.json` for the code revision and environment actually used. PDFs can vary in bytes across TeX/font versions and runs; compare extracted values and verification semantics rather than assuming byte-identical PDF outputs across machines. Hashes in the report identify the particular bundled outputs, not an immutable third-party attestation.

## Attribution and limits

The benchmark CSV is the same [four-row aggregate excerpt](../commuting/inputs/benchmark.csv) used by the [public fixture](../commuting/inputs/source.md), from Aurélien Pélissier, *Certify the Decision, Not the Outcome: Bayesian Experimental Design on Search Graphs* ([arXiv:2612.02877](https://arxiv.org/abs/2612.02877)), [source revision `4ad9933`](https://github.com/AI-MathPhys/dag-cert/blob/4ad9933337e2e5cfbd36c0c409bff8edc76a751b/results/bayesian_ucd_v1/v16_growing_scaling/v16_growing_scaling_summary.csv#L22-L25). It contains no per-trial or private data. Retain source attribution and consult the source repository's applicable terms. The [third-party notices](../../THIRD_PARTY_NOTICES.md) also describe the bundled conference template. Original demonstration code/documentation follows the repository license; third-party content retains its own terms.

The integrity checks prove neither the original experiment correct nor the fixture conclusions independently validated. The example deliberately stops before submission and does not require or call a publication service.
