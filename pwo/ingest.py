"""Read selected artifacts as data. Never check out, compile or execute an imported project."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from . import evidence, manuscript
from .common import Stop, check, clean_env, nonempty, write

DOCUMENTS = {".pdf", ".docx", ".doc", ".txt", ".md", ".tex", ".rst"}
RESULTS = {".csv", ".json"}
SKIP = {"node_modules", "venv", "env", "build", "dist", "target", "vendor", "__pycache__",
        "site-packages", "checkpoints", "wandb", "cache", "secrets", "credentials", "local"}
GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_][A-Za-z0-9_.-]*?)(?:\.git)?/?")
LIMIT = 24_000_000


def _api(endpoint):
    if shutil.which("gh"):
        response = subprocess.run(["gh", "api", "--hostname", "github.com", endpoint],
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        if response.returncode == 0:
            return json.loads(response.stdout)
    request = Request("https://api.github.com/" + endpoint, headers={"User-Agent": "paper-writer-orchestrator"})
    with urlopen(request, timeout=60) as response:
        data = response.read(40_000_001)
    check(len(data) <= 40_000_000, "GitHub response too large. Use a local checkout.")
    return json.loads(data)


def github(url):
    match = GITHUB.fullmatch(url)
    check(match, "Expected https://github.com/owner/repository")
    prefix = "repos/" + "/".join(match.groups())
    sha = _api(prefix + "/commits/HEAD")["sha"]
    check(re.fullmatch("[a-f0-9]{40}", sha), "Invalid GitHub revision")
    listing = _api(f"{prefix}/git/trees/{sha}?recursive=1")
    check(not listing.get("truncated"), "Repository tree is incomplete. Select a local subdirectory.")
    files = {item["path"]: item for item in listing["tree"]
             if item["type"] == "blob" and item["mode"] in ("100644", "100755")}

    def load(name):
        blob = files[name]["sha"]
        check(re.fullmatch("[a-f0-9]{40}", blob), "Invalid GitHub blob ID")
        content = _api(f"{prefix}/git/blobs/{blob}")
        check(content["encoding"] == "base64", "Expected a GitHub blob")
        data = base64.b64decode(content["content"])
        header = f"blob {len(data)}\0".encode()
        check(hashlib.sha1(header + data).hexdigest() == blob, "GitHub artifact changed")
        return data

    return f"{url.rstrip('/')}@{sha}", {k: v["size"] for k, v in files.items()}, load


def _allowed(name):
    path = PurePosixPath(name)
    return (not path.is_absolute() and "\\" not in name and ":" not in name
            and all(not p.startswith(".") and p.lower() not in SKIP for p in path.parts)
            and not re.search(r"secret|credential|password|private.key|api.key|token[s]?\.", name, re.I))


def _rank(name):
    path = PurePosixPath(name.lower())
    if not _allowed(name):
        return None
    if path.stem in ("paper", "main", "manuscript", "article", "draft", "proposal", "abstract"):
        return 0 if path.suffix in DOCUMENTS else None
    if path.stem == "readme" and (not path.suffix or path.suffix in DOCUMENTS):
        return 1
    if path.suffix in RESULTS and re.search(r"result|metric|summary|benchmark|score|evaluation|ablation", name, re.I):
        return 2
    if path.suffix in (".pdf", ".docx", ".doc", ".tex"):
        return 3
    if path.suffix in (".md", ".txt", ".rst") and re.search(r"research|finding|proposal|experiment|paper|source", name, re.I):
        return 4


def _directory(base):
    files = {}
    for root, dirs, entries in os.walk(base):
        parent = Path(root)
        dirs[:] = sorted(name for name in dirs if _allowed(name) and (parent / name).resolve() == parent / name)
        for name in entries:
            path = parent / name
            if path.is_file() and path.resolve() == path:
                files[path.relative_to(base).as_posix()] = path.stat().st_size
    return base.name, files, lambda name: (base / name).read_bytes()


def _word(data):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with ZipFile(io.BytesIO(data)) as doc:
        info = doc.getinfo("word/document.xml")
        check(info.file_size <= LIMIT, "Word document XML too large")
        xml = doc.read(info)
    check(b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml, "Unexpected Word XML declarations")
    lines = []
    for p in ElementTree.fromstring(xml).iter(ns + "p"):
        text = "".join(t.text or "" for t in p.iter(ns + "t")).strip()
        style = p.find(f"{ns}pPr/{ns}pStyle")
        if style is not None and style.get(ns + "val", "").lower().startswith("heading"):
            text = "## " + text
        if text:
            lines.append(text)
    return "\n\n".join(lines)


def document(data, ext):
    layout = {}
    if ext == ".docx":
        try:
            text = _word(data)
        except (KeyError, BadZipFile, ElementTree.ParseError, RuntimeError) as error:
            raise Stop("Cannot read this DOCX. Supply an unencrypted Word document or text export.") from error
    elif ext in (".doc", ".pdf"):
        tool = "antiword" if ext == ".doc" else "pdftotext"
        check(shutil.which(tool), f"Install {tool} or supply extracted text or DOCX")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ("source" + ext)
            path.write_bytes(data)
            args = [str(path)] if ext == ".doc" else ["-layout", "-enc", "UTF-8", str(path), "-"]
            proc = subprocess.run([tool, *args], capture_output=True, timeout=90, env=clean_env(),
                                  stdin=subprocess.DEVNULL)
        check(proc.returncode == 0, f"{tool} could not read this document")
        text = proc.stdout.decode("utf-8", errors="replace")
        if ext == ".pdf":
            layout["total_pages"] = len(text.rstrip().split("\f"))
            try:
                layout.update(manuscript.page_info(text))
            except Stop:
                layout["main_pages"] = None
    else:
        text = data.decode("utf-8-sig")
    check(nonempty(text) and "\0" not in text and any(c.isalnum() for c in text),
          "No readable text. Supply OCR text for a scanned document.")
    return text.strip(), layout


MEASURE = re.compile(r"(?:^|[_ -])(score|acc|accuracy|auc|auroc|f1|mae|mse|rmse|loss|cost|error|"
                     r"precision|recall|runtime|evals|n_certified|performance|reward|regret|success_rate)$", re.I)


def selectors(data, ext, filename):
    """Offer only numeric observations that the ordinary ledger can re-extract."""
    if ext == ".csv":
        reader = csv.DictReader(io.StringIO(data))
        fields = reader.fieldnames or []
        check(fields and len(set(fields)) == len(fields), "Repeated or missing CSV header")
        rows = []
        for row in reader:
            check(len(rows) < 20000 and None not in row and None not in row.values(), "Check CSV size or fields")
            rows.append(row)
        dims = [k for k in fields if k.lower() in {"task", "dataset", "method", "model", "seed", "split",
                                                   "policy", "depth", "suite", "variant", "benchmark", "fold"}]
        counts = {}
        for row in rows:
            key = tuple(row[k] for k in dims)
            counts[key] = counts.get(key, 0) + 1
        for row in rows:
            if counts[tuple(row[k] for k in dims)] != 1:
                continue
            where = {k: row[k] for k in dims}
            for column, value in row.items():
                if MEASURE.search(column):
                    yield value, dict(file=filename, where=where, column=column,
                                      label=" · ".join([*where.values(), column]))
    else:
        def walk(obj, pointer, labels):
            if isinstance(obj, (dict, list)) and len(labels) < 8:
                for key, value in (obj.items() if isinstance(obj, dict) else enumerate(obj)):
                    key = str(key)
                    child = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
                    yield from walk(value, child, labels + [key])
            elif labels and MEASURE.search(labels[-1]):
                yield obj, dict(file=filename, pointer=pointer, label=" · ".join(labels))
        yield from walk(json.loads(data), "", [])


def _add(root, records, candidates, name, data):
    ext = PurePosixPath(name).suffix.lower()
    if PurePosixPath(name).name.lower() == "readme":
        ext = ".txt"
    check(ext in DOCUMENTS | RESULTS and len(data) <= LIMIT, "Unsupported format or artifact over 24 MB")
    key = f"src{len(records) + 1}"
    filename = key + (ext if ext in RESULTS or ext == ".tex" else ".txt")
    path = root / "inputs" / filename
    if ext in RESULTS:
        content = data.decode("utf-8-sig")
        offers = {}
        for value, spec in selectors(content, ext, filename):
            try:
                evidence.number(value, 6)
            except Stop:
                continue
            if len(spec["label"]) > 300 or len(str(spec)) > 1000:
                continue
            metric = f"{key}_m{len(offers) + 1}"
            offers[metric] = dict(spec, digits=6)
            if len(offers) >= 16:
                break
        if not offers:
            raise Stop("No unambiguous supported numeric result columns")
        write(path, content)
        candidates.update(offers)
        layout = {}
    else:
        content, layout = document(data, ext)
        write(path, content)
    records[key] = dict(name=name, file=filename, sha256=hashlib.sha256(data).hexdigest(),
                        kind="results" if ext in RESULTS else "document", layout=layout)


def _registry(files, load):
    """Reuse bibliographic fields only. Never inherit an imported workspace's commands or paths."""
    names = ("project.json", "references.lock.json")
    if not all(k in files and files[k] < 1_000_000 for k in names):
        return {}
    config, receipts = (json.loads(load(name)) for name in names)
    references = config.get("references", {})
    if not references:
        return {}
    evidence.references(references, receipts)
    return {key: {k: ref[k] for k in ("id", "title", "authors", "venue", "year")}
            for key, ref in references.items()}


