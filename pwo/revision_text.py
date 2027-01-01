"""Conservative source spans for editing a flattened TeX paper in place in a copy."""
import re
from . import prose
from .common import check, nonempty, strings
from .policy import reserved_heading
from .revision_science import ENV, INLINE_PROOF, GRAPHIC, INLINE_ART, assert_preserved

SECTIONS = re.compile(r"\\section\*?\s*(?:\[[^]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}|"
                      r"\\appendix\b|\\(?:begin\{thebibliography\}|bibliography\{|printbibliography\b)")
MACROS = re.compile(r"\\(?:newcommand|renewcommand|def|providecommand|Declare\w+|newenvironment|"
                    r"documentclass|usepackage|input|include|includeonly|author|title|date|affiliation|"
                    r"hypersetup|bibliographystyle|graphicspath|setlength|newtheorem)\b[^\r\n]*")
FIXED = re.compile(r"\\(?:label|[cC]ref|eqref|ref|autoref|cite\w*|begin|end)\*?(?:\[[^]]*\])*\{[^{}]*\}")
HEAD = re.compile(r"\\(?:sub)*section\*?\s*(?:\[[^]]*\])?\{(?:[^{}]|\{[^{}]*\})*\}")
FLOAT = re.compile(r"\\begin\{(figure\*?|table\*?)\}.*?\\end\{\1\}",re.S)
SKIP = re.compile(r"(?<!\\)%[^\n]*|\\iffalse\b.*?\\fi\b|\\begin\{(verbatim|lstlisting)\}.*?\\end\{\1\}",re.S)


def _argument_end(text, start):
    depth = 1
    for i in range(start,len(text)):
        if text[i-1]!="\\":
            depth += int(text[i]=="{")-int(text[i]=="}")
            if not depth:
                return i
    check(False,"Unclosed TeX argument")


def split(tex):
    """Return a lossless ordered partition. Leave structural and administrative spans closed."""
    masked = SKIP.sub(lambda m:" "*len(m[0]),tex)
    doc = re.search(r"\\begin\{document\}",masked)
    end = re.search(r"\\end\{document\}",masked)
    check(doc and end and doc.end()<end.start(),"Use a complete TeX document")
    check(not re.search(r"\\(?:include|input|subfile)\s*\{",masked[doc.end():end.start()]),
          "Use a flattened body for editing")
    bounds = [(0,"!preamble"), (doc.end(),"!front")]
    abstract = re.search(r"\\begin\{abstract\}|\\lettrineabstract\{",masked[doc.end():end.start()])
    first = doc.end()
    if abstract:
        start = first+abstract.end()
        stop = (_argument_end(masked,start) if "lettrine" in abstract[0]
                else masked.find(r"\end{abstract}",start))
        check(start<=stop<end.start(),"Missing end of abstract")
        bounds.extend([(start,"abstract"), (stop,"!after-abstract")])
        first = stop
    supplement = False
    sections = list(SECTIONS.finditer(masked,first,end.start()))
    if sections and sections[0][1]=="Results" and abstract:
        # The Nature opening has no section heading.
        offset = masked.rfind(r"\normalsize",first,sections[0].start())
        if offset>=0:
            bounds.append((offset+len(r"\normalsize"),"introduction"))
    for m in sections:
        if m[0].startswith(r"\appendix"):
            supplement = True
            key = "supplement/guide"
        elif m[1] is None:
            key = "!references"
        else:
            name = " ".join(m[1].lower().split())
            key = ("!"+name if reserved_heading(name) or name in ("references","bibliography")
                   else ("supplement/" if supplement else "")+name)
            check(name and not name.startswith(("!","@","supplement/")),"Ambiguous heading "+name)
        bounds.append((m.start(),key))
    bounds.append((end.start(),"!end"))
    parts = {}
    for (start, key),(stop,_) in zip(bounds,bounds[1:]+[(len(tex),None)]):
        i, name = 1,key
        while name in parts:
            i += 1
            name = key+" #"+str(i)
        parts[name] = tex[start:stop]
    check("".join(parts.values())==tex,"Could not partition manuscript")
    return parts


def resolve(parts, names):
    check(strings(names),"Use a list of section names")
    allowed = {k for k in parts if not k.startswith("!")}
    choices = {"@main":{k for k in allowed if not k.startswith("supplement/")},
               "@supplement":{k for k in allowed if k.startswith("supplement/")}}
    result = set()
    for name in names:
        name = name.lower()
        check(name in allowed or name in choices,"Unknown or protected section "+name)
        result.update(choices.get(name,{name}))
    return result


