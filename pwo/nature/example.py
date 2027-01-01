"""Deterministic demonstration. The example is a known phenomenon, never a novelty claim."""
import math
from .selection import SPECIALTIES

STORY = "A random walk can forget its starting point faster when it sometimes stays still."
TITLE = "When waiting speeds up mixing on a ring"
FINDINGS = [
    ("Does spreading imply mixing?", "An even ring retains the parity of the starting site",
     "A walker can reach the far side of a ring and still leave half its sites empty. Each step on an even ring switches parity, so the distribution occupies alternating sites. An odd ring breaks this pattern when the two fronts meet. Return probability alone obscures the contrast because it probes just one site."),
    ("What breaks the constraint?", "A pause couples the two parity classes",
     "A walker that can stay put loses its perfect alternation. The signed contrast between the two classes now shrinks with every step. This change removes the obstruction, but a slower spatial mode survives. How much waiting helps depends on which trace of the starting point lasts longer."),
    ("How much waiting helps?", "The observation window changes the cost of pausing",
     "At short times the walker has barely spread, even when its parity is uncertain. At longer times a small pause makes both traces of the starting site fade. More frequent pauses eventually cost spatial range. The same observation window also covers a smaller fraction of the journey on a larger ring."),
    ("Can the two effects be separated?", "The slowest mode changes with ring size",
     "The broad spatial wave decays more slowly as the ring grows. The alternating mode depends only on the chance of pausing. Their crossing identifies the pause that minimizes the slowest asymptotic decay factor. Its drift towards zero explains why a fixed prescription for waiting need not travel well across scales.")
]


def plan():
    jobs = []
    for i, (q, heading, body) in enumerate(FINDINGS, 1):
        jobs.append(dict(question=q, heading=heading, takeaway=body.split(". ")[0],
                         rows=[[f"f{i}a", f"f{i}b"], [f"f{i}c", f"f{i}d"]]))
    return dict(title=TITLE, story=STORY, figures=jobs)


def panels():
    import numpy as np
    from functools import lru_cache
    out = {}

    @lru_cache(None)
    def walk(n, p):
        a = np.zeros((129, n))
        a[0, 0] = 1
        for t, row in enumerate(a[:-1]):
            a[t+1] = p*row + (1-p)*(np.roll(row, 1)+np.roll(row, -1))/2
        return a

    def tv(n, p):
        return np.abs(walk(n,p)-1/n).sum(axis=1)/2

    def add(key, title, xlabel, ylabel, x, lines=None, **kwargs):
        d = dict(source="Exact ring transition, pwo.nature.example.panels", x=list(x),
                 description=title, xlabel=xlabel, ylabel=ylabel, **kwargs)
        if lines:
            d["series"] = {k:list(map(float,v)) for k,v in lines.items()}
        out[key] = d

    for letter,n in zip("ab",(16,17)):
        add("f1"+letter, f"Site occupancy on {n} sites", "Site", "Step", range(n),
            y=list(range(41)), grid=walk(n,0)[:41].tolist(), scale="Probability mass")
    times = range(129)
    add("f1c","Distance from equilibrium", "Step", "Total variation", times,
        {f"{n} sites":tv(n,0) for n in (16,17)})
    add("f1d","Return to the origin", "Step", "Probability", range(31),
        {f"{n} sites":walk(n,0)[:31,0] for n in (16,17)})
    for letter, name, unit, fn in [
        ("a","Alternation","Parity contrast",lambda p:walk(16,p)@((-1.)**np.arange(16))),
        ("b","Long wavelength","Cosine contrast",lambda p:walk(16,p)@np.cos(np.arange(16)*math.pi/8)),
        ("c","Distance from equilibrium","Total variation",lambda p:tv(16,p)),
        ("d","Access to the opposite site","Probability",lambda p:walk(16,p)[:,8])]:
        add("f2"+letter,name,"Step",unit,range(41),
            {f"Pause {p}":fn(p)[:41] for p in (0,.1,.5)})
    pauses = [i/100 for i in range(0,81,2)]
    for letter,t in zip("abcd",(4,12,32,128)):
        add("f3"+letter,f"After {t} steps","Pause probability","Total variation",pauses,
            {f"{n} sites":[tv(n,p)[t] for p in pauses] for n in (16,24,32)})
    x = [i/1000 for i in range(161)]
    for letter,n in zip("abc",(8,16,32)):
        add("f4"+letter,f"Mode competition on {n} sites","Pause probability","Decay factor",x,
            {"Alternating":[1-2*p for p in x],
             "Spatial":[p+(1-p)*math.cos(2*math.pi/n) for p in x]})
    sizes = range(8,66,2)
    add("f4d","Balance point","Number of sites","Pause probability",sizes,
        {"Crossing":[(1-math.cos(2*math.pi/n))/(3-math.cos(2*math.pi/n)) for n in sizes]})
    return out


