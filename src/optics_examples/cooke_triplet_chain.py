"""Chapter 16 full-chain validation entrypoint."""

from __future__ import annotations

from typing import Any

from .optiland_adapter import (
    make_cooke_triplet,
    optimize_triplet,
    run_layout,
    run_mtf,
    run_psf,
    run_ray_fan,
    run_spot_diagram,
    run_wavefront,
)


def analyze_cooke_triplet(
    fields: Any = "all",
    wavelengths: Any = "all",
    primary_field: Any = (0.0, 0.0),
    primary_wavelength: float = 0.55,
) -> dict[str, Any]:
    system = make_cooke_triplet()
    before = {
        "layout": run_layout(system),
        "spot": run_spot_diagram(system, fields=fields, wavelengths=wavelengths),
        "ray_fan": run_ray_fan(system, fields=fields, wavelengths=wavelengths),
        "wavefront": run_wavefront(
            system,
            fields=primary_field,
            wavelength=primary_wavelength,
        ),
        "psf": run_psf(system, field=primary_field, wavelength=primary_wavelength),
        "mtf": run_mtf(system, field=primary_field, wavelength=primary_wavelength),
    }
    optimization = optimize_triplet(system)
    optimized = optimization["optimized_system"]
    after = {
        "layout": run_layout(optimized),
        "spot": run_spot_diagram(optimized, fields=fields, wavelengths=wavelengths),
        "ray_fan": run_ray_fan(optimized, fields=fields, wavelengths=wavelengths),
        "wavefront": run_wavefront(
            optimized,
            fields=primary_field,
            wavelength=primary_wavelength,
        ),
        "psf": run_psf(optimized, field=primary_field, wavelength=primary_wavelength),
        "mtf": run_mtf(optimized, field=primary_field, wavelength=primary_wavelength),
    }
    return {
        "system": system,
        "before": before,
        "after": after,
        "optimization": optimization,
    }
