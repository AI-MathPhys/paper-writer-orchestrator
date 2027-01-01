# Finalizing a manuscript

Run the same handoff on a mathematical physics, ML or Nature paper. This step packages a local copy for inspection. Publication, sharing with referees and human sign-off remain separate decisions.

## Source handoff

~~~sh
python -m pwo release paper/main.tex handoff/source --finalize
python -m pwo release paper/main.tex handoff/source --verify
~~~

The first command reads the manuscript, preserves filenames and copies explicit article dependencies. It skips compilation and ignores any adjacent PDF. The output directory must be new and outside a frozen snapshot. Use a single UTF-8 TeX source. The Nature template can also include `structure.tex`. Flatten other chapters and use explicit relative paths for local styles, classes, graphics, BibTeX databases and local bibliography styles. Dynamic filenames, nested imports from custom packages and unlisted ancillary files require separate preparation. The bundle excludes unrelated local files and private review records.

The output directory contains the deliverable `paper/`, its `submission.zip`, a short `checks.md` and `finalization.json` with input and output digests, build measurements and verification status. For a source-only handoff, the ZIP contains source files without a PDF. Failed checks remain visible even when a usable draft was produced.

For a [Grand Tensor manuscript](publication-statements.md#grand-tensor-ai), use the generated paper directory as input. Revisions, bundled reviews and final handoffs carry the ordered author names in `alphaxiv/metadata.json` outside the article ZIP. Complete the remaining submission fields for the current version. The handoff never uploads a manuscript.

For an authorized Grand Tensor publication or revision, include the [confirmed deposit record](publication-statements.md#grand-tensor-release-sync) in the paper's repository update. The Grand Tensor Pages workflow runs the orchestrator's registry sync automatically. Keep the original research snapshot and referee package intact.

The second command checks the original files, finalization record, delivered files and ZIP against the recorded hashes. It runs offline and performs no edits. A successful integrity check can reproduce an incomplete or failed assessment. Read the individual results before sharing anything.

## Exact-source build

~~~sh
python -m pwo release paper/main.tex handoff/compiled --finalize --trust-source --venue-rules limits.json
python -m pwo release paper/main.tex handoff/compiled --verify
~~~

Use `--trust-source` only for reviewed and trusted TeX and dependencies. Compiling TeX executes code. A private temporary build directory, disabled shell escapes and restricted TeX file access provide limited safeguards. They cannot confine hostile input. The default engine is `pdflatex`. Use `--engine lualatex` or `--engine xelatex` when appropriate. Install the applicable local TeX packages, BibTeX or Biber and Poppler before building.

The compiler receives staged copies of the exact files in the package. The workflow runs the bibliography tool for external databases, repeats TeX passes, records log diagnostics and checks that source bytes survived. It includes only the freshly generated PDF. It then renders every page, records image hashes, checks captioned display callouts and flags unresolved references, missing glyphs, oversized displays and overflow. Inline artwork and unconventional captions can require manual review.

For an ordinary author-reviewed project, `publication.ai_use` should contain the actual approved disclosure. A pending declaration or placeholder remains an editorial task without affecting scientific verdicts.

### Article-specific limits

Optional `--venue-rules limits.json` supplies constraints checked against a particular article, year and stage. The example is illustrative. Verify the current primary source before supplying requirements.

~~~json
{
  "venue": "Example conference",
  "year": 2026,
  "stage": "camera-ready",
  "article_type": "benchmark",
  "source": "https://example.org/author-instructions",
  "checked_on": "2026-01-15",
  "main_pages": [1, 9],
  "abstract_max_words": 160,
  "total_max_pages": 40,
  "max_main_figures": 3,
  "template": "article",
  "required_headings": ["Introduction", "Benchmark design"]
}
~~~

Keep the six identity and source fields and supply the applicable constraints only. Use the same `main_pages` range as the project’s `ml_article.main_pages` where appropriate. A main-text count requires a host-inserted main page or body-end marker. Abstract counts estimate prose words from the TeX. The template check looks for a named class or package in the preamble. For an anonymous submission include `"anonymous": true`. This screens for direct identifiers and public repository links. Anonymity still requires an independent inspection of the PDF, metadata and assets. The local checker never downloads policy text or assumes a house preference is an official requirement.

## Review records

~~~sh
python -m pwo release paper/main.tex handoff/reviewed --finalize --trust-source \
  --revision-record revision.json --scientific-record science.json \
  --visual-review layout-review.json --venue-rules limits.json
~~~

Supply assessments for this exact source. Use `revision.json` from the revision workflow for preservation. Its seal and full file inventory must match. Each assessment needs `sha256` equal to the raw TeX file’s SHA-256 and `status`. Include `files` mapping source and dependency names to digests when the paper has external assets. A source-only assessment leaves those dependencies unverified. Outstanding `tasks`, failed checks and stale records are flagged. Keep the underlying proof and data assessments available for verification. This step records the supplied findings without claiming replication or establishing who produced them.

The local `--visual-review` accepts the selected pass from a PWO layout review or an object with `page_count`, `page_sha256` (decimal page numbers as keys), `reviewed_pages`, `issues` and `errors`. It compares rendered images from `pdftoppm -png -scale-to 1150`. A complete pass requires matching hashes for every reviewed page, full coverage and no outstanding issues. To freeze approved pages, supply `locked_pages` with their accepted hashes in `page_sha256`. For instance, a first-page lock may use `{"locked_pages":[1],"page_sha256":{"1":"<approved image digest>"}}`. A lock alone leaves independent visual review outstanding. Page hashes change with rendering settings, fonts or software.

To request a new visual inspection instead, use `--visual-live` with `--trust-source`. This explicitly shares each rendered manuscript page with signed-in Codex. The layout reviewer inspects the actual page images in bounded groups and reports concrete repairs. A rendered-page inspection cannot establish data provenance.

Use `--page-locks approved.json` with either inspection route to keep approved pages fixed independently of a fresh review. Copy the accepted page fingerprints from `build.page_sha256` in the earlier trusted handoff and list their page numbers under `locked_pages` in the same format as the example above. Supply locks in one place only. A clean new review cannot override a changed locked page.

Each check is marked **PASS**, **FAIL** or **NOT CHECKED**. The overall result is the least complete or most severe finding, with failures first. The build command returns a nonzero code on a failed check. Missing evidence stays visible as **NOT CHECKED**. For an automated acceptance decision, require `status == "PASS"` in `finalization.json`. Share only the requested deliverables after checking them.

## Figure replacements

The revision workflow accepts independent protections for each supplied asset. A `file` lock preserves the exact bytes. An `appearance` lock compares dimensions and rendered pixels outside explicitly editable regions. Each box is `[left, top, right, bottom]` normalized to the image dimensions with its origin at the top left. An empty region list protects the entire appearance. Covering the whole canvas defeats the lock and is rejected.

Use `vector: true` for charts expected to contain entirely vector artwork. The audit converts the PDF with `pdftocairo` and checks its marks for embedded raster content. Legitimate scientific photographs or mixed-media figures should leave this off. Compare data, uncertainty, labels and captions separately. Visible fidelity cannot verify that corrected values came from the intended dataset. A live paired inspection shares only the approved and candidate renderings plus relevant figure metadata with the Astra reviewer.
