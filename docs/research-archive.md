# Research archive

Keep a private `research-archive/` beside each paper. The orchestrator updates the local workspace copy after successful ML, CMP/ATMP and Nature Portfolio cycles, compact consolidation and supported research commands. Existing strategic ML inventories also use the [synthesis exporter](synthesis.md). Archiving requires no provider call and does not resume exploration, alter a scientific decision or publish files.

## Recover or check an existing project

Use the workspace containing `project.json` or `import.json`. Wait until concurrent writers have finished.

```sh
python -m pwo research-archive WORKSPACE
python -m pwo research-archive WORKSPACE --verify
```

The first command scans the saved history. Repeating it preserves distinct versions of changed source records. It checks the selected cycle files against the saved snapshot hashes. If automatic archiving reports a problem, fix it and rerun this command before delivery. The scientific checkpoint remains available.

The second command checks archived records against the archive inventory. It also works on a copy, with the paper directory as the argument. It cannot prove completeness, validate handwritten files or establish a theorem. Inspect the exclusion count and compare the index with the original runs.

## Review before consolidation

The [mandatory retrospective](retrospective.md) runs before a new consolidation or draft. It records independent assessments, including older results absent from the latest graph, then passes the reconciled plan to the scientific and writing stages.

1. Open `INDEX.md` for saved records and `CLAIMS.md` for historical mathematical arguments where available. The latter groups labels missing from the latest cycle first. Trace the statements, assumptions, counterexamples and corrections. A label can change meaning or disappear in a rename.
2. Compare earlier results with the paper's central claim. Identify omissions that change the interpretation, the strength of the evidence or what a reader could measure. Document the decision for each significant omission in `scope.md`. Record the reviewed manuscript version.
3. Separate proposals, failed attempts, completed experiments and later replays. Keep relevant protocols, code, seeds, data locations, environments, outputs and limitations. Link to privately stored material when copying is inappropriate. Verify any recovered proof or experiment before promoting it into the paper.

## Hand off the private copy

The generated inventory covers recognized scientific files in saved cycles, exploration, research and consolidation folders. It includes available branch records, proof graphs, objections, diagnostics, study code and results. It cannot recover unsaved ideas, overwritten work from before archiving began or arbitrary scripts in unrelated directories. Add these separately when available. Keep project commentary in the README or separate notes outside generated paths.

The exporter skips raw call folders, source collections and dataset directories. Recognized payloads over 8 MiB or matching the credential filter get a hash and an exclusion reason. These safeguards do not guarantee that generated material is safe to share. Inspect scientific records and permissions before copying them. Preserve the inventory, earlier versions and byte-stable Git attributes. Merge the verified archive into the approved private paper directory, keeping existing notes. Exclude it from public deposits.