def answer(role, task):
    if role=="companion-scout":
        from .. import companions
        return companions.fixture(task)
    if role == "selection":
        venue = next(iter(SPECIALTIES))
        return dict(fit=venue, potential=venue, quantum_heavy=False, ready=True, why="Scripted layout exercise only.",
                    advance=STORY, test="Compare even and odd rings.", falsifier="Parity persists on odd rings.",
                    scope="Exact finite walks, no novelty assessment.", limit="OPEN", anchors=["f1a"])
    if role == "audit":
        return dict(verdict="PASS", why="Illustrative offline run only.", tasks=[])
    if role == "director":
        return plan()
    if role == "figure":
        notes = dict(f1a="With no pauses, each step on the even ring reaches only one parity class.",
                     f1b="On the odd ring, fronts meet and the alternating pattern fades.",
                     f1c="Half the mass remains missing from the even ring relative to equilibrium.",
                     f1d="Early returns coincide despite the difference at long times.",
                     f2a="On sixteen sites, waiting damps the signed difference in mass between parity classes.",
                     f2b="The first spatial harmonic persists longer as pauses become more frequent.",
                     f2c="A small chance of waiting removes the long-time plateau.",
                     f2d="With no pauses, occupancy at the farthest site vanishes on odd steps.",
                     f3a="At four steps the spread is limited on all rings.",
                     f3b="After twelve steps the cost of frequent pauses is visible even on the largest ring.",
                     f3c="By thirty-two steps, rare pauses reduce the residual distance on the smallest ring.",
                     f3d="By the last observation the same pause rate leaves different distances across sizes.",
                     f4a="Absolute mode factors intersect where the slowest mode changes identity.",
                     f4b="Doubling the ring size shifts the intersection to the left.",
                     f4c="On the largest ring shown here the spatial factor is close to unity.",
                     f4d="The balancing probability decreases across all even sizes examined.")
        return dict(title=task["job"]["heading"], panels={
            k:dict(title=d["description"],kind="heatmap" if "grid" in d else "scatter" if k=="f4d" else "line",
                   legend=notes[k]) for k,d in task["data"].items()})
    if role in ("review","figure-review"):
        return dict(verdict="PASS", assessment="Scripted review for a layout example.",
                    improvement="Check the parity contrast against the traces.", edits=[])
    if role == "reader":
        return dict(claim=STORY,consequence="Spreading and mixing differ.",uncertainty="Other geometries remain open.")
    if role == "outline":
        def finding(heading,purpose,figures,role,insight,limit):
            source_keys = [k for i in figures for row in plan()["figures"][i-1]["rows"] for k in row]
            return dict(heading=heading,purpose=purpose,figures=figures,role=role,insight=insight,limit=limit,
                        evidence=[dict(kind="derivation",sources=source_keys,supports=insight)])
        return dict(results=[
            finding("Spreading on a ring can conceal a persistent memory","Contrast odd and even rings.",[1],
                    "Isolate the obstruction.","Spreading alone does not remove parity.","Even rings without pauses."),
            finding("Waiting erases one memory and prolongs another","Separate parity from spatial relaxation.",[2],
                    "Distinguish the mechanisms.","Waiting slows spatial decay.","Fixed ring and initial condition."),
            finding("The balance between waiting and moving shifts with scale","Relate finite observations to the asymptotic crossing.",[3,4],
                    "Test the scope.","The best compromise depends on scale.","Finite rings and observation windows.")],
            methods=[dict(heading="Evolution of the site probabilities",purpose="Define the transition and initial condition."),
                     dict(heading="Measures of relaxation",purpose="Compare the distributions and modes.")],
            supplements=[dict(heading="The two traces of the starting site",purpose="Recover both contrasts."),
                         dict(heading="Locating the crossing",purpose="Derive the balance point."),
                         dict(heading="Reproducing the comparisons",purpose="Specify the parameter grids.")])
    if role == "balance":
        return dict(verdict="PASS",assessment="Scripted article structure check.",
                    improvement="Keep the two observation scales distinct.",edits=[])
    if role == "write":
        return dict(paragraphs=PASSAGES[task["kind"]])
    raise ValueError(role)


