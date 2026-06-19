import numpy as np

from optics_examples.pure_optics import (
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


def test_ray_direction_stays_normalized_and_plane_intersection_is_finite():
    ray = Ray.from_values([0, 0, 0], [0.1, 0.0, 1.0])
    assert np.isclose(np.linalg.norm(ray.direction), 1.0)
    distance, point = intersect_plane(ray, z=10.0)
    assert distance > 0
    assert np.all(np.isfinite(point))
    assert np.isclose(point[2], 10.0)


def test_sphere_intersection_and_refraction_are_finite():
    ray = Ray.from_values([0, 0, -5], [0, 0, 1])
    distance, point = intersect_sphere(ray, center=[0, 0, 0], radius=2.0)
    assert np.isclose(distance, 3.0)
    assert np.allclose(point, [0, 0, -2])

    direction = refract([0.2, 0.0, 0.98], [0, 0, -1], 1.0, 1.5)
    assert direction is not None
    assert np.isclose(np.linalg.norm(direction), 1.0)
    assert np.all(np.isfinite(direction))


def test_pupil_psf_and_mtf_normalization():
    opd, mask = toy_opd(samples=48)
    pupil = pupil_function_from_opd(opd, mask)
    psf = compute_psf_from_pupil(pupil, pad_factor=2)
    assert psf.shape == (96, 96)
    assert np.all(psf >= 0)
    assert np.isclose(psf.sum(), 1.0)

    _, mtf = compute_otf_mtf(psf)
    center = (mtf.shape[0] // 2, mtf.shape[1] // 2)
    assert np.isclose(mtf[center], 1.0)
    assert np.all(np.isfinite(mtf))


def test_frequency_axis_and_focus_merit():
    axis = mtf_frequency_axis(samples=8, dx_mm=0.01)
    assert axis.shape == (8,)
    assert np.isclose(axis[4], 0.0)

    heights = np.array([1.0, -1.0, 0.5, -0.5])
    slopes = np.array([-0.1, 0.1, -0.05, 0.05])
    z = best_focus_closed_form(heights, slopes)
    assert focus_merit(z, heights, slopes) <= focus_merit(0.0, heights, slopes)


def test_circular_pupil_mask_has_expected_shape():
    x, y, mask = circular_pupil_grid(samples=32)
    assert x.shape == y.shape == mask.shape == (32, 32)
    assert mask.dtype == np.bool_
    assert mask.any()