def collect(root, sources, idea):
    records, candidates, origins, notices = {}, {}, [], []
    references = {}
    if idea:
        _add(root, records, candidates, "idea.txt", idea.encode())
        records["src1"]["brief"] = True
        origins.append("Author brief")
    for source in sources:
        if source.startswith("https://"):
            origin, files, load = github(source)
        else:
            path = Path(source).expanduser().resolve(strict=True)
            if path.is_file():
                check(path.stat().st_size <= LIMIT, "Select a smaller source or a text excerpt")
                try:
                    _add(root, records, candidates, path.name, path.read_bytes())
                except csv.Error as error:
                    raise Stop(f"Cannot read CSV {path.name}. Supply a clean results summary.") from error
                origins.append(path.name)
                continue
            check(not root.is_relative_to(path), "Keep the output outside the source project")
            origin, files, load = _directory(path)
        origins.append(origin)
        if not references:
            try:
                references = _registry(files, load)
            except (Stop, ValueError, AttributeError, TypeError, KeyError):
                notices.append("Skipped a malformed or mismatched reference registry.")
            if references:
                notices.append("Reused matching bibliographic metadata. Verify citations before submission.")
        ranked = sorted((rank, len(name), name) for name in files if (rank := _rank(name)) is not None)
        selected = [name for _, _, name in ranked if files[name] <= LIMIT][:12]
        if len(selected) < len(ranked):
            notices.append(f"{origin} · selected {len(selected)} of {len(ranked)} eligible documents and results.")
        inventory = sorted(k for k in files if _allowed(k) and k.endswith((".py", ".lean", ".ipynb", ".R", ".jl")))
        if inventory:
            _add(root, records, candidates, "inventory.txt",
                 ("Code filenames only. No code was executed or verified.\n" + "\n".join(inventory[:80])).encode())
            records[f"src{len(records)}"]["inventory"] = True
        for name in selected:
            try:
                _add(root, records, candidates, name, load(name))
            except (Stop, ValueError, KeyError, csv.Error, subprocess.TimeoutExpired) as error:
                notices.append(f"Skipped {name} · {error}")
    check(records, "No usable artifacts. Supply an idea, document or result summary.")
    if candidates:
        notices.append("Candidate measurements are a sample of up to sixteen selectors per result file.")
    return dict(artifacts=records, candidates=candidates, origins=origins, notices=notices, references=references)
