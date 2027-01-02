"""Assemble the Nature article from a scientific outline and independently reviewed passages."""
import re
import shutil
import subprocess
from string import ascii_lowercase
import threading

from .. import displays, hygiene, layout, lengths, paper, provenance, tone
from ..common import Stop, clean_env, check, nonempty, slug, strings, write
from ..mathphys.engine import coauthor, parallel
from ..mathphys.render import text
from ..mathphys.writing import reviewed
from ..policy import reserved_heading
from . import art, style

METRIC = re.compile(r"\{\{([a-z][a-z0-9_-]*)\}\}")
FIGURE = re.compile(r"\[fig:(\d+)\]")


def numerical_results(s):
    """Recognize common notation while still rejecting bare measured values in equations."""
    plain = re.sub(r"\b[123]D\b", "", s)
    plain = re.sub(r"(?<=[A-Za-z)\]}])(?:\^|_)(?:\{[-+]?\d+\}|[-+]?\d+)", "", plain)
    return bool(re.search(r"\d",plain))


def prose(s, packet, order):
    def number(match):
        key = match[1]
        check(key in packet["metrics"], "Unknown metric " + key)
        return packet["metrics"][key]["display"]
    plain = METRIC.sub("", re.sub(r"\[@[a-z][a-z0-9_-]*\]", "", s))
    check(not numerical_results(FIGURE.sub("", plain)) and "[fig:" not in FIGURE.sub("", plain),
          "Bind numerical results to registered metrics in prose")
    value = text(METRIC.sub(number, s), {}, packet["references"], order)
    return FIGURE.sub(lambda m: r"(Fig.~\ref{fig:" + m[1] + "})", value)


def check_passage(key, reply, focus, packet):
    paras = reply.get("paragraphs")
    check(strings(paras) and paras, "Empty section " + key)
    if key == "abstract":
        check(len(paras)==1 and re.match("[A-Z]", paras[0]) and "[@" not in paras[0],
              "Use a single uncited paragraph starting with a capital letter")
        wc = lengths.abstract_words(paras[0])
        check(wc <= lengths.ABSTRACT_MAX,
              f"Abstract is too long ({wc} words; hard limit {lengths.ABSTRACT_MAX}, target 110–165). "
              "Compress or cut elsewhere rather than appending so the abstract stays within 110–165 words.")
    leads = reply.get("leads", [""] * len(paras))
    check(isinstance(leads,list) and len(leads)==len(paras) and all(isinstance(l,str) for l in leads)
          and (not any(leads) or "-" in key), "Align optional run-in headings with paragraphs")
    check(not any(reserved_heading(lead) for lead in leads), "Leave statements to the renderer")
    markers = FIGURE.findall(" ".join(paras))
    expected = focus["figures"] if key.startswith("result-") else []
    check(markers == list(map(str,expected)), "Use only these figure markers in order " +
          ", ".join(f"[fig:{i}]" for i in expected))
    for p in paras:
        check(not tone.has_em_dash(p),
              "Do not use em dashes (— or ---) anywhere in manuscript text; use commas, parentheses, a colon, or separate sentences")
        prose(p,packet,[])
    check(not any(tone.has_em_dash(lead) for lead in leads),
          "Do not use em dashes (— or ---) in run-in headings")
    return paras, leads


