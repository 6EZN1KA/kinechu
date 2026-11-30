--!strict
-- Applies Roblox colors/materials to an imported Fardriver_ND72260 model.
-- Each MeshPart is named "<Group>_<Material>" (e.g. "Cover_Green"), so the
-- suffix after the last underscore selects the look. The three sticker parts
-- (Labels_*) keep the texture the 3D Importer brought in from the FBX; this
-- script only makes sure they are not tinted. Put this Script inside the
-- imported model (or point MODEL at it) and run once / at runtime.

local MODEL = script.Parent

local LOOKS: { [string]: { color: Color3, material: Enum.Material, reflectance: number? } } = {
	Green = { color = Color3.fromRGB(118, 186, 70), material = Enum.Material.SmoothPlastic },
	Aluminium = { color = Color3.fromRGB(168, 166, 163), material = Enum.Material.Metal, reflectance = 0.05 },
	Steel = { color = Color3.fromRGB(120, 122, 126), material = Enum.Material.Metal, reflectance = 0.1 },
	Tin = { color = Color3.fromRGB(222, 220, 210), material = Enum.Material.Metal, reflectance = 0.2 },
	ModelLabel = { color = Color3.fromRGB(255, 255, 255), material = Enum.Material.SmoothPlastic },
	BrandSticker = { color = Color3.fromRGB(255, 255, 255), material = Enum.Material.SmoothPlastic },
	QCSticker = { color = Color3.fromRGB(255, 255, 255), material = Enum.Material.SmoothPlastic },
}

for _, part in MODEL:GetDescendants() do
	if part:IsA("MeshPart") then
		local suffix = string.match(part.Name, "_([%a]+)$")
		local look = suffix and LOOKS[suffix]
		if look then
			part.Color = look.color
			part.Material = look.material
			part.Reflectance = look.reflectance or 0
		end
	end
end
