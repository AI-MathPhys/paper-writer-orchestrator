"""Read-only discovery of existing AI-MathPhys theorem statements, never execution."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess

from . import exploration
from .common import Stop, check, digest, read, write

ORG = "AI-MathPhys"
INDEX = "lean-index.json"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
REV = re.compile(r"[0-9a-f]{40}")
DECL = re.compile(r"(?m)^[ \t]*(?:@\[[^\]\n]+\]\s*)?(?:protected\s+)?(theorem|lemma)\s+([\w.']+)")
IGNORE = {".lake", ".git", "build", "vendor", "node_modules", "third_party", ".elan"}


def _run(args, payload=None):
    result = subprocess.run(args, input=payload or b"", capture_output=True, timeout=120)
    check(result.returncode == 0, "Unable to read "+args[0]+" source: "+result.stderr.decode(errors="replace")[:200])
    return result.stdout.decode("utf-8-sig")


def _gh(endpoint, payload=None):
    args = ["gh", "api", "--hostname", "github.com", endpoint]
    if payload is not None:
        args.extend(["--input", "-"])
    return json.loads(_run(args, None if payload is None else json.dumps(payload).encode()))


def _wanted(path):
    p = PurePosixPath(path)
    return (not p.is_absolute() and ".." not in p.parts and not IGNORE.intersection(p.parts)
            and (p.name == "lean-toolchain" or p.suffix == ".lean"))


def github(repo):
    check(NAME.fullmatch(repo), "Use a repository name inside AI-MathPhys")
    base = f"repos/{ORG}/{repo}"
    commit = _gh(base+"/commits/HEAD")["sha"]
    check(REV.fullmatch(commit), "Invalid GitHub revision")
    tree = _gh(base+f"/git/trees/{commit}?recursive=1")
    check(not tree.get("truncated"), "Incomplete GitHub tree for "+repo)
    files = {f["path"]:f for f in tree["tree"] if f["type"] == "blob"
             and f["mode"] != "120000" and _wanted(f["path"])}
    check(sum(f["size"] for f in files.values()) <= 60_000_000, "Lean source budget exceeded for "+repo)
    docs = {}
    paths = sorted(files)
    for start in range(0, len(paths), 15):
        batch = paths[start:start+15]
        fields = " ".join(f'f{i}:object(oid:"{files[p]["sha"]}"){{...on Blob{{text isTruncated}}}}'
                          for i,p in enumerate(batch))
        query = '{repository(owner:"'+ORG+'",name:"'+repo+'"){'+fields+'}}'
        data = _gh("graphql", dict(query=query))["data"]["repository"]
        for i, path in enumerate(batch):
            blob = data["f"+str(i)]
            check(blob and not blob["isTruncated"] and isinstance(blob["text"], str), "Incomplete Lean source "+path)
            docs[path] = blob["text"]
    return repo, commit, docs


def checkout(folder):
    def git(*args):
        return _run(["git", "-C", str(folder), *args])
    url = git("remote", "get-url", "origin").strip()
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)AI-MathPhys/([\w.-]+?)(?:\.git)?", url, re.I)
    check(match, "Expected an AI-MathPhys checkout")
    rev = git("rev-parse", "HEAD").strip()
    check(REV.fullmatch(rev), "Invalid local revision")
    paths = git("ls-tree", "-r", "-z", "--name-only", rev).split("\0")
    return match[1], rev, {p:git("cat-file", "blob", rev+":"+p) for p in paths if _wanted(p)}


def declarations(repo, commit, docs):
    """Lexical candidates only. A signature is never proof or dependency clearance."""
    for path, text in sorted(docs.items()):
        if not path.endswith(".lean"):
            continue
        pin = next((docs[str(d/"lean-toolchain")].strip() for d in PurePosixPath(path).parents
                    if str(d/"lean-toolchain") in docs), None)
        # Preserve line numbers and drop comments before extracting statements.
        body = re.sub(r"--[^\n]*|/-.*?-/", lambda m: "\n"*m[0].count("\n"), text, flags=re.S)
        for m in DECL.finditer(body):
            end = _statement_end(body[m.end():m.end()+1600])
            if end is None:
                continue
            statement = " ".join(body[m.start():m.end()+end].split())
            line = body.count("\n", 0, m.start())+1
            yield dict(repo=repo, name=m[2], statement=statement, toolchain=pin,
                       link=f"https://github.com/{ORG}/{repo}/blob/{commit}/{path}#L{line}")


def _statement_end(text):
    # Exclude proof bodies. Assignments in named arguments and let bindings
    # can occur inside the statement, so do not stop at the first ':='.
    depth = lets = 0
    for token in re.finditer(r"(?m:^\s*(?:theorem|lemma|def|end)\s)|\blet\b|:=|[(){}\[\]]", text):
        v = token[0]
        if v in ("(", "{", "["):
            depth += 1
        elif v in (")", "}", "]"):
            depth -= 1
        elif v == "let" and not depth:
            lets += 1
        elif v == ":=" and not depth:
            if not lets:
                return token.start()
            lets -= 1
        elif v not in ("let", ":="):
            break
    return None


def _tokens(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return set(re.findall("[a-z]{3,}", s.lower())) - set(
        "theorem lemma the and for any all with are under this that than from one two not has can more "
        "case also which may such then let non use each every where when both their its there".split())


def search(index, question, pin, limit=6):
    terms = _tokens(question)
    if terms & {"randomized", "randomness", "lottery", "lotteries", "probability", "couple", "coupling"}:
        terms.update(("weight", "weighted", "marg", "mixture", "expectation"))
    rows = index["declarations"]
    names = [(_tokens(r["name"]), _tokens(r["statement"])) for r in rows]
    counts = Counter(t for _, words in names for t in words & terms)
    scores = []
    for r, (title, words) in zip(rows, names):
        hits = words & terms
        if len(hits) < 2 and not (title & terms)-{"rate", "bound", "exact", "sum", "test", "sharp"}:
            continue
        score = sum((3 if t in title else 1)*math.log(1+len(rows)/counts[t]) for t in sorted(hits))
        if pin == r["toolchain"]:
            score *= 1.15
        if "marg" in terms and "∑" in r["statement"] and "= 1" in r["statement"] and "ℝ" in r["statement"]:
            score += 13
        scores.append((score, r))
    selected, seen = [], set()
    for _, row in sorted(scores, key=lambda entry:-entry[0]):
        if row["statement"] in seen or sum(x["repo"] == row["repo"] for x in selected) >= 3:
            continue
        seen.add(row["statement"])
        selected.append(dict(row, pin_matches=row["toolchain"] == pin))
        if len(selected) == limit:
            break
    return selected


@lru_cache(maxsize=4)
def _catalog(file, stamp):
    data = read(file)
    check(exploration._hash(data["index"]) == data["sha256"], "Changed Lean index")
    return data["index"]


@lru_cache(maxsize=64)
def _select(file, stamp, query, pin):
    return search(_catalog(file, stamp), query, pin)


def lookup(root, query, pin):
    file = root/INDEX
    if not file.exists():
        return []
    check(file.resolve() == file, "Expected a local Lean index")
    return _select(file, digest(file), query, pin)


def candidates(root, record, pin):
    return lookup(root, record["test"]+" "+record["proposal"]["impact"][:500], pin)


def command(args):
    check(args.github or args.checkout, "Choose --github or a local --checkout")
    check(not args.repo or args.github, "--repo narrows --github")
    root = args.project.resolve()
    check(root.is_dir(), "Provide the research workspace")
    repos, failed, rows = {}, {}, []
    def add(source):
        repo, rev, docs = source
        check(repo not in repos, "Duplicate repository "+repo)
        found = list(declarations(repo, rev, docs))
        repos[repo] = dict(commit=rev, declarations=len(found))
        rows.extend(found)
        print(f"[index] {repo} {rev[:10]} {len(found)} statements", flush=True)
    for directory in args.checkout:
        add(checkout(directory))
    if args.github:
        requested = args.repo or [r["name"] for page in json.loads(_run(
            ["gh","api","--hostname","github.com","--paginate","--slurp",f"orgs/{ORG}/repos?per_page=100"]))
                                  for r in page if not r["archived"] and not r["fork"] and r["name"] != ".github"]
        with ThreadPoolExecutor(3) as pool:
            work = {repo:pool.submit(github,repo) for repo in sorted(set(requested)-repos.keys())}
            for repo, job in work.items():
                try:
                    add(job.result())
                except (Stop, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
                    failed[repo] = str(exc)[:220]
                    print("[index] failed", repo, failed[repo], flush=True)
    check(rows, "No declarations found. Prior index preserved.")
    index = dict(repositories=repos, failed=failed, declarations=rows)
    target = root/INDEX
    if failed and target.is_file():
        target = root/"lean-index.partial.json"
    write(target, dict(index=index, sha256=exploration._hash(index)))
    print(target, len(rows), "statements", len(failed), "failures")
    return int(bool(failed))
