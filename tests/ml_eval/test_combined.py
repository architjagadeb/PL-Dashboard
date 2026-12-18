"""The decision rule as code (ml.eval.combined.verdict), on hand-made numbers."""

from ml.eval.combined import Exam, build, verdict

V1 = Exam(0.20, (0.17, 0.23))


def e(mrr, ci, diff_ci):
    return Exam(mrr, ci, mrr - 0.20, diff_ci)


def test_adopt_needs_both_higher_and_one_separated():
    assert verdict(e(0.30, (0.25, 0.35), (0.05, 0.15)), V1, e(0.22, (0.18, 0.26), (-0.01, 0.05)), V1) == "adopt candidate"


def test_higher_on_both_but_overlapping_intervals_is_not_enough():
    assert verdict(e(0.24, (0.20, 0.28), (0.01, 0.07)), V1, e(0.21, (0.17, 0.25), (-0.02, 0.04)), V1) == \
        "no: not separated from V1"


def test_clearly_better_on_one_and_lower_on_the_other_is_disagreement():
    assert verdict(e(0.30, (0.25, 0.35), (0.05, 0.15)), V1, e(0.19, (0.15, 0.23), (-0.04, 0.02)), V1) == "exams disagree"


def test_clearly_worse_blocks_adoption_even_when_the_other_exam_separates():
    assert verdict(e(0.30, (0.25, 0.35), (0.05, 0.15)), V1, e(0.21, (0.18, 0.24), (-0.03, -0.001)), V1) != "adopt candidate"


def test_noise_either_way_is_a_plain_no():
    assert verdict(e(0.21, (0.17, 0.25), (-0.02, 0.04)), V1, e(0.19, (0.15, 0.23), (-0.04, 0.02)), V1) == "no"


def test_build_lays_out_both_exams_per_threshold():
    def row(method, mrr):
        return {"method": method, "split": "odd_even", "threshold": "900", "position": "ALL", "players": 10,
                "random_mrr": 0.1, "mrr": mrr, "ci": {"mrr": [mrr - 0.01, mrr + 0.01]}}
    halves = {"run_id": "h", "thresholds": {"900": 900.0}, "coverage": {"900": {"ALL": 12}},
              "scores": [row("v1_exact", 0.2), row("cosine", 0.3)],
              "paired_vs_v1": [{"method": "cosine", "split": "odd_even", "threshold": "900", "position": "ALL",
                                "mrr_difference": 0.1, "ci": [0.05, 0.15]}]}
    cross = {"run_id": "c", "past_season": "2025/26", "past_minutes": 900, "settings": {"900": [
        {"method": "v1_exact", "position": "ALL", "queries": 8, "random_mrr": 0.1, "mrr": 0.2, "ci": {"mrr": [0.19, 0.21]}},
        {"method": "cosine", "position": "ALL", "queries": 8, "random_mrr": 0.1, "mrr": 0.25, "ci": {"mrr": [0.24, 0.26]},
         "mrr_vs_v1": {"difference": 0.05, "ci": [0.02, 0.08]}}]}}
    text, record = build(halves, cross)
    assert "| Cosine | 0.30 (0.29–0.31) | +0.10 (+0.05 to +0.15) | 0.25 (0.24–0.26) |" in text
    assert record == {"900": [{"method": "v1_exact", "verdict": "(baseline)"},
                              {"method": "cosine", "verdict": "adopt candidate"}]}
