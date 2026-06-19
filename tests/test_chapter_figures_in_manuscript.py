from pathlib import Path

from optics_examples.markdown_code import project_root


EXPECTED_CHAPTER_FIGURES = {
    "chapter-01.md": [
        "../figures/chapter_01/toy_mtf_slice.png",
    ],
    "chapter-02.md": [
        "../figures/chapter_02/conic_sag_profiles.png",
    ],
    "chapter-03.md": [
        "../figures/chapter_03/bk7_dispersion.png",
    ],
    "chapter-04.md": [
        "../figures/chapter_04/ray_representation.png",
    ],
    "chapter-05.md": [
        "../figures/chapter_05/ray_surface_intersections.png",
    ],
    "chapter-06.md": [
        "../figures/chapter_06/snell_angle_mapping.png",
    ],
    "chapter-07.md": [
        "../figures/chapter_07/cooke_spot_sample.png",
    ],
    "chapter-08.md": [
        "../figures/chapter_08/paraxial_focus.png",
    ],
    "chapter-09.md": [
        "../figures/chapter_09/ray_fan_sample.png",
    ],
    "chapter-10.md": [
        "../figures/chapter_10/opd_map.png",
    ],
    "chapter-11.md": [
        "../figures/chapter_11/pupil_amplitude_phase.png",
    ],
    "chapter-12.md": [
        "../figures/chapter_12/psf_perfect_vs_aberrated.png",
    ],
    "chapter-13.md": [
        "../figures/chapter_13/mtf_slice.png",
    ],
    "chapter-14.md": [
        "../figures/chapter_14/padding_sampling_comparison.png",
    ],
    "chapter-15.md": [
        "../figures/chapter_15/focus_merit_curve.png",
    ],
    "chapter-16.md": [
        "../figures/chapter_16/cooke_chain_opd_psf_mtf.png",
        "../figures/chapter_16/cooke_merit_optimization.png",
    ],
    "chapter-17.md": [
        "../figures/chapter_17/differentiable_loss_curve.png",
    ],
    "chapter-18.md": [
        "../figures/chapter_18/output_reading_checklist.png",
    ],
}


def test_generated_figures_are_referenced_by_chapters():
    root = project_root()
    for chapter_name, figure_refs in EXPECTED_CHAPTER_FIGURES.items():
        chapter = root / "books" / "en" / "src" / chapter_name
        text = chapter.read_text(encoding="utf-8")
        for figure_ref in figure_refs:
            assert figure_ref in text


def test_referenced_generated_figures_exist():
    root = project_root()
    for figure_refs in EXPECTED_CHAPTER_FIGURES.values():
        for figure_ref in figure_refs:
            figure = root / figure_ref.removeprefix("../")
            assert figure.exists()
            assert figure.suffix == ".png"
            assert figure.stat().st_size > 1000
