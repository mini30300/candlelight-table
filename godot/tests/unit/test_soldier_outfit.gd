extends "res://tests/testing.gd"
## The soldier's outfits (ใหม่ 0.15, scenes/arena/soldier_figure.gd): setup opts "outfit" = "" (training shorts, the bare
## body, the default) or "uniform" (field uniform). A worn outfit is one mesh, outfit_<name>_<level>.res in the body's
## folder, that replaces body_<level>.res on the same skeleton, Skin and material (still one draw call): the face shader
## on hi/mid/lo, the plain shader on min. An unknown name, or a body without all four files, falls back to "" without an
## error; outfit_shown() says what is worn. Meshes are cached like the body's. Wound spots come from the outfit's lo mesh
## (on the cloth), so a wound on a uniformed soldier cuts the cloth and shows its inner layers; min still does nothing.
## Figures (app/figures.gd) keeps the dressing room's choice (outfit / select_outfit, and in the slots) and gives it to the
## player's figure only (make_builtin); a soldier made otherwise keeps training shorts.
## "field_armour" (ใหม่ 0.18, tools/soldier/gear): plates, helmet, gloves and camouflage on the same contract; hi/mid draw it
## with gear.gdshader and one small shared texture (still one draw), lo/min with the body's own materials; the wound
## variant cuts cloth and only dents plates; the figure's height stays the person's (helmet and aerial not counted).
## The uniform checks run on every
## body that has the files (all five since 0.16), so they stay valid as more bodies get them; "heavy" is a name no body has,
## and a body without the uniform files is simulated through has_outfit's cache (since 0.16 no body lacks them).

const SCRIPT := "res://scenes/arena/soldier_figure.gd"
const STORE := "user://test_soldier_outfit.cfg"
const LEVELS: PackedStringArray = ["hi", "mid", "lo", "min"]
const BODIES: PackedStringArray = ["", "m2", "m3", "f1", "f2"]
## bodies that ship with the field uniform: all five since ใหม่ 0.16 (f1 had none in 0.15)
const UNIFORMED: PackedStringArray = ["", "m2", "m3", "f1", "f2"]
## every outfit that is a mesh of its own (all five bodies ship with both)
const DRESSED: PackedStringArray = ["uniform", "field_armour"]
const ARMOUR := "field_armour"
const MARGIN := 0.97                 # an outfit stays 3 % under the body's triangle budget (tools/soldier outfits.py)
const DETAIL_MAX := 1024
const PLATE := 5                     # CUSTOM0.x classes: 5 plate, 6 liner, 8 metal are hard; 1 cloth, 3 webbing ...
const GAME_MAX_REGION := 12

var S: GDScript


func setup() -> void:
	S = load(SCRIPT)


func _tree() -> SceneTree:
	return Engine.get_main_loop() as SceneTree


func _fig(level: String, body: String, opts := {}) -> Node3D:
	var f: Node3D = S.new()
	_tree().root.add_child(f)
	f.call("set_manual", true)
	var o := {"role": &"player", "level": level, "seed": 3, "body": body}
	o.merge(opts, true)
	f.call("setup", o)
	return f


func _mesh(f: Node3D) -> Mesh:
	return (f.call("body") as MeshInstance3D).mesh


func _mat(f: Node3D) -> ShaderMaterial:
	return (f.call("body") as MeshInstance3D).material_override as ShaderMaterial


## bodies (ids) that have all four uniform files
func _with_uniform() -> PackedStringArray:
	var out := PackedStringArray()
	for b in BODIES:
		if S.call("has_outfit", "uniform", S.call("folder", b)):
			out.append(b)
	return out


func test_outfit_option() -> void:
	assert_eq(Array(S.get("OUTFITS")), ["", "uniform", ARMOUR], "three outfits: training shorts, field uniform, field armour")
	var have := _with_uniform()
	for b in UNIFORMED:
		assert_true(have.has(b), "%s ships with the field uniform (all four levels)" % b, str(have))
	assert_eq(have.size(), BODIES.size(), "every soldier body wears the field uniform (f1 since ใหม่ 0.16): %s" % str(have))
	for name in DRESSED:
		for b in have:
			_check_outfit_levels(name, b)


