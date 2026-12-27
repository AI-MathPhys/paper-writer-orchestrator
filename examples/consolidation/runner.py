"""Small paired experiment using only the standard library. Data are synthetic."""
import json
from pathlib import Path
from random import Random
import sys


def sample(rng, informative, count):
    for _ in range(count):
        y = rng.choice((-1, 1))
        x = [rng.gauss(y if d < informative else 0, 1) for d in range(4)]
        yield x, y


def fit(rows, start):
    centers = {}
    for label in (-1, 1):
        points = [x[start:] for x, y in rows if y == label]
        centers[label] = [sum(values) / len(values) for values in zip(*points)]

    def classify(x):
        return min(centers, key=lambda y: sum((v - u) ** 2 for v, u in zip(x[start:], centers[y])))
    return classify


def run(job):
    rng = Random(job["split"])
    signal = {"axis": 1, "diagonal": 2}[job["benchmark"]]
    train = Random(job["seed"]).sample(list(sample(rng, signal, 128)), 64)
    test = list(sample(rng, signal, 128))
    majority = 1 if sum(y for _, y in train) > 0 else -1
    models = dict(centroid=fit(train, 0), majority=lambda x: majority, without_signal=fit(train, signal))
    scores = {name: sum(predict(x) == y for x, y in test) / len(test) for name, predict in models.items()}
    return dict(job=job, scores=scores)


if __name__ == "__main__":
    request, output = map(Path, sys.argv[1:])
    result = run(json.loads(request.read_text(encoding="utf-8"))["job"])
    output.write_text(json.dumps(result), encoding="utf-8")
