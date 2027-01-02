"""One source map for writing roles and the policy archive for each manuscript."""
import hashlib
from pathlib import Path
import subprocess

from . import __version__
from .common import check, schema, write

ROOT = Path(__file__).resolve().parents[1]
TRACKS = ("machine-learning", "mathematical-physics", "nature-portfolio")
TONE = set("""outline writer polish section layout-writer layout alignment figure-director figure-maker
figure-reviewer abstract introduction mathematics conclusion appendix core-repair transitions write review balance
director figure figure-review display-director display-maker display-reviewer""".split())
RULES = {
    "TONE": TONE,
    "VISUAL": {role for role in TONE if role.startswith(("display","figure","director","layout"))},
    "FRAMING": set("outline writer write polish layout-writer alignment abstract introduction conclusion review".split()),
    "ABSTRACT": set("abstract writer write polish layout-writer".split()),
    "APPENDIX": set("outline appendix writer write polish layout-writer review alignment".split()),
}
WRITERS = set("writer write outline abstract introduction mathematics conclusion appendix polish layout-writer".split())
QUALIFIERS = {"ABSTRACT":"Only when working on the abstract:",
              "APPENDIX":"For supplementary writing and review only."}


def guidance(name):
    check(name in RULES, "Unknown writing policy")
    return "\n" + (ROOT/"writing"/(name+".md")).read_text(encoding="utf8")


def sections(role):
    return [k for k,v in RULES.items() if role in v]


def assemble(role):
    return "".join(("\n"+QUALIFIERS[k] if k in QUALIFIERS else "") + guidance(k) for k in sections(role))


def preferences(config, role, *, shared=False):
    # Retain direct, local access to older settings. A provider needs an explicit shared field.
    value = config.get("public_writing_guidance","" if shared else config.get("writing_preferences",""))
    check(isinstance(value, str) and len(value) <= 4000, "Expected short plain-text writing guidance")
    if not value.strip() or role not in WRITERS:
        return ""
    return ("\nProject writing preferences. Apply to exposition only, within the evidence, "
            "scientific safeguards and required response format.\n" + value.strip() + "\n")


def effective(config, mode, routes=None):
    from . import agents, team
    track = config.get("profile","machine-learning")
    check(track in TRACKS, "Unknown publication profile")
    files = [ROOT/"writing"/(k+".md") for k in RULES]
    files.extend(ROOT/"writing"/f for f in ("CONSOLIDATION.md","REVISION.md","READER.md","MILESTONES.md"))
    files.extend(f for f in (ROOT/"writing"/"AUDIENCE.md",ROOT/"writing"/"LITERARY.md") if f.is_file())
    files.extend((ROOT/"skills").glob("*.md"))
    files.extend((ROOT/"skills").glob("paper-*/SKILL.md"))
    if track == "machine-learning":
        files.extend((ROOT/"writing"/f) for f in ("STYLE.md","RUBRICS.md","FIGURES.md","ML.md"))
    else:
        files.extend(p for p in (ROOT/"profiles"/track).glob("*.md")
                     if p.stem not in ("CMP","ATMP") or p.stem == config.get("venue"))
    documents = {f.relative_to(ROOT).as_posix():f.read_text(encoding="utf8") for f in sorted(files)}
    hashes = {k:hashlib.sha256(v.encode()).hexdigest() for k,v in documents.items()}
    try:
        revision = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,timeout=5,
                                           stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.SubprocessError):
        revision = None
    live = mode in ("codex-only","mixed","live")
    roster = ["astra"] if mode=="codex-only" else list(team.MILESTONE_PANEL)
    return dict(version=__version__, revision=revision, project_schema=schema(config), track=track,
                venue=config.get("venue"), mode=mode, routes=routes or {},
                configured_models={k:list(v) for k,v in agents.MODELS.items()} if live else {},
                panel=roster if live else [], writers=list(team.WRITERS) if live and mode!="codex-only" else [],
                ml_article=config.get("ml_article",{}) if track=="machine-learning" else {},
                editorial_stage=config.get("editorial_stage","auto"),
                routing=agents.routing_profile(config),
                project_guidance_supplied=bool(preferences(config,"writer",shared=True)), preference_roles=sorted(WRITERS),
                role_policies={role:sections(role) for role in sorted(TONE)},
                sha256=hashes, documents=documents)


def freeze(folder, config, mode, routes=None):
    """Store policy sources separately from private evidence and reviewer reports."""
    write(folder/"effective-policy.json",effective(config,mode,routes))
