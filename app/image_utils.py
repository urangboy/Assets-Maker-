"""Image helpers: procedural A-pose OpenPose guides, turnaround splitting, and clean studio alpha removal."""

from __future__ import annotations

from collections import deque
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .config import ASSETS_DIR


def _draw_openpose_figure(draw: ImageDraw.ImageDraw, cx: float, top_y: float, scale: float, view: str = "front") -> None:
    """Draw a clean OpenPose COCO-18 stick figure in A-pose (black background)."""
    # Keypoints relative to center-top
    if view == "side":
        pts = {
            "nose": (cx + 12 * scale, top_y + 24 * scale),
            "neck": (cx, top_y + 52 * scale),
            "r_shoulder": (cx - 4 * scale, top_y + 58 * scale),
            "r_elbow": (cx - 10 * scale, top_y + 115 * scale),
            "r_wrist": (cx - 4 * scale, top_y + 168 * scale),
            "l_shoulder": (cx + 4 * scale, top_y + 58 * scale),
            "l_elbow": (cx - 6 * scale, top_y + 115 * scale),
            "l_wrist": (cx + 2 * scale, top_y + 168 * scale),
            "r_hip": (cx - 3 * scale, top_y + 160 * scale),
            "r_knee": (cx + 2 * scale, top_y + 245 * scale),
            "r_ankle": (cx - 4 * scale, top_y + 330 * scale),
            "l_hip": (cx + 3 * scale, top_y + 160 * scale),
            "l_knee": (cx + 5 * scale, top_y + 245 * scale),
            "l_ankle": (cx, top_y + 330 * scale),
        }
        limbs = [
            ("nose", "neck", (255, 0, 85)),
            ("neck", "r_shoulder", (255, 0, 0)),
            ("r_shoulder", "r_elbow", (255, 85, 0)),
            ("r_elbow", "r_wrist", (255, 170, 0)),
            ("neck", "l_shoulder", (85, 255, 0)),
            ("l_shoulder", "l_elbow", (0, 255, 0)),
            ("l_elbow", "l_wrist", (0, 255, 85)),
            ("neck", "r_hip", (0, 255, 170)),
            ("r_hip", "r_knee", (0, 170, 255)),
            ("r_knee", "r_ankle", (0, 85, 255)),
            ("neck", "l_hip", (0, 0, 255)),
            ("l_hip", "l_knee", (85, 0, 255)),
            ("l_knee", "l_ankle", (170, 0, 255)),
        ]
    else:
        # Front / Back symmetrical A-pose
        pts = {
            "nose": (cx, top_y + 24 * scale),
            "neck": (cx, top_y + 52 * scale),
            "r_shoulder": (cx - 34 * scale, top_y + 58 * scale),
            "r_elbow": (cx - 64 * scale, top_y + 114 * scale),
            "r_wrist": (cx - 90 * scale, top_y + 168 * scale),
            "l_shoulder": (cx + 34 * scale, top_y + 58 * scale),
            "l_elbow": (cx + 64 * scale, top_y + 114 * scale),
            "l_wrist": (cx + 90 * scale, top_y + 168 * scale),
            "r_hip": (cx - 20 * scale, top_y + 162 * scale),
            "r_knee": (cx - 24 * scale, top_y + 246 * scale),
            "r_ankle": (cx - 28 * scale, top_y + 332 * scale),
            "l_hip": (cx + 20 * scale, top_y + 162 * scale),
            "l_knee": (cx + 24 * scale, top_y + 246 * scale),
            "l_ankle": (cx + 28 * scale, top_y + 332 * scale),
            "r_eye": (cx - 8 * scale, top_y + 16 * scale),
            "l_eye": (cx + 8 * scale, top_y + 16 * scale),
        }
        limbs = [
            ("neck", "r_shoulder", (255, 0, 0)),
            ("r_shoulder", "r_elbow", (255, 85, 0)),
            ("r_elbow", "r_wrist", (255, 170, 0)),
            ("neck", "l_shoulder", (85, 255, 0)),
            ("l_shoulder", "l_elbow", (0, 255, 0)),
            ("l_elbow", "l_wrist", (0, 255, 85)),
            ("neck", "r_hip", (0, 255, 170)),
            ("r_hip", "r_knee", (0, 170, 255)),
            ("r_knee", "r_ankle", (0, 85, 255)),
            ("neck", "l_hip", (0, 0, 255)),
            ("l_hip", "l_knee", (85, 0, 255)),
            ("l_knee", "l_ankle", (170, 0, 255)),
        ]
        if view == "front":
            limbs.extend([
                ("nose", "neck", (255, 0, 85)),
                ("nose", "r_eye", (255, 0, 170)),
                ("nose", "l_eye", (255, 0, 255)),
            ])
        else:
            limbs.append(("nose", "neck", (255, 0, 85)))

    w = max(3, int(6 * scale))
    r = max(4, int(5 * scale))
    for a, b, col in limbs:
        draw.line([pts[a], pts[b]], fill=col, width=w)
    for k, (px, py) in pts.items():
        if view == "back" and k in ("r_eye", "l_eye"):
            continue
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 255, 255))


