# How a research question survived a challenge

A two-round Codex-only run started from the [public DAG-Cert example](../examples/commuting/inputs/source.md). This example uses archived aggregate results. All constructions and proposed tests below are exploratory.

At depth ten, Growing CD-Joint and Growing Best-Leaf both completed 30 of 30 campaigns. The reported means were 181.2 and 292.43 evaluations. What can we learn from the difference? The decision to certify and the search policy both change. The aggregate figures alone cannot tell us which change mattered.

## First round

The investigator ranked three questions and chose where to spend the next round of work.

| Priority | Question | Decision |
|---|---|---|
| 1 | Could deciding the first move save substantial work even when different moves reach disjoint sets of outcomes? | Make this the working question. It isolates whether sharing outcomes is necessary. |
| 2 | If every pair of plausible winners shares a first move, does that suffice to certify a move? | Give this to the rival branch. It tests what overlap means for a decision. |
| 3 | Could the slower policy complete more campaigns by a deadline? | Keep this for a future analysis of completion times. The means leave the distribution unresolved. |

The first question suggests a simple thought experiment. Suppose a hidden winner has a ten-bit address. A query reveals one chosen bit. Its first bit determines which of two moves can reach it. One query determines the move, while identifying the winner requires all ten. The example isolates what information the decision needs. Real evaluations need not reveal individual bits.

## The rival's counterexample

Imagine three equally plausible winners. The table lists the moves that can reach each winner.

| Construction | Winner 1 | Winner 2 | Winner 3 | Best coverage |
|---|---|---|---|---|
| Triangle | A, B | B, C | A, C | Two of three |
| Star | A, B | A, C | A, D | Three of three |

Every pair of winners shares exactly one move in both constructions. A decision requiring 95% confidence succeeds only in the star. Total probability covered by a single move matters. Counting pairwise intersections loses that information.

The investigator kept the working question. The counterexample changes how we would measure overlap, but says little about the number of evaluations a search policy needs. To bring it back as the main explanation, compare stopping costs under matched sampling histories.

## Second round

| Priority | Question | Decision |
|---|---|---|
| 1 | What happens if we move only the runner-up across a first-move boundary? | Assign this challenger next. Hold rewards fixed and change which first move reaches the runner-up. |
| 2 | Could Best-Leaf discover a good first move sooner while taking longer to certify its own target? | Check both methods against the same stopping criterion when traces are available. |
| 3 | Could two equally informative observations differ radically in their value for a decision? | Keep the example as a possible extension. A parity rule already illustrates the issue in the bit model. |

The first comparison has a specific prediction. If the two strongest outcomes are nearly tied but reachable by the same move, their order may be irrelevant. If different moves reach them, the tie may determine the decision. The mechanism remains unverified.

One practical proposal was to replay archived model evaluations and compare choosing a model family with identifying the best individual configuration. A size-matched shuffle of family labels would test whether the grouping itself adds useful information. This proposal still requires checking the archive and running the replay.

## Inspect a run

Use the [exploration commands](exploration-and-lean.md#run-and-resume). Open `exploration/questions.md` to see the working question, independent calculations for each candidate, reasons for deferral and the next rival assignment. The live ideas vary between runs. The offline example uses scripted responses to exercise an evidence-based change of question.
