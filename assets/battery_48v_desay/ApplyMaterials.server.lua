--!strict
-- Applies Roblox colors/materials to an imported Battery_48V_Desay model.
-- Each MeshPart is named "<Group>_<Material>" (e.g. "Case_TexturedPlastic"), so the
-- suffix after the last underscore selects the look. The two label parts
-- (Labels_*) keep the texture the 3D Importer brought in from the FBX; this
-- script only makes sure they are not tinted. Put this Script inside the
-- imported model (or point MODEL at it) and run once / at runtime.

local MODEL = script.Parent

local LOOKS: { [string]: { color: Color3, material: Enum.Material, reflectance: number? } } = {
	TexturedPlastic = { color = Color3.fromRGB(66, 66, 69), material = Enum.Material.Plastic },
	MattePlastic = { color = Color3.fromRGB(48, 50, 62), material = Enum.Material.SmoothPlastic },
	Steel = { color = Color3.fromRGB(190, 192, 196), material = Enum.Material.Metal, reflectance = 0.1 },
	BlackOxide = { color = Color3.fromRGB(84, 84, 86), material = Enum.Material.Metal },
	Rubber = { color = Color3.fromRGB(56, 56, 58), material = Enum.Material.Rubber },
	BlackWire = { color = Color3.fromRGB(48, 48, 50), material = Enum.Material.SmoothPlastic },
	RedWire = { color = Color3.fromRGB(207, 62, 60), material = Enum.Material.SmoothPlastic },
	Yellow = { color = Color3.fromRGB(250, 223, 96), material = Enum.Material.SmoothPlastic },
	RedPlastic = { color = Color3.fromRGB(237, 100, 89), material = Enum.Material.SmoothPlastic },
	Gold = { color = Color3.fromRGB(245, 225, 172), material = Enum.Material.Metal, reflectance = 0.2 },
	BatteryLabel = { color = Color3.fromRGB(255, 255, 255), material = Enum.Material.SmoothPlastic },
	QRSticker = { color = Color3.fromRGB(255, 255, 255), material = Enum.Material.SmoothPlastic },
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
