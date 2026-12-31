# Potential companion papers

Start with one ambitious question. If another result explains the mechanism, changes the central prediction, weakens a necessary assumption or exposes a flaw, it belongs in the discussion of that question. A different proof technique, dataset or application alone says little about whether two papers would be better.

Consider a stopping theorem and a coding result. If the code supplies the example that makes the theorem sharp, separating them would weaken the paper. If the code requires a distinct channel model and answers an independent rate question, preserve the calculation and the reason the models differ. Record what change in assumptions would connect them.

## During exploration

The [companion scout](../skills/paper-companion-scout/SKILL.md) reads parallel investigations before the next synthesis or pilot. It makes one choice per branch.

| Choice | Consequence |
| --- | --- |
| KEEP | The editor sees the work. This is the default for uncertainty, counterevidence and plausible improvements to the main claim. |
| TEST | A second call attempts one consequential connection using existing work. At most one such call runs per ordinary round. It cannot launch a study or add a round. |
| PARK | Archive the independent question with the original work, candidate claim, evidence, attempted connection, obstruction, falsifier and condition for returning. Remove it from current assignments. |

A test that finds a link, exposes a threat or remains open keeps the branch available. Only a demonstrated separation can park it after a test. Repeating a tested question or the same test with different spacing or capitalization is rejected. Recognizing reworded duplicates still requires scientific judgment.

A later scout can restore a lead by naming its saved ID and explaining the new evidence. Investigators see a short reminder of recent parked questions. The scout receives the full list of saved summaries. The original work remains in its round even after restoration.

## Track behavior

- **ML** protects the assigned rival and keeps a main direction. A parked branch cannot request a dataset through that branch or return as an automatic refinement in the next round. Its lens can investigate a fresh idea.
- **CMP and ATMP** protect counterexamples and comparisons with the nearest prior theorem. Assigned challenges, editor tests and focused repairs take priority and bypass the scout. A mature intake pass has no extra connection test.
- **Nature Portfolio** protects the mechanism and rival explanation. Only active proposals enter pilot selection. The venue panel keeps its existing mandate.

The scout cannot stop exploration, lower the journal target, approve a split or commission a manuscript. Existing gates still decide whether the main contribution is ready.

## Strategic ML and DDG

Strategic campaigns use their existing coherence specialist and independent votes. The specialist considers a common principle and records the obstruction and return condition in the scientific rationale for a provisional `SPINOFF`. The existing shortlist controls funding. This path adds no competing panel or extra round.

The existing synthesis and unification procedure retains authority over final placement. Its proof review, diagnostic requirements and unresolved state still apply. After unification, manuscript reviewers may recommend a split only for an item explicitly assigned to `COMPANION` in the resulting plan. For each approved main or supplementary finding, coverage must cite a passage or request revision.

## Finding the work

Open **Potential companion papers** in `research-archive/INDEX.md` after archive sync. Links point to the underlying records in source order. A restored question also retains its earlier parking record.

| Workflow | Original record |
| --- | --- |
| ML | The `companions` entry in `exploration/<campaign>/rounds.json` |
| CMP, ATMP and Nature | `cycles/<cycle>/snapshot/round-<n>/companions.json` for rounds with events |
| Strategic ML | `research/strategy/<assessment>/companions.json` alongside the decision when there are spin-offs |

The strategic record is separate from the existing allocation state, `spinoffs.json` and project `unification.json`. Prior rounds without scout records remain readable. The [retrospective](retrospective.md) receives each recorded lead as a separate item and reconsiders its connection to the paper. Historical suggestions remain provisional even when several agents agree.
