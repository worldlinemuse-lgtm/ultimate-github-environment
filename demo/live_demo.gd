extends Node3D
const Bridge = preload("addons/ai_toollab/bridge.gd")
const SceneTools = preload("addons/ai_toollab/scene_tools.gd")
var bridge: Node
var sent: bool = false

func _ready() -> void:
	bridge = Bridge.new()
	bridge.client_id = "demo-" + str(OS.get_process_id())
	bridge.port = int(OS.get_environment("TOOLLAB_PORT")) if OS.has_environment("TOOLLAB_PORT") else 8765
	bridge.metadata = {"kind":"runtime","project":"AI ToolLab demo"}
	bridge.connected.connect(_connected)
	bridge.command_received.connect(_command)
	bridge.response_received.connect(func(text: String): print("GODOT_AI_RESPONSE: ", text))
	add_child(bridge)

func _connected() -> void:
	if not sent:
		sent = true
		bridge.ask_ai("Inspect the live scene and report its position. This request originated inside Godot.")

func _command(command: Dictionary) -> void:
	var id: String = command.get("id","")
	var op: String = command.get("operation","")
	if op=="snapshot":
		bridge.acknowledge(id,SceneTools.snapshot(self))
	elif op=="set_property":
		var change: Dictionary = SceneTools.property_change(self,command.get("arguments",{}))
		if change.get("status")!="ok":
			bridge.acknowledge(id,change)
			return
		change.node.set(change.property,change.after)
		bridge.acknowledge(id,{"status":"ok","value":SceneTools.simple(change.node.get(change.property))})
		print("GODOT_LIVE_CHANGED: ", str(position))
	else:
		bridge.acknowledge(id,{"status":"error","error":"Unsupported runtime operation"})
