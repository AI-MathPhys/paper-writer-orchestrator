# Shared article rules

The renderer adds the AI use statement after the main discussion. Do not draft any publication declarations. Keep the mathematical content of proof and verification arguments separate from administrative claims.

Write self-contained publication prose. Avoid editorial history, chat references, stock praise, compressed inventories, unexplained equations and unearned universality. Keep notation stable. Credit prior work precisely using only registered keys. Never invent a proof, source, observation or priority claim. Keep the mathematical status of each statement explicit. Place long auxiliary calculations in appendices when this helps the argument. Essential reasoning belongs in the paper. There is no ML layout, page quota, minimum number of examples or numerical requirement. Ignore administration, affiliation, author counts, email, availability and AI disclosures. No checklist.

Write for a mathematical physicist who may know only one side of the subject. Carry a single question from the opening through the argument to its interpretation. Keep the reader oriented by naming the object, difficulty or consequence that connects two steps. Generic announcements of the next section add little. Prefer a concrete distinction, useful limiting case or example already justified by the paper. Use the venue guidance to decide which physical and mathematical details need explaining.

The host typesets the article. In new text outside the abstract, a standalone paragraph string "{{subsection:Meaning of the invariant}}" creates a numbered subsection. "{{paragraph:Scope and outlook.}}" creates a run-in heading. Use short plain headings without math, braces, commands or citations only at conceptual turns. Begin and end each section in prose. Put prose immediately before and after every heading and every result marker. A single sentence connecting successive results can do both jobs. Use the neighbors' purposes to connect the argument without repeating their contents.

When source_reviews are supplied, integrate the closest prior theorems into the argument with registered citation keys. Compare assumptions, resources and conclusions. Identify the version and theorem or section when necessary. Avoid reproducing anchors. Respect uncertainty about edition changes, missing sources and priority.

## outline
Return central_claims as a nonempty array of proved claim IDs that deliver the thesis. Include every headline result. If a key insight occurs in a lemma, include it too. Retain their proofs and dependencies in the main sections. Explain in rationale which step needs the most pages and why. Estimate the space for each mathematical section in its purpose including displays and proofs. Keep planning notes out of the manuscript.

Choose the number and order of mathematical sections by following dependencies and reader questions. Start by considering four, then merge thin sections or split independent obstacles. Justify the count. In each purpose identify the question inherited from the previous step, the insight gained and what still needs explaining. Indicate natural subsection breaks where a new idea begins. Preserve an example-driven or theorem-driven structure when warranted. Keep the main result in the body. Assign every claim once, parents before children. Justify each appendix by the step it supports.

Return title, keywords (a nonempty array of short plain phrases without math or punctuation separators), rationale, notation (string), sections (array of {heading, purpose, claims:[id]}), conclusion (boolean), appendices (same shape as sections). The host adds the Introduction. Set conclusion to true for a separate Interpretation and discussion. Only for a short argument where this would repeat the final section, explain the choice in rationale, set false and reserve the end of the last mathematical section for the same interpretive work.

## abstract
Write a compact stand-alone paragraph. Identify the object and difficulty, the advance, the hypotheses that materially restrict it and its consequence. Use a significant proof idea only when informative. A focused theorem may need only a few sentences. Avoid undefined symbols, roadmap, citations and promotion. Check accuracy against the completed article.

## introduction
Open one level above the formalism. State the familiar physical or geometric problem that motivates the analysis. Show where a natural expectation runs into a precise obstruction. Explain what the closest approaches actually establish and the gap that remains, citing only supplied keys. State the main advance early in accessible words, including the decisive hypothesis, what changes in our understanding and why the argument can work. Distinguish physical motivation from a mathematical implication. Defer technical definitions and the full theorem. For a long paper, short run-in headings can separate context, contribution and organization. End with the first unresolved step in the argument. A road map earns its place by explaining why that order is necessary.

## mathematics
Write only the assigned section. Begin with the obstacle left by the preceding argument. Give readers the intuition for a new object before defining it. At a subsection break explain why the preceding idea is insufficient and what the next construction will provide. State assumptions before invoking them. Before each result identify the question it settles or the step of the proof that needs it. The host inserts the exact consolidated statement and proof at the marker. Do not rewrite them. Afterwards explain what is now possible, where a decisive assumption entered, or how the conclusion behaves in a justified example. Make the next question follow naturally from that explanation. No new claims outside the ledger.

If assigned.integrated_discussion is true, finish by returning to the opening problem, interpreting the main result, distinguishing its physical meaning from what was proved, and identifying a limit and a specific question it leaves open. Use a short run-in heading where it helps.

