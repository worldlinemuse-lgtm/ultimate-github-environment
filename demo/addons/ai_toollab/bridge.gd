@tool
extends Node
## All communication stays on the explicitly configured local ToolLab port.
signal command_received(command: Dictionary)
signal response_received(text: String)
signal connected

var port: int = 8765
var client_id: String = ""
var metadata: Dictionary = {}
var token: String = ""
var http: HTTPRequest
var timer: Timer
var busy: bool = false
var phase: String = ""
var queue: Array[Dictionary] = []
var received: Dictionary = {}
var ready_link: bool = false

func _ready() -> void:
	if client_id.is_empty():
		client_id = "godot-" + str(OS.get_process_id()) + "-" + str(Time.get_ticks_msec())
	http = HTTPRequest.new()
	http.timeout = 8.0
	add_child(http)
	http.request_completed.connect(_completed)
	timer = Timer.new()
	timer.wait_time = 0.3
	add_child(timer)
	timer.timeout.connect(_tick)
	timer.start()
	_tick()

func _url(path: String) -> String:
	return "http://127.0.0.1:" + str(port) + path

func _request(path: String, payload: Dictionary, next_phase: String) -> void:
	phase = next_phase
	busy = true
	var err: Error
	if next_phase == "session":
		err = http.request(_url(path))
	else:
		err = http.request(_url(path), ["Content-Type: application/json", "X-Lab-Session: " + token], HTTPClient.METHOD_POST, JSON.stringify(payload))
	if err != OK:
		busy = false
		token = ""
		ready_link = false

func _tick() -> void:
	if busy:
		return
	if token.is_empty():
		_request("/api/session", {}, "session")
	elif ready_link and not queue.is_empty():
		_request("/api/bridge/event", queue[0], "event")
	else:
		_request("/api/bridge/poll", {"client": client_id, "metadata": metadata}, "poll")

func post_event(kind: String, data: Dictionary) -> void:
	if queue.size() >= 64:
		push_warning("ToolLab bridge event queue full")
		return
	queue.append({"client": client_id, "kind": kind, "data": data, "event_id": "e-" + str(Time.get_ticks_usec()) + "-" + str(queue.size())})

func ask_ai(prompt: String) -> void:
	post_event("request_ai", {"prompt": prompt})

func acknowledge(id: String, result: Dictionary) -> void:
	result["command_id"] = id
	post_event("command_result", result)

func _completed(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	busy = false
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		if phase == "event" and code == 400 and not queue.is_empty():
			# An expired command receipt cannot block later events.
			queue.pop_front()
		token = ""
		ready_link = false
		return
	var data: Variant = JSON.parse_string(body.get_string_from_utf8())
	if not data is Dictionary:
		token = ""
		ready_link = false
		return
	if phase == "session":
		token = str(data.get("token", ""))
	elif phase == "event":
		if not queue.is_empty():
			queue.pop_front()
		# Poll after every event to maintain a valid client session.
		ready_link = false
	elif phase == "poll":
		if not ready_link:
			ready_link = true
			connected.emit()
		var payload: Dictionary = data.get("result", {})
		for entry: Variant in payload.get("commands", []):
			if not entry is Dictionary:
				continue
			var id: String = str(entry.get("id", ""))
			if id.is_empty() or received.has(id):
				continue
			received[id] = true
			if received.size() > 256:
				received.erase(received.keys()[0])
			if str(entry.get("operation")) == "ai_response":
				response_received.emit(str(entry.get("arguments", {}).get("text", "")))
				acknowledge(id, {"status": "ok"})
			else:
				command_received.emit(entry)
