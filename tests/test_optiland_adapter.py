import numpy as np

from optics_examples.cooke_triplet_chain import analyze_cooke_triplet
from optics_examples.optiland_adapter import (
    PINNED_OPTILAND_VERSION,
    check_optiland_version,
    make_cooke_triplet,
    optimize_triplet,
    run_layout,
    run_mtf,
    run_psf,
    run_ray_fan,
    run_spot_diagram,
    run_wavefront,
)


def test_optiland_version_is_pinned():
    status = check_optiland_version()
    assert status.optiland_version == PINNED_OPTILAND_VERSION
    assert status.exact_version


def test_cooke_triplet_adapter_outputs_testable_data():
    system = make_cooke_triplet()
    layout = run_layout(system)
    assert layout["system_type"]

    spot = run_spot_diagram(system)
    assert spot["analysis_class"] == "SpotDiagram"
    assert spot["rms_radius"] >= 0
    assert spot["data"]

    fan = run_ray_fan(system, num_points=15)
    assert fan["analysis_class"] == "RayFan"
    assert fan["max_abs_error"] >= 0
    assert fan["data"]

    wavefront = run_wavefront(system, samples=32)
    assert wavefront["analysis_class"] == "Wavefront"
    assert wavefront["opd"].shape == wavefront["pupil_mask"].shape
    assert np.all(np.isfinite(wavefront["opd"][wavefront["pupil_mask"]]))
    assert wavefront["sample_opd"] is not None

    psf = run_psf(system, samples=32, pad_factor=2)
    assert psf["psf"].shape == (64, 64)
    assert np.isclose(psf["energy"], 1.0)
    assert psf["peak"] > 0

    mtf = run_mtf(system, samples=32, pad_factor=2)
    assert np.isclose(mtf["zero_frequency_mtf"], 1.0)
    assert mtf["mtf"].shape == psf["psf"].shape


def test_optiland_analysis_classes_exist_in_pinned_api():
    from optiland.analysis import RayFan, SpotDiagram
    from optiland.mtf import FFTMTF
    from optiland.psf import FFTPSF
    from optiland.wavefront import Wavefront

    assert SpotDiagram.__name__ == "SpotDiagram"
    assert RayFan.__name__ == "RayFan"
    assert Wavefront.__name__ == "Wavefront"
    assert FFTPSF.__name__ == "FFTPSF"
    assert FFTMTF.__name__ == "FFTMTF"


def test_optimization_merit_does_not_increase():
    system = make_cooke_triplet()
    result = optimize_triplet(system)
    assert result["improved_or_equal"]
    assert result["after_merit"] < result["before_merit"]
    assert result["improvement_fraction"] > 0
    assert result["optimizer_iterations"] > 0
    assert len(result["history"]) >= 2
    assert result["history"][0]["merit"] == result["before_merit"]
    assert np.isclose(result["history"][-1]["merit"], result["after_merit"])
    assert result["initial_variables"] != result["final_variables"]


def test_chapter_16_full_chain_smoke():
    result = analyze_cooke_triplet()
    assert set(result["before"]) == {"layout", "spot", "ray_fan", "wavefront", "psf", "mtf"}
    assert set(result["after"]) == {"layout", "spot", "ray_fan", "wavefront", "psf", "mtf"}
    assert result["optimization"]["improved_or_equal"]
    assert result["optimization"]["after_merit"] < result["optimization"]["before_merit"]
