# Fardriver ND72260 — e-scooter motor controller for Roblox

Procedurally modelled in Blender by [`tools/build_fardriver_nd72260.py`](../../tools/build_fardriver_nd72260.py),
built at real size from the Fardriver datasheet: **175 × 105 × 53 mm** (installing size, 72 V / 260 A phase, 12 FET).
Shapes and positions were measured off photos of a real unit: a straight front view of the green cover and a
straight back view of the heatsink.

| File | What it is |
| --- | --- |
| `Fardriver_ND72260.fbx` | Import into Roblox Studio (3D Importer); sticker textures are embedded |
| `Fardriver_ND72260.glb` | Same model as glTF binary (embedded PBR materials and textures) |
| `Fardriver_ND72260.blend` | Blender 4.2 source scene (opens in 5.0); loads its textures from `textures/` |
| `textures/` | Sticker artwork: model label, fardriver anti-counterfeit sticker, round QC sticker |
| `ApplyMaterials.server.lua` | Sets Roblox Color/Material per MeshPart after import |
| `renders/` | Cycles renders: the three reference-photo angles, a rear 3/4 and a connector close-up |
| `stats.json` | Triangle count per mesh, overall size |

## Structure

```
Fardriver_ND72260
├── Cover       green ABS shell: shoulders, connector bay, bottom lid with two screw holes
├── Connector   30-pin header (3 × 10) with keying ribs and side latches; tinned pins
├── Heatsink    cast aluminium base: end frames with slots, mounting ears, centre tabs,
│               four round pads with dimples, nameplate with logo, six Phillips screws
├── Fins        24 toothed fins and the rounded ribs between them
└── Labels      three textured sticker quads (model label, fardriver sticker, "检 08" QC dot)
```

Each mesh has exactly one material and is named `<Group>_<Material>` (for example `Cover_Green`,
`Connector_Tin`, `Fins_Aluminium`), because a Roblox MeshPart can only show one material.
About 29k triangles in total; the largest mesh (`Fins_Aluminium`) is about 12.6k, inside Roblox's 20k-per-MeshPart limit.
The build stops with an error if any mesh goes over 20k.

The stickers' text is copied from the real unit (`ND72260_80_A_H943`, `80A/260A`, `72V`, `NS12-CDMP`,
serial `JSWX05240831JAEG6288`). The barcode is a real Code 128 of that serial; the QR codes are generated
look-alikes, because the real ones are not readable in the photos.
Wires and the bottom face are not modelled.

## Importing into Roblox Studio

1. **Home → Import 3D**, pick `Fardriver_ND72260.fbx`. Keep "Import as single model" and set the file unit to **Meter** if Studio asks
   (the controller is 17.5 cm wide, about 0.6 studs).
2. The connector side faces the model's **-Z (LookVector)**; the heatsink is at the back and the model rests on the bottom of its bounding box.
3. Drop `ApplyMaterials.server.lua` into the imported model and run it (or paste its loop into the command bar). It sets
   SmoothPlastic/Metal colours and leaves the three sticker textures untinted.

## Rebuilding

```
blender -b --factory-startup -P tools/build_fardriver_nd72260.py -- assets/fardriver_nd72260 --render --export
```

Works on Blender 4.2 LTS and 5.0 (the render setup uses no compositor nodes, which 5.0 changed).
`FD_SAMPLES` (default 96) and `FD_RES` (resolution multiplier, default 1.0) control render quality.
Build and export take a few seconds; all five renders take about 40 s on a 4-core CPU.

The sticker textures are drawn by a separate script, only needed if you change them:

```
uv run tools/make_fardriver_nd72260_decals.py      # needs a Chinese font: WenQuanYi Zen Hei or Noto Sans CJK
```