func _check_outfit_levels(name: String, b: String) -> void:
	var dir: String = S.call("folder", b)
	assert_true(bool(S.call("has_outfit", name, dir)), "%s: %s has all four levels" % [b if b != "" else "base", name])
	for lv in LEVELS:
		var bare := _fig(lv, b)
		var f := _fig(lv, b, {"outfit": name})
		var m: ArrayMesh = S.call("outfit_mesh", name, lv, dir)
		var tag := "%s %s %s" % [b if b != "" else "base", name, lv]
		assert_eq(str(bare.call("outfit_shown")), "", tag + ": the default is training shorts")
		assert_eq(_mesh(bare), S.call("body_mesh", lv, dir), tag + ": the default still draws body_%s.res" % lv)
		assert_eq(str(f.call("outfit_shown")), name, tag + ": the outfit is worn")
		assert_true(m != null and _mesh(f) == m and m != S.call("body_mesh", lv, dir), tag + ": the outfit mesh replaces the body")
		assert_true(m == S.call("outfit_mesh", name, lv, dir), tag + ": the outfit mesh is cached")
		assert_eq(m.get_surface_count(), 1, tag + ": one surface (one draw call)")
		assert_eq(m.get_blend_shape_count(), 0, tag + ": no blend shapes")
		var fmt := m.surface_get_format(0)
		assert_true((fmt & Mesh.ARRAY_FORMAT_CUSTOM0) != 0, tag + ": CUSTOM0 (class, region, flesh, part)")
		assert_eq((fmt & Mesh.ARRAY_FORMAT_CUSTOM1) != 0, lv != "min", tag + ": face data (CUSTOM1) on hi/mid/lo only")
		var mi: MeshInstance3D = f.call("body")
		assert_true(mi.skin == (bare.call("body") as MeshInstance3D).skin and mi.skin != null, tag + ": the same Skin as the body")
		var sp := _mat(f).shader.resource_path.get_file()
		if name == ARMOUR and (lv == "hi" or lv == "mid"):
			assert_eq(_mat(f), S.call("gear_material", dir), tag + ": the body's shared plate material")
			assert_eq(sp, "gear.gdshader", tag + ": the plate shader on hi/mid")
		else:
			assert_eq(_mat(f), _mat(bare), tag + ": the same shared material as the bare body")
			assert_eq(sp, "body.gdshader" if lv == "min" else "body_face.gdshader", tag + ": the shader of the level")
		var mf: Dictionary = f.call("metrics")
		var mb: Dictionary = bare.call("metrics")
		for k in mb:
			assert_within(float(mf[k]), float(mb[k]), 0.001, "%s: %s as the bare body (a helmet or an aerial adds nothing)" % [tag, k])
		var face: Object = f.call("face")
		assert_eq(bool(face.call("active")), lv != "min", tag + ": the face (blink, moods, mouth) works on hi/mid/lo, not min")
		f.free()
		bare.free()


