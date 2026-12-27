"""Small persistence and validation primitives."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


class Stop(Exception):
    """A blocked handoff. Never interpret this as a review verdict."""


def check(condition, message):
    if not condition:
        raise Stop(message)


def slug(value):
    check(isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value),
          f"Invalid identifier {value!r}")
    return value


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def strings(value):
    return isinstance(value, list) and all(nonempty(x) for x in value)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    if not isinstance(data, str):
        data = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    temp.write_text(data, encoding="utf-8", newline="\n")
    temp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def manifest(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*"))
            if p.is_file()}


def clean_env():
    # Only child processes see these changes. Never print the parent environment.
    removed = ("OPENAI_", "CODEX_API_", "ANTHROPIC_", "CLAUDE_CODE_USE_",
               "GEMINI_", "GOOGLE_", "CLOUD_ML_", "AWS_", "AZURE_", "VERTEX_",
               "GITHUB_TOKEN", "GH_TOKEN", "AGY_", "CLAUDE_CODE_OAUTH_TOKEN")
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(removed)}


def git(root, *args):
    cmd = ["git", "-c", "user.name=Paper Writer", "-c", "user.email=local@localhost",
           "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args]
    run = subprocess.run(cmd, cwd=root, capture_output=True, encoding="utf-8",
                         errors="replace", timeout=120, env=clean_env())
    check(run.returncode == 0, run.stderr.strip() or "Git operation failed")
    return run.stdout.strip()
