# Public literature search

All three tracks check journal and proceedings metadata through Crossref, preprints on arXiv, HAL deposits, Zenodo publications and alphaXiv papers. The host queries the indexes in parallel. The reviewers read a record of what came back. They have no independent browsing access.

## Choosing public terms

For a specific topic, add a field such as `"public_query": "quantum memory channels"` to the existing project.json or imported TeX review config. Live runs can then search before novelty assessment and reuse the results for writing. Keep the terms public and concise. Avoid unpublished claims and project names.

- A live reference refresh can seed discovery from up to three frequent words in freshly resolved public titles. An explicit query takes precedence. During early ML exploration, an enabled lookup can use a public reference before the full refresh. A supervised journal scout can also use a public reference when `_discover` is enabled.
- `--discover` requests discovery on a live run. Without an explicit query the ML drafting path can use its outline's public keywords. For a journal project with no refreshed references, supply `public_query`.
- Set `"public_query": false` to disable automatic searches while retaining citation verification. Omit `--discover` in this case. Offline examples never query the indexes. With no authorized public terms, the literature audit records `not_run`.
- No alphaXiv account or API key is required. Search requests never include manuscript passages, reviewer notes or the private intake question.

## Interpreting evidence

The host uses the [Crossref API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/), [arXiv API](https://info.arxiv.org/help/api/user-manual.html), [HAL search API](https://api.archives-ouvertes.fr/docs/search/), [Zenodo records API](https://developers.zenodo.org/) and [alphaXiv keyword discovery](https://api.alphaxiv.org/openapi.json). It retains up to five leads per index and gives native alphaXiv deposits space alongside arXiv mirrors. Zenodo datasets, software, slides and posters are excluded from paper discovery. A record can carry several index names when the same identifier recurs.

Search receipts live under `work/literature/discovery/`. The same public query reuses its results for up to a day, or 15 minutes after a failed or partial lookup. Frozen reviews retain their original inputs. Inspect `literature-audit.json` for the search, the public editions actually read and the reviewer's reasoning in `areas.closest.index_review`. An empty result, filtered response, partial result or outage cannot establish priority. Shortlists are bounded. Check additional terms and record manual comparisons in `work/literature/searches.json` when needed.

The novelty reviewer looks for results that change the claimed advance. The introduction explains the unresolved problem relative to verified prior approaches. The discussion describes what the new results change under comparable assumptions. A coverage assessment must account for each queried index even when it recommends no citations. The same evidence reaches both section reviewers.

## Grand Tensor companion papers

For a [Grand Tensor project](publication-statements.md#grand-tensor-ai), a live run also checks the [public programme registry](https://github.com/AI-MathPhys/grand-tensor-theory/blob/main/registry.json). The host fetches a fixed catalogue and matches papers locally across series. Set the full manuscript ID or its paper folder to exclude the current work and its known versions. The host can check the catalogue without topic keywords. Setting `public_query` to false disables this lookup too.

The shortlist prioritizes shared topic keywords and related series. It includes up to twelve public companion papers plus matches already found by the external indexes. The [programme citation instructions](../skills/grand-tensor-citations.md) ask the reviewer to account for the closest connection or explain why none warrants citation.

For instance, when a new theorem removes an assumption, the introduction can credit the earlier theorem and name that restriction. When a result changes how an earlier finding should be interpreted, the discussion can explain the consequence. Cite the verified public paper at the relevant passage. Keep independent prior work in view. Proposed papers, private notes and the registry itself cannot support scientific claims.

## Verifying a lead

Use the primary publication when it supports the claim. Register a Zenodo paper by its version DOI, for example `doi:10.5281/zenodo.23143705`. Native alphaXiv and HAL records require pinned versions such as `alphaxiv:2612.quantum-memory-optimal-reset-timesv4` and `hal:hal-04679797v1`. Use the arXiv ID for an arXiv mirror. The reader verifies the public metadata, checks the PDF title and byline and records a content hash. It declines ambiguous Zenodo file lists. Public hosting makes no guarantee of peer review.

Search hits cannot enter the bibliography directly. In supervised mathematical physics projects with the public reader enabled, the scout can propose up to four missing papers. Their identifiers, metadata, PDF identity and page evidence are checked before inclusion. Other workflows flag missing evidence for registration and verification. No citation quota applies.
