# Architecture Overview

## End-to-End Local Pipeline

1. **Studio Server (`app/server.py`)**
   - FastAPI HTTP + WebSocket bridge running locally on `127.0.0.1:7860`.
   - Serves the offline Web UI (`app/frontend/`), including bundled MIT-licensed Three.js (`vendor/three/`) with zero external CDN dependencies.
   - Orchestrates jobs, progress reporting, history gallery indexing (`output/`), and automatic GPU OOM fallback retries.

2. **Hardware & Tier Engine (`app/hardware.py` & `app/models_manifest.py`)**
   - Probes local NVIDIA GPU via `nvidia-smi`, `torch.cuda`, or Windows WMI.
   - Automatically selects `HIGH` (`12 GB VRAM`, RTX 3080 Ti) for 2D and `3D HIGH` (`TRELLIS.2 INT8`) for 3D.
   - Downloads missing weights on-demand into `models/` with HTTP `Range` resume support (`app/downloader.py`).

3. **ComfyUI Local Inference (`app/comfy_client.py` & `app/workflows.py`)**
   - Drives a headless local ComfyUI instance (`127.0.0.1:8188`) configured via `extra_model_paths.yaml`.
   - **Text Mode**: SDXL / SSD-1B + MIT Low-Poly LoRA + optional SDXL-Lightning 8-step LoRA + optional OpenPose A-Pose guide + optional Style Reference IP-Adapter (`weight_type="style transfer"`).
   - **Image Mode**: Image -> Depth-Anything-V2-Small (`Apache-2.0`) + DWPose (`Apache-2.0`) -> ControlNet++ Union ProMax (`Apache-2.0`) + IP-Adapter Plus SDXL (`Apache-2.0`) -> KSampler denoise calibrated by `Keep Original`.
   - **Turnaround Mode**: Wide 3-panel OpenPose sheet anchored to the generated character via IP-Adapter `linear` conditioning, split cleanly into Front, Side, and Back PNGs.
   - **Phase 2 (3D)**: Native ComfyUI TRELLIS.2 (`LoadBackgroundRemovalModel` BiRefNet MIT -> `ImageCropToMask` -> `Trellis2Conditioning` -> Sparse Structure / Shape / Upsample / Texture -> `RemeshMesh` -> `DecimateMesh` -> `UnwrapMesh` -> `BakeTextureFromVoxel` -> `RenderMesh` + `SaveGLB`).

4. **Auto-Rigging & Godot-Ready GLB Export (`app/rigging/`)**
   - Normalizes the exported 3D character mesh to 1.75 m standing on `Y = 0` facing `+Z`.
   - Supports **UniRig (MIT)** neural weights when downloaded or **Mesh2Motion-style A-Pose Auto-Rigging** (`humanoid_rig.py`) with 19 Godot-compatible humanoid bones (`Hips`, `Spine`, `Chest`, `Neck`, `Head`, `Left/Right Shoulder/UpperArm/LowerArm/Hand`, `Left/Right UpperLeg/LowerLeg/Foot`).
   - Bakes seamless looping `Idle` and `Walk` keyframe animations (`animations.py`) and exports an **uncompressed** binary `.glb` (`glb_exporter.py`).
