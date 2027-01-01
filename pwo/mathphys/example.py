"""A scripted exposition and proof pipeline test. No novelty or publication claim."""
QUESTION = "When does a sequence of updates preserve an observable?"
CLAIMS = [
    dict(id="step", kind="lemma", depends=[],
         statement=r"Let $X$ and $Y$ be sets, $q:X\to Y$ and $T:X\to X$. If $q(Tz)=q(z)$ for every $z\in X$, then $q(T(Tx))=q(Tx)$ for every $x\in X$.",
         proof=r"Evaluate the hypothesis at $z=Tx$."),
    dict(id="pair", kind="theorem", depends=["step"],
         statement=r"Under the hypotheses of [[step]], two successive updates preserve the observable. For every $x\in X$ one has $q(T(Tx))=q(x)$.",
         proof=r"By [[step]] the first expression equals $q(Tx)$. The original hypothesis identifies this value with $q(x)$.")]


def answer(role, p):
    if role=="companion-scout":
        from .. import companions
        return companions.fixture(p)
    if role == "layout":
        return dict(pages=list(map(int, p["pages"])), issues=[])
    if role == "intake":
        return dict(question=QUESTION, reason="Scripted example.", stage="idea", route="explore")
    if role == "branch":
        row = dict(direction=p["lens"], statement=QUESTION, work="Compare the observable at successive states.",
                   obstacle="The premise must apply at the intermediate state.", test="Substitute the first update.",
                   impact="Explain forward invariance of a level set.")
        if p["lens"].startswith("computational") and p["execute"]:
            row["numerical"] = dict(n=16, metrics={"gap":"Energy difference for a sign flip"},
                source="function run({n,rng}){return Array.from({length:n},()=>{let x=rng();return {gap:(-x)**2-x*x}})}")
        return row
    if role == "investigate":
        return dict(work="Substitution is enough.", risk="Local equality alone fails.", impact=2, fit=5,
                    implication="Check the full orbit.")
    if role == "synthesis":
        return dict(thesis=QUESTION, selection="Direct substitution", deferred="Stochastic updates",
                    next="Test locality.", ready=True, reason="Known didactic example.", claims=CLAIMS)
    if role == "audit":
        return dict(verdict="PASS", findings="Scripted review only.", tasks=[],
                    claims={k:"Scripted." for k in p["claims"]})
    if role == "architect":
        rhs = "q (T x)" if p["name"] == "mp_step" else "q x"
        return dict(type="∀ (X Y : Type) (q : X → Y) (T : X → X), (∀ z, q (T z) = q z) → ∀ x, q (T (T x)) = " + rhs,
                    blocked=False, reason="Arbitrary types and a total map.")
    if role in ("formalizer", "debugger"):
        # Deliberately exercise a failed attempt and independent repair.
        term = ("h (T x)" if p["name"] == "mp_step" else
                "rfl" if role == "formalizer" else "Eq.trans (mp_step X Y q T h x) (h x)")
        return dict(term="fun X Y q T h x => " + term, reason="Apply the invariant twice.")
    if role == "equivalence":
        return dict(exact=True, reason="Scripted type correspondence for the teaching example.")
    if role == "outline":
        return dict(title="A conserved observable under repeated updates", rationale="One substitution and its consequence.",
                    keywords=["discrete dynamics", "conservation laws", "level sets"],
                    notation="T updates a state and q observes it.", conclusion=True, appendices=[], central_claims=["pair"],
                    sections=[dict(heading="The intermediate state", purpose="Propagate equality.", claims=["step"]),
                              dict(heading="Conservation over two steps", purpose="Compose the two equalities.", claims=["pair"])])
    if role == "reader":
        return dict(question=QUESTION, claim="Two steps preserve q.", scope="Invariance everywhere.",
                    consequence="Repeated updates preserve the observation.", uncertainty="Scripted example.")
    if role in ("review","figure-review","alignment"):
        return dict(verdict="PASS", assessment="Scripted review only.", improvement="Keep the order of updates.", edits=[])
    if role == "transitions":
        return dict(edits=[])
    if role == "director":
        return dict(reason="Compare time evolution with observation.",
                    figures=[dict(section=1, claim="step", purpose="Two successive updates."),
                             dict(section=2, claim="pair", purpose="One value on the orbit.")])
    if role == "figure":
        second = p["job"]["section"] == 2
        nodes = [dict(x=x,y=3,label=l) for x,l in zip([1,5,9], ["$x$", "$Tx$", "$T(Tx)$"])]
        if second:
            return dict(nodes=[dict(x=2,y=.2,label="$-v$",style="label"),
                               dict(x=8,y=.2,label="$v$",style="label"),
                               dict(x=6.3,y=3.5,label="$q=v^2$",style="label")], edges=[],
                        paths=[dict(kind="line",points=[[1,.75],[9,.75]]),
                               dict(kind="line",points=[[5,.75],[5,4.8]]),
                               dict(kind="curve",points=[[1,4.75],[2.3333,2.08333],[3.6667,.75],[5,.75]]),
                               dict(kind="curve",points=[[5,.75],[6.3333,.75],[7.6667,2.08333],[9,4.75]]),
                               dict(kind="dashed",points=[[2,.75],[2,3],[8,3],[8,.75]])],
                        lead="Velocity reversal exchanges points on a common level set.",
                        caption="A schematic graph of a quadratic observable. A horizontal line meets the graph at opposite velocities.")
        return dict(nodes=nodes, edges=[[0,1,"arrow"],[1,2,"arrow"]],
                    lead="The middle state plays two roles.",
                    caption="Each arrow applies the same update. The first output becomes the next input.")
    paragraphs = {
        "abstract":["A measurement can remain constant while the underlying state changes. "
                    "We examine when a conservation law for a single update can be used twice. "
                    "The key is that the law must still apply at the intermediate state. "
                    "Velocity reversal illustrates the distinction between a conserved quantity and a stationary state."],
        "introduction":["Reversing a particle's velocity changes its direction of motion while leaving its kinetic energy "
                        "unchanged. A measurement of energy alone therefore gives little information about the state "
                        "from which the next step begins. Predicting the next reading therefore depends on "
                        "which states obey the conservation law.",
                        "Agreement at a single initial state would leave the next step unconstrained. "
                        "A conservation law valid throughout the state space resolves the difficulty. "
                        "We isolate the point at which this stronger hypothesis enters the argument."],
        "step":["Write $T$ for one time step and $q$ for the observable. Starting from $x$, the first measurement "
                "we can predict is $q(Tx)$. To predict the next one, we have to regard $Tx$ as an initial state in its own right.",
                "{{step}}",
                "The lemma compares the last two measurements. It leaves open how to express their common value "
                "in terms of the original input."],
        "pair":["The intermediate reading provides the missing link. It occurs once as the output of the first "
                "step and again as the input measurement for the second.",
                "{{pair}}",
                "Both steps thus stay within the level set of the initial measurement. The shape of that set "
                "determines how much motion can go undetected.",
                "{{subsection:Velocity reversal}}",
                "Take $q(v)=v^2$ and $T(v)=-v$. For a nonzero velocity the level set consists of two points. "
                "The update exchanges them, so the measurement cannot reveal which point the particle occupies."],
        "conclusion":["The energy reading remains predictable because the conservation law holds at either possible "
                      "velocity. The return to the initial velocity after two reversals is a separate property of this "
                      "particular update. The theorem makes no such prediction for a general evolution.",
                      "{{paragraph:Scope and outlook.}}",
                      "The proof uses the conservation law only at the two inputs encountered along the orbit. "
                      "When the law is known only in a restricted region, the next question is whether the evolution "
                      "keeps those inputs inside that region."]}
    key = p["assigned"]["claims"][0] if role == "mathematics" else role
    return dict(paragraphs=paragraphs[key])
