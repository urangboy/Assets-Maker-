"""FastAPI backend server for LowPoly Character Creator."""

from __future__ import annotations

import asyncio
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .comfy_client import (
    ComfyClient,
    ComfyUIExecutionError,
    ComfyUIOOMError,
    ComfyUIUnavailableError,
)
from .comfy_launcher import read_log_tail, spawn_comfyui_window, stop_comfyui
from .config import (
    ASSETS_DIR,
    COMFY_LOG_FILE,
    FRONTEND_DIR,
    OUTPUT_DIR,
    build_character_prompt,
    ensure_runtime_dirs,
)
from .downloader import ModelDownloader
from .hardware import (
    detect_hardware,
    format_oom_message,
    next_fallback_2d_tier,
    next_fallback_3d_tier,
)
from .history import get_record, list_history, make_timestamp_slug, save_output_record
from .image_utils import (
    ensure_openpose_guides,
    remove_studio_background_pil,
    split_turnaround_sheet,
)
from .models_manifest import RigTierId, TIERS_2D, TIERS_3D, TierId
from .rigging.sample_character import (
    create_sample_character_images,
    create_sample_lowpoly_character_glb,
)
from .rigging.unirig_bridge import rig_and_animate_glb
from .workflows import (
    build_image_to_lowpoly_workflow,
    build_text_to_lowpoly_workflow,
    build_transparent_png_workflow,
    build_trellis2_3d_workflow,
    build_turnaround_workflow,
)

ensure_runtime_dirs()
ensure_openpose_guides()
create_sample_character_images()

app = FastAPI(title="LowPoly Character Creator", version=__version__)
comfy = ComfyClient()
downloader = ModelDownloader()


@dataclass
class JobState:
    job_id: str
    status: str = "queued"  # queued | running | completed | error
    percent: float = 0.0
    message: str = "Starting..."
    notices: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "percent": round(self.percent, 1),
            "message": self.message,
            "notices": self.notices,
            "result": self.result,
            "error": self.error,
        }


JOBS: dict[str, JobState] = {}


class DownloadTierRequest(BaseModel):
    tier_type: str  # "2d" | "3d"
    tier_id: str


class TextGenerateRequest(BaseModel):
    prompt: str = "female demon farmer, horns, simple medieval kurta, rope belt"
    tier_id: TierId = "high"
    seed: int = 42
    style_strength: float = 0.78
    style_image_path: str | None = None
    enforce_apose: bool = True
    hair_style: str = "keep"
    hair_color: str = ""
    skin_color: str = ""
    outfit_color: str = ""
    horns: bool = True
    tail: bool = False
    species_lower: str = "human"
    transparent_bg: bool = False


class ImageGenerateRequest(BaseModel):
    input_image_path: str
    prompt: str = ""
    tier_id: TierId = "high"
    seed: int = 42
    style_strength: float = 0.80
    keep_original: float = 0.65
    style_image_path: str | None = None
    hair_style: str = "keep"
    hair_color: str = ""
    skin_color: str = ""
    outfit_color: str = ""
    horns: bool = False
    tail: bool = False
    species_lower: str = "human"
    transparent_bg: bool = False


class TurnaroundRequest(BaseModel):
    character_image_path: str
    prompt: str = "fantasy character"
    tier_id: TierId = "high"
    seed: int = 42
    hair_style: str = "keep"
    hair_color: str = ""
    skin_color: str = ""
    outfit_color: str = ""
    horns: bool = False
    tail: bool = False
    species_lower: str = "human"
    transparent_bg: bool = False


class TransparentRequest(BaseModel):
    image_path: str


class Rig3DRequest(BaseModel):
    character_image_path: str
    tier_3d_id: RigTierId = "3d_high"
    seed: int = 42