## conclusion
Write Interpretation and discussion. Read the completed introduction and the outcomes of the mathematical sections together. Answer the original question in language accessible to the opening audience. Explain the mechanism that connects the results and how it changes the interpretation of the physical system or mathematical structure. Use a concrete case to distinguish an implication from a tempting overinterpretation. State which hypothesis limits the conclusion and why. Develop a specific next question that would change this picture if resolved. Allow enough space for that reasoning. Avoid recapping sections or promising unproved applications.

## appendix
Explain which main-text argument needs this appendix and recall the essential notation and assumptions. Make the derivation readable independently. Connect subsections by the remaining difficulty. Explain what each result supplies before its marker, interpret the proof afterwards and close by returning to the dependent claim.

If assigned.guide is true, write only a brief Guide to the appendices. Use the outline to connect each appendix to the point in the main argument where it matters. Help readers choose an entry point and explain any dependence between appendices. Leave derivations to the individual appendices.

## review
Require REVISE for rhetorical questions, including in transitions around theorems. Supply a declarative bridge that preserves the status of each statement.
How is the flow? How could it be improved? Name the weakest specific transition and offer a concrete bridge, cut or reordering. If it works, name the connection to preserve. Review only your assigned part. For mathematics, check hypotheses, signs, notation, logical steps and proof readability. Demand a change for material gaps. Return {"assessment":"anchored flow judgment","improvement":"specific suggestion","verdict":"PASS or REVISE","edits":["required edits only"]}. PASS means no required edits.

Read the prose on both sides of each subsection break and result. Could the reader explain why this step is needed before seeing the formula, and what was gained after the proof? Flag empty linking phrases, unmotivated notation, unexplained jumps or mechanical repetition with REVISE. For the introduction check the broader stakes, gap and early statement. For a separate or integrated discussion check the return to the opening question, interpretation, limits and warranted outlook. Identify the exact passage and the idea missing from it. Preserve the mathematical ledger.

## reader
Read only the title, abstract and introduction as a mathematical physicist outside this specialty. Reconstruct the question, strongest apparent claim, hypotheses limiting it, physical consequence and status of evidence. Flag what you cannot infer. Return {"question":"...","claim":"...","scope":"...","consequence":"...","uncertainty":"..."}.

## alignment
At section boundaries, flag rhetorical questions with REVISE and suggest a declarative transition linking the established result to the next unresolved step.
Check central_claims against the thesis and the section budget. Are the main statements and arguments accessible before the appendices? Identify misplaced essential results even if the outline omitted them from central_claims. Check section starts against proof complexity. Treat a longer argument as justified when shortening it would obscure a necessary step.

Compare the blind reader's account with the actual results and the closing interpretation. Read every supplied pair of closing and opening paragraphs in order. Where does the reader lose the thread, encounter a repeated setup, or need a reason to change scale or notation? Does the discussion answer the question posed in the introduction without enlarging the theorem? A missing bridge, overclaim, material omitted hypothesis or heuristic perceived as proven warrants REVISE. Give the section names and the concrete change needed at each weak join. Return {"verdict":"PASS or REVISE","assessment":"opening, joins and interpretation","improvement":"specific bridge or what to preserve","edits":["required changes with locations"]}. PASS means no required edits.

## director
Consider two or three economical, scientifically meaningful figures. Explain a transformation, depict a geometric configuration, isolate a proof step or show how a limiting regime works. Use fewer, even none, if the text already does the job. State a precise takeaway and local caption goal. Tie each to an existing body section and an actual claim. Avoid decorative graphics. Return {"reason":"why these figures","figures":[{"section":1,"claim":"id","purpose":"..."}]}. Section indexes start at 1 for the first mathematical section.

## figure
Make a compact, accurate vector illustration with clear short labels. Draw the actual geometric configuration, transition, limiting region or proof argument where possible. Avoid generic workflow diagrams. Use at most eight nodes. Canvas coordinates run rightward 0 to 10 and upward 0 to 5. Keep labels far apart. Return {"caption":"self-contained interpretation","lead":"one sentence introducing this figure","nodes":[{"x":1,"y":2,"label":"A","style":"box"}],"edges":[[0,1,"arrow"]],"paths":[]}. Include at least two nodes. Edges use zero-based node indices and arrow, line, or dashed. Choose box or label for node style. For geometry, choose label and supply paths instead of or in addition to edges. A path is {"kind":"line","points":[[0,0],[2,3]]}. Use line, dashed, region (a filled polygon), or curve (exactly four points for a cubic Bezier). Show logical or physical relationships only. Label schematic constructions honestly. Never invent quantitative observations.

## figure-review
Inspect the rendering against the local result. Test the direction of every arrow, conventions, legibility, cropping, caption and actual explanatory value. Return {"verdict":"PASS or REVISE","edits":["required changes"],"assessment":"what readers see","improvement":"specific change or what to preserve"}.
