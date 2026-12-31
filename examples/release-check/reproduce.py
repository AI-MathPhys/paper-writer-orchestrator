"""Rebuild the public evidence-check demonstration without model calls.

Run from any working directory with the repository's offline dependencies installed.
The output directory must not already exist. Private research workspaces are not used.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pwo import demo, evidence, paper
from pwo.common import Stop


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cli(*args, expect=0):
    result = subprocess.run([sys.executable, "-m", "pwo", *map(str, args)],
                            cwd=ROOT, text=True, capture_output=True, check=False)
    if result.returncode != expect:
        raise RuntimeError(f"Unexpected status {result.returncode}: {result.stdout}\n{result.stderr}")
    return result


def version(command):
    run = subprocess.run(command, text=True, capture_output=True, check=True)
    return (run.stdout or run.stderr).splitlines()[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for public fixture outputs")
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error("choose a new output directory")
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="pwo-public-demo-") as tmp:
        workspace = Path(tmp) / "fixture"
        cli("init", workspace)
        project_path = workspace / "project.json"
        config = json.loads(project_path.read_text(encoding="utf-8"))
        config["publication"] = {
            "code_url": "https://github.com/AI-MathPhys/paper-writer-orchestrator",
            "ai_use": "This is a software teaching fixture using scripted responses and publicly reported aggregate results. No model provider was called during this run. The rendered manuscript is a demonstration, not a new scientific publication or evidence of independent human or model review.",
        }
        project_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        run = cli("run", workspace, "--full")
        if "PIVOT_TO_RESEARCH fixture" not in run.stdout:
            raise RuntimeError("expected the fixture to decline advancement")
        verification = cli("verify", workspace)
        if "cycle-0001-rc1 verified" not in verification.stdout:
            raise RuntimeError("expected a verified local snapshot")
        cycle = workspace / "cycles/0001"
        snapshot = cycle / "snapshot"
        metrics = evidence.extract(workspace / "inputs", config["metrics"])
        draft = demo.reply("writer")
        injected = "The asserted gain was {{not_registered}}."
        draft["sections"][0]["paragraphs"].append(injected)
        try:
            paper.render(Path(tmp) / "rejected", draft, metrics, config["references"], config.get("chart"))
        except Stop as err:
            rejection = str(err)
            if "Unbound metric not_registered" not in rejection:
                raise
        else:
            raise RuntimeError("unregistered numeric claim was accepted")

        tampered = Path(tmp) / "tampered"
        shutil.copytree(workspace, tampered)
        path = tampered / "cycles/0001/snapshot/paper/main.tex"
        path.write_bytes(path.read_bytes() + b"\n% intentional integrity-test edit\n")
        tamper_result = cli("verify", tampered, expect=1)
        tamper_message = (tamper_result.stdout + tamper_result.stderr).strip()
        if "Hash comparison failed" not in tamper_message:
            raise RuntimeError("unexpected reason for tamper rejection")

        exports = {
            "paper.pdf": snapshot / "paper/main.pdf",
            "ledger.jsonl": workspace / "ledger.jsonl",
            "project.json": project_path,
            "gates.json": cycle / "gates.json",
            "decision.md": cycle / "decision.md",
            "empirical-review.json": cycle / "reviews/empirical.json",
            "bindings.json": snapshot / "paper/bindings.json",
            "layout.json": snapshot / "paper/layout.json",
            "metrics.json": snapshot / "evidence/metrics.json",
        }
        for name, source in exports.items():
            shutil.copyfile(source, output / name)
        report = {
            "source_code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "source_data": config["source"],
            "run_type": "offline scripted teaching fixture; no live model calls",
            "run_result": "PIVOT_TO_RESEARCH fixture",
            "snapshot_verification": {"exit_code": verification.returncode, "result": verification.stdout.strip()},
            "unsupported_claim": {"injected": injected, "result": "rejected", "message": rejection},
            "tamper_check": {"change": "appended a comment to a copied frozen main.tex", "exit_code": tamper_result.returncode,
                             "result": "rejected", "message": tamper_message},
            "environment": {"python": sys.version.split()[0], "matplotlib": importlib.metadata.version("matplotlib"),
                            "pdflatex": version(["pdflatex", "--version"]), "poppler": version(["pdftoppm", "-v"])},
            "artifact_sha256": {name: digest(output / name) for name in sorted(exports)},
        }
        (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Public demonstration generated: {output}")


if __name__ == "__main__":
    main()
