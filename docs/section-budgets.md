# How much space should a section get?

Use these targets during drafting and editing. A useful review names the missing argument, repeated observation or poorly placed comparison. A count alone never warrants a new experiment, a rejection or a rewrite. Give a short complete argument room to end. Preserve the font sizes and avoid manual page breaks.

## ICLR, ICML and NeurIPS

Start with a nine-page layout in the project's NeurIPS template. The existing project-wide 9–10 page check still applies, including displays and excluding references and the supplement. Confirm the particular conference and year before submission. The positions below are landmarks. Sections can share pages.

| Passage | Working allocation | What earns the space |
| --- | --- | --- |
| Abstract | 130–170 words, aim for 150 | A connected account of the advance and its reach. |
| Graphical abstract | On page 1, directly below the abstract | One small captionless visual explaining the idea. |
| Introduction | Finish around page 2, 550–800 words | The problem, previous attempts, remaining obstacle and high-level contribution. |
| Methods | Pages 3–5, 1,050–1,550 words | The general formulation, essential math and capabilities. Allow more room for displays and less prose when appropriate. |
| Experiments | Pages 6–8, 950–1,450 words in total | Common setup, one subsection per finding, real applications, comparisons and one or two compact figures. Count all tables and captions in the page plan. |
| Discussion | About 80–160 words before Outlook | Interpret the evidence and state the main boundary of the result. |
| Outlook | About one third of page 9, 100–160 words | One or two paragraphs about what becomes possible and the next test. |

After reserving the outlook, share the other two thirds of page 9 between the interpretation and whichever section needs space. A theorem-heavy paper can push the first experiment later. A comparison-heavy paper can start Experiments earlier. Page 10 is available for a substantive argument. Prefer a supplementary table over a redundant display. The supplement gets its own connected explanation, including extended related work, extended theory and reproducibility. It has no page quota.

## Nature Portfolio

Use the **selected journal** and the article type to plan prose. Scientific fit is determined before this calculation. Keep the same target when a paper needs editing. In four author-supplied examples, Results carried roughly 65–79% of the Introduction, Results and Discussion prose by an approximate PDF count. The allocations preserve that emphasis while scaling the length to the selected journal.

| Section | Starting share | Working range at 3,500 body words |
| --- | ---: | ---: |
| Introduction | 12% | 350–525 |
| Results | 72% | 2,275–2,730 |
| Discussion, including outlook | 16% | 420–770 |
| Methods after Discussion | Separate | 1,500–3,500 as a starting estimate, longer where needed |

Use the shares together. For example, a 3,500-word article could allocate 420, 2,520 and 560 words. With four findings, Results could spend 430 on the observation, 820 on the mechanism, 760 on the discriminating comparison and 510 on the boundary case. This is a shared pool for three to five subsections. Avoid four equally long descriptions of figures. The Discussion needs room for a limitation, what inference survives it, a discriminating test and a forward-looking ending.

The report counts **Introduction + Results + Discussion**. Methods, figure legends, references, declarations and supplementary information are separate. Methods may exceed Results. Cover sources, preprocessing, implementation and uncertainty there. Retain the evidence and scientific reasoning needed to understand each finding in Results.