def apply(parts, changes, allowed):
    """All offsets refer to the approved source. No cascading search and replace."""
    grouped = {}
    check(isinstance(changes,list),"Expected changes array")
    for row in changes:
        check(isinstance(row,dict) and set(row)=={"section","before","after"},"Expected section, before and after")
        name, before, after = row["section"],row["before"],row["after"]
        check(name in allowed,"Edit out of scope: "+str(name))
        check(nonempty(before) and isinstance(after,str) and parts[name].count(before)==1,
              "Expected a unique original span in "+name)
        start = parts[name].index(before)
        grouped.setdefault(name,[]).append((start,start+len(before),after))
    result = parts.copy()
    for key, edits in grouped.items():
        last = len(parts[key])
        for start,stop,text in sorted(edits,reverse=True):
            check(stop<=last,"Overlapping changes in "+key)
            result[key] = result[key][:start]+text+result[key][stop:]
            last = start
    return "".join(result.values())


def eligible(text, transitions):
    """Return offsets of editable paragraphs. Proofs and displays remain opaque."""
    opaque = [*ENV.finditer(text), *INLINE_PROOF.finditer(text)]
    available = {}
    previous = 0
    for boundary in re.finditer(r"\\par\b|\r?\n[ \t]*\r?\n|\Z",text):
        left,end = previous,boundary.start()
        previous = boundary.end()
        para = text[left:end].lstrip()
        start = end-len(para)
        if not para or any(obj.start()<end and start<obj.end() for obj in opaque):
            continue
        if transitions and not (HEAD.search(para) or
                re.search(r"\\(?:begin|end)\{(?:theorem|proof|lemma|corollary|proposition|definition)\*?\}",
                          text[max(start-120,0):start]+text[end:end+120]) or
                not text[end:].strip() or not text[:start].strip()):
            continue
        if len(para.encode()) > 24000 or MACROS.search(para) or text.count(para)!=1:
            continue
        if re.search(r"\\(?:write|begin|end|input|hspace|vspace|footnote)\b",para):
            continue
        masked, _ = prose.protect(para)
        if not re.search(r"[A-Za-z]{3}",masked) or re.search(r"[\\{}$%#&_^]",masked):
            continue
        available[str(start)] = para
    return available


def guard(before, after, allowed, mode, locks=()):
    """Used for externally supplied candidates and live edits alike."""
    a,b = split(before),split(after)
    check([k for k in a if k.startswith("!")] == [k for k in b if k.startswith("!")],
          "Changed protected structural elements")
    check(MACROS.findall(before)==MACROS.findall(after),"Changed macros, metadata or document settings")
    check(list(a)==list(b),"Retain top-level sections. Integrate material inside the selected section.")
    for quote in locks:
        check(nonempty(quote) and before.count(quote)==1 and after.count(quote)==1,
              "Missing or changed protected quotation")
    changed = [k for k in a if a[k]!=b[k]]
    check(set(changed)<=allowed,"Protected section changed: "+str(sorted(set(changed)-allowed)))
    for name in changed:
        x,y = a[name],b[name]
        check(nonempty(y),"Do not erase a section")
        if mode in ("polish","transitions","targeted"):
            assert_preserved(x,y)
            check(prose.protect(x)[1]==prose.protect(y)[1] and FIXED.findall(x)==FIXED.findall(y),
                  "Changed protected formula, command, label or display in "+name)
            check([m[0] for m in ENV.finditer(x)]==[m[0] for m in ENV.finditer(y)],
                  "Changed protected proof or statement in "+name)
            check(INLINE_PROOF.findall(x)==INLINE_PROOF.findall(y),"Changed protected inline proof in "+name)
        if mode=="transitions":
            def rest(s):
                for value in eligible(s,True).values():
                    s=s.replace(value,"")
                return s
            check(rest(x)==rest(y),"Transition edit outside a connecting paragraph in "+name)
        if mode=="figures":
            check(FLOAT.sub("",x)==FLOAT.sub("",y) and
                  [m[1] for m in FLOAT.finditer(x)]==[m[1] for m in FLOAT.finditer(y)],
                  "Figure edits may only replace existing floats")
            check(FIXED.findall(x)==FIXED.findall(y),"Changed reference or environment in a figure edit")
            for prior,updated in zip(FLOAT.finditer(x),FLOAT.finditer(y)):
                if prior[1].startswith("table"):
                    check(prior[0]==updated[0],"A figure revision cannot edit a table")
                else:
                    check(GRAPHIC.findall(prior[0])==GRAPHIC.findall(updated[0])
                          and INLINE_ART.findall(prior[0])==INLINE_ART.findall(updated[0]),
                          "Keep figure filenames and panel bindings")
                    assert_preserved(prior[0],updated[0])
    return changed
