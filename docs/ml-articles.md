# ML article types and controlled comparisons

Use the optional `ml_article` object in a project's `project.json` or a `review-tex` input file. Existing drafting projects keep the method profile and 9–10 page working format. The reviewer preserves the title of a named second section in imported TeX. A section labelled “Benchmark design” selects the benchmark rubric unless a type is supplied.

```json
{
  "ml_article": {
    "type": "benchmark",
    "heading": "Transfer benchmark design",
    "main_pages": [7, 8],
    "design_metrics": ["eligible_groups"]
  }
}
```

The example assumes a registered `eligible_groups` measurement and an illustrative working budget. Omit `design_metrics` when the design needs no bound counts. Use the actual range for the target article. Check the dated venue constraints in the finalization report separately. Generated ML drafts continue to use the bundled NeurIPS style. Import and review leave existing templates untouched.

| Type | Default second heading | Writer and reviewer focus |
|---|---|---|
| `method` | Methods | The operation, its mechanism and the distinguishing ablation |
| `objective` | Learning objective | Information retained by the objective and capabilities that require adaptation |
| `benchmark` | Benchmark design | Curation, relevance of the task, transfer splits, leakage and denominators |
| `evaluation` | Evaluation protocol | What an earlier protocol confounds and how comparisons change |
| `theory` | Theory | The guarantee, assumptions, proof mechanism and empirical implications |
| `application` | Scientific framework | The domain decision and what the evidence actually identifies |
| `auto` | Selected during outlining | The outline agent infers a type from the contribution in a new draft. An import uses its existing heading. |

The [ML guidance](../writing/ML.md) supplies a shared rule and one applicable profile to the writers and section reviewers. Set `heading` to an approved name, such as the name of a method. The stable feedback target remains `methods`. The first reader receives the opening without the named method section. Drafts save the selected settings in `snapshot/editorial/article.json`.

Benchmark and evaluation articles introduce their actual design in section two. Their `design_metrics` may name dataset descriptors needed to understand that design. Bind each count to evidence. The host rejects unregistered design keys and requests an edit for any other measured outcomes in the framework. Performance, comparisons and experimental displays still belong in Experiments. A prose reviewer must verify what the selected values mean. Qualitative identifiers such as 3D, L2, F1 and ResNet50 can appear in prose. Raw measurements still require bindings.

## Comparison records

For a new generated confirmation protocol with `ml_article` configured, the benchmark agent must supply `protocol.comparisons` covering each benchmark and every method, baseline and ablation. The record below illustrates one benchmark with one comparator. Add a record for every additional comparator. Existing registered protocols without these fields retain their original design. For a stand-alone draft or imported article, place the same object in `ml_article.comparisons` when available. This setting cannot override a frozen confirmation protocol.

```json
{
  "comparisons": {
    "transfer": {
      "predictor": {
        "inputs": "time series",
        "supervision": "historical labels",
        "training_pool": "source sites",
        "pretraining": "unlabelled source-site sequences",
        "fine_tuning": "labelled source-site windows",
        "budget": "same search and compute allowance",
        "split_unit": "site",
        "leakage": "all windows of a site stay together",
        "metric": "site-averaged error",
        "source": "illustrative protocol for predictor",
        "basis": "proposed",
        "rationale": "Estimate transfer to unseen sites"
      },
      "control": {
        "inputs": "time series",
        "supervision": "historical labels",
        "training_pool": "source sites",
        "pretraining": "unlabelled source-site sequences",
        "fine_tuning": "labelled source-site windows",
        "budget": "same search and compute allowance",
        "split_unit": "site",
        "leakage": "all windows of a site stay together",
        "metric": "site-averaged error",
        "source": "illustrative protocol for control",
        "basis": "matched",
        "rationale": "Isolate the representation by changing only its objective"
      }
    }
  }
}
```

Use `context` as the basis for an alternative with different information or resources. It remains in the mean score table with a descriptive label. The host excludes it from paired gains, signs, Holm adjustment and primary targets. All scores in a single registered task must still use its registered metric and evaluation jobs. Use separate tasks for genuinely different evaluations.

Matched rows use identical names for shared inputs, budgets, training pools, supervision, split units and metrics. Reviewers still need to check the actual sources, preprocessing, labels, chronology, tuning budgets and leakage. A declared match alone provides no evidence of a fair implementation. Record the contrast being tested and conditions under which it fails. Never invent a field to make a comparison appear complete.