def ensure_openpose_guides() -> tuple[Path, Path]:
    """Generate clean A-pose and 3-view turnaround OpenPose PNG templates locally."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    apose_path = ASSETS_DIR / "a_pose_openpose.png"
    turn_path = ASSETS_DIR / "turnaround_openpose.png"

    if not apose_path.exists():
        img = Image.new("RGB", (1024, 1024), (0, 0, 0))
        d = ImageDraw.Draw(img)
        _draw_openpose_figure(d, cx=512, top_y=110, scale=2.3, view="front")
        img.save(apose_path)

    if not turn_path.exists():
        img = Image.new("RGB", (1344, 768), (0, 0, 0))
        d = ImageDraw.Draw(img)
        _draw_openpose_figure(d, cx=224, top_y=85, scale=1.72, view="front")
        _draw_openpose_figure(d, cx=672, top_y=85, scale=1.72, view="side")
        _draw_openpose_figure(d, cx=1120, top_y=85, scale=1.72, view="back")
        img.save(turn_path)

    return apose_path, turn_path


def remove_studio_background_pil(image_bytes: bytes, tolerance: float = 28.0) -> bytes:
    """Fast edge-connected background removal for plain studio renders (offline / fallback)."""
    img = Image.open(BytesIO(image_bytes)).convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    h, w, _ = arr.shape
    rgb = arr[..., :3]

    # Sample corner patches to estimate background color
    corners = np.concatenate([
        rgb[:12, :12].reshape(-1, 3),
        rgb[:12, -12:].reshape(-1, 3),
        rgb[-12:, :12].reshape(-1, 3),
        rgb[-12:, -12:].reshape(-1, 3),
    ], axis=0)
    bg_color = np.median(corners, axis=0)

    dist = np.linalg.norm(rgb - bg_color[None, None, :], axis=-1)
    candidate_bg = dist <= tolerance

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if candidate_bg[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if candidate_bg[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if candidate_bg[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if candidate_bg[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and candidate_bg[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    mask_img = Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=0.8))
    out = img.copy()
    out.putalpha(mask_img)
    buf = BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()


def split_turnaround_sheet(sheet_bytes: bytes) -> dict[str, bytes]:
    """Split a 3-panel turnaround sheet into Front, Side, and Back PNGs."""
    img = Image.open(BytesIO(sheet_bytes)).convert("RGBA")
    w, h = img.size
    third = w // 3
    crops = {
        "front": img.crop((0, 0, third, h)),
        "side": img.crop((third, 0, third * 2, h)),
        "back": img.crop((third * 2, 0, w, h)),
    }
    out: dict[str, bytes] = {}
    for name, crop in crops.items():
        buf = BytesIO()
        crop.save(buf, format="PNG")
        out[name] = buf.getvalue()
    return out
