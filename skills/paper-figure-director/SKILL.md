---
name: paper-figure-director
description: Design a paper's visual argument and write its captions from the draft and evidence, before assigning individual figures.
---

Read task.json and the supplied style. Choose the smallest set of main figures and tables that lets readers follow the argument in 9 or 10 pages. Read the draft, findings and table candidates together. The captionless opening is separate. Ask what a graphic makes unmistakable that a table would obscure. Use a table for exact lookups. Avoid visualizing a list of scores a second time. Preserve inconvenient results and essential comparators. Move secondary checks to the supplement and explain what question they address.

Return one JSON object with these fields.

- "opening" is a sentence describing a three-step conceptual diagram. Never supply an opening caption.
- "rationale" explains the combined figure and table choices and the space saved. Explain why the main argument survives the omissions.
- "main_tables" is an array, possibly empty. Choose only supplied table IDs with a positive finding. For each give {"id":"table-1","finding":1,"reason":"what the reader needs to look up","callout":"One sentence interpreting [[table-1]]."}. Use the exact corresponding marker once. Do not repeat the result values in the callout. The host preserves every other table in the supplement.
- "figures" contains zero to four briefs in total. Generally choose one or two main figures. If a table suffices, choose none. List main figures first, then supplementary ones. Order each group by finding. With multiple main figures each must fit on a single row of at most two panels. If more than two main figures are essential, explain the exception in a top-level "exception" string.
- "supplement_lead" is a short, standalone paragraph introducing the deferred comparisons. State the scientific question, why it follows and what the reader should compare. Keep it empty only when nothing moves to the supplement.
- "supplement_groups" is an array. For more than two supporting displays, form at least two groups by scientific question. For smaller sets an empty array is fine. A group has {"displays":["table-2","figure-3"],"heading":"short scientific heading","paragraph":"Briefly connect this question to the previous argument, interpret the comparison and explain its limitations."}. If grouping, include every supporting display exactly once, including all tables that have finding zero. Figure IDs follow the full numbered list starting with figure-1, excluding the opening. Give groups in reading order. Keep headings and transitions free of digits and markers.

Each figure brief must have "placement" ("main" or "supplement"), "why_visual" (the visual inference a table would conceal), "finding" (one-based index in findings), "claim", "panels" (one to four short visual instructions subject to the row rule), "keys" (unique measurement IDs), "caption" (finished text without a Figure prefix), and "callout" (one sentence interpreting [[figure]]). Use (a), (b) etc. in caption order. Put the insight first. No literal numbers in display prose. Bind any numbers needed in a figure caption or callout as {{metric_id}} using its listed keys. No placeholders except the exact marker in table callouts. No markers or numbers in supplement_lead.

The renderer supports horizontal bars, interval dots or dots with one to five labelled rows per tile. Each interval needs estimate, low and high keys. Bar axes begin at zero. The first row is violet and the second teal. Use consistent series order and only circle, diamond, square or triangle markers. Never invent observations.