| Article route | Planning reference | Abstract or summary |
| --- | ---: | ---: |
| [Nature](https://www.nature.com/nature/for-authors/initial-submission) | About 2,500 words with four modest displays or 4,300 with five or six | Reserve 200 within the print estimate, leaving about 2,300 or 4,100 for the body |
| [Nature Computational Science](https://www.nature.com/natcomputsci/content), [Machine Intelligence](https://www.nature.com/natmachintell/content), [Electronics](https://www.nature.com/natelectron/content), [Sustainability](https://www.nature.com/natsustain/content) | 3,500 | 130–150 |
| [Physics](https://www.nature.com/nphys/content), [Photonics](https://www.nature.com/nphoton/content), [Astronomy](https://www.nature.com/natastron/content), [Geoscience](https://www.nature.com/ngeo/content) | 3,000 | 150–200 |
| [Materials](https://www.nature.com/nmat/content), [Nanotechnology](https://www.nature.com/nnano/content), [Chemistry](https://www.nature.com/nchem/content), [Energy](https://www.nature.com/nenergy/content), [Climate Change](https://www.nature.com/nclimate/content), [Methods](https://www.nature.com/nmeth/content), [Biotechnology](https://www.nature.com/nbt/content) | 3,000 | 130–150 |
| [Nature Neuroscience](https://www.nature.com/neuro/content) | 4,500 | 130–150 |
| [Nature Communications](https://www.nature.com/documents/ncomms-submission-guide.pdf) | 5,000 | 130–150 |
| [npj Quantum Information](https://www.nature.com/npjqi/content-types), [Biomedical Engineering](https://www.nature.com/articles/s41551-025-01551-0) | Internal target of 4,500 | 130–150 |

The article references are planning assumptions. For Nature the figure count is a proxy for print space. Dense plates may leave substantially less room. Do not add figures to obtain a larger allowance. The print plan defaults to the longer estimate until a display count is available. The host reports any overrun and distinguishes drafts more than **5% over**. This is an internal editing tolerance. Check current journal instructions and the actual figure footprints before submission. The npj route has no strict overall length limit. Keep nonessential variants in a self-contained supplement.

## CMP and ATMP

Plan by dependency and mathematical difficulty. Start around **18–32 main pages** in the project's 11-point article template. Count from page one through the last main argument and interpretation, including proofs, equations and figures. A compact proof may finish earlier. Allow 33–40 pages when shortening the proof chain would obscure a crucial estimate or construction. Above 40, first ask whether a secondary question can stand alone. Keep the central proof intact even if that means going longer.

| Part | Flexible allocation | Reader's question |
| --- | --- | --- |
| Abstract | 110–165 words (tighten >175, max 200) | What is proved, under which decisive hypothesis, and why does it matter? |
| Introduction | 2–4 pages, roughly 850–1,500 words | Where do existing arguments fail and which idea gets around the obstruction? |
| Framework and statement | 3–5 pages | Which objects, regimes and hypotheses make the theorem precise? |
| Central results and proofs | 8–15 pages combined, more as needed | How does the new argument work, and where does each hypothesis enter? |
| Consequences or examples | 2–4 pages if useful | What changes in a physical regime, limiting case or geometric example? |
| Interpretation and discussion | 1–2 pages, roughly 350–750 words | What has been resolved, what remains conditional, and what is the next question? |

Try three to five mathematical sections, starting with four. For CMP, let a difficult estimate or change of regime determine a section boundary. For ATMP, a worked example can precede the general construction to explain the physics. A short paper may integrate interpretation into its final mathematical section. The ranges overlap and can be redistributed. In particular, a framework that includes a first theorem has already spent some of the proof allocation.

The outline names the central proved claims in `central_claims`. The orchestrator checks their placement and the dependency order. Each statement and proof is typeset together from the claim ledger. The alignment reviewer checks whether the declared list actually captures the thesis. Reserve appendices for auxiliary calculations, further variants and technical extensions. An indispensable lemma belongs beside the proof that needs it.

### Evidence behind these choices

The ranges are house guidance. In addition to the [earlier eight-paper sample](mathphys-sample.md), the following open author versions illustrate the variation. Page numbers refer to these versions.

- CMP. [Information fragility](https://arxiv.org/pdf/2312.17450) reaches references on page 18 after proofs in the main sections. [Energy-limited dynamics](https://arxiv.org/pdf/2405.10259) develops examples and applications before open problems on page 36 and appendices on page 38. [Pure-state entanglement](https://arxiv.org/pdf/2409.17739) devotes much of the body to one sustained argument and starts a background appendix on page 37.
- ATMP. [Polygon equations](https://arxiv.org/pdf/2407.07131) fits a construction, proofs and worked examples into 18 pages. [Chiral lattice states](https://arxiv.org/pdf/2301.08697) introduces a schematic description before the general construction. [The Dirac vacuum area law](https://arxiv.org/pdf/2310.03493) places the main proof in section 9 on page 33 after developing its estimates.

## Review the rendered pages

Live manuscript generation includes this step automatically. No extra CLI flag is needed. It starts after the draft and figures compile and finishes before the final scientific review or candidate freeze.

1. Poppler renders the actual PDF at 1,150 pixels on its long side. The host maps sections to pages from TeX's page markers. Shared pages can have several writers. It sends the scientific pages, including supplementary sections, to a separate GPT-6.3 Astra high visual review in batches of up to five. Standalone bibliography and administrative pages fall outside the section assignments. A page shared with such material can still be visible. Reviewers ignore administrative content.
2. Each finding gives a page, a section or display ID, a visible problem and a proposed change. The host matches figure and table IDs to the page on which TeX actually printed them, including pages containing only floats. A caption belongs to its figure or table. Issues outside the available controls stay with the editor.
3. The host returns the affected pages and request to the section writer. The writer can split and join paragraphs or adjust their length. The host checks the sequence of citations, numerical tokens, math and result markers. Templates, graphics and formal proof records stay under host control. The scientific reviews still matter because preserving tokens alone cannot guarantee that prose has retained its meaning.
4. The [figure director](../skills/paper-display-director/SKILL.md) sees the full display map, flagged pages and grouped findings. One [maker](../skills/paper-display-maker/SKILL.md) per affected display receives its page, plan, current content and allowed controls. Multiple problems with a single figure and its caption go to the same maker. The host validates proposed changes and regenerates the affected assets.
5. The host recompiles and visually reviews the new PDF. An [independent reviewer](../skills/paper-display-reviewer/SKILL.md) also inspects each changed display on its new page. A veto excludes the trial from selection and goes back to the director and maker if a round remains. The director and reviewers use GPT-6.3 Astra high. Makers use GPT-6.3 Astra max.
6. There are at most two rounds of changes, each addressing up to six prose sections plus the flagged displays. An unchanged render, a worse approved result, or a round without an eligible change stops the loop. The best approved version wins, with the earlier draft retained on ties. The comparison prioritizes hard layout violations, distance from the ML page range, unresolved manual issues, remaining visual findings and then compiler warnings. If a trial fails compilation or loses, the host restores the selected text and assets and checks the rendered page hashes.

The workflow handles each track separately.

- **ML** can revise tile titles, row labels and captions with the same measurement bindings. A misplaced opening graphic prompts a spacing check and an abstract edit. It stays captionless. A draft over ten pages or a table wider than the small permitted fitting tolerance gets a repair opportunity before the hard gate. Accepted settings are saved in `paper/display-settings.json` when needed. The ordinary section reviews and evidence checks see the selected draft.
- **Nature Portfolio** can regroup existing panels into two or three rows, shorten titles and legends and adjust float placement. Source data, panel order, scales and uncertainty annotations stay tied to the original records. The host recomputes the main word budget and the article-level balance review uses the selected text. An extra page of Methods alone warrants no cut.
- **CMP and ATMP** can move diagram nodes, adjust float placement and revise captions. Node labels, paths, edges, the claim ledger and proofs remain fixed. The blind opening and alignment readers see the selected version.

The extra live calls send rendered page images to the configured services. Expect one visual review per five assigned pages or fraction thereof on each pass, plus targeted writing and review calls. Codex-only mode keeps the existing provider restriction. Temporary PNGs are discarded. Offline examples rasterize the compiled PDF and record measurements without claiming a model review. Review-only and imported-document assessments preserve the source. They do not start a new autonomous writing and typesetting cycle. Frozen ML candidates are never edited on resume.

Open `layout-review.json` in `snapshot/` for ML or `snapshot/round-N/manuscript/` for the journals. The zero-based `selected` field identifies the chosen pass. Each pass records the PDF and page hashes, section spans, reviewed pages and issues. `displays` maps IDs to printed pages. `display_plans`, `display_changes` and `changed` describe the next trial. Its `display_reviews` record the independent verdicts. Unresolved issues remain editorial feedback. The PDF hash identifies the reviewed candidate, before any separate AI-only post-review disclosure is typeset.

### Register tables for review

ML uses its existing metric-backed tables. The journal tracks accept optional `manuscript_tables` in `project.json`. Supply a source description and the exact text of each cell. The host escapes these strings and places the float after the named section. An example fragment for Nature follows.

```json
{
  "manuscript_tables": [{
    "after": "result-1",
    "source": "Worked example, initial and subsequent states",
    "caption": "States along the illustrated trajectory.",
    "columns": ["State", "Step index"],
    "rows": [["Initial", "0"], ["After one update", "1"]]
  }]
}
```

Use an existing `result-N`, `methods-N` or `supplementary-N` for Nature. For math, choose an existing `introduction`, `math-N`, `conclusion` or `appendix-N`. Supply 2–8 columns and 1–24 rows per table. The journal renderer takes these values as provided and does not independently verify their source. Makers can wrap labels, adjust column padding, suggest placement and edit captions. They cannot replace cells, remove rows or shrink fonts. Imported PDFs and administrative provenance tables are outside this editing loop.

## Inspect a run

Open `section-budget.json` beside the generated main PDF in the frozen snapshot. ML uses `snapshot/paper/`. Journal tracks use `snapshot/round-N/manuscript/paper/`. The file records estimates, measured starting pages where applicable, and advisory observations. Local reviewers see the relevant section. Article-level reviewers can inspect the distribution. Imported documents use the track guidance and available text, without assuming a PDF page position for an excerpt.

Word estimates omit formula markup and citation or figure markers. A bound metric counts as one token. Math reports distinguish authored exposition, statement prose and proof prose. Shared pages, display height and floating figures make page starts more useful than word counts for the ML and mathematical tracks. Short offline examples exercise the workflow and need no artificial expansion.
