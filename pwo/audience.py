"""Independent readings of one frozen manuscript, followed by a communication diagnosis."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import embedded, inline_figures, policy, release, revision_visual, skim
from .common import Stop, check, digest, nonempty, read, strings, write
from .revision_science import GRAPHIC, INLINE_ART, INLINE_PROOF, clean
from .revision_text import FLOAT, SECTIONS, _argument_end


LENSES = {
    "title": "You have the title and any available graphical abstract. Give your first impression.",
    "figures": "Read only the abstract, main figures and captions. Distinguish visual evidence from claims.",
    "main": "Read the main article. What can a reader conclude without the supplement?",
    "statements": "As a mathematician read just the definitions, assumptions and statements. Proofs are hidden.",
    "expert": "Read the full scientific article as a skeptical expert. Test the strongest competing explanation.",
    "adjacent": "As a scientist in a neighboring field, read the opening and discussion. Explain them plainly.",
}
READ = """
Reconstruct what you would tell a colleague after one reading. Use only the supplied evidence.
Report what is unclear or impossible to infer. Never fill a gap with outside knowledge. Return
nonempty strings before (what was previously possible or unresolved), result (what changed),
consequence (what can now be understood or done), limits (conditions, uncertainty and what
you could not see), recall (the one concrete point you would remember), confidence (HIGH,
MEDIUM or LOW) and quote (one distinctive verbatim passage from your supplied text, preserving
LaTeX, ideally at least 20 characters). Use the complete title for a short title. Return
images_seen as an array of IDs of the attached images you actually inspected, in order, or [].
An unavailable graphic or a caption is never an inspected image. Keep the report under 250 words."""

ROUTES = {"CLEAR":"KEEP", "COMMUNICATION":"EDIT", "UNDERUSED":"CONSOLIDATE", "LIMITATION":"REASSESS"}
CHAIR = """
Chair an independent comparison. The evidence in the manuscript controls over votes or intent.
You have the readers' observations, not their image attachments. Evaluate whether a reader
can remember a specific defensible change, why it matters and where it stops. Test whether
the same account could describe a rival paper by swapping a method name or number. Compare
the strongest result to what readers actually retained. Give weight to dissent. Distinguish
an expected omission in a restricted view from an actual distortion, including scope inflation.
Do not penalize absent or unavailable material in a restricted packet. Never demand that
the title carry the whole argument. Avoid marketing, inflated claims and additional research.
Return these JSON fields.
* before, result, consequence, limits, recall and distinction are nonempty strings describing
  the defensible account, likely remembered point and distinction from the nearest alternative.
* comparisons is an object keyed by EVERY completed reader ID. Each value has status
  (MATCH, EXPECTED_LIMIT, LOSS or CONFLICT), reason (compare the reading with the evidence,
  name any disagreement and explain its significance), and quote from the manuscript.
* diagnosis is CLEAR if readers can recover the distinctive result, COMMUNICATION if a
  specific wording, order or visual repair suffices, UNDERUSED if a specific existing result
  or comparison must be brought into the argument, LIMITATION if the evidence itself limits
  the contribution even with the strongest honest presentation. Separate absent evidence
  from a failed reading. Never infer a scientific limitation just from an unmemorable title.
* reason explains the diagnosis and competing explanations. quote anchors it to the actual
  result or limitation. All quotes must be distinctive continuous verbatim scientific text
  from the manuscript body, at least 20 characters, preserving case and LaTeX.
* confidence is HIGH, MEDIUM or LOW. recommendation is a specific next step. For LIMITATION
  advise reassessing venue or scope. New exploration would need separate authorization.
