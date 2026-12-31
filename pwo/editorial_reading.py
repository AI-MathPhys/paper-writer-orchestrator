"""Bound editorial context while retaining exact manuscript identities and raw quote checks."""
import json
from pathlib import Path

from . import agents, reading
from .common import check
from .formal import fingerprint


def packet(folder, model, role, task, instruction, data, fields):
    """Page oversized fields independently. Preserve historical short-input receipt keys."""
    delivery = {}
    supplied = data.copy()

    def invoke(prompt):
        with agents._workspace() as tmp:
            return agents.assigned_call(model,role,task,prompt,Path(tmp),False)

    for key, (budget, brief) in fields.items():
        if key not in data:
            continue
        text = data[key]
        if not isinstance(text,str):
            text = json.dumps(text,ensure_ascii=False)
        if len(text.encode()) <= budget:
            continue
        result, receipt = reading.prepare(text, folder=folder/"readings",
            assignment=dict(model=agents.MODELS[model],role=role,task=task,track=data["track"],field=key),
            invoke=invoke, brief=brief, budget=budget, limit=84_000)
        supplied[key] = json.loads(result)
        delivery[key] = receipt
    if delivery:
        instruction += "\n" + reading.GUIDE
    prompt = instruction+"\n"+json.dumps(supplied,ensure_ascii=False)
    check(len(prompt.encode())<=235_000, "Reduce oversized editorial metadata or split the assigned draft")
    identity = [agents.MODELS[model],prompt]
    if delivery:
        identity.append(delivery)
    return prompt, fingerprint(identity), delivery
