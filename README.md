# LowPoly Character Creator

**Version 1.0.0** &mdash; A 100% local Windows AI character studio built for game developers and beginners. Turn any character image or text prompt into a **locked slim, faceted, pastel low-poly 3D game character in A-pose**, generate **Front / Side / Back turnarounds**, export **Transparent PNGs**, and convert directly into a **rigged, animated, Godot-ready `.glb` (with Idle & Walk clips)** on your own NVIDIA GPU.

**No cloud generation. No paid APIs. No subscriptions. Commercial Steam-safe open-weights models only.**

---

## Screenshots

| Image & Text Studio UI | Phase 2: 3D Rigged GLB Viewer (Walk + 19-Bone Skeleton) |
|---|---|
| ![Studio UI](docs/images/studio_image_mode.png) | ![3D Rigged Viewer](docs/images/viewer_3d_rigged.png) |

---

## Features

- **Image to LowPoly**: Upload any photo or render and convert that character into a slim, faceted low-poly A-pose game character while preserving outfit, hair, and body proportions.
- **Text to LowPoly**: Type a description (e.g. `"female demon farmer, horns, simple medieval kurta, rope belt"`) to generate directly in the locked low-poly A-pose style.
- **Style Reference (Style Only)**: Upload an optional style reference image &mdash; transfers faceted shading and pastel colour palette only, never copying the reference's face or outfit.
- **Character Creator Controls**: Tweak Hair Style, Hair Colour, Skin Colour, Outfit Colour, Horns (On/Off), Tail (On/Off), and Species Lower Body (`Human legs`, `Cow`, `Goat`, `Chicken`, `Horse centaur-style`) while locking the character seed.
- **1-Click Turnaround**: Generates matching **Front / Side / Back** views and splits them automatically for 3D modelling.
- **Transparent Background PNG**: Clean cutout using **BiRefNet (MIT)** or offline edge matting.
- **Phase 2: Make 3D + Rig (Godot-Ready GLB)**:
  - Image-to-3D via native ComfyUI **TRELLIS.2** (MIT).
  - Auto-rigging via **UniRig** (MIT) or **Mesh2Motion-style A-Pose Humanoid Auto-Rigger** (MIT/CC0).
  - Bakes looping **Idle** and **Walk** animations into an **uncompressed `.glb`** ready to drop straight into **Godot 4**.
  - **Strictly license-safe**: Does **not** use Hunyuan3D (regional exclusions) or Pixal3D outputs (test-only restriction).
- **Automatic GPU Detection & OOM Protection**: Auto-selects the best tier for your GPU (e.g., **HIGH 12 GB** for RTX 3080 Ti) and automatically steps down quality/size if VRAM fills.

---

## One-Click Install (Windows 10 / 11, Zero Coding)

1. Download or unzip this repository folder (for example `C:\LowPolyCharacterCreator`).
2. Double-click **`Install-and-Run.bat`** (or **`setup.bat`**).
   - Automatically checks/installs portable **Git**, **Python 3.12**, **PyTorch CUDA**, **ComfyUI**, and required custom nodes (`ComfyUI_IPAdapter_plus`, `comfyui_controlnet_aux`).
   - Detects your NVIDIA GPU & VRAM and shows the total download size before downloading the recommended tier with a live progress bar and resume support.
   - Creates a **Desktop shortcut** (`LowPoly Character Creator`).
3. Your browser opens automatically to the studio (`http://127.0.0.1:7860`).

### Everyday Controls
- **Start App**: Double-click **`start.bat`** (or the Desktop shortcut).
- **Stop App**: Double-click **`stop.bat`** to cleanly close both the studio UI and ComfyUI engine.
- **Uninstall**: Double-click **`uninstall.bat`** to remove the runtime, downloaded models, and desktop shortcut (asks before deleting your `output/` artwork).
- **Build Portable ZIP / EXE**: Run **`build_portable_zip.bat`** or `python installer/build_launcher_exe.py`.

---

## How to Use Each Tab

1. **Image to LowPoly**:
   - Drop your character photo/render (or click **Use test character**).
   - Optionally drop a **Style Reference** image.
   - Adjust **Keep Original** (how closely outfit & pose match) and **Style Strength**.
   - Click **Generate LowPoly Character**, drag the **Before / After** slider to inspect, and edit hair/skin/outfit/horns/tail/lower body below with **Regenerate with Edits (Locked Seed)**.
2. **Text to LowPoly**:
   - Enter your prompt (or pick a preset like *Demon Farmer*), keep **Lock clean A-pose** checked, and click **Generate LowPoly Character**.
3. **Turnaround & PNG Export**:
   - Click **Save PNG** or **Save Transparent PNG**, or click **Generate Turnaround (Front / Side / Back)** to build a 3-view sheet.
4. **3D + Rig Viewer**:
   - Choose **Fast / Low 3D** or **High 3D + UniRig**, then click **Make 3D + Rig (GLB)** on any generated character (or click **Rig & Preview Sample Low-Poly Character** anytime to test the 3D viewer offline).
   - Preview **Idle**, **Walk**, **Wireframe Triangles**, and **Show Skeleton**, then click **Download Godot GLB**. See [docs/GODOT_IMPORT_GUIDE.md](docs/GODOT_IMPORT_GUIDE.md).
5. **History Gallery**:
   - Browse every saved PNG, turnaround, and GLB stored in `output/` with date-time names.

---

## Model Tiers (Low to High)

Models are downloaded **on-demand only** when you pick a tier (already-installed models show a `✓`).

