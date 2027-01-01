"""Reconcile published Grand Tensor papers with registry.json, without submitting anything."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from uuid import uuid4

from .common import Stop, check, digest, nonempty, read, strings

PUBLIC = {"preprint", "published", "journal", "conference", "released"}
FINAL = {"published", "journal", "conference"}
ALPHA = "https://www.alphaxiv.org/abs/"
SLUG = r"[a-z0-9][a-z0-9.-]*"
ID = re.compile(r"GTT-([A-Z]{3})-([0-9]{3,})")


def checked_path(folder, relative):
    path = folder / relative
    check(path.resolve() == path and path.is_relative_to(folder) and ".." not in path.parts,
          f"Unsafe release path: {relative}")
    return path


def optional(folder, relative):
    path = checked_path(folder, relative)
    return read(path) if path.is_file() else {}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def confirmed_alpha(folder, receipt, metadata):
    """The publish_paper success response only includes a URL. Check the version and bytes."""
    address = receipt.get("url", "")
    match = re.fullmatch(re.escape(ALPHA) + f"({SLUG})", address)
    check(match, "Expected the public alphaXiv URL returned by publish_paper")
    slug = match[1]
    opener = build_opener(NoRedirect)
    opener.addheaders = [("User-Agent", "GrandTensorAI/1.0 (+https://github.com/AI-MathPhys/grand-tensor-theory)"),
                         ("Cache-Control", "no-cache")]
    with opener.open("https://api.alphaxiv.org/papers/v3/" + slug, timeout=30) as response:
        live = json.load(response)
    version = live["versionLabel"]
    check(live["universalId"] == slug and live["isCurrent"] is True
          and re.fullmatch(r"v[1-9]\d*", version) and live["sourceUrl"] == address + version,
          "alphaXiv has not confirmed the current version")
    authors = metadata.get("authors")
    check(strings(authors) and authors and live["title"] == metadata.get("title")
          and live["abstract"] == metadata.get("abstract")
          and "author={" + " and ".join(authors) + "}" in live["citationBibtex"],
          "Public title, abstract or author order differs from the submitted metadata")
    pdf = checked_path(folder, "paper/main.pdf")
    sha = hashlib.sha256()
    with opener.open(address + version + ".pdf", timeout=60) as response:
        remaining = pdf.stat().st_size
        while block := response.read(1024 * 1024):
            remaining -= len(block)
            check(remaining >= 0, "Hosted PDF is larger than the release")
            sha.update(block)
    check(remaining == 0, "Incomplete hosted PDF")
    return dict(version=slug + version, public_url=address, authors=authors, title=live["title"],
                date=datetime.fromtimestamp(live["publicationDate"]/1000, timezone.utc).date().isoformat(),
                pdf_sha256=sha.hexdigest())


def release_fields(folder, record):
    """Recognize only final, paper-level records. Draft and review metadata are insufficient."""
    article = record.get("manuscript", {})
    release = record.get("release", {})
    status = article.get("publication_status") or record.get("publication_status")
    deposit = record.get("deposit")
    result = optional(folder, "alphaxiv/result.json")
    if status in {"withdrawn", "retracted"} or article.get("status") == "illustration":
        return None
    use_receipt = result.get("status") == "published" and not deposit and status not in FINAL
    if not use_receipt and status not in PUBLIC and release.get("status") != "published":
        return None
    check(record.get("programme") == "Grand Tensor Theory", "Expected Grand Tensor Theory provenance")
    pid = article.get("id") or record.get("id")
    check(isinstance(pid, str) and ID.fullmatch(pid), "Missing or invalid Grand Tensor ID")
    metadata = optional(folder, "alphaxiv/metadata.json")
    hashes = record.get("sha256") or release.get("sha256", {})
    pdf = "paper/main.pdf"
    if use_receipt:
        # No API key is read. This path is for the unmodified success receipt.
        release = confirmed_alpha(folder, result, metadata)
        status = "preprint"
    elif deposit:
        pdf = deposit["file"]
        release = dict(version=deposit["id"], public_url=deposit["url"], title=deposit["title"],
                       authors=deposit["authors"], date=deposit["date"], pdf_sha256=hashes.get(pdf))
    else:
        if release.get("status") not in (None, "published") or release.get("submitted") is False:
            return None
        check(release.get("submitted") is True or release.get("status") == "published",
              "Missing public release confirmation")
        latest = (release.get("versions") or [{}])[-1]
        for key in ("version", "date", "paper_url"):
            check(key not in latest or latest[key] == release.get(key), f"Inconsistent release {key}")
        release = dict(release)
        release["authors"] = (latest.get("authors") or release.get("authors")
                              or metadata.get("authors") or release.get("alphaxiv", {}).get("authors"))
        release["title"] = release.get("title") or article.get("title")
        release["pdf_sha256"] = latest.get("pdf_sha256") or release.get("pdf_sha256") or hashes.get(pdf)
        check(not hashes.get(pdf) or hashes[pdf] == release["pdf_sha256"], "Inconsistent PDF digests")
    check(isinstance(pdf, str) and pdf.endswith(".pdf"), "Missing deposit PDF")
    path = checked_path(folder, pdf)
    check(path.is_file() and digest(path) == release.get("pdf_sha256"), "Published PDF checksum mismatch")
    address, version = release.get("public_url"), release.get("version")
    check(nonempty(address) and nonempty(version), "Missing version or publication URL")
    parts = urlsplit(address)
    check(parts.scheme == "https" and parts.hostname and not (parts.username or parts.password or
          parts.query or parts.fragment or "\\" in address), "Expected a public HTTPS release URL")
    authors, title = release.get("authors"), release.get("title")
    check(strings(authors) and authors and nonempty(title), "Missing ordered authors or title")
    check(nonempty(release.get("date")), "Missing date of publication")
    fields = dict(title=title, authors=authors, date=date.fromisoformat(release["date"]).isoformat(),
                  version=version, public_url=address, pdf_sha256=release["pdf_sha256"],
                  publication_status=status if status in PUBLIC else "preprint")
    if parts.hostname in {"www.alphaxiv.org", "alphaxiv.org"}:
        match = re.fullmatch(r"(" + SLUG + r")v([1-9]\d*)", version)
        check(match and address in (ALPHA + match[1], ALPHA + version), "Inconsistent alphaXiv identity")
        check(not release.get("paper_url") or release["paper_url"] == ALPHA + version + ".pdf",
              "Inconsistent alphaXiv PDF version")
        for source in (metadata, release.get("alphaxiv", {})):
            check(source.get("authors", authors) == authors and source.get("title", title) == title,
                  "Inconsistent author order or title")
        fields.update(alphaxiv=match[1], public_url=ALPHA + match[1])
    if parts.hostname == "hal.science":
        check(re.fullmatch(r"hal-\d+v[1-9]\d*", version) and address == "https://hal.science/" + version,
              "Inconsistent HAL identity")
        fields["hal"] = version
    if parts.hostname == "doi.org":
        fields["doi"] = parts.path.lstrip("/")
    if record.get("system") == "Grand Tensor AI" or "Grand Tensor AI" in authors:
        fields["authorship"] = "mixed" if any(a != "Grand Tensor AI" for a in authors) else "AI"
    elif record.get("authorship"):
        fields["authorship"] = record["authorship"]
    if nonempty(record.get("verification")):
        fields["verification"] = record["verification"]
    elif record.get("review", {}).get("manuscript_review") is True:
        fields["verification"] = "automated review"
    return pid, fields


def merge(registry, relative, pid, fields):
    series = ID.fullmatch(pid)[1]
    area = registry["series"].get(series)
    check(area and area["path"] == relative.parent.as_posix()
          and (relative.name == pid[4:] or relative.name.startswith(pid[4:] + "-")),
          f"{pid} does not belong to {relative}")
    papers = registry["papers"]
    old = papers.get(pid, {})
    check(not old or (old["path"] == relative.as_posix() and old["id"] == pid and old["series"] == series),
          f"Conflicting registry path for {pid}")
    for other, entry in papers.items():
        if other == pid:
            continue
        check(entry["path"] != relative.as_posix() and entry.get("public_url") != fields["public_url"]
              and not (fields.get("alphaxiv") and fields["alphaxiv"] == entry.get("alphaxiv")),
              f"Duplicate publication or project path for {pid} and {other}")
    old_status = old.get("publication_status")
    if old_status in {"withdrawn", "retracted"} or (old_status in FINAL and fields["publication_status"] == "preprint"):
        return False
    if old_status in PUBLIC:
        if old.get("alphaxiv") and fields.get("alphaxiv"):
            check(old["alphaxiv"] == fields["alphaxiv"], f"Different alphaXiv paper for {pid}")
        before = old.get("version") or ""
        after = fields["version"]
        if before == after:
            check(not old.get("pdf_sha256") or old["pdf_sha256"] == fields["pdf_sha256"],
                  f"{pid} changed PDF without a new version")
        elif fields["publication_status"] == "preprint":
            prior, current = (re.fullmatch(r"(.+)v(\d+)", v) for v in (before, after))
            if prior and current:
                check(prior[1] == current[1] and int(prior[2]) < int(current[2]),
                      f"Stale or unrelated version for {pid}")
        check(not old.get("date") or fields["date"] >= old["date"], f"Older publication date for {pid}")
    updated = old.copy() if old else dict(id=pid, series=series, path=relative.as_posix(),
                                         secondary_series=[], verification=None)
    updated.update(fields)
    if updated == old:
        return False
    papers[pid] = updated
    return True


def sync(root, *, write=False):
    """Validate the complete batch before a single atomic registry replacement."""
    root = Path(root).resolve()
    path = checked_path(root, "registry.json")
    original = path.read_bytes()
    registry = json.loads(original)
    changed = []
    for source in sorted(root.glob("papers/*/*/provenance.json")):
        relative = source.parent.relative_to(root)
        try:
            checked_path(root, source.relative_to(root))
            result = release_fields(source.parent, read(source))
            if result and merge(registry, relative, *result):
                changed.append(result[0])
        except (KeyError, TypeError, ValueError, OSError, Stop) as exc:
            raise Stop(f"{relative}: {exc}") from exc
    if changed and write:
        tmp = path.with_name(f".registry-{uuid4().hex}.tmp")
        try:
            tmp.write_text(json.dumps(registry, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                           encoding="utf8", newline="\n")
            check(path.read_bytes() == original, "Registry changed during sync. Retry with the latest checkout")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return changed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Grand Tensor Theory repository root")
    parser.add_argument("--write", action="store_true", help="Atomically update the local registry")
    args = parser.parse_args(argv)
    ids = sync(args.root, write=args.write)
    if ids:
        print("Updated" if args.write else "Pending", ", ".join(ids))
    else:
        print("Grand Tensor registry is current")
    return int(bool(ids) and not args.write)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Stop, OSError, ValueError) as exc:
        sys.exit(str(exc))
