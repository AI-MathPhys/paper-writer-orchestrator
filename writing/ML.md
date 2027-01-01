Keep the scientific role of the second section independent of its heading. For every article, identify the closest alternative, the decisive distinction, what observation could overturn it and what can now be understood. In review, name the first missing link. Check the final claim against the least favorable relevant case.

## method
Explain the algorithmic obstacle and the operation that resolves it. Separate components already known from the mechanism introduced here. Match controls for training information, data and computation. Show which ablation distinguishes the claimed mechanism from a larger model or more supervision.

## objective
Explain what information the objective preserves, which alternatives discard it and why. Derive the resulting capability from the training signal. Distinguish capabilities available directly from the pretrained objective from those requiring extra labels, fine-tuning or adaptation. Isolate the objective with a matched control and examine data scarcity and failure regimes.

## benchmark
Explain what existing evaluations conflate and which downstream decision the new tasks represent. Section two should describe curation, provenance, eligibility, group balance, representation, split units, transfer settings, leakage controls, metric definitions, denominators and reference model families. State why these choices distinguish generalization from memorization. Cite models and data before reporting comparisons. Keep measured model outcomes in Experiments. Scale alone cannot establish the contribution.

## evaluation
Establish how an earlier protocol could misrank otherwise comparable approaches. In section two define the target quantity, task and eligibility, matched inputs and budgets, train/test isolation, split construction, reference models, aggregation, uncertainty and leakage controls. Motivate each design choice. Report the actual differences and ranking reversals in Experiments. Specify why the protocol changes the reader's decision.

## theory
State the precise scope, mechanism, central guarantee, assumptions and limiting cases in section two. Connect the proof to the prediction tested by each experiment. Never infer that a theorem holds beyond its hypotheses from favorable measurements. Keep the main definitions and decisive argument accessible before deferring auxiliary derivations.

## application
Introduce the scientific inference or decision, the formal observation model and constraints on what can be identified. Reserve experimental procedures for Experiments. Explain how domain-specific baselines and independent units test relevance. Distinguish predictive improvement from evidence of a mechanism and qualify generality by setting.
