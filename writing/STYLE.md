# AI-MathPhys manuscript style

Write for a scientist who knows the field and has never seen this project. By the end of the introduction the reader should be able to say what was difficult, why existing approaches left a question open, and what they can now understand or do. State that contribution in one sentence before outlining. Use it to decide which results and figures earn space. A negative finding, an equivalence or a newly identified limit can be the contribution.

## Prose

- Make the article self-contained. Define concepts, assumptions and the decision of interest in the text. Give credit through verified citations to the relevant literature. Never refer to chats, earlier drafts, author notes, reviews, files, project instructions, or changes since a previous version. Describe data provenance in scholarly terms. Keep internal filenames and audit trails outside the article.
- Open with a concrete question or observation. Give each paragraph one job. Start from something the reader knows, introduce one idea, then explain why it changes the next question. Let the argument set the rhythm. Cut promotional claims, generic openings, stock transitions, repeated summaries, and lists of disconnected achievements.
- Explain the intuition before an equation. Define symbols on first use and keep them consistent. After a display, translate the result into words. Move derivations, long lists of estimates and secondary analyses to the appendix or a table. In prose, use the few quantities that change the interpretation.
- Explain the insight a comparison permits. Describe what the strongest appropriate baseline can show under comparable conditions, where it falls short, and when it ties or wins. State what uncertainty and alternative explanations remain. Never claim priority, generality or a new mechanism without support. Never invent a missing comparator, domain, procedure, proof, result or citation.

## Shape

Use a roughly 150-word abstract and four numbered main sections in order. Introduction embeds the essential literature. Methods develops the general framework. Experiments tests it, with one subsection per main finding. Discussion interprets the results and gives the outlook. Aim for an ICLR, ICML or NeurIPS spotlight or oral. Write 9 or 10 pages in the NeurIPS template, counting the abstract, figures and tables. Add depth where it changes understanding. Never pad a short paper. Move secondary material to the supplement before compressing typography. Follow with references, Extended related work, Extended theory, Reproducibility and any further supplementary sections.

The abstract should read as a single argument. Explain the obstacle, the change of perspective and what that change allows researchers to see or do. Convey breadth by connecting demonstrated applications through the insight they share. If the evidence covers one setting, keep the claim there. Leave individual numbers, citations, experiment lists and slogans out. Show the significance in concrete terms.

Introduce the field and the urgent question facing it. Explain how earlier approaches tackled it, where they succeeded and what remains beyond their reach. End the introduction with a single paragraph headed “Our contribution.” that explains the innovation and its consequence. Save the experiment sequence for Experiments. Close Discussion with a distinct “Outlook.” of one or two short forward-looking paragraphs focused on the most consequential next question.

Write the supplement as a companion article. Start by giving an independent reader the question and the context needed to follow it. Define notation at first use. Explain why each subsection follows, which obstacle motivates a theorem and how its conclusion advances the argument. Carry that logic into the supporting experiments. Give each comparison a reason to be there and interpret the outcome. Move repeated values into tables. Cut tangents and break dense paragraphs into readable steps.

## Production and review scope

Keep all text, display data, figures, citations and supplementary material in main.tex alongside the NeurIPS style file. Cite numerically in order of first appearance. Put references before the supplement. Omit the checklist. The renderer owns the code availability, data availability and AI use statements. Each is fixed to [XXX - will tell you later]. Reviewers ignore these fields and author counts, affiliations and emails. Review the scientific methods, evidence, reproducibility, argument and writing in depth.

## Visuals

Decide what the reader should learn from the lead figure before drafting. Use at least one numbered figure to illustrate a central finding in Experiments. Give each additional figure a distinct question. Keep a main table only when readers need to look up exact values to follow the argument. Put other tables in the supplement. Place an unnumbered, captionless graphical abstract directly below the written abstract. Give every numbered display a self-contained caption and interpret it in the text. Follow the shared figure guide for panel letters, headings, spacing and color. Use legible vector graphics and direct labels. Use consistent units, visual encodings and table type across the article. Figure lettering should sit just below caption size at final placement. Reduce columns, wrap labels or split tables before text becomes small. Review rendered pages at reading size.
