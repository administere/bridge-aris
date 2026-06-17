#!/usr/bin/env python3
"""Unit tests for bridge_pipeline.py point cloud processing functions.

Uses minimal synthetic point clouds with known ground truth to validate
each stage independently.
"""

import numpy as np
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import open3d as o3d
import laspy
from bridge_pipeline import (
    downsample, segment_multiple_planes, classify_planes,
    compute_deck_from_plane, find_piers_abutments, extract_dimensions,
    detect_arch_curvature, compute_multi_span, extract_terrain_profile,
    filter_by_classification,
)

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  ✅ {name}")
    else:
        FAILED += 1
        print(f"  ❌ {name} — {detail}")


def make_flat_plane(n_pts, z, x_range=(-10, 10), y_range=(-5, 5), noise=0.01):
    """Generate a flat horizontal plane with noise."""
    x = np.random.uniform(*x_range, n_pts)
    y = np.random.uniform(*y_range, n_pts)
    z_arr = np.full(n_pts, z) + np.random.normal(0, noise, n_pts)
    return np.column_stack([x, y, z_arr])


def make_vertical_cluster(cx, cy, z_bottom, z_top, n_pts, noise=0.05):
    """Generate vertical column points (simulating a pier)."""
    x = np.random.normal(cx, noise, n_pts)
    y = np.random.normal(cy, noise, n_pts)
    z = np.random.uniform(z_bottom, z_top, n_pts)
    return np.column_stack([x, y, z])


