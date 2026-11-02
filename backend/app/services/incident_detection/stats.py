"""Small, dependency-free statistics helpers used by the detector."""

from __future__ import annotations

import math
from collections.abc import Sequence

_MAX_TAIL_TERMS = 200_000


def _poisson_log_pmf(i: int, mu: float) -> float:
    return i * math.log(mu) - mu - math.lgamma(i + 1)


def poisson_sf(k: int, mu: float) -> float:
    """P(X >= k) for X ~ Poisson(mu).

    Computed from the log-pmf so it stays accurate for large expected counts. The
    naive form ``1 - sum(pmf)`` starts from ``exp(-mu)``, which underflows to 0 once
    ``mu`` exceeds ~745 and makes every bucket look unremarkable (p = 1.0).

    When ``k > mu`` the upper tail is small and is summed directly, term by term,
    starting at the mode-side edge ``k``; otherwise the lower tail is summed and
    subtracted. Both sums only ever multiply by ratios below 1, so they converge
    and never overflow.
    """
    if k <= 0:
        return 1.0
    if mu <= 0:
        return 0.0
    if k > mu:
        # Upper tail: pmf(k) * (1 + mu/(k+1) + mu^2/((k+1)(k+2)) + ...)
        term, total, i = 1.0, 1.0, k
        while term > 1e-17 * total and i - k < _MAX_TAIL_TERMS:
            i += 1
            term *= mu / i
            total += term
        return min(1.0, math.exp(_poisson_log_pmf(k, mu) + math.log(total)))
    # Lower tail P(X <= k-1): pmf(k-1) * (1 + (k-1)/mu + (k-1)(k-2)/mu^2 + ...)
    term, total, i = 1.0, 1.0, k - 1
    while i > 0 and term > 1e-17 * total:
        term *= i / mu
        total += term
        i -= 1
    lower = math.exp(_poisson_log_pmf(k - 1, mu) + math.log(total))
    return max(0.0, 1.0 - lower)


def quantile(values: Sequence[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def median(values: Sequence[float]) -> float | None:
    return quantile(values, 0.5)


def trimmed_low_mean(values: Sequence[float], keep: float = 0.6) -> float:
    """Mean of the lowest ``keep`` fraction: a baseline that ignores incident buckets."""
    if not values:
        return 0.0
    ordered = sorted(values)
    count = max(1, int(len(ordered) * keep))
    return sum(ordered[:count]) / count
