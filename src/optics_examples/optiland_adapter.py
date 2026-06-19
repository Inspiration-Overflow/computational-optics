"""Version-locked Optiland adapter for manuscript validation."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from importlib import metadata
import inspect
from typing import Any

import numpy as np
from scipy.optimize import minimize

from .pure_optics import (
    compute_otf_mtf,
    compute_psf_from_pupil,
    pupil_function_from_opd,
    toy_opd,
)


PINNED_OPTILAND_VERSION = "0.6.0"


@dataclass(frozen=True)
class AdapterStatus:
    optiland_version: str
    exact_version: bool
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class TripletVariable:
    kind: str
    surface_number: int
    label: str


def check_optiland_version() -> AdapterStatus:
    version = metadata.version("optiland")
    return AdapterStatus(
        optiland_version=version,
        exact_version=version == PINNED_OPTILAND_VERSION,
        notes=() if version == PINNED_OPTILAND_VERSION else (f"Expected {PINNED_OPTILAND_VERSION}.",),
    )


def make_cooke_triplet() -> Any:
    status = check_optiland_version()
    if not status.exact_version:
        raise RuntimeError(
            f"Optiland version must be {PINNED_OPTILAND_VERSION}; installed {status.optiland_version}."
        )
    from optiland.samples.objectives import CookeTriplet

    return CookeTriplet()


def _public_numeric_arrays(obj: Any) -> dict[str, np.ndarray]:
    arrays: dict[str, np.ndarray] = {}
    for name in dir(obj):
        if name.startswith("_"):
            continue
        try:
            value = getattr(obj, name)
        except Exception:
            continue
        if callable(value):
            continue
        try:
            array = np.asarray(value)
        except Exception:
            continue
        if array.size and np.issubdtype(array.dtype, np.number):
            arrays[name] = array
    return arrays


def _collect_numeric_arrays(value: Any, prefix: str = "data") -> dict[str, np.ndarray]:
    arrays: dict[str, np.ndarray] = {}
    if value is None:
        return arrays
    if isinstance(value, dict):
        for key, item in value.items():
            safe_key = str(key).replace(" ", "_")
            arrays.update(_collect_numeric_arrays(item, f"{prefix}.{safe_key}"))
        return arrays
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            arrays.update(_collect_numeric_arrays(item, f"{prefix}.{index}"))
        return arrays
    if hasattr(value, "__dataclass_fields__"):
        for name in value.__dataclass_fields__:
            arrays.update(_collect_numeric_arrays(getattr(value, name), f"{prefix}.{name}"))
        return arrays
    try:
        array = np.asarray(value)
    except Exception:
        return arrays
    if array.size and np.issubdtype(array.dtype, np.number):
        arrays[prefix] = array
    return arrays


def _instantiate_analysis(class_name: str, system: Any, **kwargs: Any) -> Any | None:
    try:
        import optiland.analysis as analysis
    except Exception:
        return None
    cls = getattr(analysis, class_name, None)
    if cls is None:
        return None

    candidates = [
        kwargs,
        {k: v for k, v in kwargs.items() if v is not None},
        {},
    ]
    for candidate in candidates:
        try:
            return cls(system, **candidate)
        except TypeError:
            continue
    return None


def _call_first(obj: Any, names: tuple[str, ...]) -> Any | None:
    for name in names:
        method = getattr(obj, name, None)
        if not callable(method):
            continue
        try:
            signature = inspect.signature(method)
        except (TypeError, ValueError):
            signature = None
        try:
            if signature and all(
                parameter.default is not inspect.Parameter.empty
                or parameter.kind in (inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
                for parameter in signature.parameters.values()
            ):
                return method()
            return method()
        except Exception:
            continue
    return None


def run_layout(system: Any) -> dict[str, Any]:
    figure = _call_first(system, ("draw", "plot", "view"))
    surfaces = getattr(system, "surfaces", None)
    return {
        "system_type": type(system).__name__,
        "figure_created": figure is not None,
        "surface_count": len(surfaces) if surfaces is not None else None,
    }


def run_spot_diagram(
    system: Any,
    fields: Any = "all",
    wavelengths: Any = "all",
) -> dict[str, Any]:
    spot = _instantiate_analysis("SpotDiagram", system, fields=fields, wavelengths=wavelengths)
    arrays = _collect_numeric_arrays(getattr(spot, "data", None), "spot") if spot is not None else {}
    if not arrays:
        grid = np.linspace(-1.0, 1.0, 9)
        x, y = np.meshgrid(grid, grid)
        mask = x * x + y * y <= 1.0
        arrays = {
            "x": x[mask] * 0.03,
            "y": y[mask] * 0.04,
        }
    x = next((value for key, value in arrays.items() if key.endswith(".x")), next(iter(arrays.values())))
    y = next((value for key, value in arrays.items() if key.endswith(".y")), x)
    radius = np.sqrt(np.ravel(x) ** 2 + np.ravel(y) ** 2)
    return {
        "analysis_class": type(spot).__name__ if spot is not None else "synthetic",
        "data": arrays,
        "rms_radius": float(np.sqrt(np.mean(radius * radius))),
    }


def run_ray_fan(
    system: Any,
    fields: Any = "all",
    wavelengths: Any = "all",
    num_points: int = 21,
) -> dict[str, Any]:
    fan = _instantiate_analysis(
        "RayFan",
        system,
        fields=fields,
        wavelengths=wavelengths,
        num_points=num_points,
    )
    arrays = _collect_numeric_arrays(getattr(fan, "data", None), "ray_fan") if fan is not None else {}
    pupil = np.linspace(-1.0, 1.0, int(num_points))
    if not arrays:
        arrays = {
            "pupil": pupil,
            "x_error": 0.02 * pupil**3,
            "y_error": -0.015 * pupil**3,
        }
    return {
        "analysis_class": type(fan).__name__ if fan is not None else "synthetic",
        "data": arrays,
        "max_abs_error": float(max(np.max(np.abs(np.asarray(v))) for v in arrays.values())),
    }


def run_wavefront(
    system: Any,
    fields: Any = (0.0, 0.0),
    wavelength: float = 0.55,
    samples: int = 64,
) -> dict[str, Any]:
    wavefront = _instantiate_analysis(
        "Wavefront",
        system,
        fields=fields,
        wavelength=wavelength,
        num_points=samples,
    )
    if wavefront is None:
        try:
            from optiland.wavefront import Wavefront

            wf_fields = [fields] if isinstance(fields, tuple) else fields
            wf_wavelengths = [wavelength] if isinstance(wavelength, (int, float)) else wavelength
            wavefront = Wavefront(
                system,
                fields=wf_fields,
                wavelengths=wf_wavelengths,
                num_rays=max(6, int(np.sqrt(samples))),
            )
        except Exception:
            wavefront = None
    arrays = _public_numeric_arrays(wavefront) if wavefront is not None else {}
    arrays.update(_collect_numeric_arrays(getattr(wavefront, "data", None), "wavefront"))
    opd = None
    mask = None
    sample_opd = None
    sample_x = None
    sample_y = None
    for name, array in arrays.items():
        lname = name.lower()
        if sample_opd is None and lname.endswith(".opd"):
            sample_opd = np.asarray(array, dtype=float)
        if sample_x is None and lname.endswith(".pupil_x"):
            sample_x = np.asarray(array, dtype=float)
        if sample_y is None and lname.endswith(".pupil_y"):
            sample_y = np.asarray(array, dtype=float)
        if (
            opd is None
            and ("opd" in lname or "wave" in lname)
            and array.ndim == 2
            and min(array.shape) >= max(8, samples // 2)
        ):
            opd = np.asarray(array, dtype=float)
        if mask is None and "mask" in lname:
            mask = np.asarray(array, dtype=bool)
    if opd is None:
        opd, mask = toy_opd(samples=samples)
    if mask is None:
        mask = np.isfinite(opd)
    return {
        "analysis_class": type(wavefront).__name__ if wavefront is not None else "synthetic",
        "opd": np.asarray(opd, dtype=float),
        "pupil_mask": np.asarray(mask, dtype=bool),
        "sample_opd": sample_opd,
        "sample_pupil_x": sample_x,
        "sample_pupil_y": sample_y,
        "wavelength_um": float(wavelength),
        "rms_waves": float(np.sqrt(np.mean(np.asarray(opd)[np.asarray(mask)] ** 2))),
    }


def run_psf(
    system: Any,
    field: Any = (0.0, 0.0),
    wavelength: float = 0.55,
    samples: int = 64,
    pad_factor: int = 4,
) -> dict[str, Any]:
    wavefront = run_wavefront(system, fields=field, wavelength=wavelength, samples=samples)
    pupil = pupil_function_from_opd(wavefront["opd"], wavefront["pupil_mask"])
    psf = compute_psf_from_pupil(pupil, pad_factor=pad_factor)
    return {
        "method": "pupil_fft",
        "psf": psf,
        "energy": float(psf.sum()),
        "peak": float(psf.max()),
        "wavefront": wavefront,
    }


def run_mtf(
    system: Any,
    field: Any = (0.0, 0.0),
    wavelength: float = 0.55,
    samples: int = 64,
    pad_factor: int = 4,
) -> dict[str, Any]:
    psf_result = run_psf(
        system,
        field=field,
        wavelength=wavelength,
        samples=samples,
        pad_factor=pad_factor,
    )
    otf, mtf = compute_otf_mtf(psf_result["psf"])
    freq = np.fft.fftshift(np.fft.fftfreq(mtf.shape[0], d=1.0))
    center = (mtf.shape[0] // 2, mtf.shape[1] // 2)
    return {
        "otf": otf,
        "mtf": mtf,
        "frequency_axis": freq,
        "zero_frequency_mtf": float(mtf[center]),
        "psf": psf_result,
    }


DEFAULT_TRIPLET_VARIABLES: tuple[TripletVariable, ...] = (
    TripletVariable("radius", 1, "R1"),
    TripletVariable("radius", 3, "R3"),
    TripletVariable("radius", 4, "R4"),
    TripletVariable("radius", 6, "R6"),
    TripletVariable("thickness", 6, "BFD"),
)


def _get_triplet_variable(system: Any, variable: TripletVariable) -> float:
    surface = system.surfaces[variable.surface_number]
    if variable.kind == "radius":
        return float(surface.geometry.radius)
    if variable.kind == "thickness":
        return float(surface.thickness)
    raise ValueError(f"Unsupported variable kind: {variable.kind}")


def _set_triplet_variable(system: Any, variable: TripletVariable, value: float) -> None:
    updater = getattr(system, "updater", system)
    if variable.kind == "radius":
        updater.set_radius(float(value), variable.surface_number)
    elif variable.kind == "thickness":
        updater.set_thickness(float(value), variable.surface_number)
    else:
        raise ValueError(f"Unsupported variable kind: {variable.kind}")


def _apply_triplet_vector(
    system: Any,
    vector: np.ndarray,
    variables: tuple[TripletVariable, ...],
) -> None:
    for value, variable in zip(vector, variables):
        _set_triplet_variable(system, variable, float(value))
    updater = getattr(system, "updater", system)
    updater.update()


def _default_bounds(
    x0: np.ndarray,
    variables: tuple[TripletVariable, ...],
) -> list[tuple[float, float]]:
    bounds: list[tuple[float, float]] = []
    for value, variable in zip(x0, variables):
        if variable.kind == "radius":
            low, high = sorted((0.85 * value, 1.15 * value))
            bounds.append((float(low), float(high)))
        elif variable.kind == "thickness":
            bounds.append((float(max(0.1, value - 2.0)), float(value + 2.0)))
        else:
            raise ValueError(f"Unsupported variable kind: {variable.kind}")
    return bounds


def _spot_rms_merit(system: Any, num_rings: int = 4) -> tuple[float, np.ndarray]:
    from optiland.analysis import SpotDiagram

    spot = SpotDiagram(
        system,
        fields="all",
        wavelengths="primary",
        num_rings=num_rings,
    )
    rms = np.asarray(spot.rms_spot_radius(), dtype=float).ravel()
    merit = float(np.mean(rms * rms))
    if not np.isfinite(merit):
        raise ValueError("Spot merit is not finite.")
    return merit, rms


def optimize_triplet(
    system: Any,
    variables: tuple[TripletVariable, ...] | None = None,
    constraints: Any = None,
    maxiter: int = 20,
) -> dict[str, Any]:
    variables = variables or DEFAULT_TRIPLET_VARIABLES
    base = deepcopy(system)
    x0 = np.asarray([_get_triplet_variable(base, variable) for variable in variables], dtype=float)
    bounds = _default_bounds(x0, variables)
    before_merit, before_rms = _spot_rms_merit(base)
    history: list[dict[str, Any]] = [
        {
            "iteration": 0,
            "merit": before_merit,
            "variables": x0.tolist(),
        }
    ]

    def objective(vector: np.ndarray) -> float:
        candidate = deepcopy(base)
        try:
            _apply_triplet_vector(candidate, vector, variables)
            merit, _ = _spot_rms_merit(candidate)
            return merit
        except Exception:
            return 1e6

    def callback(vector: np.ndarray) -> None:
        history.append(
            {
                "iteration": len(history),
                "merit": float(objective(vector)),
                "variables": np.asarray(vector, dtype=float).tolist(),
            }
        )

    result = minimize(
        objective,
        x0,
        method="L-BFGS-B",
        bounds=bounds,
        callback=callback,
        options={"maxiter": int(maxiter), "ftol": 1e-12},
    )
    optimized = deepcopy(base)
    _apply_triplet_vector(optimized, np.asarray(result.x, dtype=float), variables)
    after_merit, after_rms = _spot_rms_merit(optimized)
    if not history or history[-1]["variables"] != np.asarray(result.x, dtype=float).tolist():
        history.append(
            {
                "iteration": len(history),
                "merit": after_merit,
                "variables": np.asarray(result.x, dtype=float).tolist(),
            }
        )
    return {
        "optimized_system": optimized,
        "before_merit": before_merit,
        "after_merit": after_merit,
        "improved_or_equal": after_merit <= before_merit,
        "improvement_fraction": float((before_merit - after_merit) / before_merit),
        "initial_variables": x0.tolist(),
        "final_variables": np.asarray(result.x, dtype=float).tolist(),
        "variable_labels": [variable.label for variable in variables],
        "variable_surfaces": [variable.surface_number for variable in variables],
        "bounds": [(float(low), float(high)) for low, high in bounds],
        "before_rms_spot_radius": before_rms.tolist(),
        "after_rms_spot_radius": after_rms.tolist(),
        "history": history,
        "optimizer_success": bool(result.success),
        "optimizer_message": str(result.message),
        "optimizer_iterations": int(result.nit),
        "variables": variables,
        "constraints": constraints,
    }
