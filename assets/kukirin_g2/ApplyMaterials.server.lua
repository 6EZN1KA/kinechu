--!strict
-- Applies Roblox colors/materials to an imported KuKirin_G2 model.
-- Each MeshPart is named "<Group>_<Material>" (e.g. "Frame_Gunmetal"), so the
-- suffix after the last underscore selects the look. Put this Script inside the
-- imported model (or point MODEL at it) and run once / at runtime.

local MODEL = script.Parent

local LOOKS: { [string]: { color: Color3, material: Enum.Material, reflectance: number? } } = {
	Gunmetal = { color = Color3.fromRGB(70, 72, 77), material = Enum.Material.Metal },
	Charcoal = { color = Color3.fromRGB(26, 26, 29), material = Enum.Material.Metal },
	Orange = { color = Color3.fromRGB(255, 108, 5), material = Enum.Material.SmoothPlastic },
	BlackPlastic = { color = Color3.fromRGB(10, 10, 11), material = Enum.Material.SmoothPlastic },
	BlackMetal = { color = Color3.fromRGB(12, 12, 14), material = Enum.Material.Metal },
	Rubber = { color = Color3.fromRGB(8, 8, 8), material = Enum.Material.Rubber },
	Screen = { color = Color3.fromRGB(4, 5, 6), material = Enum.Material.Glass, reflectance = 0.25 },
	Silver = { color = Color3.fromRGB(200, 201, 204), material = Enum.Material.Metal, reflectance = 0.15 },
	LEDWhite = { color = Color3.fromRGB(255, 248, 232), material = Enum.Material.Neon },
	LEDRed = { color = Color3.fromRGB(255, 20, 10), material = Enum.Material.Neon },
	ReflectorRed = { color = Color3.fromRGB(190, 8, 8), material = Enum.Material.SmoothPlastic, reflectance = 0.2 },
}

for _, part in MODEL:GetDescendants() do
	if part:IsA("MeshPart") then
		local suffix = string.match(part.Name, "_([%a]+)$")
		local look = suffix and LOOKS[suffix]
		if look then
			part.Color = look.color
			part.Material = look.material
			part.Reflectance = look.reflectance or 0
			if look.material == Enum.Material.Glass then
				part.Transparency = 0
			end
		end
	end
end
