"""v0.9.0: 미량 결정 표시, 큰 배경에서 halo 맞춤, 넓은 피크 가림 상한."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from xrdcheck.analysis.pipeline import analyze
from xrdcheck.analysis.profiles import gaussian
from xrdcheck.model import Pattern, Verdict
from xrdcheck.report.excel import summary_row

X = np.linspace(20, 90, 2666)


def _pattern(mu, seed=1, name="s") -> Pattern:
    return Pattern(two_theta=X, counts=np.random.default_rng(seed).poisson(mu).astype(float), source_path=Path(f"{name}.xrdml"),
                   file_format="xrdml", sample_name=name, counting_time_s=78.54, kalpha2_A=None, kalpha2_ratio=None)


def _amorphous():
    return 15 + 45 * np.exp(-(X - 20) / 8) + gaussian(X, 120, 44.8, 6.0) + gaussian(X, 20, 80, 10)


def test_single_small_peak_is_marked_trace():
    r = analyze(_pattern(_amorphous() + gaussian(X, 35, 44.9, 0.15)))
    assert r.verdict in (Verdict.DETECTED, Verdict.NANO)
    assert r.trace is not None and 0.1 < r.trace["rel_height"] < 1.0
    assert r.trace["label"].startswith("미량 결정(피크 1개 44.9")
    assert r.sentence.endswith(f"{r.trace['label']}.")
    assert summary_row(r, [])["미량 결정"] == r.trace["label"]


def test_big_or_several_peaks_are_not_trace():
    big = analyze(_pattern(_amorphous() + gaussian(X, 200, 44.9, 0.15), seed=2))
    assert big.verdict in (Verdict.DETECTED, Verdict.NANO) and big.trace is None
    two = analyze(_pattern(_amorphous() + gaussian(X, 35, 44.9, 0.15) + gaussian(X, 30, 65.3, 0.18), seed=3))
    assert two.verdict in (Verdict.DETECTED, Verdict.NANO) and two.trace is None
    amo = analyze(_pattern(_amorphous(), seed=4))
    assert amo.verdict == Verdict.AMORPHOUS and amo.trace is None and summary_row(amo, [])["미량 결정"] == ""


def test_halo_found_on_large_rising_background():
    """배경이 수천 counts 이고 각도에 따라 크게 오르는 측정: 예전엔 배경 기울기 한계(±5 counts/°)와
    구간 끝 최댓값 때문에 halo 중심이 47.8°(허용 경계)에 붙었다."""
    mu = 6000 + 35 * (X - 20) + gaussian(X, 800, 44.7, 5.5)
    r = analyze(_pattern(mu, seed=5))
    assert abs(r.halo.center - 44.7) < 0.3  # 고치기 전: 43.8°, 우 FWHM 15°(한계)
    assert max(r.halo.fwhm_left, r.halo.fwhm_right) < 10
