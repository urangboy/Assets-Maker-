"""Integration tests for FastAPI backend endpoints and sample rigging flow."""

from __future__ import annotations

from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image

from app.server import app


def test_state_and_static_ui():
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    assert "LowPoly Character Creator" in r.text

    st = client.get("/api/state")
    assert st.status_code == 200
    data = st.json()
    assert set(data["tiers_2d"].keys()) == {"low", "medium", "high", "ultra"}
    assert set(data["tiers_3d"].keys()) == {"3d_fast", "3d_high", "3d_ultra"}


def test_upload_transparent_export_and_demo_rig():
    client = TestClient(app)

    # Create sample PNG and upload it
    img = Image.new("RGB", (64, 64), (242, 240, 236))
    for x in range(20, 44):
        for y in range(12, 56):
            img.putpixel((x, y), (110, 150, 130))
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    up = client.post("/api/uploads", files={"file": ("test.png", buf.read(), "image/png")}, data={"role": "character"})
    assert up.status_code == 200
    uploaded_path = up.json()["path"]

    # Export transparent PNG
    tr = client.post("/api/export/transparent", json={"image_path": uploaded_path})
    assert tr.status_code == 200
    cut_url = tr.json()["path"]
    cut_res = client.get(cut_url)
    assert cut_res.status_code == 200
    assert Image.open(BytesIO(cut_res.content)).mode == "RGBA"

    # Rig bundled sample low-poly mesh and verify downloadable GLB
    rig = client.post("/api/demo/rig-sample")
    assert rig.status_code == 200
    rig_data = rig.json()
    assert rig_data["metadata"]["stats"]["godot_ready"] is True
    glb_res = client.get(rig_data["files"]["glb"])
    assert glb_res.status_code == 200
    assert glb_res.content[:4] == b"glTF"
