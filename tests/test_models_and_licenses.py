"""Verify commercial licenses and live Hugging Face URL availability for every model artifact."""

from __future__ import annotations

import httpx

from app.models_manifest import ARTIFACTS, TIERS_2D, TIERS_3D


FORBIDDEN_TERMS = ("hunyuan", "pixal3d", "rmbg", "sdxl-turbo", "sdxl_turbo", "faceid", "cc-by-nc")


def test_all_models_commercial_safe_and_no_forbidden_models():
    assert len(ARTIFACTS) >= 15
    for aid, art in ARTIFACTS.items():
        assert art.commercial_safe is True, f"{aid} must be commercial_safe"
        assert art.license_name, f"{aid} missing license_name"
        combined = f"{art.id} {art.name} {art.repo_id} {art.url} {art.license_name}".lower()
        for bad in FORBIDDEN_TERMS:
            assert bad not in combined, f"Forbidden model/license term '{bad}' found in {aid}"


def test_tiers_have_increasing_vram_and_valid_artifacts():
    order_2d = ["low", "medium", "high", "ultra"]
    vrams = [TIERS_2D[t].vram_min_gb for t in order_2d]
    assert vrams == sorted(vrams)
    for t in order_2d:
        for aid in TIERS_2D[t].artifact_ids:
            assert aid in ARTIFACTS

    order_3d = ["3d_fast", "3d_high", "3d_ultra"]
    vrams3 = [TIERS_3D[t].vram_min_gb for t in order_3d]
    assert vrams3 == sorted(vrams3)
    for t in order_3d:
        for aid in TIERS_3D[t].artifact_ids:
            assert aid in ARTIFACTS


def test_huggingface_urls_exist_via_head():
    with httpx.Client(follow_redirects=True, timeout=15.0) as client:
        for aid, art in ARTIFACTS.items():
            resp = client.head(art.url)
            assert resp.status_code == 200, f"HEAD failed for {aid} ({art.url}): {resp.status_code}"
