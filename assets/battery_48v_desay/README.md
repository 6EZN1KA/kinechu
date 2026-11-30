# 48 V 15.6 Ah e-scooter battery (Huizhou Desay) for Roblox

Procedurally modelled in Blender by [`tools/build_battery_48v_desay.py`](../../tools/build_battery_48v_desay.py)
from two photos of a real pack:
- a straight top view of the lid, with the rating label, QR sticker, screws, ribbed side and cable grommet
- a 3/4 view of the pack lying upside down, showing the plain bottom and long side, the end tabs and the two leads

Label data: 48 V dc, 15.6 Ah, 748.8 Wh, 13S6P, IEC 13INR19/66-6, made by Huizhou Desay Battery Co., Ltd.

## Size and where it comes from

The case is **290 × 143 × 72 mm** (L × W × H). No datasheet for this pack was found, so the size is derived:

- The label gives the cells: 13S6P with IEC 13INR19/66-6, which is 78 cylindrical cells about 19 × 66 mm (18650 size).
- Standing upright in a 13 × 6 grid, those cells take about 239 × 110 × 65 mm. Add the cell holders, the BMS, the
  lid and walls, and you get 290 × 143 × 72.
- Both photos agree with this. The top face is 2.03 : 1 in the top view (290 / 143 = 2.03). The 3/4 view's
  proportions fit a 72 mm height, with the camera about 30° above the table.

Expect about ±5 % on each dimension. The case's own bounding box in `stats.json` is a little bigger (296.4 × 146.4 × 72 mm)
because of the end tabs and the screw lobes. With the leads it is 402 mm long.

| File | What it is |
| --- | --- |
| `Battery_48V_Desay.fbx` | Import into Roblox Studio (3D Importer); label textures are embedded |
| `Battery_48V_Desay.glb` | Same model as glTF binary (embedded PBR materials and textures) |
| `Battery_48V_Desay.blend` | Blender 4.2 source scene (opens in 5.0); loads its textures from `textures/` |
| `textures/` | Label artwork: the printed rating/warning label and the QR serial sticker |
| `ApplyMaterials.server.lua` | Sets Roblox Color/Material per MeshPart after import |
| `renders/` | Cycles renders: the two reference-photo angles, a 3/4 view and a close-up of the leads |
| `stats.json` | Triangle count per mesh, case size and size with leads |

## Structure

```
Battery_48V_Desay
├── Case        textured lid: rounded rim, two notches, ribbed band along one long side
│               with two screw lobes and a centre screw, two screws flanking the label;
│               smooth near-black base tub with two end tabs
├── Leads       rubber grommet; red and black wires into a heat-shrink joint, then a thick lead
│               and a thin lead
├── Connectors  yellow XT60 (two gold sockets, black boot) and a small red 2-pin plug
└── Labels      two textured quads: rating/warning label and QR sticker
```

Each mesh has exactly one material and is named `<Group>_<Material>` (for example `Case_TexturedPlastic`,
`Connectors_Yellow`), because a Roblox MeshPart can only show one material. About 10k triangles in total; the largest
mesh (`Case_TexturedPlastic`) is about 3.5k, well inside Roblox's 20k-per-MeshPart limit. The build stops with an error
if any mesh goes over 20k.

The label text is copied from the photo. The model number is only partly legible, and `DS-MS002-4815` is the best
reading. The QR code is a generated look-alike of the sticker's serial lines (`09001902`, `C0B20009`, `D003`), because
the real one can't be read. The lid's fine moulded grain is render-only (a shader bump); FBX/GLB carry the base colours.

## Importing into Roblox Studio

1. **Home → Import 3D**, pick `Battery_48V_Desay.fbx`. Keep "Import as single model" and set the file unit to **Meter**
   if Studio asks (the case is 29 cm long, about 1 stud).
2. The ribbed long side faces the model's **-Z (LookVector)**, the label is on top, and the leads come out of the
   **-X** end. The model rests on the bottom of the case.
3. Drop `ApplyMaterials.server.lua` into the imported model and run it (or paste its loop into the command bar). It
   sets Plastic/SmoothPlastic/Metal/Rubber colours and leaves the two label textures untinted.

## Rebuilding

```
blender -b --factory-startup -P tools/build_battery_48v_desay.py -- assets/battery_48v_desay --render --export
```

Works on Blender 4.2 LTS and 5.0. The render setup uses no compositor nodes, which 5.0 changed.
`BAT_SAMPLES` (default 128) and `BAT_RES` (resolution multiplier, default 1.0) control render quality.
Build and export take a few seconds. All four renders take about a minute on a 4-core CPU.

The label textures are drawn by a separate script, which you only need to change them:

```
uv run tools/make_battery_48v_desay_decals.py      # Pillow + qrcode; uses DejaVu Sans / Sans Mono
```