def _resolve_local_file(web_or_rel: str) -> Path:
    cleaned = web_or_rel.lstrip("/")
    if cleaned.startswith("output/"):
        candidate = (OUTPUT_DIR / cleaned[len("output/"):]).resolve()
        if OUTPUT_DIR.resolve() in candidate.parents or candidate == OUTPUT_DIR.resolve():
            if candidate.exists():
                return candidate
    if cleaned.startswith("assets/"):
        candidate = (ASSETS_DIR / cleaned[len("assets/"):]).resolve()
        if ASSETS_DIR.resolve() in candidate.parents and candidate.exists():
            return candidate
    p = Path(web_or_rel).resolve()
    if p.exists() and (OUTPUT_DIR.resolve() in p.parents or ASSETS_DIR.resolve() in p.parents):
        return p
    raise FileNotFoundError(f"Referenced image file not found: {web_or_rel}")


def _to_web_path(path: Path) -> str:
    rel = path.resolve().relative_to(OUTPUT_DIR.resolve())
    return f"/output/{rel.as_posix()}"


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/state")
async def get_state() -> dict[str, Any]:
    hw = detect_hardware()
    comfy_stats = await comfy.health()
    comfy_running = comfy_stats is not None
    return {
        "version": __version__,
        "hardware": hw.to_dict(),
        "comfy_running": comfy_running,
        "comfy_log_path": "logs/comfyui.log",
        "comfy_log_tail": [] if comfy_running else read_log_tail(COMFY_LOG_FILE, lines=10),
        "recommended_2d_tier": hw.recommended_2d_tier,
        "recommended_3d_tier": hw.recommended_3d_tier,
        "tiers_2d": {k: v.to_dict() for k, v in TIERS_2D.items()},
        "tiers_3d": {k: v.to_dict() for k, v in TIERS_3D.items()},
        "download_progress": downloader.progress.to_dict(),
        "samples": {
            "character_input": "/assets/samples/sample_character_input.png",
            "style_ref": "/assets/samples/sample_lowpoly_style_ref.png",
        },
    }


@app.get("/api/comfy/logs")
async def get_comfy_logs(lines: int = 10) -> dict[str, Any]:
    clamped = max(1, min(200, int(lines)))
    return {
        "path": "logs/comfyui.log",
        "exists": COMFY_LOG_FILE.exists(),
        "lines": read_log_tail(COMFY_LOG_FILE, lines=clamped),
    }


@app.post("/api/comfy/restart")
async def restart_comfyui() -> dict[str, Any]:
    hw = detect_hardware()
    try:
        stop_comfyui()
        pid = spawn_comfyui_window(vram_flag=hw.comfy_vram_mode)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to restart ComfyUI: {exc}") from exc
    return {
        "started": True,
        "pid": pid,
        "vram_flag": hw.comfy_vram_mode,
        "log_path": "logs/comfyui.log",
    }


@app.post("/api/uploads")
async def upload_image(file: UploadFile = File(...), role: str = Form("character")) -> dict[str, str]:
    uploads_dir = OUTPUT_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"
    slug = make_timestamp_slug(role)
    dest = uploads_dir / f"{slug}{ext}"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    dest.write_bytes(data)
    return {"path": _to_web_path(dest), "filename": dest.name}


@app.post("/api/models/download")
async def start_model_download(req: DownloadTierRequest) -> dict[str, Any]:
    if downloader.is_busy():
        raise HTTPException(status_code=409, detail="Another download is already running.")

    def _run() -> None:
        try:
            if req.tier_type == "2d":
                if req.tier_id not in TIERS_2D:
                    raise ValueError(f"Unknown 2D tier: {req.tier_id}")
                downloader.download_2d_tier(req.tier_id)  # type: ignore[arg-type]
            elif req.tier_type == "3d":
                if req.tier_id not in TIERS_3D:
                    raise ValueError(f"Unknown 3D tier: {req.tier_id}")
                downloader.download_3d_tier(req.tier_id)  # type: ignore[arg-type]
            else:
                raise ValueError(f"Unknown tier_type: {req.tier_type}")
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
    return {"started": True, "tier_type": req.tier_type, "tier_id": req.tier_id}


@app.post("/api/models/cancel")
async def cancel_model_download() -> dict[str, bool]:
    downloader.cancel()
    return {"cancelled": True}


@app.get("/api/models/progress")
async def model_download_progress() -> dict[str, Any]:
    return downloader.progress.to_dict()


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()