PASSAGES = {
    "abstract":[
        "The spread of a population is often taken as an indication that it has lost the memory of its initial location. Yet a population can reach every part of a system and retain a precise record of where it started. Here we illustrate this distinction by following a random walk on a ring. On an even ring, walkers that always move alternate between two sets of sites. Allowing a walker to wait occasionally erases this alternation, while delaying its progress around the ring. The competition between these effects determines how rapidly the distribution approaches equilibrium. As the ring grows, a smaller probability of waiting suffices to bring the two rates into balance. This example illustrates how the choice of a mixing rule depends on which information about the initial state survives the longest."
    ],
    "introduction":[
        "A drop of dye dispersing along a narrow circular channel eventually reaches the point opposite its release. One might ask whether an observer could still infer where the dye entered the channel. The distance travelled alone gives little guidance if the observer can resolve a pattern within the spreading cloud.",
        "A random walk offers a particularly simple setting in which to separate these questions. Early in the walk, a particle can only return to its starting point by retracing some of its steps. Later, it can also arrive there by travelling around the ring. Whether these paths have compatible lengths depends on a single feature of the geometry.",
        "Here we compare rings that differ by one site. We follow the distribution at every step and ask how a small probability of remaining in place changes the information it retains. This comparison allows us to identify when a pause accelerates relaxation and when it delays it."
    ],
    "result-1":[
        "Consider a walker released at a single site and moving to either neighbour with equal probability. On a short observation window, the chance of a return is almost indistinguishable on the two rings. In both cases, the walker leaves the origin on the first step and can return on the next. The same sequence of peaks persists as the population spreads.",
        "The spatial distributions reveal a difference that the return curves largely conceal [fig:1]. On the even ring, colouring successive sites alternately around the circumference assigns a different colour to each pair of neighbours. All walkers therefore occupy sites of the same colour at a given step. Even after the fronts have met, half the sites remain empty. An observer who knows the elapsed time can still identify the colour of the starting site.",
        "Adding a single site makes this colouring impossible. The two paths from the origin to any other site now have opposite parity. Once both paths become accessible the alternating bands fade, and the distance to the uniform distribution continues to fall. This observation suggests a way of removing the same constraint without changing the ring."
    ],
    "result-2":[
        "Suppose that each walker occasionally remains where it is. Two walkers can now arrive at the same site at consecutive times by following the same path and differing by a single pause. The distribution of elapsed steps alone no longer determines which colour a walker occupies.",
        "To follow the loss of this information, we measured the difference in probability mass between the two colours. Even a small probability of waiting damps its oscillations [fig:2]. When moving and waiting are equally likely, the difference vanishes after the first step. The walkers nevertheless remain concentrated near their origin.",
        "A second contrast measures this broader concentration by weighting each site with a cosine that peaks at the point of release and reaches its minimum on the opposite side. Increasing the chance of a pause slows the decay of this contrast. At the opposite site, for example, the gaps in occupancy disappear while the initial rise in probability is delayed. The two contrasts therefore favour different choices of the waiting probability."
    ],
    "result-3":[
        "To determine which effect dominates at a given time, we compared the distance from uniformity after a fixed number of steps. At early times even a walker that never pauses has explored only a small part of the larger rings. Increasing the chance of a pause further limits its range. As the observation window grows, the benefit of breaking the alternation becomes apparent over a wider range of waiting probabilities [fig:3].",
        "A comparison at a single time can obscure how the balance changes with size. We therefore calculated the fraction of each contrast retained per step. A move always reverses the colour of the walker, irrespective of the circumference. By contrast, the same move covers a smaller fraction of a spatial wavelength on a larger ring. The rate at which the two colours exchange mass is thus independent of size, while the broad spatial pattern becomes progressively slower to relax.",
        "The two decay factors cross where neither contrast persists longer than the other [fig:4]. Below the crossing, more frequent pauses reduce the larger factor. Above it, further pauses increase that factor by slowing the spatial wave. The intersection shifts towards rarer pauses as the ring grows. A rule chosen to remove visible alternation as quickly as possible can consequently delay the loss of the last remaining trace of the starting site."
    ],
    "discussion":[
        "The time at which a walker reaches the far side of a ring tells us surprisingly little about the information an observer can still recover. On an even ring the observer need only identify one occupied site to exclude half the possible origins. This information persists even when the occupied sites are distributed around the entire circumference.",
        "The distinction matters for how one evaluates a change to the dynamics. Counting the disappearance of empty sites would favour frequent pauses. Following the broad spatial wave would favour continual motion. Both observations are informative, but neither on its own identifies the rate at which the entire distribution relaxes.",
        "The crossing gives an asymptotic criterion. It need not locate the smallest error at a specified time, when several spatial waves still contribute. The calculation also relies on equal transition probabilities in both directions and a regular ring. If one link were difficult to cross, the slowest pattern could instead reflect the location of that bottleneck.",
        "A first test would be to vary the strength of a single link while preserving the equilibrium distribution. Comparing relaxation from starting sites on either side of the link would indicate whether a global pause rate still suffices. Such a comparison could separate the cost of crossing a local barrier from the cost of disrupting a system-wide alternation.",
        "More generally, a mixing procedure could use the spatial patterns that persist during its own evolution to decide when to intervene. A pause would then serve a specific purpose, disrupting a pattern that motion alone preserves, and could be withdrawn as soon as that pattern ceased to limit relaxation."
    ],
    "methods-1":[
        "We initialised the probability distribution with unit mass at the origin. At each step every site retained a fixed fraction of its mass and transferred equal shares of the remainder to its two neighbours. We implemented the transfers as circular shifts of the same probability vector and added the three contributions before advancing time.",
        "We propagated the full distribution for each ring and waiting probability. The comparisons consequently contain no trajectory sampling error. All sites were observed at every recorded step."
    ],
    "methods-2":[
        "We measured total variation as half the sum of absolute differences between the site probabilities and the uniform probability. The return probability is the mass at the origin. For the even rings we also recorded the mass at the diametrically opposite site.",
        "We projected the distribution onto the alternating signs and the first cosine wave, each normalised to unity at the origin. We compared absolute one-step multipliers to measure persistence independently of sign changes. The supplementary derivation gives the crossing used in the size comparison."
    ],
    "supplementary":[
        "Pausing changes the rate at which the walk approaches equilibrium while preserving the uniform equilibrium distribution. We derive the two contrasts directly from the transition rule. Their decay rates determine the crossing, which we then relate to the numerical comparisons."
    ],
    "supplementary-1":[
        "Consider a walk on an even ring with a fixed probability of remaining at the current site. A uniform distribution remains uniform because each site receives exactly as much probability from its neighbours as it sends them.",
        "Assign alternating positive and negative unit weights to the sites, beginning with a positive sign at the origin. A move reverses the sign and a pause preserves it. The expected sign is therefore multiplied at each step by twice the waiting probability less one.",
        "For the spatial contrast assign each site the cosine of its angular position. The average of the cosines at its neighbours equals its own cosine multiplied by the cosine of the angular spacing. A pause preserves the original weight. Averaging over these possibilities gives the spatial multiplier."
    ],
    "supplementary-2":[
        "On an even ring each Fourier mode follows the same averaging rule with its own angular frequency. The nonconstant modes have cosines between negative unity and the cosine of one angular spacing. Since the multiplier is affine in this cosine, its largest absolute value occurs at one of the endpoints.",
        "For a waiting probability below one half, the magnitude of the alternating multiplier decreases linearly while the spatial multiplier increases. Equating them gives a numerator of one minus the cosine of the angular spacing and a denominator of three minus that cosine. Above one half the spatial multiplier continues to increase. The crossing therefore minimises the largest absolute nonconstant multiplier."
    ],
    "supplementary-3":[
        "The initial comparison uses rings with sixteen and seventeen sites and no waiting. For the contrast comparison on sixteen sites we used waiting probabilities of zero, one tenth and one half. We recorded the first forty steps together with the initial condition.",
        "For the fixed-time comparisons we varied the probability from zero to eighty per cent in increments of two percentage points on rings of sixteen, twenty-four and thirty-two sites. The observation times were four, twelve, thirty-two and one hundred and twenty-eight steps. For the crossing curve we evaluated the expression above at every even size from eight to sixty-four sites."
    ]
}
