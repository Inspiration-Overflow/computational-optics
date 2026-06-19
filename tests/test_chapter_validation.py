import json
from pathlib import Path

import numpy as np

from optics_examples.chapter_validation import run_all_chapter_validations, write_reports


def test_all_chapters_validate_and_generate_figures(tmp_path):
    figures = tmp_path / "figures"
    validation = tmp_path / "validation"
    results = run_all_chapter_validations(figures)
    reports = write_reports(results, validation)

    assert len(results) == 18
    assert all(result.passed for result in results)
    assert all(result.figures for result in results)
    for result in results:
        for figure in result.figures:
            path = Path(figure)
            assert path.exists()
            assert path.suffix == ".png"
            assert path.stat().st_size > 1000

    assert reports["json"].exists()
    assert reports["markdown"].exists()
    loaded = json.loads(reports["json"].read_text(encoding="utf-8"))
    assert len(loaded) == 18
    assert (figures / "chapter_16" / "cooke_optimization_history.csv").exists()


def test_key_cross_checks_are_recorded(tmp_path):
    results = {result.chapter: result for result in run_all_chapter_validations(tmp_path)}

    assert np.isclose(results[1].metrics["psf_energy"], 1.0)
    assert np.isclose(results[1].metrics["mtf_zero_frequency"], 1.0)
    assert 63.0 < results[3].metrics["abbe_vd"] < 66.0
    assert results[6].metrics["tir_detected"] is True
    assert results[12].metrics["perfect_peak"] > results[12].metrics["aberrated_peak"]
    assert np.isclose(results[13].metrics["mtf_zero_frequency"], 1.0)
    assert results[15].metrics["best_merit"] <= results[15].metrics["initial_merit"]
    assert results[16].metrics["after_merit"] < results[16].metrics["before_merit"]
    assert results[16].metrics["merit_improvement_percent"] > 0
    history = tmp_path / "chapter_16" / "cooke_optimization_history.csv"
    assert history.exists()
    assert len(history.read_text(encoding="utf-8").splitlines()) >= 3
