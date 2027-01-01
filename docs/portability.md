# Policies, workspaces and existing manuscripts

## Upgrading from 0.21

Reuse the existing workspace in place. Old project files and editorial snapshots without `pwo_schema` are read as version 1. New projects and snapshots use version 2. A future or malformed schema raises an error. Opening an old snapshot never rewrites a Git tag, generates missing text or changes the evidence hashes.

A historical ML snapshot can omit the newer `appendix_intro` field. Its original section reviews and any rendered supplementary introduction remain available. A replacement draft supplied for review and every new paper must satisfy the current structure. Earlier decisions have no implied impact rating. Old reports are historical records. A new review package is needed to bind a new revision.

## Where to change an instruction

| Scope | Source |
| --- | --- |
| Academic tone, opening, closing and appendix | [Shared writing guides](../writing/) |
| Placement and reconciliation of overlapping findings | [Consolidation](../writing/CONSOLIDATION.md) |
| Which roles receive each shared guide | [Policy map](../pwo/policies.py) |
| Research decisions and stopping | [Common supervision](supervision.md) |
| ML article style and section rubrics | [Style](../writing/STYLE.md) and [rubrics](../writing/RUBRICS.md) |
| Journal-specific structure and section instructions | [Mathematical physics](../profiles/mathematical-physics/) and [Nature Portfolio](../profiles/nature-portfolio/) |
| Individual assignments, response fields and permitted actions | [Agent skills](../skills/) |
| Shareable project terminology | `public_writing_guidance` in project.json |
| Private corrections and preferences | [Private editorial library](private-editorial.md) outside the project |

Use the common guides for principles that transfer across disciplines. Keep target venues, evidence expectations, data formats, theorem dependencies and project vocabulary at their appropriate scope. Supply a short plain-text `public_writing_guidance` value only when it may be shared with the writing providers. It cannot relax host checks or direct the blind reviewer. As of 0.36, the legacy `writing_preferences` field is excluded from writer guidance. Review existing project files and Git history separately before sharing.

~~~sh
python -m pwo policies local/paper
python -m pwo policies local/paper --role introduction
python -m pwo policies local/paper --role writer
~~~

The first command reports the currently configured sources and routes. The role view shows the shared writing instructions applicable to the named role. A new manuscript snapshot includes `effective-policy.json` with policy texts, their digests, the role map, track, editorial stage, whether shared guidance was supplied, software version, Git revision when available and configured providers. Compact journal consolidation keeps its policy record in the consolidation work directory. Runtime tasks and evidence vary per call, and the individual receipts establish which models actually contributed. Keep private snapshots local.

## Importing a manuscript

Use `review-tex` for an existing ML article with selected evidence and a pre-rendered PDF. New imports retain the scientific appendix and bibliography for the panel. The first reader still sees only the opening and an optional isolated graphic. The importer never executes the TeX file.

For inline TikZ figures in a single-column article, the importer uses PDF text coordinates. It expects a graphical abstract between the abstract and introduction on page one, if present, and numbered captions below the other figures. Inspect `snapshot/inline-figures.json` and the extracted PNGs before proceeding with live review. The crop is an estimate. Supply individual figure PDFs for unusual layouts or ambiguous captions.

The optional `public_references` mapping in a review configuration accepts scholarly metadata by citation key using the normal publication registry. Missing public editions produce explicit repair tasks. New full imports write checks separately from their frozen inputs. An imported review stays advisory, even when its independent recommendations are favorable. Use [release verification](referees.md) to check the exact article package.

~~~sh
python -m pwo inventory paper/main.tex --track machine-learning
python -m pwo inventory paper/main.tex --track mathematical-physics
python -m pwo inventory paper/main.tex --track nature-portfolio
~~~

Inspection is local and sends nothing to a provider. It does not verify scientific claims. See [inventory interpretation](synthesis.md) for placement and budget decisions.

## Adapting public study recruitment

The branch pool uses UCI discovery by default. To constrain recruitment to other public archives, add a `datasets` object in `branch-pool.json` using the same identifiers, direct URLs, descriptions, citations, reuse terms and optional SHA-256 checksums as the download catalogue. Only approved public hosts and formats supported by the tabular adapter are eligible. The shared download budget remains in force. Register a new pool for a different catalogue so that earlier results remain reproducible.

With `protocol` set to `general`, the agent seeks a new setting in which the proposed mechanism could fail. The optional `one_bit` protocol adds the specific binary measurement and access-cost requirements. Non-tabular projects can use existing data or a registered local runner.

## Offline testing

Set `PWO_NO_MODELS=1` to prevent the native provider driver from launching a signed-in model CLI. CI sets this flag. For TeX integration also set `PWO_TEX_TEST=1`. Optional Lean tests use `PWO_LEAN_TEST=1` and `PWO_MP_LEAN_TEST=1`. `PWO_MATHLIB_TEST` points to a registered workspace. The Python guest tests run when that runtime is installed in the active environment.

~~~sh
python -m unittest discover -s tests -v
~~~

The suite exercises scripted reviewer behavior, integration boundaries and local verification. It cannot measure the scientific judgment of live reviewers or predict acceptance.
