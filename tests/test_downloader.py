"""Test HTTP Range resume support in ModelDownloader using a local test server."""

from __future__ import annotations

import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app.downloader import ModelDownloader
from app.models_manifest import ModelArtifact


def test_resume_download_over_range_http(tmp_path: Path, monkeypatch):
    payload = os.urandom(128 * 1024)

    class RangeHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                start = int(rng.split("=")[1].split("-")[0])
                chunk = payload[start:]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{len(payload)-1}/{len(payload)}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self.wfile.write(chunk)
            else:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), RangeHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        monkeypatch.setattr("app.models_manifest.MODELS_DIR", tmp_path)
        art = ModelArtifact(
            id="test_bin",
            name="Test Model",
            repo_id="local/test",
            url=f"http://127.0.0.1:{port}/test.safetensors",
            target_subdir="checkpoints",
            filename="test.safetensors",
            size_bytes=len(payload),
            license_name="MIT",
            license_url="https://example.com",
            commercial_safe=True,
            role="Test",
        )
        # Seed a partial download (.part) with the first 40 KB
        target = tmp_path / "checkpoints" / "test.safetensors"
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".safetensors.part")
        part.write_bytes(payload[:40960])

        out = ModelDownloader.download_single_artifact(art)
        assert out == target
        assert target.exists()
        assert not part.exists()
        assert target.read_bytes() == payload
    finally:
        srv.shutdown()