@app.get("/api/history")
async def get_history() -> dict[str, Any]:
    return {"items": list_history(limit=100)}


def _ensure_tier_2d_ready(tier_id: TierId) -> None:
    tier = TIERS_2D[tier_id]
    missing = tier.missing_artifacts()
    if missing:
        names = ", ".join(m.name for m in missing[:3])
        raise ComfyUIExecutionError(
            f"Models for {tier.label} are not downloaded yet ({names}). Click 'Download Selected Model' first."
        )


def _ensure_tier_3d_ready(tier_id: RigTierId) -> None:
    tier = TIERS_3D[tier_id]
    # Note: UniRig weights are optional fallback; TRELLIS.2 base files are required
    core_missing = [a for a in tier.missing_artifacts() if not a.id.startswith("unirig_")]
    if core_missing:
        names = ", ".join(m.name for m in core_missing[:3])
        raise ComfyUIExecutionError(
            f"3D models for {tier.label} are not downloaded yet ({names}). Download the 3D tier in Models first."
        )


async def _run_2d_with_oom_fallback(
    job: JobState,
    initial_tier: TierId,
    build_fn: Any,
) -> tuple[TierId, Any]:
    cur_tier: TierId | None = initial_tier
    while cur_tier is not None:
        _ensure_tier_2d_ready(cur_tier)
        wf = build_fn(cur_tier)

        def _prog(val: int, mx: int, msg: str) -> None:
            job.percent = max(job.percent, min(95.0, (val / max(1, mx)) * 90.0 + 5.0))
            job.message = f"[{TIERS_2D[cur_tier].label}] {msg}"

        try:
            outputs = await comfy.run_workflow(wf, on_progress=_prog)
            return cur_tier, outputs
        except ComfyUIOOMError:
            nxt = next_fallback_2d_tier(cur_tier)
            notice = format_oom_message(cur_tier, nxt)
            job.notices.append(notice)
            job.message = notice
            if nxt is None:
                raise ComfyUIExecutionError(notice)
            cur_tier = nxt
    raise ComfyUIExecutionError("Generation failed across all quality tiers.")


@app.post("/api/generate/text")
async def generate_text(req: TextGenerateRequest) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    job = JobState(job_id=job_id, status="running", percent=2.0, message="Preparing Text-to-LowPoly pipeline...")
    JOBS[job_id] = job

    async def _worker() -> None:
        try:
            style_name = None
            if req.style_image_path:
                style_name = await comfy.upload_image(_resolve_local_file(req.style_image_path))
            pose_name = None
            if req.enforce_apose:
                apose_path, _ = ensure_openpose_guides()
                pose_name = await comfy.upload_image(apose_path)

            slug = make_timestamp_slug("text_lowpoly")
            used_tier, outputs = await _run_2d_with_oom_fallback(
                job,
                req.tier_id,
                lambda t: build_text_to_lowpoly_workflow(
                    prompt_text=req.prompt,
                    tier_id=t,
                    seed=req.seed,
                    style_strength=req.style_strength,
                    style_image_name=style_name,
                    pose_image_name=pose_name,
                    hair_style=req.hair_style,
                    hair_color=req.hair_color,
                    skin_color=req.skin_color,
                    outfit_color=req.outfit_color,
                    horns=req.horns,
                    tail=req.tail,
                    species_lower=req.species_lower,
                    transparent_bg=req.transparent_bg,
                    filename_prefix=f"lpcc/{slug}",
                ),
            )
            if not outputs.images:
                raise ComfyUIExecutionError("ComfyUI completed without returning an image.")

            out_dir = OUTPUT_DIR / "2d"
            main_path = out_dir / f"{slug}.png"
            main_path.write_bytes(outputs.images[0][1])

            trans_path: Path | None = None
            if len(outputs.images) > 1:
                trans_path = out_dir / f"{slug}_transparent.png"
                trans_path.write_bytes(outputs.images[-1][1])
            elif req.transparent_bg:
                trans_path = out_dir / f"{slug}_transparent.png"
                trans_path.write_bytes(remove_studio_background_pil(outputs.images[0][1]))

            pos_prompt, _ = build_character_prompt(
                req.prompt,
                hair_style=req.hair_style,
                hair_color=req.hair_color,
                skin_color=req.skin_color,
                outfit_color=req.outfit_color,
                horns=req.horns,
                tail=req.tail,
                species_lower=req.species_lower,
            )
            files = {"image": _to_web_path(main_path)}
            if trans_path:
                files["transparent"] = _to_web_path(trans_path)

            record = save_output_record(
                "2d",
                slug,
                files,
                {
                    "mode": "text",
                    "prompt": req.prompt,
                    "compiled_prompt": pos_prompt,
                    "tier_id": used_tier,
                    "seed": req.seed,
                    "hair_style": req.hair_style,
                    "hair_color": req.hair_color,
                    "skin_color": req.skin_color,
                    "outfit_color": req.outfit_color,
                    "horns": req.horns,
                    "tail": req.tail,
                    "species_lower": req.species_lower,
                },
            )
            job.status = "completed"
            job.percent = 100.0
            job.message = "Done! Low-poly character generated."
            job.result = record
        except Exception as exc:
            job.status = "error"
            job.error = str(exc)
            job.message = str(exc)

    asyncio.create_task(_worker())
    return {"job_id": job_id}


