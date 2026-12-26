# Changelog

All notable changes to **LowPoly Character Creator** are documented here.

## [1.0.0] - 2026-12-26
### Added
- **Image to LowPoly Mode**: Converts any character photo or render into a locked slim, faceted, pastel low-poly 3D game character in A-pose using SDXL + ControlNet Union ProMax (Depth-Anything-V2-Small + DWPose) + IP-Adapter Plus SDXL.
- **Text to LowPoly Mode**: Generates A-pose low-poly game characters directly from text prompts with optional OpenPose A-pose enforcement.
- **Style Reference (Style-Only)**: Optional style image transfer via IP-Adapter `style transfer` mode (transfers facets, shading, and colours without copying face or outfit).
- **Character Creator Controls**: Locked-seed trait editing for Hair Style, Hair Colour, Skin Colour, Outfit Colour, Horns On/Off, Tail On/Off, and Species Lower Body (`human`, `cow`, `goat`, `chicken`, `centaur`).
- **Turnaround Generator**: One-click Front / Side / Back 3-view sheet generation and automatic panel splitting.
- **Transparent PNG Export**: Commercial-safe BiRefNet (MIT) cutout + clean offline studio alpha matting fallback.
- **Phase 2: 3D + Rigging (Godot-Ready GLB)**: Native ComfyUI TRELLIS.2 (`Fast Turbo INT8`, `High INT8`, `Ultra BF16`) + UniRig (MIT) / Mesh2Motion-style A-Pose Auto-Rig + seamless looping `Idle` & `Walk` animation baking into uncompressed `.glb`.
- **Interactive Offline Three.js 3D Viewer**: Orbit viewer with `Idle`, `Walk`, `A-Pose Rest`, `Wireframe Triangles`, and `Show Skeleton` toggles.
- **Low-to-High Quality Tiers & OOM Auto-Fallback**: Auto-detects GPU/VRAM on first launch, downloads models on-demand with HTTP Range resume, and automatically steps down quality/resolution if VRAM fills.
- **One-Click Windows Packaging**: `Install-and-Run.bat`, `setup.bat`, `start.bat`, `stop.bat`, `uninstall.bat`, desktop shortcut creation, portable ZIP builder, and Inno Setup `.iss`.
