from math import sqrt
from statistics import mean


def predict(y, seasonal):
    return y[-12:-9] if seasonal else [y[-1]] * 3


def score(errors, actual):
    return {
        "n": len(errors),
        "mae": mean(map(abs, errors)),
        "rmse": sqrt(mean(e * e for e in errors)),
        "bias": mean(errors),
        "wape": sum(map(abs, errors)) / sum(actual) if sum(actual) else None,
    }


def evaluate(y):
    if len(y) < 33:
        return []
    results = []
    for seasonal in [False, True]:
        for phase, origins in [
            ("Validation", range(24, len(y) - 8)),
            ("Holdout", [len(y) - 6, len(y) - 3]),
        ]:
            pairs = [
                (h, p - y[t + h], y[t + h])
                for t in origins
                for h, p in enumerate(predict(y[:t], seasonal))
            ]

            def metrics(rows):
                return score([e for _, e, _ in rows], [a for _, _, a in rows])

            results.append(
                dict(
                    model="Seasonal naive" if seasonal else "Naive",
                    phase=phase,
                    forecast=predict(y, seasonal),
                    horizons=[
                        metrics([r for r in pairs if r[0] == h]) for h in range(3)
                    ],
                    **metrics(pairs),
                )
            )
    return results
