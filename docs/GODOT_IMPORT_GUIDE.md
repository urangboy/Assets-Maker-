# Godot 4 Import Guide

Every `.glb` exported by **LowPoly Character Creator** is:
- **Uncompressed glTF 2.0 binary** (no Draco or Meshopt extensions).
- **Scaled in meters** (`~1.75 m` tall, feet resting at `Y = 0.0`).
- **Pre-rigged** with a 19-bone Humanoid skeleton (`Hips`, `Spine`, `Chest`, `Neck`, `Head`, `Left/RightShoulder`, `Left/RightUpperArm`, `Left/RightLowerArm`, `Left/RightHand`, `Left/RightUpperLeg`, `Left/RightLowerLeg`, `Left/RightFoot`).
- **Pre-animated** with looping `Idle` and `Walk` clips.

## Steps in Godot 4.x
1. Copy your exported `*_godot.glb` file from `output/3d/` into your Godot project (e.g. `res://assets/characters/`).
2. Wait 1 second for Godot to import the asset automatically.
3. Double-click the `.glb` in Godot's FileSystem dock (or right-click -> **New Inherited Scene**).
4. You will see:
   - `CharacterRoot`
   - `Skeleton3D` with all 19 humanoid bones
   - `CharacterBody` (`MeshInstance3D`) bound to `Skeleton3D`
   - `AnimationPlayer` containing **`Idle`** and **`Walk`**
5. Select `AnimationPlayer`, pick **`Idle`** or **`Walk`**, toggle **Looping**, and press **Play**!
6. Optional: In the Advanced Import Settings dialog -> `Skeleton3D` -> set **BoneMap** to `SkeletonProfileHumanoid` if you want to retarget external Godot/Mixamo/Mesh2Motion animations.