@app.post("/api/generate/image")
async def generate_image(req: ImageGenerateRequest) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    job = JobState(job_id=job_id, status="running", percent=2.0, message="Preparing Image-to-LowPoly conversion...")
    JOBS[job_id] = job

    async def _worker() -> None:
        try:
            in_path = _resolve_local_file(req.input_image_path)
            in_name = await comfy.upload_image(in_path)
            style_name = None
            if req.style_image_path:
                style_name = await comfy.upload_image(_resolve_local_file(req.style_image_path))

            slug = make_timestamp_slug("img_lowpoly")
            used_tier, outputs = await _run_2d_with_oom_fallback(
                job,
                req.tier_id,
                lambda t: build_image_to_lowpoly_workflow(
                    input_image_name=in_name,
                    prompt_text=req.prompt,
                    tier_id=t,
                    seed=req.seed,
                    style_strength=req.style_strength,
                    keep_original=req.keep_original,
                    style_image_name=style_name,
                    hair_style=req.hair_style,
                    hair_color=req.hair_color,
                    skin_color=req.skin_color,
                    outfit_color=req.outfit_color,
                    horns=req.horns,
                    tail=req.tail,
                    species_lower=req.species_lower,
                    transparent_bg=req.transparent_bg,
                    filename_prefix=f"lpcc/{slug}",
                ),
            )
            if not outputs.images:
                raise ComfyUIExecutionError("ComfyUI completed without returning an image.")

            out_dir = OUTPUT_DIR / "2d"
            main_path = out_dir / f"{slug}.png"
            main_path.write_bytes(outputs.images[0][1])

            trans_path: Path | None = None
            if len(outputs.images) > 1:
                trans_path = out_dir / f"{slug}_transparent.png"
                trans_path.write_bytes(outputs.images[-1][1])
            elif req.transparent_bg:
                trans_path = out_dir / f"{slug}_transparent.png"
                trans_path.write_bytes(remove_studio_background_pil(outputs.images[0][1]))

            files = {
                "image": _to_web_path(main_path),
                "before": req.input_image_path,
            }
            if trans_path:
                files["transparent"] = _to_web_path(trans_path)

            record = save_output_record(
                "2d",
                slug,
                files,
                {
                    "mode": "image",
                    "prompt": req.prompt,
                    "tier_id": used_tier,
                    "seed": req.seed,
                    "style_strength": req.style_strength,
                    "keep_original": req.keep_original,
                    "hair_style": req.hair_style,
                    "hair_color": req.hair_color,
                    "skin_color": req.skin_color,
                    "outfit_color": req.outfit_color,
                    "horns": req.horns,
                    "tail": req.tail,
                    "species_lower": req.species_lower,
                },
            )
            job.status = "completed"
            job.percent = 100.0
            job.message = "Done! Character converted to Low-Poly style."
            job.result = record
        except Exception as exc:
            job.status = "error"
            job.error = str(exc)
            job.message = str(exc)

    asyncio.create_task(_worker())
    return {"job_id": job_id}


