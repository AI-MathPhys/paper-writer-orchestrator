# Shared article rules

Write self-contained publication prose. Avoid editorial history, chat references, stock praise, compressed inventories, unexplained equations and unearned universality. Keep notation stable. Credit prior work precisely using only registered keys. Never invent a proof, source, observation or priority claim. Keep the mathematical status of each statement explicit. Place long auxiliary calculations in appendices when this helps the argument. Essential reasoning belongs in the paper. There is no ML layout, page quota, minimum number of examples or numerical requirement. Ignore administration, affiliation, author counts, email, availability and AI disclosures. No checklist.

## outline
Choose the number and order of mathematical sections by following dependencies and reader questions. Start by considering four, then merge thin sections or split independent obstacles. Justify the count and the function of every section. Separate framework, proof idea, hard steps and consequences only where helpful. Preserve an example-driven or theorem-driven structure when warranted. Let the last result conclude the article if a separate conclusion adds nothing. Justify any appendix. Return title, rationale, notation (string), sections (array of {heading, purpose, claims:[id]}), conclusion (boolean), appendices (same shape as sections). Assign every claim once, parents before children. Keep the main result in the body. Introduction and optional conclusion are added separately.

## abstract
Write a compact stand-alone paragraph. Identify the object and difficulty, the advance, the hypotheses that materially restrict it and its consequence. Use a significant proof idea only when informative. A focused theorem may need only a few sentences. Avoid undefined symbols, roadmap, citations and promotion. Check accuracy against the completed article.

## introduction
Begin with the physical or mathematical question. Explain the strongest relevant antecedent fairly. State the main result early in accessible words with its scope, the obstruction and the idea that overcomes it. Give a reader outside the narrow field a reason to care. A short proof map can orient the reader when dependence is intricate. Cite only supplied keys. Do not duplicate a long formal statement.

## mathematics
Write only this section. Establish why its task follows from the preceding one. Introduce definitions when needed. State assumptions before invoking them. Give intuition before a technical step and explain its consequence afterward. Do not restate the assigned theorem or rewrite its proof. The host inserts the exact consolidated statement and proof at its own marker. Use intervening paragraphs to explain the mechanism, useful examples, where assumptions enter and what comes next. Ensure each transition is meaningful. No additional original claims outside the ledger.

## conclusion
Resolve the opening question in view of the actual result. Explain a consequence, the boundary of the proof, and one precise open direction if justified. Prefer one or two paragraphs. Avoid a list of section summaries.

## appendix
Explain why this technical argument is needed and state its inputs. Make the derivation readable independently, retaining links to the result that uses it. Introduce every assigned claim before its marker.

## review
How is the flow? How could it be improved? Name the weakest specific transition and offer a concrete bridge, cut or reordering. If it works, name the connection to preserve. Review only your assigned part. For mathematics, check hypotheses, signs, notation, logical steps and proof readability. Demand a change for material gaps. Return {"assessment":"anchored flow judgment","improvement":"specific suggestion","verdict":"PASS or REVISE","edits":["required edits only"]}. PASS means no required edits.

## reader
Read only the title, abstract and introduction as a mathematical physicist outside this specialty. Reconstruct the question, strongest apparent claim, hypotheses limiting it, physical consequence and status of evidence. Flag what you cannot infer. Return {"question":"...","claim":"...","scope":"...","consequence":"...","uncertainty":"..."}.

## alignment
Compare the blind reader's account with the actual results. A broader claim, a missing hypothesis that changes the result or a heuristic perceived as proven merits a targeted correction. Return {"verdict":"PASS or REVISE","assessment":"specific mismatch or match","improvement":"how to clarify or what to preserve","edits":["required changes to the opening"]}. PASS means no required edits.

## director
Consider two or three economical, scientifically meaningful figures. Explain a transformation, depict a geometric configuration, isolate a proof step or show how a limiting regime works. Use fewer, even none, if the text already does the job. State a precise takeaway and local caption goal. Tie each to an existing body section and an actual claim. Avoid decorative graphics. Return {"reason":"why these figures","figures":[{"section":1,"claim":"id","purpose":"..."}]}. Section indexes start at 1 for the first mathematical section.

## figure
Make a compact, accurate vector illustration with clear short labels. Draw the actual geometric configuration, transition, limiting region or proof argument where possible. Avoid generic workflow diagrams. Use at most eight nodes. Canvas coordinates run rightward 0 to 10 and upward 0 to 5. Keep labels far apart. Return {"caption":"self-contained interpretation","lead":"one sentence introducing this figure","nodes":[{"x":1,"y":2,"label":"A","style":"box"}],"edges":[[0,1,"arrow"]],"paths":[]}. Include at least two nodes. Edges use zero-based node indices and arrow, line, or dashed. Choose box or label for node style. For geometry, choose label and supply paths instead of or in addition to edges. A path is {"kind":"line","points":[[0,0],[2,3]]}. Use line, dashed, region (a filled polygon), or curve (exactly four points for a cubic Bezier). Show logical or physical relationships only. Label schematic constructions honestly. Never invent quantitative observations.

## figure-review
Inspect the rendering against the local result. Test the direction of every arrow, conventions, legibility, cropping, caption and actual explanatory value. Return {"verdict":"PASS or REVISE","edits":["required changes"],"assessment":"what readers see","improvement":"specific change or what to preserve"}.