## Field armour against the outfit contract of tools/soldier/README.md, on the imported meshes of every body and level
func test_field_armour_contract() -> void:
	var budget: Dictionary = S.get("BUDGET")
	var game: PackedStringArray = S.get("GAME_BONES")
	for b in BODIES:
		var dir: String = S.call("folder", b)
		var skin := load(dir + "skin.res") as Skin
		for lv in LEVELS:
			var tag := "%s armour %s" % [b if b != "" else "base", lv]
			var a := (S.call("outfit_mesh", ARMOUR, lv, dir) as ArrayMesh).surface_get_arrays(0)
			var u := (S.call("outfit_mesh", "uniform", lv, dir) as ArrayMesh).surface_get_arrays(0)
			var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var cus: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
			var tris := (a[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
			assert_true(tris <= int(int(budget[lv]) * MARGIN), "%s: %d triangles within the budget - 3 %% (%d)" % [tag, tris, int(int(budget[lv]) * MARGIN)])
			var low := INF
			var worst := 0
			var kinds := {}
			for i in pos.size():
				low = minf(low, pos[i].y)
				var k := int(round(cus[i * 4]))
				kinds[k] = int(kinds.get(k, 0)) + 1
				worst = maxi(worst, 0 if k >= 0 and k <= 8 and cus[i * 4 + 1] <= GAME_MAX_REGION and cus[i * 4 + 3] <= 5.0 else 1)
			assert_true(absf(low) <= 0.0015, "%s: soles at the floor (%.2f mm)" % [tag, low * 1000.0])
			assert_eq(worst, 0, tag + ": CUSTOM0 holds known classes, regions and body parts only")
			assert_true(kinds.has(PLATE) and kinds.has(1) and kinds.has(0), tag + ": plates, cloth and the bare face are all there", str(kinds))
			assert_eq(a[Mesh.ARRAY_TEX_UV] != null, lv == "hi" or lv == "mid", tag + ": UV for the camouflage texture on hi/mid only")
			for side in [1.0, -1.0]:
				var wa := _boot_width(a, side)
				var wu := _boot_width(u, side)
				assert_true(wu > 0.05 and wa > wu * 1.12, "%s: the laced shaft is around the %s boot (%.0f mm wide, the uniform's %.0f mm)"
					% [tag, "left" if side > 0.0 else "right", wa * 1000.0, wu * 1000.0])
			var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
			var wts: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
			var extra := {}
			for i in bones.size():
				if wts[i] > 0.0001 and lv == "min" and not game.has(String(skin.get_bind_name(bones[i]))):
					extra[String(skin.get_bind_name(bones[i]))] = true
			assert_true(extra.is_empty(), tag + ": min rides the 23 game bones only", str(extra.keys()))
			if lv != "min":
				assert_eq(_seam(a), _seam(u), tag + ": the mouth seam is whole (as many seam vertices as the uniform)")
			if lv == "hi" or lv == "mid":
				assert_true(_seam(a) > 0, tag + ": the mouth seam is there")


## how wide the boots region (4) is above the ankle on one leg: a small body once lost its boot shafts at min
func _boot_width(a: Array, side: float) -> float:
	var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var cus: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
	var lo := INF
	var hi := -INF
	for i in pos.size():
		if int(round(cus[i * 4 + 1])) == 4 and pos[i].x * side > 0.0 and pos[i].y > 0.13 and pos[i].y < 0.26:
			lo = minf(lo, pos[i].x)
			hi = maxf(hi, pos[i].x)
	return maxf(hi - lo, 0.0)


func _seam(a: Array) -> int:
	var f: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM1]
	var n := 0
	for i in range(0, f.size(), 4):
		n += 1 if absf(f[i] + f[i + 1] - 24.0) < 0.5 else 0
	return n


## gear.gdshader and its wound variant share one file with the skin's light and face; one small texture, no TIME, no
## discard while unwounded; lo and min never see it unless wounded (lo), and then without the texture
func test_field_armour_material() -> void:
	var dir := str(S.get("DIR"))
	var strip := RegEx.create_from_string("//[^\\n]*|/\\*[\\s\\S]*?\\*/")
	var inc := strip.sub(FileAccess.get_file_as_string(dir + "gear_body.gdshaderinc"), "", true)
	var face := strip.sub(FileAccess.get_file_as_string(dir + "body_face.gdshader"), "", true)
	for fn in ["vec3 skin_light(", "vec3 mat_gloss(", "vec3 skin_gloss("]:
		assert_eq(_block(inc, fn), _block(face, fn), "the plate shader lights like the skin: %s) is the same" % fn)
	assert_true(RegEx.create_from_string("\\bTIME\\b").search(inc) == null, "the plate shader uses no TIME")
	assert_true(inc.contains("#include \"face.gdshaderinc\""), "and keeps the face section")
	var plain := strip.sub(FileAccess.get_file_as_string(dir + "gear.gdshader"), "", true)
	assert_false(plain.contains("GEAR_WOUND"), "the shared plate shader has no wound code (no discard)")
	assert_true(strip.sub(FileAccess.get_file_as_string(dir + "gear_wound.gdshader"), "", true).contains("#define GEAR_WOUND"), "the wound variant has it")
	var before := inc.get_slice("#ifdef GEAR_WOUND", 0)
	assert_false(before.contains("discard"), "no discard outside the wound section")
	var t := load(str(S.get("GEAR_DETAIL"))) as Texture2D
	assert_true(t != null and t.get_width() <= DETAIL_MAX and t.get_height() <= DETAIL_MAX, "one small texture (at most %d px)" % DETAIL_MAX,
		str(t.get_size()) if t != null else "none")
	var mats := {}
	for b in BODIES:
		var g: ShaderMaterial = S.call("gear_material", S.call("folder", b))
		assert_true(g != null and g.get_shader_parameter("gear_detail") == t, "%s: its plate material uses that texture" % b)
		assert_true(bool(g.get_shader_parameter("face_on")), "%s: the face is on" % b)
		mats[g] = true
	assert_eq(mats.size(), BODIES.size(), "one plate material per body (its own eyelid colour)")
	# ไฟของฉากโชว์ (set_light): วัสดุของตัวเองบนเชดเดอร์ของระดับ
	for lv in LEVELS:
		var f := _fig(lv, "", {"outfit": ARMOUR})
		f.call("set_light", Vector3(0, 1, 0), Color(0.5, 0.5, 0.5), Color(0.2, 0.2, 0.2), true)
		var want: String = {"hi": "gear.gdshader", "mid": "gear.gdshader", "lo": "body_face.gdshader", "min": "body.gdshader"}[lv]
		assert_eq(_mat(f).shader.resource_path.get_file(), want, "%s: a lit figure keeps the level's shader" % lv)
		assert_true(_mat(f) != S.call("gear_material", dir), "%s: on its own material" % lv)
		f.call("setup", {"role": &"player", "level": lv, "seed": 3, "outfit": ""})
		assert_eq(_mat(f).shader.resource_path.get_file(), "body.gdshader" if lv == "min" else "body_face.gdshader", "%s: taking it off brings the skin shader back" % lv)
		assert_eq(_mat(f).get_shader_parameter("sun_dir"), Vector3(0, 1, 0), "%s: and keeps the light" % lv)
		f.free()


func _block(code: String, head: String) -> String:
	var i := code.find(head)
	var j := code.find("\n}", i)
	return code.substr(i, j - i) if i >= 0 and j > i else ""


func test_fallback() -> void:
	for b in BODIES:
		var dir: String = S.call("folder", b)
		var tag := b if b != "" else "base"
		assert_false(bool(S.call("has_outfit", "heavy", dir)), tag + ": no body has a \"heavy\" outfit")
		assert_true(bool(S.call("has_outfit", "", dir)), tag + ": training shorts always fit")
		var f := _fig("mid", b, {"outfit": "heavy"})
		assert_eq(str(f.call("outfit_shown")), "", tag + ": an unbuilt outfit falls back to training shorts")
		assert_eq(_mesh(f), S.call("body_mesh", "mid", dir), tag + ": and draws the body")
		f.free()
		if not bool(S.call("has_outfit", "uniform", dir)):
			var g := _fig("hi", b, {"outfit": "uniform"})
			assert_eq(str(g.call("outfit_shown")), "", tag + ": no uniform files: training shorts")
			assert_eq(_mesh(g), S.call("body_mesh", "hi", dir), tag + ": no uniform files: the body mesh")
			g.free()
	# 0.16: every body has the uniform files, so a body without them is simulated through has_outfit's cache (as
	# test_no_inner_layers does for the wound layers); a folder without the four files has no uniform
	assert_false(bool(S.call("has_outfit", "uniform", "res://assets/figures/no_such_body/")), "a folder without the files has no uniform")
	var ok: Dictionary = S.get("_outfit_ok")
	var saved := ok.duplicate()
	var fdir: String = S.call("folder", "f1")
	ok[fdir + "uniform"] = false
	var h := _fig("hi", "f1", {"outfit": "uniform"})
	assert_eq(str(h.call("outfit_shown")), "", "a body without the uniform files (simulated on f1): training shorts")
	assert_eq(_mesh(h), S.call("body_mesh", "hi", fdir), "a body without the uniform files (simulated on f1): the body mesh")
	h.free()
	ok.clear()
	ok.merge(saved)
	assert_eq(S.call("outfit_mesh", "heavy", "hi", S.call("folder", "m2")), null, "no file: no outfit mesh")
	assert_eq(S.call("outfit_mesh", "", "hi", S.call("folder", "m2")), null, "\"\" is the body, not an outfit mesh")


func test_getter_and_resetup() -> void:
	var b := _with_uniform()[0] if not _with_uniform().is_empty() else ""
	if b == "" and not bool(S.call("has_outfit", "uniform", S.call("folder", ""))):
		assert_true(false, "a body with the uniform to test on")
		return
	var dir: String = S.call("folder", b)
	var f := _fig("hi", b, {"outfit": "uniform"})
	assert_eq(str(f.get("outfit")), "uniform", "the asked outfit is kept on the figure")
	f.call("setup", {"role": &"player", "level": "hi", "seed": 3})
	assert_eq(str(f.call("outfit_shown")), "uniform", "setup again without \"outfit\" keeps it")
	f.call("setup", {"role": &"player", "level": "hi", "seed": 3, "outfit": ""})
	assert_eq(str(f.call("outfit_shown")), "", "setup with \"\" takes it off")
	assert_eq(_mesh(f), S.call("body_mesh", "hi", dir), "and the body mesh is back")
	f.call("apply_level", "min")
	assert_eq(_mesh(f), S.call("body_mesh", "min", dir), "levels follow the bare body")
	f.free()
	var g: Node3D = S.new()
	g.set("body_id", b)
	g.set("outfit", "uniform")
	_tree().root.add_child(g)
	g.call("setup", {"role": &"deck", "level": "lo", "seed": 0})
	assert_eq(str(g.call("outfit_shown")), "uniform", "the outfit set before setup (as Figures does) is worn")
	g.call("apply_level", "mid")
	assert_eq(_mesh(g), S.call("outfit_mesh", "uniform", "mid", dir), "a level change keeps the outfit")
	g.free()


func test_wounds_on_cloth() -> void:
	for b in _with_uniform():
		var dir: String = S.call("folder", b)
		var tag := b if b != "" else "base"
		var cloth: Dictionary = S.call("wound_spots", dir, "uniform")
		var bare: Dictionary = S.call("wound_spots", dir)
		assert_true(cloth.has(&"chest") and cloth.has(&"spine") and cloth.has(&"pelvis"), tag + ": wound spots on the uniform's trunk")
		assert_false(is_same(cloth, bare), tag + ": the uniform has its own spots (not the skin's)")
		var sc: Array = S.call("wound_spot", &"chest", Vector3(0, 0, 1), 0.03, dir, "uniform")
		var sb: Array = S.call("wound_spot", &"chest", Vector3(0, 0, 1), 0.03, dir)
		assert_true(sc.size() == 3 and sb.size() == 3, tag + ": a front chest spot on the cloth and on the skin")
		if sc.size() == 3 and sb.size() == 3:
			var skin: Skin = (load(dir + "skin.res") as Skin)
			var bi := -1
			for i in skin.get_bind_count():
				if skin.get_bind_name(i) == &"chest":
					bi = i
			var inv := skin.get_bind_pose(bi).affine_inverse()
			# จุดบนชุด: ส่วนใหญ่เป็นผ้า/สายรัด (ชนิด ≥ 1 ใน outfit_uniform_lo) · คอเสื้อเปิด = ผิว (ชนิด 0)
			var oa := (S.call("outfit_mesh", "uniform", "lo", dir) as ArrayMesh).surface_get_arrays(0)
			var ov: PackedVector3Array = oa[Mesh.ARRAY_VERTEX]
			var oc: PackedFloat32Array = oa[Mesh.ARRAY_CUSTOM0]
			var list: Array = cloth[&"chest"]
			var on_cloth := 0
			var tried := 0
			for k in range(0, list.size(), maxi(1, list.size() / 40)):
				tried += 1
				var pc := inv * (list[k][0] as Vector3)
				var cls := -1
				for i in ov.size():
					if ov[i].distance_squared_to(pc) < 1e-8:
						cls = int(round(oc[i * 4]))
						break
				if cls >= 1:
					on_cloth += 1
			assert_true(on_cloth * 2 >= tried, tag + ": most chest spots are on the uniform, not on skin (%d of %d)" % [on_cloth, tried])
		for lv in ["hi", "mid", "lo"]:
			var f := _fig(lv, b, {"outfit": "uniform"})
			var mat0 := _mat(f)
			f.call("play", &"hit")
			assert_eq(int(f.call("wound_count")), 1, "%s %s: a hit wounds the uniformed soldier" % [tag, lv])
			var m := _mat(f)
			assert_true(m != mat0 and m.shader == S.call("wound_shader", dir), "%s %s: its own material on the wound shader" % [tag, lv])
			assert_eq(int(m.get_shader_parameter("wound_mode")), 2 if lv != "lo" else 1, "%s %s: hi/mid cut the cloth, lo tints it" % [tag, lv])
			var shown := 0
			for mi: MeshInstance3D in f.call("inner_layers"):
				shown += 1 if mi.visible else 0
			assert_eq(shown, 2 if lv != "lo" else 0, "%s %s: the flesh and bone layers show under the cloth on hi/mid" % [tag, lv])
			f.free()
		var mn := _fig("min", b, {"outfit": "uniform"})
		var mm := _mat(mn)
		mn.call("play", &"hit")
		assert_eq(int(mn.call("wound_count")), 0, tag + " min: no wound on the uniform either")
		assert_true(_mat(mn) == mm and not mn.has_method("_process"), tag + " min: shared material, nothing per frame")
		mn.free()


## Wounds on the field armour: spots lie on plates and on cloth; hi/mid/lo wear the plate wound shader (cloth is cut and
## opens on the inner layers, plates only take a dent), lo paints per vertex without the texture, min does nothing
func test_wounds_on_armour() -> void:
	for b in BODIES:
		var dir: String = S.call("folder", b)
		var tag := (b if b != "" else "base") + " armour"
		var spots: Dictionary = S.call("wound_spots", dir, ARMOUR)
		for bone in [&"chest", &"spine", &"pelvis", &"shoulderL", &"hipL", &"kneeL"]:
			assert_true(spots.has(bone), "%s: wound spots on %s" % [tag, bone])
		for lv in ["hi", "mid", "lo"]:
			var f := _fig(lv, b, {"outfit": ARMOUR})
			var mat0 := _mat(f)
			f.call("play", &"hit")
			var m := _mat(f)
			assert_eq(int(f.call("wound_count")), 1, "%s %s: a hit marks the armoured soldier" % [tag, lv])
			assert_true(m != mat0 and m.shader.resource_path.get_file() == "gear_wound.gdshader", "%s %s: its own material on the plate wound shader" % [tag, lv])
			assert_eq(int(m.get_shader_parameter("wound_mode")), 2 if lv != "lo" else 1, "%s %s: hi/mid cut the cloth, lo tints" % [tag, lv])
			assert_eq(bool(m.get_shader_parameter("detail_on")), lv != "lo", "%s %s: the texture on hi/mid only" % [tag, lv])
			f.call("clear_wounds")
			assert_eq(_mat(f), mat0, "%s %s: without wounds the shared material is back" % [tag, lv])
			f.free()
		var mn := _fig("min", b, {"outfit": ARMOUR})
		var mm := _mat(mn)
		mn.call("play", &"hit")
		assert_eq(int(mn.call("wound_count")), 0, tag + " min: no wound")
		assert_true(_mat(mn) == mm and not mn.has_method("_process"), tag + " min: shared material, nothing per frame")
		mn.free()


func test_figures_choice() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(STORE))
	Figures.store_path = STORE
	assert_eq(Figures.outfit(), "", "nothing saved: training shorts")
	Figures.select_outfit("uniform")
	assert_eq(Figures.outfit(), "uniform", "the field uniform is saved")
	Figures.select_outfit(ARMOUR)
	assert_eq(Figures.outfit(), ARMOUR, "the field armour is saved")
	var q: Node3D = Figures.make_builtin("soldier_f2")
	assert_true(q != null and str(q.get("outfit")) == ARMOUR, "and dresses the player's figure")
	if q != null:
		q.free()
	Figures.select_outfit("heavy")
	assert_eq(Figures.outfit(), "", "an unknown outfit is saved as training shorts")
	Figures.select_outfit("uniform")
	var p: Node3D = Figures.make_builtin("soldier_m2")
	assert_true(p != null and str(p.get("outfit")) == "uniform", "the player's figure (make_builtin) gets the saved outfit")
	if p != null:
		p.free()
	var other: Node3D = S.new()
	assert_eq(str(other.get("outfit")), "", "a soldier made otherwise (other soldiers, bots) keeps training shorts")
	other.free()
	Figures.save_slot(0, "soldier_m2", "original", "uniform")
	Figures.save_slot(1, "soldier_m3", "original")
	Figures.save_slot(2, "soldier_f1", "original", ARMOUR)
	var sl: Array = Figures.slots()
	assert_eq(sl[0], {"figure": "soldier_m2", "scheme": "original", "outfit": "uniform"}, "a slot keeps the outfit")
	assert_eq(sl[1], {"figure": "soldier_m3", "scheme": "original"}, "training shorts leave the slot as before")
	assert_eq(sl[2], {"figure": "soldier_f1", "scheme": "original", "outfit": ARMOUR}, "a slot keeps the field armour")
	assert_eq(Figures.selected().keys(), ["figure", "scheme"], "the selection keeps its two keys")
	Figures.store_path = ""
	DirAccess.remove_absolute(ProjectSettings.globalize_path(STORE))
