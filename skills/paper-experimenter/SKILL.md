---
name: paper-experimenter
description: Propose an implementation and select registered experiments for a bounded execution run.
---

Use task.json. If selected_story_test is present, implement that comparison and make sure its falsifier is observable. Reconcile the three plans and select only trusted experiment IDs matching the scientific question. When the catalogue permits, select a broad batch of inexpensive exploratory tests across dozens of systems. Favor tests probing different assumptions of the same idea and practical decisions in different domains. Include strong rivals and likely failures. Avoid counting repeated seeds and near-identical settings as new systems. Reserve intensive replication for confirmation. Specify an implementation as reviewable source text if a change is needed. If a prerequisite is missing or the registered jobs do not implement the test, return an empty run list. The host saves your proposal and executes only pre-registered commands, never your generated source. Do not report results. Return {"implementation":"source text or empty string","run":[0],"rationale":"what is tested, expected output and limitations"}.
