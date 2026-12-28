extends Node3D
## Orbital Garden: a small living system built entirely through ToolLab tools.
## A glowing core, three orbiting seeds, and a ground ring. No imported assets:
## every mesh, material, light and camera is created in code at runtime.

var seeds: Array[MeshInstance3D] = []
var core: MeshInstance3D
var elapsed := 0.0

func _ready() -> void:
	var camera := Camera3D.new()
	add_child(camera)
	camera.position = Vector3(0.0, 4.5, 9.0)
	camera.look_at(Vector3.ZERO)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50.0, -30.0, 0.0)
	add_child(sun)

	core = _sphere(0.9, Color(1.0, 0.75, 0.25), 1.6)
	add_child(core)

	var ring := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 3.1
	torus.outer_radius = 3.25
	ring.mesh = torus
	ring.material_override = _material(Color(0.25, 0.8, 0.65), 0.4)
	ring.rotation_degrees.x = 90.0
	add_child(ring)

	var colors := [Color(0.35, 0.65, 1.0), Color(0.95, 0.4, 0.75), Color(0.55, 1.0, 0.45)]
	for i in 3:
		var seed := _sphere(0.32, colors[i], 1.0)
		add_child(seed)
		seeds.append(seed)

	print("ORBITAL_GARDEN_READY seeds=", seeds.size())

func _process(delta: float) -> void:
	elapsed += delta
	core.rotation.y += delta * 0.6
	var pulse := 1.0 + 0.08 * sin(elapsed * 2.4)
	core.scale = Vector3.ONE * pulse
	for i in seeds.size():
		var angle := elapsed * (0.7 + 0.25 * i) + TAU * float(i) / 3.0
		var radius := 2.0 + 0.55 * i
		seeds[i].position = Vector3(cos(angle) * radius, 0.45 * sin(elapsed * 1.7 + i), sin(angle) * radius)
		seeds[i].rotation.y -= delta * 1.5

func _sphere(radius: float, color: Color, glow: float) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var mesh := SphereMesh.new()
	mesh.radius = radius
	mesh.height = radius * 2.0
	node.mesh = mesh
	node.material_override = _material(color, glow)
	return node

func _material(color: Color, glow: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.emission_enabled = true
	material.emission = color
	material.emission_energy_multiplier = glow
	return material
