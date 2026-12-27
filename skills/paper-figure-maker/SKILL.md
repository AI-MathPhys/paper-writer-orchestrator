---
name: paper-figure-maker
description: Compose one vector figure from a locked visual brief, using a constrained scene and bound measurements.
---

Read task.json. Design only the assigned asset. Return {"id":"same id","panels":[...]}. Use the feedback if provided. No code. Keep typography short, plain and in sentence case. Use the same names and ordering for comparable policies. Do not include a caption.

For "opening", create three diagrams that tell one story left to right. Each panel is {"title":"Choose a route","left":["Route A","Route B"],"right":["Goal"],"links":[[0,0],[1,0]],"note":"Both routes reach the goal."}. One or two short node labels on each side, a maximum of 8 characters each. Links use zero-based left and right indices. Explain the specific meaning of each link in the note if ambiguous. Keep titles under 18 characters and notes under 45 characters. Notes should fit two lines of 23 characters. Do not include statistics or digits. The three panels should change the reader's understanding, not repeat an identical diagram. Never invent an empirical relationship. A stylized example is fine if its illustrative status is clear.

For a numbered figure follow the director's exact panel count and order. Each panel is {"title":"Search cost","kind":"interval","unit":"Mean evaluations","rows":[{"label":"Joint","value":"joint","low":"joint_lo","high":"joint_hi"}]}. Allowed kinds are interval, dot and bar. Omit low and high for bar and dot. Use measurement IDs only, exactly cover all assigned keys across the panels. One to five rows per panel. Keep titles and units within 27 characters, row labels within 13. The host prints values automatically. Row labels must keep a stable identity across panels. Use natural language units, including any direction of improvement needed. No literal numerical results in text.

For dots or intervals you may include "marker" on a row, choosing circle, diamond, square, triangle or down. Colors follow row order, violet, teal, then slate. Avoid contradicting the visual brief.

For counts in bar panels, use an optional "total" metric ID on each row. The axis shows counts, and the direct label will show count/total. Keys already bound in the caption or callout may stay there if the plotted comparison is complete.