def pts_to_pcd(pts):
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(pts)
    return pcd


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 1: Downsampling
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_downsample():
    print("\n━━━ Downsampling ━━━")
    pts = make_flat_plane(10000, z=5.0)
    pcd = pts_to_pcd(pts)
    pcd_down = downsample(pcd, voxel_size=0.5)
    check("Reduces point count", len(pcd_down.points) < 10000)
    check("Keeps reasonable density", len(pcd_down.points) > 100)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 2: RANSAC plane segmentation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_ransac():
    print("\n━━━ RANSAC Segmentation ━━━")
    # Ground at z=0, deck at z=5
    ground = make_flat_plane(5000, z=0.0)
    deck = make_flat_plane(3000, z=5.0)
    all_pts = np.vstack([ground, deck])
    pcd = pts_to_pcd(all_pts)

    planes, remaining = segment_multiple_planes(pcd, distance_threshold=0.2, max_planes=5)
    check("Finds 2+ planes", len(planes) >= 2)

    ground_p, deck_p, others = classify_planes(planes)
    check("Ground plane found", ground_p is not None)
    check("Deck plane found", deck_p is not None)
    if ground_p:
        check("Ground below deck", ground_p['z_median'] < deck_p['z_median'])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 3: Deck dimension extraction
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_deck_extraction():
    print("\n━━━ Deck Dimension Extraction ━━━")
    # Rectangular deck: 30m x 8m, oriented along X axis
    x = np.random.uniform(-15, 15, 5000)
    y = np.random.uniform(-4, 4, 5000)
    z = np.full(5000, 5.0) + np.random.normal(0, 0.02, 5000)
    pts = np.column_stack([x, y, z])
    pcd = pts_to_pcd(pts)

    deck_plane = {'pcd': pcd, 'z_median': 5.0, 'n_points': 5000,
                  'model': [0, 0, 1, -5.0]}
    info = compute_deck_from_plane(deck_plane)
    check("Deck not None", info is not None)
    if info:
        check("Length ~30m", 28 < info['length'] < 32,
              f"got {info['length']:.1f}m")
        check("Width ~8m", 7 < info['width'] < 9,
              f"got {info['width']:.1f}m")
        check("Elevation ~5m", abs(info['elevation'] - 5.0) < 0.2,
              f"got {info['elevation']:.2f}m")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 4: Pier detection
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_pier_detection():
    print("\n━━━ Pier Detection ━━━")
    # Two piers at x=-6 and x=6, spanning z=0 to z=5
    pier1 = make_vertical_cluster(cx=-6, cy=0, z_bottom=0, z_top=5, n_pts=500)
    pier2 = make_vertical_cluster(cx=6, cy=0, z_bottom=0, z_top=5, n_pts=500)
    # Some scattered noise
    noise_pts = np.random.uniform(-10, 10, (200, 3))
    noise_pts[:, 2] = np.random.uniform(1, 4, 200)
    all_pts = np.vstack([pier1, pier2, noise_pts])

    pcd = pts_to_pcd(all_pts)
    deck_info = {
        'start': [-15, 0, 5], 'end': [15, 0, 5],
        'axis_direction': [1.0, 0.0], 'perpendicular_direction': [0.0, 1.0],
        'length': 30, 'width': 8,
    }
    piers, abutments = find_piers_abutments(
        pcd, deck_elevation=5.0, ground_elevation=0.0,
        deck_info=deck_info, eps=0.8, min_points=30
    )
    check("Finds 2 piers", len(piers) == 2,
          f"got {len(piers)}: {[(p.get('height'), p.get('x')) for p in piers]}")
    if len(piers) >= 2:
        xs = sorted([p['x'] for p in piers])
        check("Pier 1 near x=-6", abs(xs[0] + 6) < 1.5, f"got {xs[0]:.1f}")
        check("Pier 2 near x=6", abs(xs[1] - 6) < 1.5, f"got {xs[1]:.1f}")
        for p in piers:
            check(f"Pier height ~5m", 3 < p['height'] < 7,
                  f"got {p['height']:.1f}m")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 5: Dimension computation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_dimensions():
    print("\n━━━ Dimension Computation ━━━")
    deck_info = {
        'length': 30.0, 'width': 8.0, 'elevation': 5.0,
        'axis_direction': [1.0, 0.0], 'perpendicular_direction': [0.0, 1.0],
        'start': [-15, 0, 5], 'end': [15, 0, 5],
        'center': [0, 0, 5.0],
    }
    piers = [
        {'x': -6.0, 'y': 0.0, 'z': 2.5, 'height': 5.0, 'n_points': 500},
        {'x': 6.0, 'y': 0.0, 'z': 2.5, 'height': 5.0, 'n_points': 500},
    ]
    all_pts = np.random.uniform(-20, 20, (100, 3))
    all_pts[:, 2] = np.random.uniform(0, 6, 100)

    dims = extract_dimensions(deck_info, piers, ground_elevation=-1.0,
                               deck_elevation=5.0, all_points=all_pts)
    check("Span correct", dims['span_length'] == 30.0)
    check("Width correct", dims['deck_width'] == 8.0)
    check("Clearance ~6m", abs(dims['clearance_under_bridge'] - 6.0) < 0.1,
          f"got {dims['clearance_under_bridge']:.1f}")
    check("2 piers", dims['num_piers'] == 2)
    if dims['pier_spacings']:
        check("Pier spacing ~12m", abs(dims['pier_spacings'][0] - 12.0) < 0.5,
              f"got {dims['pier_spacings'][0]:.1f}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 6: Arch curvature detection
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_arch_detection():
    print("\n━━━ Arch Curvature Detection ━━━")
    # Generate parabolic arch points
    x = np.linspace(-20, 20, 200)
    x_pts = np.tile(x, 20) + np.random.normal(0, 0.3, 4000)
    z = 8.0 * (1 - 4 * (x_pts / 40) ** 2)  # Parabola with 8m rise
    y = np.random.uniform(-3, 3, 4000)
    pts = np.column_stack([x_pts, y, z])

    is_arch, score = detect_arch_curvature(pts)
    check("Arch detected", is_arch, f"score={score:.4f}")

    # Flat deck should NOT be detected as arch
    x_flat = np.random.uniform(-15, 15, 2000)
    z_flat = np.full(2000, 5.0) + np.random.normal(0, 0.05, 2000)
    y_flat = np.random.uniform(-4, 4, 2000)
    pts_flat = np.column_stack([x_flat, y_flat, z_flat])

    is_arch2, score2 = detect_arch_curvature(pts_flat)
    check("Flat deck not arch", not is_arch2, f"score={score2:.4f}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 7: Multi-span computation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_multi_span():
    print("\n━━━ Multi-Span Computation ━━━")
    deck_info = {
        'start': [-15, 0, 5], 'end': [15, 0, 5],
        'axis_direction': [1.0, 0.0],
    }
    piers = [
        {'x': -6.0, 'y': 0, 'z': 2.5, 'height': 5},
        {'x': 6.0, 'y': 0, 'z': 2.5, 'height': 5},
    ]
    spans = compute_multi_span(piers, deck_info)
    check("3 spans", len(spans) == 3, f"got {len(spans)}: {spans}")
    if len(spans) == 3:
        check("Span 1 ~9m", 7 < spans[0] < 10, f"got {spans[0]:.1f}")
        check("Span 2 ~12m", 11 < spans[1] < 13, f"got {spans[1]:.1f}")
        check("Span 3 ~9m", 7 < spans[2] < 10, f"got {spans[2]:.1f}")

    # No piers
    spans_empty = compute_multi_span([], deck_info)
    check("No piers = empty spans", spans_empty == [])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 8: Terrain profile extraction
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_terrain_profile():
    print("\n━━━ Terrain Profile Extraction ━━━")
    # Flat ground
    ground_pts = make_flat_plane(5000, z=0.0, x_range=(-20, 20), y_range=(-10, 10))
    ground_pcd = pts_to_pcd(ground_pts)
    ground_plane = {'pcd': ground_pcd, 'z_median': 0.0}

    deck_info = {
        'start': [-15, 0, 5], 'end': [15, 0, 5],
        'axis_direction': [1.0, 0.0], 'length': 30,
    }

    profile = extract_terrain_profile(ground_plane, deck_info, num_samples=10)
    check("Profile has samples", len(profile) > 0)
    if profile:
        check("Terrain Z ~0", all(abs(p['z']) < 0.5 for p in profile),
              f"Z range: {min(p['z'] for p in profile):.2f} to {max(p['z'] for p in profile):.2f}")

    # No ground plane
    empty = extract_terrain_profile(None, deck_info)
    check("No ground = empty profile", empty == [])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Test 9: Vegetation filtering
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_veg_filter():
    print("\n━━━ Vegetation Filtering ━━━")
    # Create synthetic LAS with classification
    n_pts = 1000
    pts = np.random.uniform(0, 10, (n_pts, 3))
    pts[:, 2] = np.random.uniform(0, 5, n_pts)
    pcd = pts_to_pcd(pts)

    # Create LAS file with classes
    tf = tempfile.NamedTemporaryFile(suffix='.las', delete=False)
    tf.close()
    try:
        header = laspy.LasHeader(point_format=3, version="1.2")
        las = laspy.LasData(header)
        las.x = pts[:, 0]
        las.y = pts[:, 1]
        las.z = pts[:, 2]
        # Half vegetation, half structure
        class_ids = np.full(n_pts, 6, dtype=np.uint8)  # All building
        class_ids[:200] = 3  # Low veg
        class_ids[200:400] = 4  # Med veg
        class_ids[400:450] = 5  # High veg
        las.classification = class_ids
        las.write(tf.name)

        # Only raw pts is passed (pre-downsample), pcd is downsampled
        result_pcd, veg_mask, _ = filter_by_classification(pts, tf.name, pcd)
        check("Veg filter returns pcd", result_pcd is not None)
    finally:
        Path(tf.name).unlink(missing_ok=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def run_all():
    global PASSED, FAILED
    PASSED = FAILED = 0
    print("=" * 60)
    print("Bridge Pipeline v0.4 — Test Suite")
    print("=" * 60)

    test_downsample()
    test_ransac()
    test_deck_extraction()
    test_pier_detection()
    test_dimensions()
    test_arch_detection()
    test_multi_span()
    test_terrain_profile()
    test_veg_filter()

    print(f"\n{'=' * 60}")
    print(f"Results: {PASSED} passed, {FAILED} failed out of {PASSED + FAILED}")
    print(f"{'=' * 60}")
    return FAILED == 0


if __name__ == "__main__":
    ok = run_all()
    sys.exit(0 if ok else 1)
