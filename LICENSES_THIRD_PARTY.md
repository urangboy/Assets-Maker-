# Third-Party Model & Software Licenses

Every component bundled or downloaded on-demand by **LowPoly Character Creator** has been audited for **commercial indie/Steam game asset creation**.
We explicitly **exclude** non-commercial, research-only, or regionally restricted models (such as Hunyuan3D, Pixal3D for shipped assets, SDXL-Turbo, BRIA RMBG-1.4/2.0, IP-Adapter-FaceID, and Depth-Anything-V2 Base/Large).

## 1. 2D Generation Models

| Model | Role | Source | License | Commercial Game Assets? |
|---|---|---|---|---|
| **Segmind SSD-1B** | LOW Tier (4-6 GB) Checkpoint | `segmind/SSD-1B` | Apache-2.0 | Yes |
| **Stable Diffusion XL 1.0 Base** | MEDIUM/HIGH/ULTRA Checkpoint | `stabilityai/stable-diffusion-xl-base-1.0` | CreativeML Open RAIL++-M | Yes |
| **Stable Diffusion XL 1.0 Refiner** | ULTRA Tier Refiner | `stabilityai/stable-diffusion-xl-refiner-1.0` | CreativeML Open RAIL++-M | Yes |
| **SDXL-Lightning 8-Step LoRA** | MEDIUM Tier Speed LoRA | `ByteDance/SDXL-Lightning` | CreativeML Open RAIL++-M | Yes |
| **SDXL VAE FP16 Fix** | FP16 Safe VAE | `madebyollin/sdxl-vae-fp16-fix` | MIT | Yes |
| **Low-Poly Count Slider LoRA** | Faceted Low-Poly Style LoRA | `ntc-ai/SDXL-LoRA-slider.low-poly-count` | MIT | Yes |
| **ControlNet++ Union SDXL ProMax** | Depth / OpenPose / Canny Control | `xinsir/controlnet-union-sdxl-1.0` | Apache-2.0 | Yes |
| **Depth Anything V2 Small** | Depth Preprocessor (`vits`) | `depth-anything/Depth-Anything-V2-Small` | Apache-2.0 | Yes |
| **DWPose** | OpenPose Keypoint Preprocessor | `yzd-v/DWPose` | Apache-2.0 | Yes |
| **IP-Adapter Plus SDXL (ViT-H)** | Style & Identity Transfer | `h94/IP-Adapter` | Apache-2.0 | Yes |
| **OpenCLIP ViT-H-14** | CLIP Vision Encoder | `h94/IP-Adapter` / LAION | MIT / Apache-2.0 | Yes |
| **BiRefNet** | Background Removal (Transparent PNG) | `Comfy-Org/BiRefNet` | MIT | Yes |

## 2. Phase 2: 3D Generation & Rigging Models

| Model / Tool | Role | Source | License | Commercial Game Assets? |
|---|---|---|---|---|
| **TRELLIS.2-4B (INT8 / BF16)** | Image-to-3D Mesh + PBR Textures | `Comfy-Org/TRELLIS.2` / `microsoft/TRELLIS.2` | MIT | Yes |
| **TRELLIS.2-Turbo (INT8)** | Fast 4-Step Image-to-3D | `voyager-so/TRELLIS.2-Turbo` | MIT | Yes |
| **DINOv3 ViT-L/16** | TRELLIS.2 Image Conditioning Encoder | `Comfy-Org/TRELLIS.2` / Meta | DINOv3 License | Yes (include attribution notice if redistributing model weights) |
| **UniRig** | Neural Skeleton & Skin Weight Prediction | `VAST-AI-Research/UniRig` | MIT | Yes |
| **Mesh2Motion-Style Auto-Rigger & Clips** | A-Pose Humanoid Rigging + Idle/Walk Clips | Inspired by `Mesh2Motion` (MIT + CC0) | MIT / CC0 | Yes |

## 3. Local Runtime Tools

- **ComfyUI** (`Comfy-Org/ComfyUI`): GPL-3.0 (local backend engine; generated PNG/GLB outputs are your property and are not GPL-licensed).
- **ComfyUI_IPAdapter_plus** (`cubiq/ComfyUI_IPAdapter_plus`): GPL-3.0.
- **comfyui_controlnet_aux** (`Fannovel16/comfyui_controlnet_aux`): Apache-2.0.
- **Three.js** (`mrdoob/three.js`, bundled offline): MIT.
- **FastAPI / Uvicorn / Trimesh / PyGLTFlib / Pillow**: MIT / BSD / Apache-2.0.
