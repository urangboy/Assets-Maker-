"""Resume-capable on-demand model downloader with live progress tracking."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable

import httpx

from .models_manifest import ARTIFACTS, ModelArtifact, RigTierId, TIERS_2D, TIERS_3D, TierId


@dataclass
class DownloadProgress:
    status: str  # idle | downloading | completed | error | cancelled
    tier_id: str
    current_file: str
    current_index: int
    total_files: int
    downloaded_bytes: int
    total_bytes: int
    speed_mbps: float
    eta_seconds: float
    message: str

    @property
    def percent(self) -> float:
        if self.total_bytes <= 0:
            return 0.0
        return round(min(100.0, (self.downloaded_bytes / self.total_bytes) * 100.0), 1)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["percent"] = self.percent
        return d


class ModelDownloader:
    """Downloads missing artifacts for a tier with HTTP Range resume support."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancel_flag = threading.Event()
        self.progress = DownloadProgress(
            status="idle",
            tier_id="",
            current_file="",
            current_index=0,
            total_files=0,
            downloaded_bytes=0,
            total_bytes=0,
            speed_mbps=0.0,
            eta_seconds=0.0,
            message="Ready",
        )

    def cancel(self) -> None:
        self._cancel_flag.set()

    def is_busy(self) -> bool:
        return self.progress.status == "downloading"

    @staticmethod
    def _safe_replace(src: Path, dst: Path, retries: int = 6, delay_sec: float = 0.5) -> None:
        """Replace dst with src, retrying briefly for Windows AV/indexer transient locks."""
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                src.replace(dst)
                return
            except PermissionError as exc:
                last_exc = exc
                if attempt + 1 < retries:
                    time.sleep(delay_sec * (attempt + 1))
                else:
                    raise
        if last_exc is not None:
            raise last_exc

    @staticmethod
    def download_single_artifact(
        artifact: ModelArtifact,
        on_chunk: Callable[[int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_sec: float = 120.0,
        max_retries: int = 3,
    ) -> Path:
        target = artifact.local_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if artifact.is_downloaded():
            if on_chunk:
                on_chunk(target.stat().st_size, target.stat().st_size)
            return target

        part_path = target.with_suffix(target.suffix + ".part")
        timeout_cfg = httpx.Timeout(connect=30.0, read=timeout_sec, write=60.0, pool=30.0)
        last_exc: Exception | None = None

        for attempt in range(1, max_retries + 1):
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Download paused by user. Progress saved for resume.")
            try:
                existing = part_path.stat().st_size if part_path.exists() else 0
                headers = {"User-Agent": "LowPolyCharacterCreator/1.0"}
                if existing > 0:
                    headers["Range"] = f"bytes={existing}-"

                with httpx.Client(follow_redirects=True, timeout=timeout_cfg) as client:
                    with client.stream("GET", artifact.url, headers=headers) as resp:
                        # If server ignores Range and sends 200 instead of 206, restart cleanly
                        if resp.status_code == 200 and existing > 0:
                            existing = 0
                            mode = "wb"
                        elif resp.status_code == 206:
                            mode = "ab"
                        elif resp.status_code == 416 and existing > 0:
                            # Already fully downloaded in .part
                            ModelDownloader._safe_replace(part_path, target)
                            if on_chunk:
                                on_chunk(target.stat().st_size, target.stat().st_size)
                            return target
                        else:
                            resp.raise_for_status()
                            mode = "wb"

                        content_len = int(resp.headers.get("Content-Length") or 0)
                        total_expected = existing + content_len if content_len > 0 else artifact.size_bytes
                        written = existing

                        with open(part_path, mode) as fh:
                            for chunk in resp.iter_bytes(chunk_size=1024 * 512):
                                if cancel_event and cancel_event.is_set():
                                    raise InterruptedError("Download paused by user. Progress saved for resume.")
                                fh.write(chunk)
                                written += len(chunk)
                                if on_chunk:
                                    on_chunk(written, total_expected)

                ModelDownloader._safe_replace(part_path, target)
                return target
            except InterruptedError:
                raise
            except (httpx.HTTPError, TimeoutError, OSError) as exc:
                last_exc = exc
                # Do not retry permanent 4xx client errors (except 408/429)
                if isinstance(exc, httpx.HTTPStatusError):
                    code = exc.response.status_code
                    if 400 <= code < 500 and code not in (408, 429):
                        raise
                if attempt >= max_retries:
                    raise
                time.sleep(min(8.0, 2.0 ** attempt))

        if last_exc is not None:
            raise last_exc
        return target

    def download_artifacts(
        self,
        tier_id: str,
        artifacts: list[ModelArtifact],
    ) -> list[Path]:
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("A model download is already in progress.")

        self._cancel_flag.clear()
        downloaded_paths: list[Path] = []
        try:
            missing = [a for a in artifacts if not a.is_downloaded()]
            if not missing:
                self.progress = DownloadProgress(
                    status="completed",
                    tier_id=tier_id,
                    current_file="",
                    current_index=len(artifacts),
                    total_files=len(artifacts),
                    downloaded_bytes=1,
                    total_bytes=1,
                    speed_mbps=0.0,
                    eta_seconds=0.0,
                    message="All models for this tier are already installed.",
                )
                return [a.local_path for a in artifacts]

            total_bytes_all = sum(a.size_bytes for a in missing)
            completed_prefix = 0
            start_time = time.monotonic()

            for idx, art in enumerate(missing, start=1):
                def _on_chunk(cur_file_bytes: int, cur_file_total: int) -> None:
                    now = time.monotonic()
                    elapsed = max(0.01, now - start_time)
                    overall_done = completed_prefix + cur_file_bytes
                    mbps = (overall_done / (1024 * 1024)) / elapsed
                    remaining_bytes = max(0, total_bytes_all - overall_done)
                    eta = remaining_bytes / max(1.0, (overall_done / elapsed)) if overall_done > 0 else 0.0
                    self.progress = DownloadProgress(
                        status="downloading",
                        tier_id=tier_id,
                        current_file=art.name,
                        current_index=idx,
                        total_files=len(missing),
                        downloaded_bytes=overall_done,
                        total_bytes=total_bytes_all,
                        speed_mbps=round(mbps, 2),
                        eta_seconds=round(eta, 1),
                        message=f"Downloading {art.name} ({idx}/{len(missing)})...",
                    )

                _on_chunk(
                    art.local_path.with_suffix(art.local_path.suffix + ".part").stat().st_size
                    if art.local_path.with_suffix(art.local_path.suffix + ".part").exists()
                    else 0,
                    art.size_bytes,
                )
                out_path = self.download_single_artifact(
                    art,
                    on_chunk=_on_chunk,
                    cancel_event=self._cancel_flag,
                )
                downloaded_paths.append(out_path)
                completed_prefix += art.size_bytes

            self.progress = DownloadProgress(
                status="completed",
                tier_id=tier_id,
                current_file="",
                current_index=len(missing),
                total_files=len(missing),
                downloaded_bytes=total_bytes_all,
                total_bytes=total_bytes_all,
                speed_mbps=0.0,
                eta_seconds=0.0,
                message=f"Ready! Downloaded {len(missing)} model file(s) for '{tier_id}'.",
            )
            return downloaded_paths
        except InterruptedError as exc:
            self.progress.status = "cancelled"
            self.progress.message = str(exc)
            raise
        except Exception as exc:
            self.progress.status = "error"
            self.progress.message = f"Download failed: {exc}"
            raise
        finally:
            self._lock.release()

    def download_2d_tier(self, tier_id: TierId) -> list[Path]:
        tier = TIERS_2D[tier_id]
        arts = [ARTIFACTS[aid] for aid in tier.artifact_ids]
        return self.download_artifacts(tier_id, arts)

    def download_3d_tier(self, tier_id: RigTierId) -> list[Path]:
        tier = TIERS_3D[tier_id]
        arts = [ARTIFACTS[aid] for aid in tier.artifact_ids]
        return self.download_artifacts(tier_id, arts)