### 2D Generation Tiers

| Tier | Model Stack | Total Size | VRAM Needed | Speed | Quality |
|---|---|---|---|---|---|
| **LOW** | Segmind SSD-1B + Low-Poly LoRA + IP-Adapter + BiRefNet | ~8.04 GB | 4-6 GB | Fastest (~4-12s) | Good (768px) |
| **MEDIUM** | SDXL 1.0 + 8-Step Lightning + ControlNet ProMax + IP-Adapter + BiRefNet | ~12.71 GB | 8 GB | Fast (~5-10s) | Balanced (896px) |
| **HIGH** *(RTX 3080 Ti Default)* | SDXL 1.0 FP16 + Low-Poly LoRA + ControlNet ProMax + IP-Adapter + BiRefNet | ~12.34 GB | 12 GB | Medium (~14-24s) | High (1024px) |
| **ULTRA** | SDXL 1.0 + SDXL Refiner + ControlNet ProMax + IP-Adapter + BiRefNet | ~18.00 GB | 16-24 GB | Slow (~35-60s) | Maximum (1152px + Refiner) |

### Phase 2: 3D + Rigging Tiers

| Tier | 3D Model + Rigging Route | Total Size | VRAM Needed | Speed | Output |
|---|---|---|---|---|---|
| **FAST / LOW 3D** | TRELLIS.2 Turbo INT8 (4 steps) + Mesh2Motion-Style A-Pose Rig | ~8.33 GB | 8-12 GB | Fast (~45-90s) | 6k tris GLB + Idle/Walk |
| **HIGH 3D + UNIRIG** *(RTX 3080 Ti Default)* | TRELLIS.2 INT8 (1024) + UniRig / A-Pose Rig Fallback | ~13.75 GB | 12 GB | Medium (~2-4m) | 10k tris GLB, 2K PBR + Idle/Walk |
| **ULTRA 3D + UNIRIG** | TRELLIS.2 BF16 (1536 Cascade) + UniRig | ~18.49 GB | 16-24 GB | Slow (~5-8m) | 14k tris GLB, 2K PBR + Idle/Walk |

---

## Where Outputs Go

All generated files are saved locally inside `output/` using date-time filenames (`YYYYMMDD_HHMMSS_...`):
- `output/2d/` &mdash; Generated character PNGs, transparent PNGs, and metadata `.json`
- `output/turnarounds/` &mdash; Full 3-view sheets + split `*_front.png`, `*_side.png`, `*_back.png`
- `output/3d/` &mdash; Uncompressed Godot-ready `*_godot.glb` rigged models + preview renders

---

## Model Licences (Commercial Steam Game Audit)

Every model used by this app permits commercial game asset output. Full details live in [LICENSES_THIRD_PARTY.md](LICENSES_THIRD_PARTY.md):
- **Application Code**: MIT ([LICENSE](LICENSE))
- **SDXL 1.0 Base / Refiner / SDXL-Lightning**: CreativeML Open RAIL++-M
- **Segmind SSD-1B / ControlNet++ Union ProMax / IP-Adapter Plus SDXL / Depth-Anything-V2-Small / DWPose**: Apache-2.0
- **SDXL VAE FP16 Fix / Low-Poly Slider LoRA / BiRefNet / TRELLIS.2 / TRELLIS.2-Turbo / UniRig**: MIT
- **DINOv3 ViT-L/16** (`Comfy-Org/TRELLIS.2`): Meta DINOv3 License (permits commercial use; include DINOv3 notice if redistributing weights)
- **Mesh2Motion-style Rigs & Animations**: MIT / CC0

---

## What to Do If GPU Memory Errors Appear

- The app **automatically detects CUDA Out-Of-Memory**, lowers to the next smaller tier/resolution (for example `ULTRA` &rarr; `HIGH` &rarr; `MEDIUM` &rarr; `LOW`, or `3D HIGH` &rarr; `3D FAST`), retries once, and displays a plain-English message in the top banner.
- If a 12 GB card still runs low during 3D generation:
  1. Switch the 3D dropdown to **FAST / LOW 3D (8-12 GB)**.
  2. Close heavy background GPU apps (browsers with many WebGL tabs, games, or Blender).
  3. Restart cleanly via `stop.bat` then `start.bat` to clear cached VRAM.

---

## Project Structure

```
Assets-Maker-/
├── Install-and-Run.bat      # Single one-click Windows install + launch
├── setup.bat / start.bat / stop.bat / uninstall.bat / build_portable_zip.bat
├── app/
│   ├── server.py            # FastAPI backend & auto-OOM retry orchestrator
│   ├── workflows.py         # ComfyUI API graphs (SDXL, ControlNet, IP-Adapter, BiRefNet, TRELLIS.2)
│   ├── models_manifest.py   # Verified commercial-safe model catalog & sizes
│   ├── hardware.py          # NVIDIA GPU / VRAM auto-detection
│   ├── downloader.py        # Resume-capable Hugging Face downloader
│   ├── rigging/             # Humanoid auto-rig, Idle/Walk animations, uncompressed GLB writer
│   └── frontend/            # Offline Web UI + bundled Three.js GLB viewer
├── docs/                    # Architecture, Godot 4 guide & screenshots
├── installer/               # Inno Setup script & Windows EXE launcher builder
├── models/                  # Downloaded AI weights (gitignored)
├── output/                  # Date-time generated characters & GLBs (gitignored)
└── tests/                   # Automated verification suite
```
