"""Verify GPU VRAM tier recommendation and automatic OOM fallback sequence."""

from __future__ import annotations

from app.hardware import (
    detect_hardware,
    format_oom_message,
    next_fallback_2d_tier,
    next_fallback_3d_tier,
    recommend_2d_tier,
    recommend_3d_tier,
)


def test_vram_tier_recommendations():
    assert recommend_2d_tier(4096, True) == "low"
    assert recommend_2d_tier(6144, True) == "low"
    assert recommend_2d_tier(8192, True) == "medium"
    assert recommend_2d_tier(12288, True) == "high"  # RTX 3080 Ti 12GB
    assert recommend_2d_tier(24576, True) == "ultra"
    assert recommend_2d_tier(0, False) == "low"

    assert recommend_3d_tier(8192, True) == "3d_fast"
    assert recommend_3d_tier(12288, True) == "3d_high"
    assert recommend_3d_tier(24576, True) == "3d_ultra"


def test_oom_fallback_ladder():
    assert next_fallback_2d_tier("ultra") == "high"
    assert next_fallback_2d_tier("high") == "medium"
    assert next_fallback_2d_tier("medium") == "low"
    assert next_fallback_2d_tier("low") is None

    assert next_fallback_3d_tier("3d_ultra") == "3d_high"
    assert next_fallback_3d_tier("3d_high") == "3d_fast"
    assert next_fallback_3d_tier("3d_fast") is None

    msg = format_oom_message("high", "medium")
    assert "GPU memory full" in msg and "medium" in msg


def test_detect_hardware_returns_valid_profile():
    hw = detect_hardware()
    assert hw.cpu_count >= 1
    assert hw.disk_free_gb > 0
    assert hw.recommended_2d_tier in ("low", "medium", "high", "ultra")
    assert hw.recommended_3d_tier in ("3d_fast", "3d_high", "3d_ultra")
