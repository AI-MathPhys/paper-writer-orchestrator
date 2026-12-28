"""Ground a candidate in a declared subset of local files and registry records."""
import csv
from decimal import Decimal, InvalidOperation
import json
import re
import shutil
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from . import __version__
from .common import Stop, check, digest, nonempty, read, slug, strings, write


def select(path, spec):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = [r for r in csv.DictReader(stream)
                    if all(r.get(k) == str(v) for k, v in spec["where"].items())]
        check(len(rows) == 1, f"{path.name} selected {len(rows)} rows, expected one")
        return rows[0][spec["column"]]
    obj = read(path)
    pointer = spec["pointer"]
    check(pointer.startswith("/"), f"Expected a JSON pointer in {path.name}")
    for part in pointer[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        obj = obj[int(key)] if isinstance(obj, list) else obj[key]
    return obj


def number(raw, digits):
    check(type(digits) is int and 0 <= digits <= 12, "Invalid decimal precision")
    try:
        n = Decimal(str(raw))
        check(n.is_finite() and abs(n.adjusted()) <= 100, "Invalid metric range")
        return format(n, f".{digits}f")
    except InvalidOperation as exc:
        raise Stop("Expected a finite numeric observation") from exc


def extract(folder, specs):
    result = {}
    for key, spec in specs.items():
        slug(key)
        path = folder / spec["file"]
        check(path.resolve().is_relative_to(folder.resolve()), "Metric outside evidence")
        raw = select(path, spec)
        value = number(raw, spec["digits"])
        if spec["file"] in ("confirmation.json", "review-tests.json") and Decimal(value) == 0 and Decimal(str(raw)) != 0:
            value = format(Decimal(str(raw)), ".3g")
        check(nonempty(spec["label"]), f"Missing description for {key}")
        result[key] = dict(spec, raw=raw, display=value, sha256=digest(path))
    check(result, "Define at least one metric")
    return result


def copy_inputs(root, out, config):
    base = root / "inputs"
    check(not base.is_symlink() and base.resolve().parent == root, "Bad inputs root")
    names = {v["file"] for v in config["metrics"].values()}
    names.update(config.get("support_files", []))
    for name in sorted(names):
        src = base / name
        check(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._-]*", name)
              and not src.is_symlink() and src.is_file()
              and src.resolve().parent == base.resolve(), f"Bad input file {name}")
        check(src.suffix.lower() in {".json", ".csv", ".md", ".txt", ".lean", ".tex", ".py"},
              f"Unexpected evidence format {name}")
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)


def fetch(url):
    request = Request(url, headers={"User-Agent": f"paper-writer-orchestrator/{__version__}"})
    with urlopen(request, timeout=25) as response:
        return response.read(5_000_000)


def crossref(item):
    return {"id": "doi:" + item["DOI"].lower(), "title": item["title"][0],
            "authors": [" ".join(filter(None, [a.get("given"), a.get("family")]))
                        or a.get("name", "") for a in item["author"]],
            "year": item["published"]["date-parts"][0][0],
            "venue": (item.get("container-title") or [item["publisher"]])[0]}


def resolve(identifier):
    if re.fullmatch(r"doi:10\.\d{4,9}/[^\s{}\\]+", identifier):
        url = "https://api.crossref.org/works/" + quote(identifier[4:], safe="")
        return crossref(json.loads(fetch(url))["message"])
    check(re.fullmatch(r"arxiv:\d{4}\.\d{4,5}(?:v\d+)?", identifier),
          f"Use doi: or arxiv: for {identifier}")
    url = "https://export.arxiv.org/api/query?" + urlencode({"id_list": identifier[6:]})
    entry = ET.fromstring(fetch(url)).find("{*}entry")
    check(entry is not None, f"Missing arXiv entry {identifier}")
    returned = entry.findtext("{*}id").split("/")[-1]
    check(returned == identifier[6:] or re.sub("v[0-9]+$", "", returned) == identifier[6:],
          f"Unexpected arXiv response for {identifier}")
    return dict(id=identifier, title=" ".join(entry.findtext("{*}title").split()),
                year=int(entry.findtext("{*}published")[:4]), venue="arXiv",
                authors=[a.text for a in entry.findall("{*}author/{*}name")])


def discover(query):
    params = urlencode({"query.title": query, "rows": 25,
                        "filter": "type:journal-article,type:proceedings-article"})
    items = json.loads(fetch("https://api.crossref.org/works?" + params))["message"]["items"]
    candidates = []
    for item in items:
        try:
            candidates.append(crossref(item))
        except (KeyError, IndexError, TypeError):
            continue
    return candidates[:5]  # Leads only. Never cite them automatically.


def references(registry, receipts):
    check(registry and set(registry) == set(receipts), "Missing or stale registry receipts")
    for key, entry in registry.items():
        slug(key)
        check(strings(entry["authors"]) and entry["authors"] and nonempty(entry["title"])
              and nonempty(entry["venue"]) and type(entry["year"]) is int
              and re.fullmatch(r"(?:arxiv:\d{4}\.\d{4,5}(?:v\d+)?|doi:10\.\d{4,9}/[^\s{}\\]+)",
                               entry["id"]), f"Malformed reference {key}")
        for field in ("id", "title", "authors", "venue", "year"):
            expected, found = entry[field], receipts[key][field]
            if field == "id" and entry[field].startswith("doi:"):
                expected, found = expected.casefold(), found.casefold()
            check(expected == found, f"{key} differs from registry on {field}")
    check(len({r["id"].casefold() for r in registry.values()}) == len(registry),
          "Duplicate reference identifier")
    return registry


def capture(root, snapshot, config, cycle, refresh, confirmation=None, reopened=None):
    evidence = snapshot / "evidence"
    copy_inputs(root, evidence / "raw", config)
    specs = config["metrics"]
    if confirmation:
        write(evidence / "raw/confirmation.json", confirmation["numbers"])
        write(evidence / "benchmark-protocol.json", confirmation["protocol"])
        write(snapshot / "consolidation/records.json", confirmation)
        specs = {**specs, **confirmation["specs"]}
    if reopened:
        check(not (evidence / "raw/review-tests.json").exists()
              and not specs.keys() & reopened["specs"].keys(), "Research evidence collision")
        write(evidence / "raw/review-tests.json", reopened["numbers"])
        specs = {**specs, **reopened["specs"]}
        check(extract(evidence / "raw", reopened["specs"]) == reopened["measurements"],
              "Research evidence drift")
    metrics = extract(evidence / "raw", specs)
    registry = config["references"]
    if refresh:
        receipts = {key: resolve(r["id"]) for key, r in registry.items()}
        references(registry, receipts)
        write(root / "references.lock.json", receipts)
    refs = references(registry, read(root / "references.lock.json"))
    write(evidence / "references.json", refs)
    write(evidence / "metrics.json", metrics)
    write(evidence / "scope.json", {"limitations": config["limitations"],
                                    "source": config["source"]})
    check(strings(config["limitations"]) and config["limitations"] and nonempty(config["source"]),
          "Record the source revision and scope limits")
    row = {"cycle": cycle, "source": config["source"], "metrics": metrics,
           "parameters": config.get("parameters", {})}
    with (root / "ledger.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    return metrics, refs
