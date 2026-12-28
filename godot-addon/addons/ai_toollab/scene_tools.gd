@tool
extends RefCounted

static func simple(value: Variant) -> Variant:
	if value is Vector3:
		return [value.x, value.y, value.z]
	if value is Vector2:
		return [value.x, value.y]
	if value is String:
		return value.left(2000)
	if value is bool or value is float or value is int:
		return value
	return str(value)

static func snapshot(root: Node) -> Dictionary:
	var queue: Array[Node] = [root]
	var nodes: Array[Dictionary] = []
	while not queue.is_empty() and nodes.size() < 64:
		var node: Node = queue.pop_front()
		var rec: Dictionary = {"path": str(root.get_path_to(node)), "class": node.get_class()}
		for k in ["position", "rotation_degrees", "scale", "visible", "text"]:
			if k in node:
				rec[k] = simple(node.get(k))
		if JSON.stringify(nodes).length() + JSON.stringify(rec).length() > 12000:
			return {"status":"ok","nodes":nodes,"truncated":true}
		nodes.append(rec)
		for child: Node in node.get_children():
			if queue.size() < 64:
				queue.append(child)
	return {"status":"ok","nodes":nodes,"truncated":not queue.is_empty()}

static func property_change(root: Node, args: Dictionary) -> Dictionary:
	var path: String = str(args.get("node",""))
	if path.begins_with("/") or ".." in path.split("/") or ":" in path:
		return {"status":"error","error":"Invalid node path"}
	var node: Node = root if path=="." else root.get_node_or_null(NodePath(path))
	var key: String = str(args.get("property",""))
	if node == null or not key in ["position","rotation","rotation_degrees","scale","visible","text"] or not key in node:
		return {"status":"error","error":"Invalid node or property"}
	var previous: Variant = node.get(key)
	var value: Variant = args.get("value")
	if previous is Vector3 and value is Array and value.size()==3 and _numbers(value):
		value = Vector3(float(value[0]),float(value[1]),float(value[2]))
	elif previous is Vector2 and value is Array and value.size()==2 and _numbers(value):
		value = Vector2(float(value[0]),float(value[1]))
	elif previous is bool and value is bool:
		pass
	elif previous is String and value is String and value.length()<=5000:
		pass
	else:
		return {"status":"error","error":"Value does not match property type"}
	return {"status":"ok","node":node,"property":key,"before":previous,"after":value}

static func _numbers(values: Array) -> bool:
	for v in values:
		if not (v is int or v is float) or not is_finite(float(v)) or absf(float(v))>1000000.0:
			return false
	return true