* tasks is an array of mandatory, localized editorial actions using only the present evidence
  for COMMUNICATION or UNDERUSED. For CLEAR or LIMITATION return []. Never order a new study,
  proof, consultation, search or venue change. Optional advice goes only in recommendation."""

ABSTRACT = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}|\\(?:lettrine)?abstract\s*\{", re.S)
PROOF = re.compile(r"\\begin\{(proof\*?)\}.*?\\end\{\1\}", re.S)
STATEMENT = re.compile(r"\\begin\{((?:theorem|lemma|proposition|(?:rank)?corollary|definition|"
                       r"assumption|conjecture|heuristic)\*?)\}.*?\\end\{\1\}", re.S)
SUPPLEMENT = re.compile(r"\\(?:appendix\b|begin\{(?:appendices|supplement\w*)\}|"
                        r"(?:part|section|chapter)\*?\s*(?:\[[^]]*\]\s*)?\{\s*"
                        r"(?:appendix|appendices|supplement(?:ary|al)?(?:\s+(?:information|material))?)\b)", re.I)
TIKZ = re.compile(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", re.S)
GRAPHICAL = re.compile(r"\\begin\{graphicalabstract\}.*?\\end\{graphicalabstract\}", re.S)
BIB = re.compile(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}",re.S)


def _artwork(first, body, supplement):
    """Give a graphical abstract its own slot. Never promote a numbered figure to that slot."""
    opening = FLOAT.sub("", first)
    if any(pattern.search(opening) for pattern in (GRAPHIC, INLINE_ART, TIKZ)):
        yield "opening", opening, ""
    for group, name in ((body,"figure"), (supplement,"supplement")):
        figures = (m for m in FLOAT.finditer(group) if m[1].startswith("figure"))
        for i, m in enumerate(figures, 1):
            yield f"{name}-{i}", m[0], "\n".join(skim._arguments(m[0], "caption"))


def _extract(tex):
    tex = tex.replace("\r\n","\n")
    text = clean(embedded.prose(tex)).partition(r"\end{document}")[0]
    text = re.sub(r"\\begin\{comment\}.*?\\end\{comment\}", "", text, flags=re.S)
    for m in reversed(list(re.finditer(r"\\thanks\s*\{",text))):
        text = text[:m.start()]+text[_argument_end(text,m.end())+1:]
    title = next(skim._arguments(text,"title"),"").strip()
    article = policy.review_text(text.split(r"\begin{document}",1)[-1])
    bibliography = BIB.findall(article)
    article = BIB.sub("",article)
    graphical = GRAPHICAL.findall(article)
    article = GRAPHICAL.sub("",article)
    # Exclude bylines and front matter before the abstract, including the Nature title block.
    match = ABSTRACT.search(article)
    abstract = ""
    if match:
        end = match.end() if match[1] is not None else _argument_end(article,match.end())+1
        abstract = match[1] if match[1] is not None else article[match.end():end-1]
        article = article[end:]
    else:
        article = re.sub(r"\\(?:author|date|title)\s*\{[^{}]*\}", "", article)
    main, supplement = article, ""
    split = SUPPLEMENT.search(article)
    if split:
        main, supplement = article[:split.start()], article[split.start():]
    sections = list(SECTIONS.finditer(main))
    first = main[:sections[0].start()] if sections else main
    art = list(_artwork("\n".join([*graphical,first]),main,supplement))
    opening = discussion = ""
    if sections and sections[0][1] == "Results" and r"\normalsize" in first:
        opening = first.rsplit(r"\normalsize",1)[-1]
    for i, heading in enumerate(sections):
        name = heading[1] or ""
        block = main[heading.start():sections[i+1].start() if i+1<len(sections) else None]
        if re.search(r"\bintroduction\b", name, re.I):
            opening = block
        elif re.search(r"\b(?:discussion|conclusions?|interpretation|outlook)\b", name, re.I):
            discussion += "\n"+block

    def prose(*parts):
        value = "\n".join(p.strip() for p in parts if p.strip())
        return GRAPHIC.sub("", INLINE_ART.sub("", TIKZ.sub("",value))).strip()

    statements = INLINE_PROOF.sub("",PROOF.sub("",main+"\n"+supplement))
    claims = [m[0] for m in STATEMENT.finditer(statements)]
    captions = [cap for key,_,cap in art if key.startswith("figure-")]
    adjacent = FLOAT.sub("",opening+"\n"+discussion)
    views = dict(title=title, figures=prose(abstract,*captions), main=prose(title,abstract,main),
                 statements=prose(*claims), expert=prose(title,abstract,main,supplement,*bibliography),
                 adjacent=prose(title,abstract,adjacent))
    missing = [key for key,value in (("title",title),("abstract",abstract),("introduction",opening),
                                      ("discussion",discussion)) if not value.strip()]
    return views, art, missing, prose(abstract,main,supplement)


def _imported(paper, key, target):
    """An imported review has an anonymized source and separately pinned, detached plots."""
    snap = paper.parent.parent
    inputs = snap.parent/"inputs.json"
    if (snap.name!="snapshot" or paper!=snap/"paper/main.tex" or not inputs.is_file()
            or not (snap/"manuscript.json").is_file() or key.startswith("supplement")):
        return False
    pins = read(inputs).get("snapshot",{})
    name = {"opening":"narrative/opening.png", "figure-1":"narrative/figure.png"}.get(
        key, "figures/"+key+".png")
    if name not in pins or pins.get("paper/main.tex")!=digest(paper):
        return False
    src = snap/name
    check(src.resolve()==src and digest(src)==pins[name], "Changed detached import figure")
    revision_visual._png(target.parent,src,target)
    return True


def _render(tex, paper, key, token, target):
    """Only isolated graphics. Never attach a manuscript PDF, page preview or sibling directory."""
    work = target.parent
    item = work/"source.pdf"
    if paper and _imported(paper,key,target):
        return
    if INLINE_ART.fullmatch(token):
        embedded.restore(tex.replace("\r\n","\n"),INLINE_ART.fullmatch(token)[1],item)
    elif paper and GRAPHIC.fullmatch(token):
        # Validate just this reference. An unavailable panel must not disqualify unrelated ones.
        check(not re.search(r"\b(?:page|trim|viewport)\s*=",token),"Cropped source requires an isolated figure")
        files = release._assets(paper,token,include_pdf=False)
        source = next(path for path in files.values() if path!=paper)
        check(not re.fullmatch(r"page-\d+",source.stem,re.I),"Page previews are not isolated artwork")
        item = item.with_suffix(source.suffix.lower())
        shutil.copyfile(source,item)
    elif paper and TIKZ.fullmatch(token) and not key.startswith("supplement"):
        pdf = paper.with_suffix(".pdf")
        check(pdf.is_file() and pdf.resolve()==pdf and pdf.stat().st_mtime_ns>=paper.stat().st_mtime_ns,
              "No current PDF to crop")
        # Use the existing single-column cropper. Reject a crop with no preceding prose
        # because it could expose the page header, neighboring text or another figure.
        region = inline_figures.render(pdf,1000,{key:target})[key]
        check(region["top"]>2, "Ambiguous inline artwork")
        return
    else:
        raise Stop("No isolated artwork")
    revision_visual._png(work,item,target)


def _images(tex, paper, art, folder):
    images, unavailable = {}, []
    for key,source,_ in art:
        tokens = [m[0] for m in re.finditer(
            "|".join(p.pattern for p in (GRAPHIC, INLINE_ART, TIKZ)),source,re.S)]
        for i,token in enumerate(tokens or [""],1):
            name = key if len(tokens)<=1 else f"{key}-{i}"
            path = folder/name/"image.png"
            path.parent.mkdir()
            try:
                _render(tex,paper,key,token,path)
            except (Stop, ValueError, OSError, ImportError, subprocess.SubprocessError):
                unavailable.append(name)
            else:
                images[name] = path
    return images, unavailable


def _included(role, key):
    return (role=="expert" or role=="main" and not key.startswith("supplement") or
            role=="title" and key.startswith("opening") or role=="figures" and key.startswith("figure-"))


def _packet(role, text, images, unavailable):
    return dict(text=text, images={k:digest(v) for k,v in images.items() if _included(role,k)},
                unavailable=[k for k in unavailable if _included(role,k)])


def _anchor(quote, text, original, minimum):
    value = " ".join(quote.split())
    check(len(value)>=minimum and value in " ".join(text.split()) and value in original,
          "Copy a distinctive verbatim quotation from the assigned manuscript material")


def _account(row):
    skim._required(row,("before","result","consequence","limits","recall","confidence","quote"))
    check(row["confidence"] in ("LOW","MEDIUM","HIGH"), "Invalid reading confidence")


def _comparison(row, readers, body, original):
    _account(row)
    skim._required(row,("diagnosis","reason","recommendation","distinction"))
    check(row["diagnosis"] in ROUTES and strings(row.get("tasks")) and
          bool(row["tasks"])==(row["diagnosis"] in ("COMMUNICATION","UNDERUSED")),
          "Only communication or consolidation problems require a specific editorial task")
    _anchor(row["quote"],body,original,20)
    comparisons = row.get("comparisons")
    check(isinstance(comparisons,dict) and comparisons.keys()==readers.keys(),"Compare every completed reader")
    for item in comparisons.values():
        skim._required(item,("status","reason","quote"))
        check(item["status"] in ("MATCH","EXPECTED_LIMIT","LOSS","CONFLICT"),"Invalid reader comparison")
        _anchor(item["quote"],body,original,20)
    if row["diagnosis"]=="CLEAR":
        check(all(item["status"] in ("MATCH","EXPECTED_LIMIT") for item in comparisons.values()),
              "Resolve material reader disagreements before passing the article")


def _intent(intent):
    # A plan, history, editorial preferences and prior votes are never evidence. Only a
    # supplied scientific description can go to the chair after all blind readings finish.
    keys = ("question","thesis","gap","contribution","result","consequence","scope")
    return {k:intent[k] for k in keys if isinstance(intent,dict) and nonempty(intent.get(k))}


def audit(root, output, tex, track, mode, intent, *, paper=None, config=None):
    """Inspect a scheduled milestone. Never invoke an editor, researcher or venue selector."""
    from . import agents
    check(mode in ("offline","fixture","example","codex-only","mixed","live"),"Unknown audience mode")
    live = mode in ("codex-only","mixed","live")
    sha = hashlib.sha256(tex.encode()).hexdigest()
    original = " ".join(tex.split())
    views, art, missing, body = _extract(tex)
    if paper is not None:
        paper = Path(paper).absolute()
        check(paper.resolve()==paper and paper.is_file() and digest(paper)==sha,
              "Use the matching manuscript for audience figures")
    result = dict(manuscript=sha, track=track, mode=mode, status="NOT CHECKED", route="KEEP",
                  confidence="NOT CHECKED", tasks=[], missing=missing, readers={}, models={}, views={})
    lean_ext = (mode in ("mixed", "live") and agents.routing_profile(config) == "lean-external")
    models = dict.fromkeys(views, "neon" if lean_ext else "astra")
    models.update(statements="astra-math",expert="astra-math")
    if mode!="codex-only" and not lean_ext:
        models["adjacent"] = "opus"
    with tempfile.TemporaryDirectory() as temp:
        images, unavailable = _images(tex,paper,art,Path(temp)) if live else ({},[])
        packets = {}
        for role, text in views.items():
            packet = _packet(role,text,images,unavailable)
            result["views"][role] = dict(sha256=hashlib.sha256(text.encode()).hexdigest(),
                images=packet["images"], unavailable=packet["unavailable"],
                unchecked=[] if live else [k for k,_,_ in art if _included(role,k)],
                status="NOT CHECKED" if text else "NOT APPLICABLE" if role=="statements" else "MISSING")
            if text:
                packets[role] = packet

        def review(role):
            packet = packets[role]
            def validate(row):
                _account(row)
                _anchor(row["quote"],packet["text"],original,min(12,len(" ".join(packet["text"].split()))))
                check(row.get("images_seen")==list(packet["images"]), "Confirm exactly the attached figure IDs")
            return skim.call(root,models[role],"reader","audience-"+role,LENSES[role]+READ,
                dict(track=track,**packet),
                {"text":(135_000,"Retain verbatim statements, prior situation, change, consequences and limits.")},
                validate, images=[images[k] for k in packet["images"]])

        if live:
            check(body and "expert" in packets,"Missing scientific article for audience review")
            with ThreadPoolExecutor(3) as pool:
                result["readers"] = dict(zip(packets,pool.map(review,packets)))
            for role in packets:
                result["views"][role]["status"] = "READ"
                result["models"][role] = models[role]
    if live:
        chair = "astra-math" if mode=="codex-only" else "opus"
        result["models"]["chair"] = chair
        readers = result["readers"]
        assessment = skim.call(root,chair,"alignment","audience-chair",CHAIR,
            dict(track=track, manuscript=views["expert"], intent=_intent(intent), readers=readers,
                 views=result["views"],
                 missing=missing, unavailable=unavailable),
            {"manuscript":(128_000,"Keep verbatim result passages, competing explanations and limitations."),
             "intent":(20_000,"Retain intended scientific claims and scope.")},
            lambda row:_comparison(row,readers,body,original))
        route = ROUTES[assessment["diagnosis"]]
        status = ("REVISE" if assessment["tasks"] else
                  "ADVISORY" if route=="REASSESS" or missing or unavailable else "PASS")
        result.update(status=status, route=route, confidence=assessment["confidence"],
                      assessment=assessment, tasks=assessment["tasks"])
    if paper:
        check(digest(paper)==sha,"Manuscript changed during audience review")
    write(output/"audience-review.json",result)
    return result