def plate(i, fig, packet):
    scene = fig["scene"]
    caption = [r"\textbf{"+paper.escape(scene["title"].rstrip("."))+".}"]
    keys = (k for row in fig["job"]["rows"] for k in row)
    for label,key in zip(ascii_lowercase,keys):
        d = packet["panels"][key]
        legend = scene["panels"][key]["legend"]
        if d.get("kind")=="schematic":
            legend = "Conceptual schematic. " + legend
        elif d.get("kind")=="image":
            legend += " " + d["modality"].rstrip(".") + "."
        elif d.get("kind")=="phase":
            legend += " Phase codes " + ", ".join(f"{i} ({p})" for i,p in enumerate(d["phases"])) + "."
        elif d.get("kind")=="matched":
            legend += " Lines connect observations from the same unit."
        elif d.get("kind")=="distribution":
            legend += " Points show observations. Boxes span the quartiles with medians and whiskers to the furthest data within 1.5 interquartile ranges."
        for field in ("scale","uncertainty"):
            if field in d:
                legend += " " + ("Colour scale, " if field=="scale" else "Band, ") + d[field].rstrip(".")+"."
        caption.append(r"\textbf{"+label+",} "+paper.escape(legend))
    return "\n".join([displays.begin(f"figure-{i}",fig),
                      rf"\includegraphics[width=\linewidth]{{figure-{i}/figure.pdf}}",
                      r"\caption{"+" ".join(caption)+"}", rf"\label{{fig:{i}}}", r"\end{figure}"])


def statements(publication, packet, order):
    """Only the author can attest to access terms, a licence or complete Lean coverage."""
    def field(key, default=None):
        return paper.publication_text(publication, key, default)

    data = field("data_intro", "The data supporting this study are archived at")
    data += " " + paper.publication_url(publication, "data_url") + "."
    if "data_details" in publication:
        data += " " + field("data_details")
    code = field("code_intro", "The analysis and visualization code and experimental protocols are available")
    if "code_licence" in publication:
        code += " under " + field("code_licence")
    code += " at " + paper.publication_url(publication, "code_url") + "."
    verified = publication.get("lean_verified", False)
    check(type(verified) is bool, "Use true or false for publication.lean_verified")
    if verified:
        key = publication.get("lean_reference", "demoura2021lean4")
        check(isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9_-]*", key) and key in packet["references"],
              "Register the cited Lean reference")
        code += (r" All mathematical results presented in the main text and Supplementary Information have been "
                 r"formalized and machine-verified in Lean~4" + text("[@" + key + "]", {}, packet["references"], order)
                 + r". The complete formalization, together with verification instructions and a detailed correspondence "
                 r"between manuscript statements and formal proofs, is available in the \texttt{lean/} directory "
                 r"of the repository.")
    return dict(DATA=data, CODE=code, AI=paper.ai_use_statement(publication))


def compose(article, packet, author, publication=None, record=None):
    order = []
    def paragraphs(key):
        prefix = "" if key == "abstract" else lengths.marker(key) + "\n"
        return prefix + "\n\n".join((r"\paragraph*{"+paper.escape(lead.rstrip("."))+".} " if lead else "")
                           + prose(p,packet,order) for lead,p in
                           zip(article["leads"][key],article["sections"][key]))

    def group(name):
        lines = []
        for key,part in style.units(article["outline"],name).items():
            cmd = r"\section{" if name=="supplements" else r"\subsection*{"
            lines.append(cmd + paper.escape(part["heading"]) + "}")
            lines.append(paragraphs(key))
            if name=="results":
                for i in part["figures"]:
                    lines.append(plate(i,article["figures"][i-1],packet))
            tables = displays.tables_after(article,key,paper.escape)
            if tables:
                lines.append(tables)
        return "\n\n".join(lines)

    fields = dict(TITLE=paper.escape(article["title"]), AUTHOR=paper.escape(author) if author else "",
                  ABSTRACT=paragraphs("abstract"), INTRODUCTION=paragraphs("introduction"),
                  RESULTS=group("results"), DISCUSSION=paragraphs("discussion"), METHODS=group("methods"))
    fields["METHODS"] += "\n" + lengths.marker("body-end")
    publication = {} if publication is None else publication
    fields.update(statements(publication, packet, order))
    fields.update(BYLINE=r"\authorstyle{" + fields["AUTHOR"] + "}", PDFAUTHOR=fields["AUTHOR"], CREATOR="")
    if provenance.enabled(publication):
        check(not author or author == "Offline demonstration", "Resolve human authorship before using AI-only mode")
        fields.update(AUTHOR=paper.escape(", ".join(provenance.authors(record, publication))),
                      BYLINE=provenance.byline(record, publication),
                      PDFAUTHOR=provenance.pdf_author(record, publication), CREATOR=",pdfcreator={Paper Writer Orchestrator}",
                      AI=r"\clearpage" + "\n" + paper.ai_use_statement(publication, record))
    fields.update(GUIDE=paragraphs("supplementary"), SUPPLEMENT=group("supplements"))
    fields["REFERENCES"] = paper.bibliography(order,{k:packet["references"][k] for k in order}) if order else ""
    template = (style.PROFILE/"main.tex.in").read_text(encoding="utf8")
    return re.sub(r"@@([A-Z]+)@@",lambda m: fields[m[1]],template), order


