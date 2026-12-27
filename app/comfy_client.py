"""Async & sync client for driving local ComfyUI over HTTP + WebSocket."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import httpx
import websockets

from .config import COMFY_HOST, COMFY_PORT, COMFY_URL


class ComfyUIUnavailableError(RuntimeError):
    """Raised when the local ComfyUI backend is not running or reachable."""


class ComfyUIOOMError(RuntimeError):
    """Raised when ComfyUI aborts due to CUDA Out-Of-Memory."""


class ComfyUIExecutionError(RuntimeError):
    """Raised when a ComfyUI workflow fails with a node error."""


@dataclass
class ComfyOutputs:
    prompt_id: str
    images: list[tuple[str, bytes]]
    models_3d: list[tuple[str, bytes]]


def is_oom_error_text(msg: str) -> bool:
    low = msg.lower()
    return any(
        needle in low
        for needle in (
            "out of memory",
            "cuda out of memory",
            "oom",
            "allocation on device",
            "cublas_status_alloc_failed",
            "not enough memory",
        )
    )


class ComfyClient:
    def __init__(self, base_url: str = COMFY_URL) -> None:
        self.base_url = base_url.rstrip("/")
        self.ws_base = f"ws://{COMFY_HOST}:{COMFY_PORT}/ws"

    async def health(self) -> dict[str, Any] | None:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{self.base_url}/system_stats")
                if resp.status_code == 200:
                    return resp.json()
        except Exception:
            return None
        return None

    async def upload_image(self, image_path: Path, overwrite: bool = True) -> str:
        if not image_path.exists():
            raise FileNotFoundError(f"Input image not found: {image_path}")
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                with open(image_path, "rb") as fh:
                    files = {"image": (image_path.name, fh, "image/png")}
                    data = {"overwrite": "true" if overwrite else "false"}
                    resp = await client.post(f"{self.base_url}/upload/image", files=files, data=data)
                resp.raise_for_status()
                payload = resp.json()
                return payload["name"]
        except httpx.HTTPError as exc:
            raise ComfyUIUnavailableError(
                f"Could not upload image to ComfyUI ({self.base_url}): {exc}. "
                "ComfyUI appears offline — click 'Restart ComfyUI' or check logs/comfyui.log."
            ) from exc

    async def run_workflow(
        self,
        workflow: dict[str, Any],
        on_progress: Callable[[int, int, str], None] | None = None,
        timeout_sec: float = 600.0,
    ) -> ComfyOutputs:
        client_id = str(uuid.uuid4())
        ws_url = f"{self.ws_base}?clientId={client_id}"

        try:
            async with websockets.connect(ws_url, open_timeout=5.0, close_timeout=2.0) as ws:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(
                        f"{self.base_url}/prompt",
                        json={"prompt": workflow, "client_id": client_id},
                    )
                    if resp.status_code >= 400:
                        detail = resp.text
                        if is_oom_error_text(detail):
                            raise ComfyUIOOMError(detail)
                        raise ComfyUIExecutionError(f"ComfyUI rejected workflow ({resp.status_code}): {detail}")
                    prompt_id = resp.json()["prompt_id"]

                while True:
                    raw = await ws.recv()
                    if isinstance(raw, bytes):
                        continue
                    msg = json.loads(raw)
                    mtype = msg.get("type")
                    data = msg.get("data", {})

                    if mtype == "progress" and data.get("prompt_id") == prompt_id:
                        val = int(data.get("value", 0))
                        mx = max(1, int(data.get("max", 1)))
                        if on_progress:
                            on_progress(val, mx, f"Step {val}/{mx}")
                    elif mtype == "executing" and data.get("prompt_id") == prompt_id:
                        node_id = data.get("node")
                        if node_id is None:
                            break
                        node_title = workflow.get(str(node_id), {}).get("class_type", f"Node {node_id}")
                        if on_progress:
                            on_progress(0, 1, f"Running {node_title}...")
                    elif mtype == "execution_error" and data.get("prompt_id") == prompt_id:
                        err_text = str(data.get("exception_message") or data)
                        if is_oom_error_text(err_text):
                            raise ComfyUIOOMError(err_text)
                        raise ComfyUIExecutionError(f"ComfyUI error: {err_text}")

                return await self._collect_outputs(prompt_id, timeout_sec=timeout_sec)
        except (ComfyUIOOMError, ComfyUIExecutionError):
            raise
        except Exception as exc:
            raise ComfyUIUnavailableError(
                f"Local ComfyUI engine is not running on {self.base_url}. Run start.bat to launch it. ({exc})"
            ) from exc

    async def _collect_outputs(self, prompt_id: str, timeout_sec: float = 60.0) -> ComfyOutputs:
        images: list[tuple[str, bytes]] = []
        models_3d: list[tuple[str, bytes]] = []

        async with httpx.AsyncClient(timeout=timeout_sec) as client:
            hist_resp = await client.get(f"{self.base_url}/history/{prompt_id}")
            hist_resp.raise_for_status()
            history = hist_resp.json().get(prompt_id, {})
            outputs = history.get("outputs", {})

            for node_out in outputs.values():
                for img in node_out.get("images", []):
                    params = {
                        "filename": img["filename"],
                        "subfolder": img.get("subfolder", ""),
                        "type": img.get("type", "output"),
                    }
                    r = await client.get(f"{self.base_url}/view", params=params)
                    r.raise_for_status()
                    images.append((img["filename"], r.content))

                for key in ("3d", "models", "gltf", "files"):
                    for item in node_out.get(key, []):
                        params = {
                            "filename": item["filename"],
                            "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output"),
                        }
                        r = await client.get(f"{self.base_url}/view", params=params)
                        r.raise_for_status()
                        models_3d.append((item["filename"], r.content))

        return ComfyOutputs(prompt_id=prompt_id, images=images, models_3d=models_3d)
