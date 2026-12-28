@tool
extends EditorPlugin
const Bridge = preload("bridge.gd")
const SceneTools = preload("scene_tools.gd")
var bridge: Node
var dock: VBoxContainer
var input: LineEdit
var result_label: Label

func _enter_tree() -> void:
	dock = VBoxContainer.new()
	dock.name = "ToolLab"
	input = LineEdit.new()
	input.placeholder_text = "Ask the connected AI…"
	dock.add_child(input)
	var button := Button.new()
	button.text = "Send to AI ToolLab"
	dock.add_child(button)
	result_label = Label.new()
	result_label.text = "Link: 127.0.0.1:" + str(ProjectSettings.get_setting("ai_toollab/port",8765))
	result_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	dock.add_child(result_label)
	add_control_to_dock(DOCK_SLOT_RIGHT_UL,dock)
	bridge = Bridge.new()
	bridge.port = int(ProjectSettings.get_setting("ai_toollab/port",8765))
	bridge.metadata = {"kind":"editor","project":ProjectSettings.get_setting("application/config/name","Godot")}
	bridge.command_received.connect(_command)
	bridge.response_received.connect(func(text: String): result_label.text = text)
	add_child(bridge)
	button.pressed.connect(func():
		if not input.text.strip_edges().is_empty():
			bridge.ask_ai(input.text.strip_edges())
			result_label.text="Request sent to ToolLab"
			input.clear()
	)

func _exit_tree() -> void:
	if is_instance_valid(bridge):
		bridge.queue_free()
	if is_instance_valid(dock):
		remove_control_from_docks(dock)
		dock.queue_free()

func _command(command: Dictionary) -> void:
	var id: String = command.get("id","")
	var root: Node = EditorInterface.get_edited_scene_root()
	if root == null:
		bridge.acknowledge(id,{"status":"error","error":"No edited scene"})
		return
	var op: String = command.get("operation","")
	if op=="snapshot":
		bridge.acknowledge(id,SceneTools.snapshot(root))
	elif op=="set_property":
		var change: Dictionary = SceneTools.property_change(root,command.get("arguments",{}))
		if change.get("status")!="ok":
			bridge.acknowledge(id,change)
			return
		var undo := get_undo_redo()
		undo.create_action("ToolLab property change")
		undo.add_do_property(change.node,change.property,change.after)
		undo.add_undo_property(change.node,change.property,change.before)
		undo.commit_action()
		bridge.acknowledge(id,{"status":"ok","property":change.property,"value":SceneTools.simple(change.node.get(change.property))})
	elif op=="save_scene":
		var error: Error = EditorInterface.save_scene()
		bridge.acknowledge(id,{"status":"ok" if error==OK else "error","error_code":error})
	else:
		bridge.acknowledge(id,{"status":"error","error":"Unsupported operation"})