@app.post("/api/generate/turnaround")
async def generate_turnaround(req: TurnaroundRequest) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    job = JobState(job_id=job_id, status="running", percent=2.0, message="Generating Front / Side / Back turnaround...")
    JOBS[job_id] = job

    async def _worker() -> None:
        try:
            char_file = _resolve_local_file(req.character_image_path)
            char_name = await comfy.upload_image(char_file)
            _, turn_pose_path = ensure_openpose_guides()
            pose_name = await comfy.upload_image(turn_pose_path)

            slug = make_timestamp_slug("turnaround")
            used_tier, outputs = await _run_2d_with_oom_fallback(
                job,
                req.tier_id,
                lambda t: build_turnaround_workflow(
                    character_image_name=char_name,
                    prompt_text=req.prompt,
                    tier_id=t,
                    seed=req.seed,
                    view_angle="turnaround",
                    pose_sheet_image_name=pose_name,
                    hair_style=req.hair_style,
                    hair_color=req.hair_color,
                    skin_color=req.skin_color,
                    outfit_color=req.outfit_color,
                    horns=req.horns,
                    tail=req.tail,
                    species_lower=req.species_lower,
                    transparent_bg=req.transparent_bg,
                    filename_prefix=f"lpcc/{slug}",
                ),
            )
            if not outputs.images:
                raise ComfyUIExecutionError("ComfyUI turnaround completed without an image.")

            sheet_bytes = outputs.images[-1][1] if (req.transparent_bg and len(outputs.images) > 1) else outputs.images[0][1]
            out_dir = OUTPUT_DIR / "turnarounds"
            sheet_path = out_dir / f"{slug}_sheet.png"
            sheet_path.write_bytes(sheet_bytes)

            panels = split_turnaround_sheet(sheet_bytes)
            files = {"sheet": _to_web_path(sheet_path)}
            for angle, pbytes in panels.items():
                p_path = out_dir / f"{slug}_{angle}.png"
                p_path.write_bytes(pbytes)
                files[angle] = _to_web_path(p_path)

            record = save_output_record(
                "turnarounds",
                slug,
                files,
                {"prompt": req.prompt, "tier_id": used_tier, "seed": req.seed},
            )
            job.status = "completed"
            job.percent = 100.0
            job.message = "Turnaround (Front / Side / Back) ready!"
            job.result = record
        except Exception as exc:
            job.status = "error"
            job.error = str(exc)
            job.message = str(exc)

    asyncio.create_task(_worker())
    return {"job_id": job_id}


@app.post("/api/export/transparent")
async def export_transparent_png(req: TransparentRequest) -> dict[str, Any]:
    src = _resolve_local_file(req.image_path)
    out_dir = OUTPUT_DIR / "2d"
    slug = make_timestamp_slug("transparent")
    out_path = out_dir / f"{slug}.png"

    # Try BiRefNet via ComfyUI if running and installed; otherwise clean studio matte fallback
    if await comfy.health() is not None and TIERS_2D["low"].artifacts[-1] if hasattr(TIERS_2D["low"], "artifacts") else False:
        pass
    try:
        from .models_manifest import ARTIFACTS

        if await comfy.health() is not None and ARTIFACTS["birefnet_bg"].is_downloaded():
            up_name = await comfy.upload_image(src)
            wf = build_transparent_png_workflow(up_name, filename_prefix=f"lpcc/{slug}")
            outputs = await comfy.run_workflow(wf)
            if outputs.images:
                out_path.write_bytes(outputs.images[0][1])
                return {"path": _to_web_path(out_path), "method": "BiRefNet (MIT)"}
    except Exception:
        pass

    out_path.write_bytes(remove_studio_background_pil(src.read_bytes()))
    return {"path": _to_web_path(out_path), "method": "Studio Edge Matte"}


