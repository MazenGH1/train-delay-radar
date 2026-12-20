"""Portable inference from JSON coefficients. An unseen category adds zero."""

from math import exp


def probability(model: dict, station: str, hour: int, weekday: int) -> float:
    score = model["intercept"]
    for key, value in (("station", station), ("hour", hour), ("weekday", weekday)):
        score += model["weights"][key].get(str(value), 0.0)
    return 1 / (1 + exp(-score))
