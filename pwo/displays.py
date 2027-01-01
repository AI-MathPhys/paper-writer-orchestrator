"""Shipout IDs, constrained display edits and independent checks on the recompiled pages."""
from copy import deepcopy
from pathlib import Path
import re
import tempfile
import textwrap

from . import layout
from .common import Stop, check, digest, nonempty, strings

ROUTES = {"display-director": "astra", "display-maker": "astra-max", "display-reviewer": "astra"}
PLACES = {"auto": "!htbp", "top": "!t", "bottom": "!b", "page": "!p"}
GAPS = {"normal": 6, "compact": 3, "relaxed": 8}


def marker(key):
    check(re.fullmatch(r"opening|figure(?:-\d+)?|table-\d+", key), "Invalid display ID")
    return r"\write16{PWO-DISPLAY:" + key + r":\thepage}"


def pages(log):
    matches = re.findall(r"^PWO-DISPLAY:([a-z0-9-]+):(\d+)", log, re.M)
    result = {k:int(n) for k,n in matches}
    check(len(matches) == len(result), "Repeated display ID")
    return result


def oversized(log):
    return re.findall(r"^PWO-WIDE:([a-z0-9-]+)", log, re.M)


def begin(key, item, default="!htbp"):
    kind = "table" if key.startswith("table-") else "figure"
    place = PLACES[item["float"]] if "float" in item else default
    return r"\begin{" + kind + "}[" + place + r"]\centering" + marker(key)


def spacing(item):
    if "spacing" not in item:
        return ""
    return r"\setlength{\tabcolsep}{" + str(GAPS[item["spacing"]]) + "pt}"


def cell(text, item, escape):
    width = item.get("wrap", 0)
    if not width:
        return escape(text)
    lines = textwrap.wrap(text, width, break_long_words=False, break_on_hyphens=False)
    return (r"\shortstack[l]{\rule{0pt}{2.4ex}" + r"\\".join(escape(line) for line in lines) + "}"
            if len(lines) > 1 else escape(text))


def register(config, anchors):
    """Journal tables are supplied by the project. No agent writes any cells."""
    supplied = config.get("manuscript_tables", [])
    check(isinstance(supplied, list), "Expected an array of manuscript_tables")
    tables = []
    for t in supplied:
        check(isinstance(t, dict) and nonempty(t.get("after")) and t["after"] in anchors and
              all(nonempty(t.get(k)) for k in ("source", "caption")) and
              strings(t.get("columns")) and 2 <= len(t["columns"]) <= 8 and
              isinstance(t.get("rows"), list) and 1 <= len(t["rows"]) <= 24 and
              all(strings(row) and len(row) == len(t["columns"]) for row in t["rows"]),
              "Use a valid section anchor, source, caption, 2–8 columns and 1–24 aligned text rows")
        tables.append({k:t[k] for k in ("after","source","caption","columns","rows")})
    return tables


def tables_after(article, key, escape):
    parts = []
    for i, t in enumerate(article.get("tables", []), 1):
        if t["after"] != key:
            continue
        name = f"table-{i}"
        parts.extend([begin(name, t), r"\caption{" + escape(t["caption"]) + r"}\label{" + name + "}",
                      r"\small" + spacing(t), r"\setbox0=\hbox{\begin{tabular}{l" +
                      "r"*(len(t["columns"])-1) + r"}\hline"])
        for j,row in enumerate([t["columns"], *t["rows"]]):
            parts.append(" & ".join(cell(s,t,escape) for s in row) + r"\\" + (r"\hline" if not j else ""))
        parts.extend([r"\hline\end{tabular}}", r"\ifdim\wd0>\linewidth\typeout{PWO-WIDE:" + name +
                      r"}\fi\leavevmode\box0", r"\end{table}"])
    return "\n".join(parts)


def journal_items(state):
    article = state[0]
    return {f"{kind}-{i}":obj for kind in ("figure", "table")
            for i,obj in enumerate(article.get(kind+"s", []), 1)}


def catalog(positions, items):
    check(positions.keys() == items.keys(), "Missing or unexpected display page markers")
    result = {}
    for key,item in items.items():
        scene = item.get("scene", {})
        caption = item.get("caption") or item.get("job", {}).get("caption") or scene.get("caption") or scene.get("title")
        result[key] = dict(page=positions[key], kind="table" if key.startswith("table-") else "figure",
                           title=(caption or "Graphical abstract")[:220])
    return result


