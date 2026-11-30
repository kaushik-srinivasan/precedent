from bench.stats import compare, fisher_exact, ratio_ci, wilson


def test_fisher_exact_matches_known_values():
    assert round(fisher_exact(0, 36, 5, 31), 4) == 0.0539
    assert round(fisher_exact(3, 1, 1, 3), 4) == 0.4857
    assert round(fisher_exact(2, 2, 2, 2), 9) == 1.0
    assert fisher_exact(0, 0, 0, 0) == 1.0


def test_wilson_interval_is_sane_at_the_edges():
    lo, hi = wilson(0, 36)
    assert lo == 0.0 and 0.09 < hi < 0.10
    lo, hi = wilson(36, 36)
    assert hi == 1.0 and 0.90 < lo < 0.91
    assert wilson(0, 0) == (0.0, 1.0)


def test_compare_reports_every_pair():
    out = compare({"none": (5, 36), "stuffed": (2, 36), "precedent": (0, 36)})
    assert set(out["p"]) == {"none vs stuffed", "none vs precedent", "stuffed vs precedent"}
    assert out["ci"]["precedent"][0] == 0.0


def test_ratio_ci_brackets_the_point_estimate_and_is_reproducible():
    pairs = [(300, 100), (500, 200), (260, 130), (900, 300), (410, 190)]
    point, lo, hi = ratio_ci(pairs, draws=2000)
    assert round(point, 3) == round(2370 / 920, 3) and lo <= point <= hi and lo > 1.5
    assert ratio_ci(pairs, draws=2000) == (point, lo, hi)
    assert ratio_ci([]) == (0.0, 0.0, 0.0)
