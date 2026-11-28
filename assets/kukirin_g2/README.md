# KuKirin G2 (2024) — stylized Roblox scooter

Procedurally modelled in Blender by [`tools/build_kukirin_g2.py`](../../tools/build_kukirin_g2.py), so you can tweak a dimension and rebuild instead of hand-editing meshes.

| File | What it is |
| --- | --- |
| `KuKirin_G2.fbx` | Import into Roblox Studio (3D Importer) |
| `KuKirin_G2.glb` | Same model as glTF binary (embedded PBR materials) |
| `KuKirin_G2.blend` | Blender 4.2 source scene |
| `ApplyMaterials.server.lua` | Sets Roblox Color/Material per MeshPart after import |
| `renders/` | Preview renders (hero shots + orthographic sheet) |
| `stats.json` | Triangle count per mesh |

## Structure

```
KuKirin_G2
├── Frame        deck, neck, kick-tail, rear swingarm + shocks, hugger fender, kickstand
├── Steering     head tube, front swingarm + shocks, stem, handlebar, head unit, strap, cables
├── FrontWheel   tire, hub, wave rotor   (pivot at the axle, so you can spin it)
└── RearWheel    tire, hub, wave rotor   (pivot at the axle)
```

Each mesh has exactly one material and is named `<Group>_<Material>` (for example `Frame_Gunmetal`,
`Steering_Orange`, `FrontWheel_Rubber`). That's because a Roblox MeshPart can only show one material.
About 26k triangles in total, and no single mesh is above roughly 3k, so you're well inside Roblox's 20k-per-MeshPart limit.

## Importing into Roblox Studio

1. **Home → Import 3D**, pick `KuKirin_G2.fbx`. Keep "Import as single model" and set the file unit to **Meter** if Studio asks (the model is built at real size, about 1.3 m tall, which comes in at roughly 4.5 studs).
2. The scooter faces the model's **-Z (LookVector)**, and its wheels rest on the bottom of the bounding box.
3. Drop `ApplyMaterials.server.lua` into the imported model and run it (or paste its loop into the command bar). This sets Metal/SmoothPlastic/Rubber/Neon colours, including Neon for the headlight LEDs and taillight.
4. For a ride-able vehicle, weld `Frame` + `Steering` together and use `FrontWheel`/`RearWheel` as the spinning parts (their pivots sit on the axles). You can also make `Steering` rotate around the stem axis.

## Rebuilding

```
blender -b --factory-startup -P tools/build_kukirin_g2.py -- assets/kukirin_g2 --render --export
```

`KG2_SAMPLES` (default 48) and `KG2_RES` (resolution multiplier, default 1.0) control render quality.
The build itself takes about a second; rendering on CPU takes a few minutes.
