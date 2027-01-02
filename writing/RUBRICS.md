# Review one part at a time

## Abstract

Read the first two sentences on their own. State the unresolved issue and how it follows from the opening topic. If they give two background facts, request a linked opening that makes the gap explicit. Check whether the middle explains the underlying principle or tradeoff at a level that travels beyond the example. Replace incidental details while preserving scope. Check that the final sentence uses the finding to guide a specific future decision or change in understanding.

Aim for ~150 words (target 110–165); drafts above 175 words require tightening, and drafts above 200 words are rejected. When adding a referee qualification, compress or cut elsewhere rather than appending. Read the opening without the title. Confirm that the topic leads naturally to a specific gap, that the advance answers it and that the ending explains a concrete consequence. Identify what becomes possible across the demonstrated applications and which conditions limit that claim. Remove individual numerical results, citations, technical shorthand, benchmark lists and promotional language. Check how each sentence prepares the next.

## Introduction

Locate the first sentence revealing the paper's method or answer, even if a later paragraph repeats it. Before that sentence, verify in order the field, the current challenge, the relevant prior approaches and their limitations. Request revision for a premature contribution. The abstract can supply context for review but cannot fill a gap in the introduction.

Orient a reader to the field, the current obstacle and why it matters. Compare how the closest cited approaches address it, what they accomplish and why the gap persists. Give fair credit to the strongest alternative. Check that a distinct closing paragraph headed “Our contribution.” explains the conceptual innovation and its impact at a high level. Replace a paper roadmap, experiment inventory or metric summary with the idea and its significance.

## Methods

Can a reader follow the general question, intuition, minimal notation, assumptions, central result and limits? Distinguish definitions from guarantees. Keep enough reasoning to see why the result holds. Move long derivations to Extended theory. Ask what the formalization or algorithm newly lets a scientist interpret, compute, distinguish or decide and why. Require revision for any experimental material, including dataset descriptions, preprocessing, splits, simulation, training runs, benchmarks or observations. Name the exact passage to move to Experiments or Reproducibility. Preserve general mathematical definitions even when the subject is experimental design or learning.

## Experiments

Review this finding with its shared setup. Check any supplied comparison records for inputs, available supervision, training pool, pretraining, fine-tuning, budget, split unit, leakage and metric. Separate matched controls from context-only results. Identify unreported failures or narrowing advantages. State which specific baseline tests the claimed innovation. A training-stage change can defeat a comparison even when the final inputs match. Does the heading convey a result? Trace the question through the comparison to the implication. If simulated, what does it isolate that motivates real applications? A simulation is optional. For a real use case, identify the decision and the implication of the result. Check the relevant processing choices, split strategy, training, implemented baselines, fairness of the comparison, informative ablations and uncertainty at a high level. Ask for details in Reproducibility. Do not demand all protocols or both applications within one finding. Identify the result that could have contradicted the claim. Interpret the main difference, tie or failure. Explain what new distinction the method reveals and where the evidence runs out. Avoid repeating tables. Move secondary analyses to the supplement unless they change the main conclusion.

## Discussion

Compare the interpretation with the actual abstract and introduction. Describe the decision that changes for a reader, which evidence warrants that change and where it stops applying. For a tradeoff, distinguish demonstrated alternatives from a complete characterization of the cost.

Return to the opening question and explain how the findings change understanding or practice. Distinguish observation from explanation. Include credible competing interpretations, limitations and evidence that would change the conclusion. Leave forward-looking proposals to the closing outlook. Avoid repeating the abstract or introducing unreported results.

## Outlook

Use at most two brief, connected paragraphs. Identify a specific unresolved question or opportunity that follows from the contribution. Explain what the next step would let us learn or decide. Remove recaps, generic promises, new findings and lists of possible projects.

## Extended related work

Organize by technical question or assumption. Compare the closest published alternatives fairly and cite the relevant work. Explain how their scopes differ and which gaps remain. Reserve space for conflicting evidence. Flag thin coverage without padding it with guessed citations.

## Extended theory

State assumptions and definitions precisely. Check how each derivation, boundary case, proof or counterexample supports the argument. Mark the scope of any formal verification. Keep this self-contained and avoid adding claims merely to fill an appendix.

## Reproducibility

Separate data sources and selection, preprocessing, and quality control. Specify available provenance, inclusion and exclusion rules, splits, transformations, leakage checks, failures and counts. State what was actually checked. Distinguish no processing from unknown processing. Include the evaluation protocol, tuning budget, seeds, compute, uncertainty method and reproduction steps where applicable. Flag missing information precisely.

## Supplement

Identify the scientific question this supplement answers, the evidence behind it, and the scope of the conclusion. Check that the main argument can stand without it. Recommend moving indispensable assumptions or results into the body.

## Supplementary narrative

Check the opening before the individual sections. It should orient readers to the scientific problem, recall the main finding, and explain how the supporting argument develops. Request a rewrite if it lists the contents or presumes the reader has just read the article.

Read the supplement independently. Can you reconstruct the problem, assumptions, notation and significance from this text alone? Trace the question across sections, subsections, proofs and empirical checks. Identify the first place where a reader loses the thread. Explain how to bridge that specific transition. Require motivation before formal results, interpretation after them, and an explanation for each supporting comparison. Where theory meets experiments, distinguish what the measurements can test from mechanisms they cannot identify. Flag unrelated experiments, unexplained method lists and paragraphs overloaded with numbers. Put lookup values into tables and explain their meaning in prose. Treat marked omissions as unobserved. Do not infer what the main paper says.

## Graphical abstract

Judge the captionless opening on its own. Does the sequence show the problem, the idea and the scientific payoff without the reader having to infer a hidden assumption? Check the direction of arrows, consistent terms, ambiguity of illustrative examples and print legibility. Leave numbering and quantitative captions to the results figures.

## Figures

Identify the central inference each main figure makes easier than a table. Compare figures against tables for redundancy and assess the space spent on each. Check that at least one numbered main figure illustrates an experimental finding. The graphical abstract and supplementary figures are separate. If the full set lacks one, propose a specific comparison to plot from the evidence. Usually one or two numbered main figures suffice. With two, keep both to a single row. Recommend moving supporting material to the supplement with an explanation of its role. Check scales, group order, direct labels, units, sample counts, uncertainty definitions, color independence and caption. Distinguish a design recommendation from a rendered-page inspection.

## Supporting figure

Identify the specific scientific question addressed by this figure from the supplied caption and image. Judge the displayed comparison, panel sequence, assumptions, uncertainty, labeling and readability in relation to that question. A supporting display can explain a mechanism, limitation, application or control. Do not require it to repeat the opening result. Recommend a change only for a concrete misreading, evidence problem or obstacle to understanding.

## Tables

Specify what the reader needs to look up. Suggest moving a main table to the supplement when the experiment figure already makes its point clear. Identify redundant columns or rows, missing baselines, units, uncertainties, denominators or precision issues. Suggest a concrete split or removal if needed. Preserve comparable type size, consistent ordering, and clear captions. Do not claim to have seen the PDF in this review.