def bindings(key, item, actions):
    """Expose a flat allowlist. Coordinates refer only to TikZ nodes, never sampled data."""
    fields = {}
    def bind(name, node, field, options=None, default=None):
        fields[name] = (node, field, dict(value=node.get(field,default), allowed=options or "text"))
    if key != "opening" and actions != {"caption"}:
        bind("float",item,"float",list(PLACES),"auto")
    if key.startswith("table-") or key == "figure":
        if actions != {"caption"}:
            bind("spacing", item, "spacing", list(GAPS), "normal")
            bind("wrap", item, "wrap", [0,12,18,24], 0)
        bind("caption",item,"caption")
        return fields
    scene, job = item["scene"], item["job"]
    if "nodes" in scene:
        bind("caption",scene,"caption")
        if actions != {"caption"}:
            for i, node in enumerate(scene["nodes"], 1):
                for axis,limit in (("x",10),("y",5)):
                    bind(f"node.{i}.{axis}",node,axis,f"number from 0 to {limit}")
    elif scene.get("kind") == "plot":
        bind("caption", scene, "caption")
        if actions != {"caption"}:
            for i, p in enumerate(scene["panels"], 1):
                bind(f"panel.{i}.title", p, "title")
    elif "rows" in job:
        bind("caption",scene,"title")
        for k,p in scene["panels"].items():
            bind(k+".legend",p,"legend")
            if actions != {"caption"}:
                bind(k+".title",p,"title")
        if actions != {"caption"}:
            bind("row_sizes",item,"row_sizes","1 to 3 rows of 1 to 3 panels each, same total",
                 [len(r) for r in job["rows"]])
    else:
        if key != "opening":
            bind("caption",job,"caption")
        else:
            bind("height",scene,"height",["normal","compact"],"normal")
        if actions != {"caption"}:
            for i,p in enumerate(scene["panels"],1):
                bind(f"panel.{i}.title",p,"title")
                if key == "opening":
                    bind(f"panel.{i}.note",p,"note")
                else:
                    for j,row in enumerate(p["rows"],1):
                        bind(f"panel.{i}.label.{j}",row,"label")
    return fields


def edit(key, item, actions, changes):
    fields = bindings(key,item,actions)
    check(isinstance(changes,dict) and changes.keys() <= fields.keys(), "Change only listed fields")
    for name,value in changes.items():
        node, field, spec = fields[name]
        old, options = spec["value"], spec["allowed"]
        if isinstance(options,list):
            check(type(value) is type(old) and value in options, "Invalid choice for "+name)
        elif name == "row_sizes":
            keys = [k for row in item["job"]["rows"] for k in row]
            check(isinstance(value,list) and len(value) in (1,2,3)
                  and all(type(n) is int and 1<=n<=3 for n in value) and sum(value)==len(keys),
                  "Preserve panel count and order")
            item["job"]["rows"] = [keys[sum(value[:i]):sum(value[:i+1])] for i in range(len(value))]
            continue
        elif options == "text":
            check(nonempty(value) and len(value) <= max(len(old), 1600) and not re.search(r"[\x00-\x1f]",value),
                  "Supply a short single line of prose")
            layout.preserve([old],[value])
            for pattern in (r"\([a-z]\)",r"\\[a-zA-Z]+",r"[\[\]{}$]"):
                check(re.findall(pattern,old)==re.findall(pattern,value),"Preserve panel labels and markup")
        else:
            check(type(value) in (float,int) and 0<=value<=(10 if field=="x" else 5), "Invalid coordinate")
        if old != value:
            node[field] = value


class Assets:
    """Stage changes away from the selected paper and retain exact originals for rollback."""
    def __init__(self):
        self.versions = {}

    def stage(self, folder, names, draw):
        def capture(root):
            self.versions[folder,names[0],digest(root/names[0])] = {n:(root/n).read_bytes() for n in names}
        capture(folder)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            draw(dest)
            capture(dest)
            return digest(dest/names[0])

    def sync(self, folder, filename, sha):
        for name,content in self.versions.get((folder,filename,sha), {}).items():
            (folder/name).write_bytes(content)