@app.post("/api/generate/3d")
async def generate_3d_and_rig(req: Rig3DRequest) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    job = JobState(job_id=job_id, status="running", percent=2.0, message="Starting TRELLIS.2 Image-to-3D...")
    JOBS[job_id] = job

    async def _worker() -> None:
        try:
            in_path = _resolve_local_file(req.character_image_path)
            in_name = await comfy.upload_image(in_path)
            slug = make_timestamp_slug("rigged_char")

            cur_tier: RigTierId | None = req.tier_3d_id
            outputs = None
            used_tier: RigTierId = req.tier_3d_id

            while cur_tier is not None:
                _ensure_tier_3d_ready(cur_tier)
                wf = build_trellis2_3d_workflow(
                    image_name=in_name,
                    tier_3d_id=cur_tier,
                    seed=req.seed,
                    filename_prefix=f"lpcc/{slug}",
                )

                def _prog(val: int, mx: int, msg: str) -> None:
                    job.percent = max(job.percent, min(80.0, (val / max(1, mx)) * 75.0 + 5.0))
                    job.message = f"[{TIERS_3D[cur_tier].label}] {msg}"

                try:
                    outputs = await comfy.run_workflow(wf, on_progress=_prog, timeout_sec=900.0)
                    used_tier = cur_tier
                    break
                except ComfyUIOOMError:
                    nxt = next_fallback_3d_tier(cur_tier)
                    notice = format_oom_message(cur_tier, nxt)
                    job.notices.append(notice)
                    job.message = notice
                    if nxt is None:
                        raise ComfyUIExecutionError(
                            "3D generation ran out of GPU memory (12 GB VRAM). Try 'FAST / LOW 3D (8-12 GB)' or close other apps."
                        )
                    cur_tier = nxt

            if outputs is None or not outputs.models_3d:
                raise ComfyUIExecutionError("TRELLIS.2 finished without exporting a GLB mesh.")

            raw_glb_bytes = outputs.models_3d[0][1]
            out_dir = OUTPUT_DIR / "3d"
            raw_glb_path = out_dir / f"{slug}_raw.glb"
            raw_glb_path.write_bytes(raw_glb_bytes)

            preview_path: Path | None = None
            if outputs.images:
                preview_path = out_dir / f"{slug}_preview.png"
                preview_path.write_bytes(outputs.images[0][1])

            job.percent = 85.0
            job.message = "Auto-rigging humanoid skeleton + baking Idle & Walk animations..."
            rigged_glb_path = out_dir / f"{slug}_rigged_godot.glb"
            stats = rig_and_animate_glb(
                raw_glb_bytes,
                rigged_glb_path,
                tier_3d_id=used_tier,
                on_notice=lambda m: job.notices.append(m),
            )

            files = {"glb": _to_web_path(rigged_glb_path), "raw_glb": _to_web_path(raw_glb_path)}
            if preview_path:
                files["preview"] = _to_web_path(preview_path)

            record = save_output_record(
                "3d",
                slug,
                files,
                {"tier_3d_id": used_tier, "seed": req.seed, "stats": stats},
            )
            job.status = "completed"
            job.percent = 100.0
            job.message = "3D Character Rigged & Exported (Idle + Walk ready for Godot)!"
            job.result = record
        except Exception as exc:
            job.status = "error"
            job.error = str(exc)
            job.message = str(exc)

    asyncio.create_task(_worker())
    return {"job_id": job_id}


@app.post("/api/demo/rig-sample")
async def rig_sample_character() -> dict[str, Any]:
    """Run the real rigging + Idle/Walk animation + uncompressed GLB pipeline on our bundled faceted low-poly sample mesh."""
    slug = make_timestamp_slug("sample_rigged")
    out_dir = OUTPUT_DIR / "3d"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_bytes = create_sample_lowpoly_character_glb()
    rigged_path = out_dir / f"{slug}_godot.glb"
    stats = rig_and_animate_glb(raw_bytes, rigged_path, tier_3d_id="3d_fast")
    record = save_output_record(
        "3d",
        slug,
        {"glb": _to_web_path(rigged_path)},
        {"tier_3d_id": "3d_fast", "sample": True, "stats": stats},
    )
    return record


app.mount("/output", StaticFiles(directory=str(OUTPUT_DIR)), name="output")
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
