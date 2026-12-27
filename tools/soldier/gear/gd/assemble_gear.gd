extends SceneTree
## ผลของ gear.py -> ไฟล์ของเกม (รัน headless ในโปรเจกต์เกม): GEAR_WORK=<โฟลเดอร์งาน> [GEAR_BODIES=base,m2,...]
##   assets/figures/soldier[_<ร่าง>]/outfit_field_armour_<ระดับ>.res = เมชเดียวต่อระดับ (1 พื้นผิว วัสดุ body_material.tres ของร่าง)
##     CUSTOM0 (ชนิดวัสดุ, เขตสี, ความเป็นเนื้อ, ส่วนร่างกาย) · CUSTOM1 พิกัดหน้า (hi/mid/lo) · UV ลาย (hi/mid) ·
##     meta: body_height (ม. ส่วนสูงของคน ไม่นับหมวกกับเสาอากาศ)
##   assets/figures/soldier/gear_detail.png = ลายผ้า (ช่องสว่าง) + รอยสึกของเกราะ (ช่องอัลฟา) ใช้ร่วมทุกร่าง
const OUTFIT := "field_armour"
const LEVELS: PackedStringArray = ["hi", "mid", "lo", "min"]
const DETAIL := "res://assets/figures/soldier/gear_detail.png"

var _work := OS.get_environment("GEAR_WORK")


func _initialize() -> void:
	var ids := OS.get_environment("GEAR_BODIES")
	var ok := true
	for id in (ids if ids != "" else "base,m2,m3,f1,f2").split(","):
		var dir := "res://assets/figures/soldier/" if id == "base" else "res://assets/figures/soldier_%s/" % id
		var mat := load(dir + "body_material.tres") as ShaderMaterial
		for lv in LEVELS:
			var p := "%s/gear_%s_%s.bin" % [_work, id, lv]
			if FileAccess.file_exists(p):
				ok = _mesh(p, dir + "outfit_%s_%s.res" % [OUTFIT, lv], mat) and ok
	var raw := FileAccess.get_file_as_bytes(_work + "/detail.bin")
	if raw.size() > 0:
		var n := int(sqrt(raw.size() / 2.0))
		ok = Image.create_from_data(n, n, false, Image.FORMAT_LA8, raw).save_png(DETAIL) == OK and ok
	quit(0 if ok else 1)


func _read(path: String) -> Dictionary:
	var b := FileAccess.get_file_as_bytes(path)
	var n := b.decode_u32(0)
	var h: Dictionary = JSON.parse_string(b.slice(4, 4 + n).get_string_from_utf8())
	var out := {"meta": h["meta"]}
	for a: Dictionary in h["arrays"]:
		var from := 4 + n + int(a["offset"])
		var s := b.slice(from, from + int(a["count"]) * 4)
		out[a["name"]] = s.to_float32_array() if a["type"] == "f32" else s.to_int32_array()
	return out


func _v3(a: PackedFloat32Array) -> PackedVector3Array:
	var v := PackedVector3Array()
	v.resize(a.size() / 3)
	for i in v.size():
		v[i] = Vector3(a[3 * i], a[3 * i + 1], a[3 * i + 2])
	return v


func _mesh(src: String, dst: String, mat: Material) -> bool:
	var d := _read(src)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = _v3(d["pos"])
	arr[Mesh.ARRAY_NORMAL] = _v3(d["nrm"])
	var c: PackedFloat32Array = d["col"]
	var col := PackedColorArray()
	col.resize(c.size() / 4)
	for i in col.size():
		col[i] = Color(c[4 * i], c[4 * i + 1], c[4 * i + 2])
	arr[Mesh.ARRAY_COLOR] = col
	arr[Mesh.ARRAY_CUSTOM0] = d["cus"]
	var flags := Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
	if d.has("face"):
		arr[Mesh.ARRAY_CUSTOM1] = d["face"]
		flags |= Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT
	if d.has("uv"):
		var u: PackedFloat32Array = d["uv"]
		var uv := PackedVector2Array()
		uv.resize(u.size() / 2)
		for i in uv.size():
			uv[i] = Vector2(u[2 * i], u[2 * i + 1])
		arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_BONES] = d["bones"]
	arr[Mesh.ARRAY_WEIGHTS] = d["weights"]
	arr[Mesh.ARRAY_INDEX] = d["idx"]
	var m := ArrayMesh.new()
	m.resource_name = "soldier_" + dst.get_file().get_basename()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {}, flags)
	m.surface_set_material(0, mat)
	m.set_meta("body_height", float(d["meta"]["height"]))
	var err := ResourceSaver.save(m, dst, ResourceSaver.FLAG_COMPRESS)
	print("%s: %d verts %d tris %d bytes" % [dst.trim_prefix("res://assets/figures/"), d["meta"]["verts"], d["meta"]["tris"],
		FileAccess.get_file_as_bytes(dst).size()])
	return err == OK