class Repair:
    def __init__(self, ask, items, prepare, evidence):
        self.ask, self.items, self.prepare, self.evidence = ask, items, prepare, evidence

    def request(self, role, task, images, validate, record):
        for attempt in range(2):
            answer = self.ask(role,task,ROUTES[role],images)
            try:
                check(isinstance(answer,dict), "Expected an object")
                return validate(answer)
            except (Stop, KeyError, ValueError, TypeError) as error:
                record.setdefault("display_corrections",[]).append(
                    dict(role=role,display=task.get("display"),reason=str(error)[:400]))
                if attempt:
                    raise layout.UnsafeEdit(str(error)) from error
                task = dict(task, correction=str(error)[:400])

    def packet(self, key, item, issues):
        actions = {i["action"] for i in issues}
        data = {k:item[k] for k in ("job","scene","caption","columns","rows","source","keys") if k in item}
        return dict(display=key, issues=issues, current=data, evidence=self.evidence(key,item),
                    editable={k:v[2] for k,v in bindings(key,item,actions).items()})

    def revise(self, state, jobs, record, images, attempt):
        items = self.items(state)
        pages = sorted({i["page"] for group in jobs.values() for i in group})
        brief = dict(track=record.get("track"),pass_number=attempt,displays=record["displays"],issues=jobs,pages=pages,
                     controls={k:list(bindings(k,items[k],{i["action"] for i in group})) for k,group in jobs.items()})
        def plans(reply):
            result = reply["plans"]
            check(isinstance(result,dict) and result.keys()==jobs.keys() and
                  all(nonempty(s) and len(s)<=750 for s in result.values()), "Give one concise plan per flagged ID")
            return result
        try:
            director = self.request("display-director",brief,tuple(images[n] for n in pages),plans,record)
        except layout.UnsafeEdit as error:
            record["rejected"]["display-director"] = str(error)
            return {}
        record["display_plans"] = director
        edits = {}
        for key,issues in jobs.items():
            item = items[key]
            page = record["displays"][key]["page"]
            task = dict(self.packet(key,item,issues),track=record.get("track"),plan=director[key],
                        page=page,pass_number=attempt)
            def propose(reply):
                check(reply.get("display")==key,"Wrong display")
                candidate = deepcopy(item)
                edit(key,candidate,{i["action"] for i in issues},reply["changes"])
                if candidate != item:
                    self.prepare(key,candidate,item)
                return candidate,reply["changes"]
            try:
                candidate,changes = self.request("display-maker",task,(images[page],),propose,record)
            except layout.UnsafeEdit as error:
                record["rejected"][key] = str(error)
                continue
            if candidate != item:
                item.update(candidate)
                edits[key] = dict(issues=issues,changes=changes,plan=director[key],before=task["editable"])
                record.setdefault("display_changes",{})[key] = changes
        return edits

    def review(self, state, modified, record, images):
        approved = True
        items = self.items(state)
        reviews = record["display_reviews"] = {}
        for key,change in modified.items():
            item = items[key]
            page = record["displays"][key]["page"]
            task = dict(self.packet(key,item,change["issues"]),track=record.get("track"),change=change,page=page)
            def validate(reply):
                check(reply.get("display")==key and reply.get("page")==page and type(reply["page"]) is int
                      and reply.get("verdict") in ("PASS","REVISE")
                      and all(nonempty(reply.get(k)) and len(reply[k])<=750 for k in ("assessment","instruction")),
                      "Check the target, current page, verdict, assessment and instruction")
                return {k:reply[k] for k in ("display","page","verdict","assessment","instruction")}
            try:
                review = self.request("display-reviewer",task,(images[page],),validate,record)
            except layout.UnsafeEdit as error:
                review = dict(display=key,page=page,verdict="REVISE",assessment=str(error),
                              instruction="Recheck this display. An independent review is missing.")
            reviews[key] = review
            item["layout_review"] = review
            if review["verdict"] != "PASS":
                approved = False
                record["issues"].append(dict(display=key,page=page,action=record["displays"][key]["kind"],
                    reason=review["assessment"],instruction=review["instruction"]))
        return approved


def journal(session, prepare, evidence):
    def ask(role,task,model,images):
        return session.ask(role,task,model=model,image=images)
    return Repair(ask,journal_items,prepare,evidence)


def journal_review(item):
    row = item["layout_review"]
    check(row["verdict"]=="PASS", "Unapproved display")
    return dict(verdict="PASS",assessment=row["assessment"],improvement=row["instruction"],edits=[])
