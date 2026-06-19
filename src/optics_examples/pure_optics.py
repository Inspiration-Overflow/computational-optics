"""Small deterministic optics functions used by tests and examples."""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from scipy.fft import fft2, fftshift, ifftshift


ArrayLike = np.ndarray | list[float] | tuple[float, ...]


@dataclass(frozen=True)
class Ray:
    origin: np.ndarray
    direction: np.ndarray
    wavelength_um: float = 0.55
    opl: float = 0.0
    valid: bool = True

    @classmethod
    def from_values(
        cls,
        origin: ArrayLike,
        direction: ArrayLike,
        wavelength_um: float = 0.55,
    ) -> "Ray":
        return cls(
            origin=np.asarray(origin, dtype=float),
            direction=normalize(direction),
            wavelength_um=float(wavelength_um),
        )

    def advance(self, distance: float, refractive_index: float = 1.0) -> "Ray":
        distance = float(distance)
        return Ray(
            origin=self.origin + distance * self.direction,
            direction=self.direction,
            wavelength_um=self.wavelength_um,
            opl=self.opl + refractive_index * abs(distance),
            valid=self.valid,
        )


def normalize(vector: ArrayLike) -> np.ndarray:
    vector = np.asarray(vector, dtype=float)
    norm = np.linalg.norm(vector)
    if norm == 0:
        raise ValueError("Cannot normalize a zero vector.")
    return vector / norm


def intersect_plane(ray: Ray, z: float) -> tuple[float, np.ndarray]:
    dz = ray.direction[2]
    if abs(dz) < 1e-14:
        raise ValueError("Ray is parallel to the target plane.")
    t = (float(z) - ray.origin[2]) / dz
    return t, ray.origin + t * ray.direction


def intersect_sphere(
    ray: Ray,
    center: ArrayLike,
    radius: float,
) -> tuple[float, np.ndarray]:
    center = np.asarray(center, dtype=float)
    radius = float(radius)
    oc = ray.origin - center
    b = 2.0 * float(np.dot(ray.direction, oc))
    c = float(np.dot(oc, oc) - radius * radius)
    discriminant = b * b - 4.0 * c
    if discriminant < 0:
        raise ValueError("Ray misses the sphere.")
    roots = sorted(((-b - math.sqrt(discriminant)) / 2.0, (-b + math.sqrt(discriminant)) / 2.0))
    positive = [root for root in roots if root > 1e-12]
    if not positive:
        raise ValueError("Sphere intersections are behind the ray origin.")
    t = positive[0]
    return t, ray.origin + t * ray.direction


def refract(
    incident: ArrayLike,
    normal: ArrayLike,
    n1: float,
    n2: float,
) -> np.ndarray | None:
    incident = normalize(incident)
    normal = normalize(normal)
    cos_i = -float(np.dot(normal, incident))
    if cos_i < 0:
        normal = -normal
        cos_i = -float(np.dot(normal, incident))
    eta = float(n1) / float(n2)
    sin_t2 = eta * eta * (1.0 - cos_i * cos_i)
    if sin_t2 > 1.0:
        return None
    cos_t = math.sqrt(max(0.0, 1.0 - sin_t2))
    return normalize(eta * incident + (eta * cos_i - cos_t) * normal)


def circular_pupil_grid(samples: int = 64) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    axis = np.linspace(-1.0, 1.0, int(samples))
    x, y = np.meshgrid(axis, axis)
    mask = x * x + y * y <= 1.0
    return x, y, mask


def toy_opd(
    samples: int = 64,
    defocus_waves: float = 0.12,
    astig_waves: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    x, y, mask = circular_pupil_grid(samples)
    rho2 = x * x + y * y
    opd = defocus_waves * (2.0 * rho2 - 1.0) + astig_waves * (x * x - y * y)
    return np.where(mask, opd, 0.0), mask


def pupil_function_from_opd(
    opd_waves: np.ndarray,
    mask: np.ndarray,
    amplitude: np.ndarray | None = None,
) -> np.ndarray:
    opd_waves = np.asarray(opd_waves, dtype=float)
    mask = np.asarray(mask, dtype=bool)
    if amplitude is None:
        amplitude = np.ones_like(opd_waves)
    pupil = np.asarray(amplitude, dtype=float) * mask * np.exp(1j * 2.0 * np.pi * opd_waves)
    return pupil


def pad_array_centered(array: np.ndarray, pad_factor: int = 4) -> np.ndarray:
    array = np.asarray(array)
    if pad_factor < 1:
        raise ValueError("pad_factor must be at least 1.")
    rows, cols = array.shape
    out = np.zeros((rows * pad_factor, cols * pad_factor), dtype=array.dtype)
    row0 = (out.shape[0] - rows) // 2
    col0 = (out.shape[1] - cols) // 2
    out[row0 : row0 + rows, col0 : col0 + cols] = array
    return out


def compute_psf_from_pupil(pupil: np.ndarray, pad_factor: int = 4) -> np.ndarray:
    padded = pad_array_centered(np.asarray(pupil), pad_factor=pad_factor)
    field = fftshift(fft2(ifftshift(padded)))
    psf = np.abs(field) ** 2
    total = float(psf.sum())
    if total <= 0 or not np.isfinite(total):
        raise ValueError("PSF energy is not positive and finite.")
    return psf / total


def compute_otf_mtf(psf: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    psf = np.asarray(psf, dtype=float)
    otf = fftshift(fft2(ifftshift(psf)))
    center = (otf.shape[0] // 2, otf.shape[1] // 2)
    dc = abs(otf[center])
    if dc == 0:
        raise ValueError("OTF zero-frequency value is zero.")
    otf = otf / dc
    mtf = np.abs(otf)
    return otf, mtf


def mtf_frequency_axis(samples: int, dx_mm: float) -> np.ndarray:
    if dx_mm <= 0:
        raise ValueError("dx_mm must be positive.")
    return fftshift(np.fft.fftfreq(int(samples), d=float(dx_mm)))


def focus_merit(z: float, heights: np.ndarray, slopes: np.ndarray) -> float:
    intercepts = np.asarray(heights, dtype=float) + float(z) * np.asarray(slopes, dtype=float)
    return float(np.mean(intercepts * intercepts))


def best_focus_closed_form(heights: np.ndarray, slopes: np.ndarray) -> float:
    heights = np.asarray(heights, dtype=float)
    slopes = np.asarray(slopes, dtype=float)
    denominator = float(np.sum(slopes * slopes))
    if denominator == 0:
        raise ValueError("At least one slope must be nonzero.")
    return -float(np.sum(heights * slopes)) / denominator
