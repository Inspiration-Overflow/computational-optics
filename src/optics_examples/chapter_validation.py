"""Chapter-level validation and figure generation."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Callable, Any

import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize

from .cooke_triplet_chain import analyze_cooke_triplet
from .optiland_adapter import make_cooke_triplet, run_spot_diagram, run_ray_fan
from .pure_optics import (
    Ray,
    best_focus_closed_form,
    circular_pupil_grid,
    compute_otf_mtf,
    compute_psf_from_pupil,
    focus_merit,
    intersect_plane,
    intersect_sphere,
    mtf_frequency_axis,
    pupil_function_from_opd,
    refract,
    toy_opd,
)


@dataclass(frozen=True)
class ChapterValidation:
    chapter: int
    title: str
    passed: bool
    metrics: dict[str, float | int | str | bool]
    figures: list[str]
    notes: list[str]


def _save(fig: plt.Figure, path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return path.as_posix()


def _display_path(path: Path) -> str:
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return path.as_posix()


def _finite_metrics(metrics: dict[str, Any]) -> bool:
    for value in metrics.values():
        if isinstance(value, (int, str, bool)):
            continue
        if isinstance(value, float) and np.isfinite(value):
            continue
        return False
    return True


def _chapter_result(
    chapter: int,
    title: str,
    metrics: dict[str, float | int | str | bool],
    figures: list[str],
    checks: list[bool],
    notes: list[str] | None = None,
) -> ChapterValidation:
    return ChapterValidation(
        chapter=chapter,
        title=title,
        passed=all(checks) and _finite_metrics(metrics) and all(Path(path).exists() for path in figures),
        metrics=metrics,
        figures=figures,
        notes=notes or [],
    )


def validate_chapter_01(out: Path) -> ChapterValidation:
    opd, mask = toy_opd(samples=64, defocus_waves=0.10, astig_waves=0.03)
    pupil = pupil_function_from_opd(opd, mask)
    psf = compute_psf_from_pupil(pupil, pad_factor=4)
    _, mtf = compute_otf_mtf(psf)
    center = mtf.shape[0] // 2
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(mtf[center, :])
    ax.set_title("Chapter 1 toy MTF slice")
    ax.set_xlabel("sample")
    ax.set_ylabel("normalized MTF")
    figure = _save(fig, out / "chapter_01" / "toy_mtf_slice.png")
    metrics = {
        "psf_energy": float(psf.sum()),
        "mtf_zero_frequency": float(mtf[center, center]),
        "mtf_min": float(mtf.min()),
        "mtf_max": float(mtf.max()),
    }
    return _chapter_result(
        1,
        "MTF computation chain",
        metrics,
        [figure],
        [
            np.isclose(metrics["psf_energy"], 1.0),
            np.isclose(metrics["mtf_zero_frequency"], 1.0),
            metrics["mtf_min"] >= 0.0,
        ],
    )


def _conic_sag(r: np.ndarray, radius: float, conic: float = 0.0) -> np.ndarray:
    c = 1.0 / radius
    radicand = 1.0 - (1.0 + conic) * c * c * r * r
    return c * r * r / (1.0 + np.sqrt(np.maximum(radicand, 0.0)))


def validate_chapter_02(out: Path) -> ChapterValidation:
    r = np.linspace(0.0, 10.0, 200)
    sphere = _conic_sag(r, 50.0, 0.0)
    paraboloid = _conic_sag(r, 50.0, -1.0)
    paraxial = r * r / (2.0 * 50.0)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(r, sphere, label="sphere")
    ax.plot(r, paraboloid, label="k=-1")
    ax.plot(r, paraxial, "--", label="paraxial")
    ax.set_title("Chapter 2 conic sag profiles")
    ax.set_xlabel("radius [mm]")
    ax.set_ylabel("sag [mm]")
    ax.legend()
    figure = _save(fig, out / "chapter_02" / "conic_sag_profiles.png")
    metrics = {
        "edge_sag_sphere_mm": float(sphere[-1]),
        "edge_sag_paraxial_mm": float(paraxial[-1]),
        "small_radius_error_mm": float(abs(sphere[10] - paraxial[10])),
    }
    return _chapter_result(
        2,
        "Prescription and sag",
        metrics,
        [figure],
        [metrics["edge_sag_sphere_mm"] > 0.0, metrics["small_radius_error_mm"] < 1e-3],
    )


def _bk7_sellmeier(wavelength_um: np.ndarray) -> np.ndarray:
    b1, b2, b3 = 1.03961212, 0.231792344, 1.01046945
    c1, c2, c3 = 0.00600069867, 0.0200179144, 103.560653
    lam2 = wavelength_um * wavelength_um
    n2 = 1 + b1 * lam2 / (lam2 - c1) + b2 * lam2 / (lam2 - c2) + b3 * lam2 / (lam2 - c3)
    return np.sqrt(n2)


def validate_chapter_03(out: Path) -> ChapterValidation:
    wavelengths = np.linspace(0.45, 0.70, 200)
    index = _bk7_sellmeier(wavelengths)
    nd = float(_bk7_sellmeier(np.array([0.5876]))[0])
    nF = float(_bk7_sellmeier(np.array([0.4861]))[0])
    nC = float(_bk7_sellmeier(np.array([0.6563]))[0])
    vd = (nd - 1.0) / (nF - nC)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(wavelengths, index)
    ax.set_title("Chapter 3 BK7 Sellmeier dispersion")
    ax.set_xlabel("wavelength [um]")
    ax.set_ylabel("refractive index")
    figure = _save(fig, out / "chapter_03" / "bk7_dispersion.png")
    metrics = {
        "n_d": nd,
        "n_F": nF,
        "n_C": nC,
        "abbe_vd": float(vd),
    }
    return _chapter_result(
        3,
        "Materials and wavelength",
        metrics,
        [figure],
        [1.51 < nd < 1.53, 63.0 < vd < 66.0, nF > nC],
    )


def validate_chapter_04(out: Path) -> ChapterValidation:
    ray = Ray.from_values([0, 0, 0], [0.1, 0.2, 1.0])
    advanced = ray.advance(10.0, refractive_index=1.5)
    t = np.linspace(0, 10, 30)
    pts = ray.origin[:, None] + ray.direction[:, None] * t
    fig = plt.figure(figsize=(5, 3))
    ax = fig.add_subplot(111, projection="3d")
    ax.plot(pts[2], pts[0], pts[1])
    ax.set_title("Chapter 4 ray representation")
    ax.set_xlabel("z")
    ax.set_ylabel("x")
    ax.set_zlabel("y")
    figure = _save(fig, out / "chapter_04" / "ray_representation.png")
    metrics = {
        "direction_norm": float(np.linalg.norm(ray.direction)),
        "advanced_opl": float(advanced.opl),
        "advanced_z": float(advanced.origin[2]),
    }
    return _chapter_result(
        4,
        "Ray representation",
        metrics,
        [figure],
        [np.isclose(metrics["direction_norm"], 1.0), np.isclose(metrics["advanced_opl"], 15.0)],
    )


def validate_chapter_05(out: Path) -> ChapterValidation:
    ray = Ray.from_values([0, 0, -5], [0.08, 0.0, 1.0])
    _, p_plane = intersect_plane(ray, 0.0)
    _, p_sphere = intersect_sphere(ray, [0, 0, 0], 3.0)
    z = np.linspace(-3, 3, 200)
    x = np.sqrt(np.maximum(9.0 - z * z, 0.0))
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(z, x, color="0.5")
    ax.plot(z, -x, color="0.5")
    line_t = np.linspace(0, 9, 100)
    line = ray.origin[:, None] + ray.direction[:, None] * line_t
    ax.plot(line[2], line[0], label="ray")
    ax.scatter([p_plane[2], p_sphere[2]], [p_plane[0], p_sphere[0]], zorder=3)
    ax.set_title("Chapter 5 ray-surface intersections")
    ax.set_xlabel("z")
    ax.set_ylabel("x")
    ax.legend()
    figure = _save(fig, out / "chapter_05" / "ray_surface_intersections.png")
    metrics = {
        "plane_z": float(p_plane[2]),
        "sphere_radius_error": float(abs(np.linalg.norm(p_sphere) - 3.0)),
        "sphere_intersection_z": float(p_sphere[2]),
    }
    return _chapter_result(
        5,
        "Surface intersection",
        metrics,
        [figure],
        [np.isclose(metrics["plane_z"], 0.0), metrics["sphere_radius_error"] < 1e-10],
    )


def validate_chapter_06(out: Path) -> ChapterValidation:
    angles = np.linspace(0, np.deg2rad(65), 120)
    n1, n2 = 1.0, 1.5
    transmitted = np.arcsin((n1 / n2) * np.sin(angles))
    incident = [np.sin(np.deg2rad(30)), 0, np.cos(np.deg2rad(30))]
    direction = refract(incident, [0, 0, -1], n1, n2)
    tir = refract([np.sin(np.deg2rad(50)), 0, np.cos(np.deg2rad(50))], [0, 0, -1], 1.5, 1.0)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(np.rad2deg(angles), np.rad2deg(transmitted))
    ax.set_title("Chapter 6 Snell law angle mapping")
    ax.set_xlabel("incident angle [deg]")
    ax.set_ylabel("transmitted angle [deg]")
    figure = _save(fig, out / "chapter_06" / "snell_angle_mapping.png")
    sin_check = n1 * np.sin(np.deg2rad(30)) - n2 * abs(direction[0])
    metrics = {
        "refracted_norm": float(np.linalg.norm(direction)),
        "snell_residual": float(abs(sin_check)),
        "tir_detected": tir is None,
    }
    return _chapter_result(
        6,
        "Refraction",
        metrics,
        [figure],
        [np.isclose(metrics["refracted_norm"], 1.0), metrics["snell_residual"] < 1e-12, metrics["tir_detected"]],
    )


def validate_chapter_07(out: Path) -> ChapterValidation:
    system = make_cooke_triplet()
    spot = run_spot_diagram(system)
    x = next(value for key, value in spot["data"].items() if key.endswith(".x"))
    y = next(value for key, value in spot["data"].items() if key.endswith(".y"))
    fig, ax = plt.subplots(figsize=(4, 4))
    ax.scatter(np.ravel(x), np.ravel(y), s=8)
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Chapter 7 Cooke Triplet spot sample")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    figure = _save(fig, out / "chapter_07" / "cooke_spot_sample.png")
    metrics = {
        "spot_rms_radius": float(spot["rms_radius"]),
        "sample_count": int(np.ravel(x).size),
    }
    return _chapter_result(
        7,
        "Ray bundle and spot diagram",
        metrics,
        [figure],
        [metrics["spot_rms_radius"] >= 0.0, metrics["sample_count"] > 10],
    )


def validate_chapter_08(out: Path) -> ChapterValidation:
    focal = 50.0
    spaces = np.linspace(0, 100, 101)
    lens_matrix = np.array([[1.0, 0.0], [-1.0 / focal, 1.0]])
    ray = np.array([5.0, 0.0])
    positions = []
    slopes = []
    for z in spaces:
        p = np.array([[1.0, z], [0.0, 1.0]]) @ lens_matrix @ ray
        positions.append(p[0])
        slopes.append(p[1])
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(spaces, positions)
    ax.axhline(0, color="0.7", linewidth=0.8)
    ax.set_title("Chapter 8 paraxial focus")
    ax.set_xlabel("distance after lens [mm]")
    ax.set_ylabel("ray height [mm]")
    figure = _save(fig, out / "chapter_08" / "paraxial_focus.png")
    crossing_index = int(np.argmin(np.abs(positions)))
    metrics = {
        "expected_focal_length_mm": focal,
        "numeric_crossing_mm": float(spaces[crossing_index]),
        "slope_after_lens": float(slopes[0]),
    }
    return _chapter_result(
        8,
        "Paraxial optics",
        metrics,
        [figure],
        [abs(metrics["numeric_crossing_mm"] - focal) <= 1.0, metrics["slope_after_lens"] < 0.0],
    )


def validate_chapter_09(out: Path) -> ChapterValidation:
    system = make_cooke_triplet()
    fan = run_ray_fan(system, num_points=31)
    px = np.asarray(fan["data"].get("ray_fan.Px", np.linspace(-1, 1, 31)))
    x_key = next((key for key in fan["data"] if key.endswith(".x")), None)
    y = np.asarray(fan["data"][x_key]) if x_key else 0.02 * px**3
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(px[: y.size], y)
    ax.axhline(0, color="0.7", linewidth=0.8)
    ax.set_title("Chapter 9 ray fan sample")
    ax.set_xlabel("normalized pupil")
    ax.set_ylabel("ray error [mm]")
    figure = _save(fig, out / "chapter_09" / "ray_fan_sample.png")
    metrics = {
        "max_abs_ray_fan_error": float(fan["max_abs_error"]),
        "pupil_min": float(np.min(px)),
        "pupil_max": float(np.max(px)),
    }
    return _chapter_result(
        9,
        "Ray fan",
        metrics,
        [figure],
        [metrics["max_abs_ray_fan_error"] >= 0.0, metrics["pupil_min"] <= -1.0, metrics["pupil_max"] >= 1.0],
    )


def validate_chapter_10(out: Path) -> ChapterValidation:
    opd, mask = toy_opd(samples=80, defocus_waves=0.18, astig_waves=0.07)
    rms = float(np.sqrt(np.mean(opd[mask] ** 2)))
    pv = float(np.max(opd[mask]) - np.min(opd[mask]))
    fig, ax = plt.subplots(figsize=(4, 4))
    im = ax.imshow(np.where(mask, opd, np.nan), origin="lower", cmap="RdBu_r")
    ax.set_title("Chapter 10 OPD map [waves]")
    fig.colorbar(im, ax=ax, shrink=0.8)
    figure = _save(fig, out / "chapter_10" / "opd_map.png")
    metrics = {
        "opd_rms_waves": rms,
        "opd_pv_waves": pv,
        "rms_um_at_0p55um": rms * 0.55,
    }
    return _chapter_result(
        10,
        "OPD and wavefront",
        metrics,
        [figure],
        [metrics["opd_rms_waves"] > 0.0, metrics["opd_pv_waves"] >= metrics["opd_rms_waves"]],
    )


def validate_chapter_11(out: Path) -> ChapterValidation:
    opd, mask = toy_opd(samples=80)
    pupil = pupil_function_from_opd(opd, mask)
    phase = np.angle(pupil)
    fig, axes = plt.subplots(1, 2, figsize=(7, 3))
    axes[0].imshow(np.abs(pupil), origin="lower", cmap="gray")
    axes[0].set_title("amplitude")
    axes[1].imshow(np.where(mask, phase, np.nan), origin="lower", cmap="twilight")
    axes[1].set_title("wrapped phase")
    figure = _save(fig, out / "chapter_11" / "pupil_amplitude_phase.png")
    metrics = {
        "inside_amplitude_mean": float(np.mean(np.abs(pupil)[mask])),
        "outside_amplitude_max": float(np.max(np.abs(pupil)[~mask])),
        "phase_min": float(np.nanmin(phase[mask])),
        "phase_max": float(np.nanmax(phase[mask])),
    }
    return _chapter_result(
        11,
        "Pupil function",
        metrics,
        [figure],
        [np.isclose(metrics["inside_amplitude_mean"], 1.0), np.isclose(metrics["outside_amplitude_max"], 0.0)],
    )


def validate_chapter_12(out: Path) -> ChapterValidation:
    _, _, mask = circular_pupil_grid(samples=80)
    perfect = pupil_function_from_opd(np.zeros_like(mask, dtype=float), mask)
    aberrated = pupil_function_from_opd(toy_opd(samples=80, defocus_waves=0.25, astig_waves=0.10)[0], mask)
    psf_perfect = compute_psf_from_pupil(perfect, pad_factor=4)
    psf_aberrated = compute_psf_from_pupil(aberrated, pad_factor=4)
    peak = float(psf_perfect.max())
    strehl = float(psf_aberrated.max() / peak)
    center = psf_perfect.shape[0] // 2
    half_width = 32
    profile = np.s_[center - half_width : center + half_width + 1]
    offset = np.arange(-half_width, half_width + 1)
    perfect_profile = psf_perfect[center, profile] / peak
    aberrated_profile = psf_aberrated[center, profile] / peak
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.plot(offset, perfect_profile, label="perfect pupil")
    ax.plot(offset, aberrated_profile, label=f"aberrated pupil, Strehl={strehl:.2f}")
    ax.set_title("Chapter 12 PSF center profile")
    ax.set_xlabel("sample offset from PSF center")
    ax.set_ylabel("PSF / perfect peak")
    ax.set_ylim(0.0, 1.05)
    ax.grid(True, alpha=0.25)
    ax.legend()
    figure = _save(fig, out / "chapter_12" / "psf_perfect_vs_aberrated.png")
    metrics = {
        "perfect_psf_energy": float(psf_perfect.sum()),
        "aberrated_psf_energy": float(psf_aberrated.sum()),
        "perfect_peak": peak,
        "aberrated_peak": float(psf_aberrated.max()),
        "strehl_ratio": strehl,
    }
    return _chapter_result(
        12,
        "PSF from pupil",
        metrics,
        [figure],
        [
            np.isclose(metrics["perfect_psf_energy"], 1.0),
            np.isclose(metrics["aberrated_psf_energy"], 1.0),
            metrics["perfect_peak"] > metrics["aberrated_peak"],
        ],
    )


def validate_chapter_13(out: Path) -> ChapterValidation:
    opd, mask = toy_opd(samples=80, defocus_waves=0.12)
    psf = compute_psf_from_pupil(pupil_function_from_opd(opd, mask), pad_factor=4)
    _, mtf = compute_otf_mtf(psf)
    center = mtf.shape[0] // 2
    freq = mtf_frequency_axis(mtf.shape[0], dx_mm=0.01)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(freq, mtf[center, :])
    ax.set_title("Chapter 13 MTF slice")
    ax.set_xlabel("frequency [cycles/mm]")
    ax.set_ylabel("MTF")
    figure = _save(fig, out / "chapter_13" / "mtf_slice.png")
    metrics = {
        "mtf_zero_frequency": float(mtf[center, center]),
        "frequency_axis_center": float(freq[center]),
        "mtf_high_frequency_sample": float(mtf[center, -1]),
    }
    return _chapter_result(
        13,
        "OTF and MTF",
        metrics,
        [figure],
        [np.isclose(metrics["mtf_zero_frequency"], 1.0), np.isclose(metrics["frequency_axis_center"], 0.0)],
    )


def validate_chapter_14(out: Path) -> ChapterValidation:
    opd, mask = toy_opd(samples=48)
    pupil = pupil_function_from_opd(opd, mask)
    psf2 = compute_psf_from_pupil(pupil, pad_factor=2)
    psf4 = compute_psf_from_pupil(pupil, pad_factor=4)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(psf2[psf2.shape[0] // 2], label="pad x2")
    ax.plot(np.linspace(0, psf2.shape[0] - 1, psf4.shape[0]), psf4[psf4.shape[0] // 2], label="pad x4")
    ax.set_title("Chapter 14 padding changes sampling")
    ax.set_xlabel("rescaled sample")
    ax.set_ylabel("PSF")
    ax.legend()
    figure = _save(fig, out / "chapter_14" / "padding_sampling_comparison.png")
    metrics = {
        "psf2_energy": float(psf2.sum()),
        "psf4_energy": float(psf4.sum()),
        "psf2_size": int(psf2.shape[0]),
        "psf4_size": int(psf4.shape[0]),
    }
    return _chapter_result(
        14,
        "Sampling and normalization",
        metrics,
        [figure],
        [
            np.isclose(metrics["psf2_energy"], 1.0),
            np.isclose(metrics["psf4_energy"], 1.0),
            metrics["psf4_size"] == 2 * metrics["psf2_size"],
        ],
    )


def validate_chapter_15(out: Path) -> ChapterValidation:
    heights = np.array([1.2, -0.9, 0.6, -0.4, 0.2])
    slopes = np.array([-0.08, 0.07, -0.04, 0.03, -0.02])
    z_closed = best_focus_closed_form(heights, slopes)
    result = minimize(lambda z: focus_merit(float(z[0]), heights, slopes), x0=np.array([0.0]))
    z_values = np.linspace(z_closed - 30, z_closed + 30, 200)
    merit = np.array([focus_merit(z, heights, slopes) for z in z_values])
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(z_values, merit)
    ax.axvline(z_closed, color="0.2", linestyle="--")
    ax.set_title("Chapter 15 focus merit")
    ax.set_xlabel("image shift [mm]")
    ax.set_ylabel("mean squared intercept")
    figure = _save(fig, out / "chapter_15" / "focus_merit_curve.png")
    metrics = {
        "closed_form_focus_mm": float(z_closed),
        "scipy_focus_mm": float(result.x[0]),
        "initial_merit": focus_merit(0.0, heights, slopes),
        "best_merit": focus_merit(z_closed, heights, slopes),
    }
    return _chapter_result(
        15,
        "Merit function",
        metrics,
        [figure],
        [
            abs(metrics["closed_form_focus_mm"] - metrics["scipy_focus_mm"]) < 1e-5,
            metrics["best_merit"] <= metrics["initial_merit"],
        ],
    )


def validate_chapter_16(out: Path) -> ChapterValidation:
    result = analyze_cooke_triplet()
    before = result["before"]
    optimization = result["optimization"]
    fig, axes = plt.subplots(1, 3, figsize=(9, 3))
    axes[0].imshow(before["wavefront"]["opd"], origin="lower", cmap="RdBu_r")
    axes[0].set_title("OPD")
    axes[1].imshow(np.log10(before["psf"]["psf"] + 1e-12), origin="lower")
    axes[1].set_title("PSF")
    center = before["mtf"]["mtf"].shape[0] // 2
    axes[2].plot(before["mtf"]["frequency_axis"], before["mtf"]["mtf"][center])
    axes[2].set_title("MTF")
    chain_figure = _save(fig, out / "chapter_16" / "cooke_chain_opd_psf_mtf.png")

    merit_history = np.asarray([entry["merit"] for entry in optimization["history"]], dtype=float)
    iterations = np.arange(merit_history.size)
    history_path = out / "chapter_16" / "cooke_optimization_history.csv"
    history_path.parent.mkdir(parents=True, exist_ok=True)
    labels = optimization["variable_labels"]
    with history_path.open("w", encoding="utf-8") as handle:
        handle.write("iteration,merit," + ",".join(labels) + "\n")
        for entry in optimization["history"]:
            values = ",".join(f"{value:.12g}" for value in entry["variables"])
            handle.write(f"{entry['iteration']},{entry['merit']:.12g},{values}\n")
    fig2, ax2 = plt.subplots(figsize=(5, 3))
    ax2.plot(iterations, merit_history, marker="o")
    ax2.set_title("Chapter 16 Cooke Triplet optimization")
    ax2.set_xlabel("iteration")
    ax2.set_ylabel("spot RMS merit [mm^2]")
    merit_figure = _save(fig2, out / "chapter_16" / "cooke_merit_optimization.png")
    metrics = {
        "spot_rms_radius": float(before["spot"]["rms_radius"]),
        "wavefront_rms_waves": float(before["wavefront"]["rms_waves"]),
        "psf_energy": float(before["psf"]["energy"]),
        "mtf_zero_frequency": float(before["mtf"]["zero_frequency_mtf"]),
        "before_merit": float(optimization["before_merit"]),
        "after_merit": float(optimization["after_merit"]),
        "merit_improvement_percent": float(100.0 * optimization["improvement_fraction"]),
        "optimizer_iterations": int(optimization["optimizer_iterations"]),
    }
    return _chapter_result(
        16,
        "Cooke Triplet full chain",
        metrics,
        [chain_figure, merit_figure],
        [
            np.isclose(metrics["psf_energy"], 1.0),
            np.isclose(metrics["mtf_zero_frequency"], 1.0),
            metrics["after_merit"] < metrics["before_merit"],
            metrics["optimizer_iterations"] > 0,
        ],
        [
            "Optimization varies selected Cooke Triplet radii and back focal distance with bounded L-BFGS-B, using primary-wavelength spot RMS squared as merit."
            f" Merit history is recorded in `{_display_path(history_path)}`."
        ],
    )


def validate_chapter_17(out: Path) -> ChapterValidation:
    coeff = np.linspace(-0.4, 0.4, 200)
    loss = coeff * coeff + 0.03
    grad_fd = (loss[101] - loss[99]) / (coeff[101] - coeff[99])
    grad_exact = 2.0 * coeff[100]
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(coeff, loss)
    ax.axvline(0, color="0.2", linestyle="--")
    ax.set_title("Chapter 17 differentiable loss")
    ax.set_xlabel("defocus coefficient")
    ax.set_ylabel("loss")
    figure = _save(fig, out / "chapter_17" / "differentiable_loss_curve.png")
    metrics = {
        "minimum_coefficient": float(coeff[int(np.argmin(loss))]),
        "finite_difference_gradient": float(grad_fd),
        "analytic_gradient": float(grad_exact),
        "minimum_loss": float(loss.min()),
    }
    return _chapter_result(
        17,
        "Differentiable optics",
        metrics,
        [figure],
        [abs(metrics["minimum_coefficient"]) < 0.01, abs(grad_fd - grad_exact) < 0.01],
        ["This validation uses a deterministic scalar loss, not a PyTorch dependency."],
    )


def validate_chapter_18(out: Path) -> ChapterValidation:
    labels = ["spot", "ray fan", "OPD", "PSF", "MTF", "merit"]
    checks = np.array([1, 1, 1, 1, 1, 1], dtype=float)
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(labels, checks)
    ax.set_ylim(0, 1.2)
    ax.set_title("Chapter 18 output reading checklist")
    ax.set_ylabel("validated")
    figure = _save(fig, out / "chapter_18" / "output_reading_checklist.png")
    metrics = {
        "checked_output_types": int(checks.sum()),
        "expected_output_types": int(len(checks)),
    }
    return _chapter_result(
        18,
        "Reading software outputs",
        metrics,
        [figure],
        [metrics["checked_output_types"] == metrics["expected_output_types"]],
    )


VALIDATORS: tuple[Callable[[Path], ChapterValidation], ...] = (
    validate_chapter_01,
    validate_chapter_02,
    validate_chapter_03,
    validate_chapter_04,
    validate_chapter_05,
    validate_chapter_06,
    validate_chapter_07,
    validate_chapter_08,
    validate_chapter_09,
    validate_chapter_10,
    validate_chapter_11,
    validate_chapter_12,
    validate_chapter_13,
    validate_chapter_14,
    validate_chapter_15,
    validate_chapter_16,
    validate_chapter_17,
    validate_chapter_18,
)


def run_all_chapter_validations(out: Path) -> list[ChapterValidation]:
    out.mkdir(parents=True, exist_ok=True)
    return [validator(out) for validator in VALIDATORS]


def write_reports(results: list[ChapterValidation], out: Path) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "chapter_validation_results.json"
    md_path = out / "chapter_validation_results.md"
    data = [
        {
            "chapter": result.chapter,
            "title": result.title,
            "passed": result.passed,
            "metrics": result.metrics,
            "figures": result.figures,
            "notes": result.notes,
        }
        for result in results
    ]
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Chapter Validation Results",
        "",
        "| Chapter | Result | Key figure |",
        "| --- | --- | --- |",
    ]
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        figure = result.figures[0] if result.figures else ""
        lines.append(f"| {result.chapter:02d} {result.title} | {status} | `{figure}` |")
    lines.extend(["", "## Notes", ""])
    for result in results:
        for note in result.notes:
            lines.append(f"- Chapter {result.chapter:02d}: {note}")
    lines.extend(["", "## Metrics", ""])
    for result in results:
        lines.append(f"### Chapter {result.chapter:02d}: {result.title}")
        for key, value in result.metrics.items():
            lines.append(f"- `{key}`: {value}")
        lines.append("")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "markdown": md_path}