def render(folder, article, packet, author, publication=None, record=None):
    tex, order = compose(article,packet,author,publication,record)
    shutil.copyfile(style.PROFILE/"structure.tex",folder/"structure.tex")
    write(folder/"main.tex",tex)
    write(folder/"citations.json",order)
    for _ in range(3):
        proc = subprocess.run(["pdflatex","-no-shell-escape","-halt-on-error","-interaction=nonstopmode","main.tex"],
                              cwd=folder, env=clean_env(), stdin=subprocess.DEVNULL, timeout=120,
                              capture_output=True,encoding="utf8",errors="replace")
        check(proc.returncode==0, "TeX compilation failed " + proc.stdout[-1200:])
    log = (folder/"main.log").read_text(encoding="utf8",errors="replace")
    check("undefined references" not in log and "undefined citations" not in log, "Unresolved references")
    return ["Review overflowing material in main.pdf."] if "Overfull" in log or "Float too large" in log else []


def outline_for(session,packet,plan):
    task = dict(packet, plan=plan, evidence_kinds=style.EVIDENCE)
    for attempt in range(2):
        outline = session.ask("outline",task)
        try:
            style.validate(outline,len(plan["figures"]))
            return outline,style.evidence_map(outline,packet,plan)
        except (Stop, TypeError, KeyError) as error:
            if attempt:
                raise
            task.update(previous=outline,repair=str(error))


def design(session, packet, data, folder):
    """The director can illustrate a sourced mechanism, never synthesize observations."""
    target = packet["target"]
    task = dict(packet, section_budget=lengths.nature_plan(target))
    sources = set(data) | set(packet["metrics"]) | set(packet["documents"])
    for attempt in range(3):
        plan = session.ask("director",task)
        write(folder/"plan.json",plan)
        try:
            if nonempty(plan.get("gap")):
                raise Stop(plan["gap"])
            check(nonempty(plan["title"]) and nonempty(plan["story"]), "Missing article thesis")
            check(not tone.has_em_dash(plan["title"]), "Do not use em dashes in the article title")
            additions = {}
            drawings = plan.get("schematics",{})
            check(isinstance(drawings,dict),"Key conceptual illustrations by panel ID")
            for key,d in drawings.items():
                check(slug(key) not in sources and isinstance(d,dict) and
                      set(d)=={"source","description","steps","links"} and d["source"] in sources,
                      "Use a new ID and cite a registered source for each conceptual drawing")
                additions[key] = dict(d,kind="schematic")
            combined = {**data, **art.validate(additions)}
            jobs = art.layout(plan,combined)
            check(set(additions)<={k for job in jobs for row in job["rows"] for k in row},
                  "Use each proposed schematic in the plan")
            return plan,dict(packet,panels={**packet["panels"],**additions}),combined
        except (Stop,KeyError,TypeError) as error:
            if attempt==2:
                return None,[f"Revise the figure plan. {error}"],None
            task.update(previous=plan,repair=str(error))


