class_name GameData
extends RefCounted
## Cached JSON content: heroes, weapons, campaigns, index. Static functions only.
## The returned dictionaries are shared and cached. Callers must not change them (use duplicate(true)).

static var root := "res://"
static var _cache := {}
static var _warned := {}

static func _read(path: String) -> Dictionary:
	if _cache.has(path):
		return _cache[path]
	var out := {}
	if FileAccess.file_exists(path):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if parsed is Dictionary:
			out = parsed
		else:
			_warn(path, "is not a JSON object")
	else:
		_warn(path, "not found")
	_cache[path] = out
	return out

static func _warn(path: String, why: String) -> void:
	if not _warned.has(path):
		_warned[path] = true
		push_warning("GameData: %s %s" % [path, why])

## Forgets every cached file (tests and hot reload).
static func reload() -> void:
	_cache.clear()
	_warned.clear()

static func hero(id: String) -> Dictionary:
	return _read(root + "data/heroes/" + id + ".json")

static func weapon(id: String) -> Dictionary:
	return _read(root + "data/weapons/" + id + ".json")

static func campaign(id: String) -> Dictionary:
	return _read(root + "data/campaigns/" + id + ".json")

## The parsed data/index.json: {"heroes": {kingdom: [ids]}, "campaigns": [ids]}.
static func index() -> Dictionary:
	return _read(root + "data/index.json")

## Hero ids in the order of index.json. With a kingdom: only that one ("shu", "wei", "wu", "other").
static func hero_ids(kingdom := "") -> Array[String]:
	var out: Array[String] = []
	var heroes: Variant = index().get("heroes", {})
	if heroes is Dictionary:
		for k in heroes:
			if kingdom != "" and k != kingdom:
				continue
			for id in heroes[k]:
				out.append(str(id))
	elif heroes is Array:
		for e in heroes:
			if e is Dictionary:
				if kingdom == "" or e.get("kingdom", "") == kingdom:
					out.append(str(e.get("id", "")))
			elif kingdom == "" or kingdom_of(str(e)) == kingdom:
				out.append(str(e))
	return out

static func campaign_ids() -> Array[String]:
	var out: Array[String] = []
	for id in index().get("campaigns", []):
		out.append(str(id))
	return out

## Kingdom key of a hero id from index.json ("" when unknown).
static func kingdom_of(id: String) -> String:
	var heroes: Variant = index().get("heroes", {})
	if heroes is Dictionary:
		for k in heroes:
			if id in heroes[k]:
				return str(k)
	return str(hero(id).get("kingdom", ""))

## [x, y, z] (or [x, z] with y = 0) to Vector3.
static func v3(a: Array) -> Vector3:
	if a.size() >= 3:
		return Vector3(float(a[0]), float(a[1]), float(a[2]))
	if a.size() == 2:
		return Vector3(float(a[0]), 0.0, float(a[1]))
	return Vector3.ZERO

## "#rrggbb" or a palette key like "fx", "main", "accent" (the palette maps keys to "#rrggbb").
static func color(s: String, palette := {}) -> Color:
	if s.begins_with("#"):
		return Color.html(s)
	if palette.has(s):
		var v: String = str(palette[s])
		if v.begins_with("#"):
			return Color.html(v)
	return Color.WHITE