def _abstract_body_digest(body):
    """Compact body digest for abstract drafting: full intro/discussion, framing for middle sections."""
    if not isinstance(body, dict):
        return body
    result = {}
    for key, paras in body.items():
        if key in ("introduction", "discussion") or not isinstance(paras, list):
            result[key] = paras
        else:
            result[key] = dict(opening=paras[0] if paras else "", closing=paras[-1] if paras else "")
    return result


def build(session, packet, data, folder, *, defer_polish=False):
    from .. import milestones
    target = packet["target"]
    guidance = milestones.brief(session.root,folder,session.cfg,"nature-portfolio",session.mode,
        question=session.cfg.get("brief",""),venue=target,audience="Scientists in related fields")
    design_input = dict(packet,structural_guidance=guidance) if guidance else packet
    plan,context,data = design(session,design_input,data,folder)
    if plan is None:
        return None,context
    # The final provenance render receives the same contextual panel descriptions.
    packet["panels"] = context["panels"]
    jobs = plan["figures"]
    budget = lengths.nature_plan(target, len(jobs))
    packet = dict(packet, section_budget=budget)
    if guidance:
        packet["structural_guidance"] = guidance
    outline,findings_map = outline_for(session,packet,plan)
    write(folder/"outline.json",outline)
    write(folder/"finding-evidence.json",findings_map)
    paper_dir = folder/"paper"
    keys = {f"figure-{i}":j for i,j in enumerate(jobs,1)}
    colours = art.encodings({k:data[k] for job in jobs for row in job["rows"] for k in row})
    write(folder/"figure-encodings.json",dict(palette=art.PALETTE,markers=art.MARKERS,slots=colours))
    figs = parallel(keys,lambda key: art.make(session,paper_dir/key,keys[key],data,target,
                                             packet["objections"],colours=colours))
    targets, reviews, sections, leads = {}, {}, {}, {}
    for key,item in figs.items():
        targets[key] = dict(target=target,job=item["job"],scene=item["scene"],
                            data={k:data[k] for k in item["scene"]["panels"]})
        reviews[key] = item["review"]
    context = dict(packet,plan=plan,outline=outline,captions=[item["scene"] for item in figs.values()])

    def passage(key, focus, body):
        if key == "abstract":
            drop = ("documents", "source_reviews", "literature_search",
                    "prior_draft_for_revision", "challenges", "retrospective", "overflow_context")
            trimmed = {k: v for k, v in context.items() if k not in drop}
            prior_draft = context.get("prior_draft_for_revision")
            if isinstance(prior_draft, dict) and isinstance(prior_draft.get("abstract"), str):
                trimmed["prior_abstract"] = prior_draft["abstract"]
            base = dict(trimmed, kind=key, focus=focus, allocation=lengths.nature_unit(budget, key, outline))
        else:
            base = dict(context, kind=key, focus=focus, allocation=lengths.nature_unit(budget, key, outline))
        if key.startswith("result-") or key in ("abstract","discussion"):
            base["evidence_kinds"] = style.EVIDENCE
        if key in ("introduction","discussion"):
            from ..framing import LENSES
            base["literature_focus"] = LENSES[key]
            if key == "discussion":
                base["opening"] = body["introduction"]
                base["actual_findings"] = {k:body[k] for k in findings_map}
        if key == "abstract":
            full_task = dict(base, body=body)
            if hasattr(session, "has_cached") and session.has_cached("write", full_task, model="astra"):
                task = full_task
            else:
                task = dict(base, body=_abstract_body_digest(body))
        else:
            task = dict(base, body=body)
        for attempt in range(3):
            reply = coauthor(session, "write", task, lead="astra" if key in ("abstract","discussion") else "neon")
            try:
                paras, headings = check_passage(key,reply,focus,packet)
            except Stop as error:
                if attempt==2:
                    raise
                task.update(previous=reply,repair=str(error))
                continue
            wc = lengths.abstract_words(paras) if key == "abstract" else lengths.words([*paras, *headings])
            review_task = dict(base, section=paras, leads=headings, passage_words=wc)
            review = reviewed(session.ask("review",review_task))
            write(folder/"passes"/f"{key}-{attempt}.json",dict(section=paras,leads=headings,review=review))
            if review["verdict"]=="PASS":
                break
            task.update(previous=reply,repair=review)
            if key == "abstract":
                task.pop("body", None)
        return paras,headings,review_task,review

    def stage(parts,body):
        for key,value in parallel(parts,lambda k: passage(k,parts[k],body)).items():
            sections[key],leads[key],targets[key],reviews[key] = value

    # Write the evidence first. Interpret only findings that survived section review.
    findings = style.units(outline,"results")
    stage(findings,{})
    results = sections.copy()
    stage({"introduction":dict(purpose="Frame the discovery and the unresolved question.")},results)
    stage({"discussion":dict(purpose="Interpret the evidence and return to the opening.")},sections.copy())
    argument = sections.copy()
    stage(style.units(outline,"methods"),results)
    stage(style.units(outline,"supplements"),sections.copy())
    stage({"supplementary":dict(purpose="Explain how the completed supplementary argument supports the main finding.")},
          {k:[v[0],v[-1]] for k,v in sections.items()})
    stage({"abstract":dict(purpose="State the central discovery and the change it enables.")},argument)
    author = "Offline demonstration" if session.mode=="example" else session.cfg.get("author","")
    article = dict(title=plan["title"], story=plan["story"], outline=outline, sections=sections,
                   leads=leads, figures=list(figs.values()))
    if defer_polish:
        article["deferred_polish"] = True
    if session.cfg.get("manuscript_tables"):
        anchors = {k for group,_ in style.GROUPS for k in style.units(outline,group)}
        article["tables"] = displays.register(session.cfg,anchors)
    warnings = []
    assets = displays.Assets()

    def preview(state):
        candidate, _, _ = state
        for i,fig in enumerate(candidate["figures"],1):
            assets.sync(paper_dir/f"figure-{i}","figure.pdf",fig["asset"])
        report = lengths.nature_report(budget, outline, candidate["sections"], candidate["leads"])
        write(paper_dir/"section-budget.json", report)
        warnings[:] = render(paper_dir, candidate, packet, author, session.cfg.get("publication"))
        if not (paper_dir/"main.pdf").is_file():
            return None
        log = (paper_dir/"main.log").read_text(errors="replace")
        starts = lengths.pages(log)
        end = starts.pop("body-end")
        check(set(starts) == set(candidate["sections"]) - {"abstract"}, "Missing Nature section positions")
        return dict(starts=dict(abstract=1, **starts), main_end=end, budget=report,
                    displays=displays.catalog(displays.pages(log),displays.journal_items(state)),
                    oversized=displays.oversized(log),
                    supplement=[k for k in starts if k.startswith("supplementary")], warnings=list(warnings))

    revise_lock = threading.Lock()

    def revise(state, key, feedback, images):
        candidate, local, reports = state
        with revise_lock:
            old = local[key]
        before = old["section"]
        task = dict(old, previous=dict(paragraphs=before, leads=old["leads"]), layout_feedback=feedback)
        reply = session.ask("write", task, model="astra" if key in ("abstract","discussion") else "neon",
                            image=images)
        paras, headings = layout.validate_edit(check_passage, key, reply, old["focus"], packet)
        layout.validate_edit(layout.preserve, before, paras)
        if any(old["leads"]) or any(headings):
            layout.validate_edit(layout.preserve, [" ".join(old["leads"])], [" ".join(headings)])
        if paras == before and headings == old["leads"]:
            return False
        wc = lengths.abstract_words(paras) if key == "abstract" else lengths.words([*paras, *headings])
        target_task = dict(old, section=paras, leads=headings, passage_words=wc)
        review = reviewed(session.ask("review",dict(target_task, previous=before, layout_feedback=feedback)))
        if review["verdict"] != "PASS":
            raise layout.UnsafeEdit(review["assessment"])
        with revise_lock:
            candidate["sections"][key], candidate["leads"][key] = paras, headings
            local[key], reports[key] = target_task, review
        return True

    def prepare(key, item, previous):
        if "scene" in item:
            def graphic(fig):
                return fig["job"]["rows"], {k:p["title"] for k,p in fig["scene"]["panels"].items()}
            if graphic(item) == graphic(previous):
                art.scene_check(item["job"],item["scene"],data)
                return
            files = ("figure.pdf","figure.svg","figure.png","source-data.csv","panel-sources.json")
            item["asset"] = assets.stage(paper_dir/key,files,
                lambda dest: art.draw(dest,item["job"],item["scene"],data,
                                      inputs=session.root/"inputs",colours=colours))

    def evidence(key,item):
        if "scene" not in item:
            return item["source"]
        return {k:packet["panels"][k] for k in item["scene"]["panels"]}

    repair = displays.journal(session,prepare,evidence)
    judge = None if defer_polish else layout.journal_judge(session)
    (article, targets, reviews), issues = layout.refine(paper_dir, (article, targets, reviews), preview,
                                                       judge, revise, repair,
                                                       parallel_sections=True)
    for i,fig in enumerate(article["figures"],1):
        if "layout_review" in fig:
            key = f"figure-{i}"
            reviews[key] = fig["review"] = displays.journal_review(fig)
            targets[key].update(scene=fig["scene"],job=fig["job"])
            write(paper_dir/key/"scene.json",fig["scene"])
            write(paper_dir/key/"review.json",reviews[key])
            plan["figures"][i-1] = fig["job"]
    if any("layout_review" in fig for fig in article["figures"]):
        write(folder/"plan.json",plan)
        for task in targets.values():
            if "captions" in task:
                task.update(captions=[f["scene"] for f in article["figures"]],plan=plan)
    sections, leads = article["sections"], article["leads"]
    reader = session.ask("reader",dict(target=target,title=plan["title"],abstract=sections["abstract"],
                                       introduction=sections["introduction"]))
    check(all(nonempty(reader[k]) for k in ("claim","consequence","uncertainty")), "Incomplete first reading")
    report = lengths.nature_report(budget, outline, sections, leads)
    write(paper_dir/"section-budget.json", report)
    totals = report["totals"]
    targets["balance"] = dict(target=target,outline=outline,words=totals,reader=reader,
                              section_budget=report,discussion=sections["discussion"],
                              evidence_kinds=style.EVIDENCE,
                              transitions={k:[v[0][:450],v[-1][-450:]] for k,v in sections.items()})
    reviews["balance"] = reviewed(session.ask("balance",targets["balance"],model="opus"))
    article.update(reader=reader, words=totals)
    write(folder/"article.json",article)
    write(folder/"reviews.json",reviews)
    write(folder/"targets.json",targets)
    edits = [f"{key} – {e}" for key,row in reviews.items() for e in row["edits"]]
    hygiene_edits = []
    tex_path = paper_dir / "main.tex"
    if tex_path.is_file():
        plot_pdfs = [paper_dir / f"figure-{i}" / "figure.pdf" for i in range(1, len(article["figures"]) + 1)
                     if (paper_dir / f"figure-{i}" / "figure.pdf").is_file()]
        hygiene_report = hygiene.audit(tex_path.read_text(encoding="utf8"),
                                       abstract=sections["abstract"][0], figure_pdfs=plot_pdfs)
        write(folder / "hygiene.json", hygiene_report)
        if session.mode != "example":
            hygiene_edits = hygiene_report["blockers"]
    else:
        abs_check = hygiene.check_abstract_length(sections["abstract"][0])
        if session.mode != "example" and abs_check["blocker"]:
            hygiene_edits = [abs_check["blocker"]]
    if len(sections["discussion"]) < 3:
        edits.append("Develop limitations, next tests and the forward-looking implication in Discussion.")
    return article, edits + hygiene_edits + warnings + issues
