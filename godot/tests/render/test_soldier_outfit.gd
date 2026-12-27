extends SceneTree
## The soldier's field uniform (ใหม่ 0.15) in the real game, under xvfb (scenes/arena/soldier_figure.gd, opts "outfit").
## Checks, on the m2 body (it ships with the uniform; the base body and f2 follow when their builds are imported):
##  - each level, bare (training shorts) next to the uniform, same pose and camera: one draw call each; the trunk and
##    the knee are cloth (most pixels there change from the bare body) while the face and both hands stay skin (almost
##    no pixel there changes, and they are not background);
##  - a chest wound on the uniform (a cloth spot, as large as the spot allows up to 5.5 cm: the chest bone's spots are
##    small, 3.9 cm on m2) on hi and mid: one draw call before, three while wounded
##    (uniform, flesh, bone), red flesh in the wound and in the middle of the hole, no background through it, bone
##    through the flesh, and a close-up on hi with bone through flesh;
##  - the dressing room with m2 and the Outfit row on ชุดสนาม: the preview wears the uniform; ใช้ตัวนี้ saves it;
##  - the arena: the player (m2 chosen in the dressing room, uniform saved) wears the uniform.
## and for the field armour (ใหม่ 0.18, tools/soldier/gear), on m2 and the whole squad:
##  - each level, bare | uniform | armour: one draw call each; trunk, knee, hands (gloves) and the top of the head change
##    from the bare body, the face stays the body's own;
##  - a shoulder wound lands on a plate: the draw count is the same three, but no flesh and no hole shows, only a dark dent;
##    a thigh wound opens the cloth on red flesh as on the uniform;
##  - five bodies front and back; seven poses of the clips on every body, hi and lo (no background seen through the body
##    where the same mesh drawn from both sides covers it, 2 px inside its outline), every body and level drawn from both
##    sides with the backs of the faces in white (a back seen from outside = a hole, or a piece turned inside out), the dressing room with เกราะสนาม, the
##    arena, the deck, a mission and the campaign's "normal" hero card in it.
## PNGs (TEST_OUT, default tests/out): soldier_outfit_lods.png (per level: bare | uniform), soldier_outfit_wound.png
## (hi and mid: before | after, and the hi close-up), soldier_outfit_dressing.png, soldier_outfit_arena.png,
## soldier_armour_lods.png (per level: bare | uniform | armour), soldier_armour_wound.png (hi, mid: plate | cloth),
## soldier_armour_squad.png, soldier_armour_poses.png, soldier_armour_dressing.png, soldier_armour_arena.png,
## soldier_armour_deck.png, soldier_armour_mission.png, soldier_armour_hero.png. Run:
##   timeout 900 xvfb-run -a -s "-screen 0 1280x720x24" <godot> --path godot --rendering-driver opengl3 \
##       --resolution 1280x720 --audio-driver Dummy -s tests/render/test_soldier_outfit.gd

const SCENE := "res://scenes/main.tscn"
const ARENA_SCREEN := "res://ui/screens/arena_screen.tscn"
const MISSION := "res://ui/screens/mission_screen.tscn"
const Specs := preload("res://tests/fixtures/campaign_missions/specs.gd")
const DRESSING := "res://ui/screens/dressing_screen.tscn"
const SCRIPT := "res://scenes/arena/soldier_figure.gd"
const DEFAULT_OUT_DIR := "res://tests/out"
const SETTINGS_FILE := "user://test_soldier_outfit_render.cfg"
const FAKE_NET := "res://tests/unit/fixtures/fake_net.gd"
const NONE_LIST := "res://tests/unit/fixtures/no_such_pack/figures.json"
const NONE_PACK := "res://tests/unit/fixtures/no_such_pack/pack.json"
const BODY := "m2"
const LEVELS: PackedStringArray = ["hi", "mid", "lo", "min"]
const CELL := Vector2i(360, 520)
const BG := Color(0.22, 0.24, 0.27)
const WOUND_R := 0.055
const MIN_FLESH := 300
const MIN_BONE := 15
const CORE_R := 0.7
const MIN_FLESH_CORE := 250
## a pixel "changes" when a channel moves more than CHANGE between bare and uniform, or its warmth (red - green)
## moves more than WARM (dark olive cloth on dark skin differs in hue more than in brightness)
const CHANGE := 0.1
const WARM := 0.04
## least room of the chest spot (the chest bone's spots on the uniform reach 3.9 cm on m2 and 4.0 cm on m3)
const SPOT_ROOM := 0.035
const ARMOUR := "field_armour"
const KEY := Color(0.0, 0.9, 0.2)    # background of the gap check: a colour nothing on the soldier has
const HOLE_PX := 12                  # background pixels allowed inside a posed body (of 187 200; sub-pixel cracks)
const BACK_PX := 40                  # white pixels allowed of 360 x 360 (6.4 mm each) in any view: sleeve ends, cracks; the uniform has 0-20
## joint angles of a limp body (degrees from arms-at-the-sides: x bend, y twist, z spread), as the physics fall leaves it
const LIMP := [
	["arms out", {"spine": Vector3(-10, 5, 8), "neck": Vector3(-25, 30, 10), "shoulderL": Vector3(-20, 0, 100), "shoulderR": Vector3(-20, 0, -100),
		"elbowL": Vector3(-30, 0, 0), "elbowR": Vector3(-60, 0, 0), "hipL": Vector3(-10, 10, 20), "hipR": Vector3(-15, -10, -20), "kneeL": Vector3(20, 0, 0), "kneeR": Vector3(35, 0, 0)}],
	["curled", {"spine": Vector3(35, 10, 10), "chest": Vector3(15, 20, 5), "neck": Vector3(25, -35, 10), "shoulderL": Vector3(-70, 20, -10), "shoulderR": Vector3(-95, -30, 20),
		"elbowL": Vector3(-90, 0, 0), "elbowR": Vector3(-70, 0, 0), "hipL": Vector3(-80, 0, 5), "hipR": Vector3(-60, 0, -5), "kneeL": Vector3(100, 0, 0), "kneeR": Vector3(85, 0, 0)}],
	["one arm up", {"spine": Vector3(5, -10, -15), "chest": Vector3(-10, -25, -10), "neck": Vector3(10, 45, -20), "shoulderL": Vector3(-150, 20, 20), "shoulderR": Vector3(35, 20, -15),
		"elbowL": Vector3(-40, 0, 0), "elbowR": Vector3(-20, 0, 0), "hipL": Vector3(15, 0, 10), "hipR": Vector3(-70, 0, 0), "kneeL": Vector3(10, 0, 0), "kneeR": Vector3(110, 0, 0)}],
]
const SQUAD: PackedStringArray = ["", "m2", "m3", "f1", "f2"]
## clip, time (s), yaw of the camera (degrees), height looked at
const POSES := [["idle", 0.0, 25.0, 0.95], ["run", 0.2, 60.0, 0.9], ["aim", 0.0, 30.0, 0.95], ["reload", 0.8, 20.0, 0.95],
	["punch_0", 0.2, -40.0, 0.95], ["die_knees", 0.9, 50.0, 0.7], ["die_back", 1.2, 70.0, 0.35]]

var _out_dir := DEFAULT_OUT_DIR
var _main: Node
var _started := false
var _done := false
var _passed := 0
var _failed := 0
var _fake: Node
var _real_net: Node
var S: GDScript


func _initialize() -> void:
	var env := OS.get_environment("TEST_OUT")
	if env != "" and env.is_absolute_path():
		_out_dir = env
	DirAccess.remove_absolute(ProjectSettings.globalize_path(SETTINGS_FILE))
	var app := _app()
	app.set("settings_file", SETTINGS_FILE)
	app.call("set_lang", "th")
	app.call("set_gfx", "hi")
	app.call("set_touch", "off")
	Figures.store_path = SETTINGS_FILE
	Figures.pack_list = NONE_LIST
	Figures.pack_manifest = NONE_PACK
	S = load(SCRIPT)
	_real_net = root.get_node_or_null(^"Net")
	if _real_net != null:
		_real_net.name = "NetReal"
	_fake = (load(FAKE_NET) as GDScript).new()
	_fake.name = "Net"
	root.add_child(_fake)
	_main = (load(SCENE) as PackedScene).instantiate()
	_main.set("first_run_guess", false)
	root.add_child(_main)


func _process(_delta: float) -> bool:
	if not _started:
		_started = true
		_run()
	return _done


func _run() -> void:
	await _frames(4)
	var ok := bool(S.call("has_outfit", "uniform", S.call("folder", BODY)))
	_check(ok, "%s has the field uniform at every level" % BODY)
	if ok:
		await _lods()
		await _chest_wound()
		await _dressing("uniform", 1, "soldier_outfit_dressing.png")
		await _arena("uniform", "soldier_outfit_arena.png")
	var okb := true
	for b in SQUAD:
		okb = okb and bool(S.call("has_outfit", ARMOUR, S.call("folder", b)))
	_check(okb, "all five bodies have the field armour at every level")
	if okb:
		await _armour_lods()
		await _armour_wounds()
		await _armour_squad()
		await _armour_poses()
		await _armour_outside()
		await _dressing(ARMOUR, 2, "soldier_armour_dressing.png")
		await _arena(ARMOUR, "soldier_armour_arena.png")
		await _places()
	_finish()


# ---- each level: bare | uniform ----

func _lods() -> void:
	var sheet := Image.create(CELL.x * 2, CELL.y * LEVELS.size(), false, Image.FORMAT_RGBA8)
	for i in LEVELS.size():
		var lv := LEVELS[i]
		var imgs: Array[Image] = []
		var draws: Array[int] = []
		var at := {}
		var px := {}
		for k in 2:
			var vp := _viewport()
			var fig: Node3D = S.new()
			vp.add_child(fig)
			fig.call("setup", {"role": &"player", "level": lv, "seed": 0, "manual": true, "body": BODY, "outfit": "uniform" if k == 1 else ""})
			fig.call("step", 0.0)
			var cam := Camera3D.new()
			cam.fov = 30.0
			vp.add_child(cam)
			cam.current = true
			var from := Vector3(0.0, 0.95, 4.2)
			cam.transform = Transform3D(Basis.looking_at(Vector3(0.0, 0.92, 0.0) - from, Vector3.UP), from)
			var sk: Skeleton3D = fig.call("skeleton")
			if k == 0:
				var head := _bone(sk, "head")
				var pts := {"face": [head + Vector3(0.0, 0.06, 0.09), 0.035], "hand_l": [_bone(sk, "handL"), 0.022],
					"hand_r": [_bone(sk, "handR"), 0.022], "trunk": [_bone(sk, "spine"), 0.07], "knee": [_bone(sk, "kneeL"), 0.035]}
				for key in pts:
					var p: Vector3 = pts[key][0]
					at[key] = cam.unproject_position(p)
					px[key] = float(pts[key][1]) / (cam.global_position.distance_to(p) * tan(deg_to_rad(cam.fov * 0.5))) * CELL.y * 0.5
			var m := await _measure_vp(vp)
			draws.append(int(m[0]))
			imgs.append(await _grab(vp))
			if k == 1:
				_check(str(fig.call("outfit_shown")) == "uniform", "%s: the uniform is worn" % lv)
			sheet.blit_rect(imgs[k], Rect2i(Vector2i.ZERO, CELL), Vector2i(k * CELL.x, i * CELL.y))
			vp.queue_free()
			await _frames(1)
		_check(draws[0] == 1 and draws[1] == 1, "%s: one draw call bare and in uniform" % lv, str(draws))
		var line := "outfit %-4s" % lv
		for key in ["trunk", "knee", "face", "hand_l", "hand_r"]:
			var d := _diff(imgs[0], imgs[1], at[key], px[key])
			line += "  %s %.0f%% (body %.0f%%)" % [key, d[0] * 100.0, d[1] * 100.0]
			if key == "trunk" or key == "knee":
				_check(d[0] >= 0.6, "%s: the %s is cloth in the uniform (%.0f%% of its pixels change)" % [lv, key, d[0] * 100.0])
			else:
				_check(d[0] <= (0.12 if key == "face" else 0.25) and d[1] >= 0.7,
					"%s: the %s stays skin (%.0f%% change, %.0f%% on the body)" % [lv, key, d[0] * 100.0, d[1] * 100.0])
		print(line)
	_save_img(sheet, "soldier_outfit_lods.png")


# ---- a chest wound on the uniform ----

func _chest_wound() -> void:
	var dir: String = S.call("folder", BODY)
	var spot := _cloth_spot(dir, Vector3(0.3, 0.1, 1.0), SPOT_ROOM)
	_check(spot.size() == 3, "a cloth spot on the front of the chest with room for %.1f cm" % (SPOT_ROOM * 100.0), str(spot))
	if spot.size() != 3:
		return
	var r := minf(WOUND_R, float(spot[2]))
	var offset: Vector3 = (spot[0] as Vector3) - (spot[1] as Vector3) * r * 0.3
	var sheet := Image.create(CELL.x * 3, CELL.y * 2, false, Image.FORMAT_RGBA8)
	for i in 2:
		var lv: String = ["hi", "mid"][i]
		var vp := _viewport()
		var fig: Node3D = S.new()
		vp.add_child(fig)
		fig.call("setup", {"role": &"player", "level": lv, "seed": 0, "manual": true, "body": BODY, "outfit": "uniform"})
		fig.call("step", 0.0)
		var sk: Skeleton3D = fig.call("skeleton")
		var centre := sk.global_transform * (sk.get_bone_global_pose(sk.find_bone("chest")) * offset)
		var cam := Camera3D.new()
		cam.fov = 30.0
		vp.add_child(cam)
		cam.current = true
		var from := centre + Vector3(0.25, 0.15, 1.6)
		cam.transform = Transform3D(Basis.looking_at(centre - from, Vector3.UP), from)
		var at := cam.unproject_position(centre)
		var rad := r / (cam.global_position.distance_to(centre) * tan(deg_to_rad(cam.fov * 0.5))) * CELL.y * 0.5
		var m0 := await _measure_vp(vp)
		var img0 := await _grab(vp)
		var c0 := _classify(img0, at, rad * 1.25)
		var added := bool(fig.call("add_wound", &"chest", offset, r))
		var m1 := await _measure_vp(vp)
		var img1 := await _grab(vp)
		var c1 := _classify(img1, at, rad * 1.25)
		var k1 := _classify(img1, at, rad * CORE_R)
		print("outfit wound %-4s draws %d -> %d  flesh %d -> %d  bone %d -> %d  core: flesh %d background %d  (r %.1f cm, %.0f px)"
			% [lv, m0[0], m1[0], c0[0], c1[0], c0[1], c1[1], k1[0], k1[2], r * 100.0, rad])
		sheet.blit_rect(img0, Rect2i(Vector2i.ZERO, CELL), Vector2i(0, i * CELL.y))
		sheet.blit_rect(img1, Rect2i(Vector2i.ZERO, CELL), Vector2i(CELL.x, i * CELL.y))
		_check(added and int(fig.call("wound_count")) == 1, "%s: the wound is placed on the uniform" % lv)
		_check(c0[0] == 0 and c0[1] == 0, "%s: no flesh or bone pixels on the uniform's chest before the wound" % lv, str(c0))
		_check(m0[0] == 1 and m1[0] == 3, "%s: one draw call, three while wounded (uniform, flesh, bone)" % lv, "%s -> %s" % [m0, m1])
		_check(c1[0] >= MIN_FLESH and k1[0] >= MIN_FLESH_CORE, "%s: the cloth opens on red flesh (%d px, %d px in the middle of the hole)"
			% [lv, c1[0], k1[0]])
		_check(k1[2] == 0, "%s: no background shows through the hole in the cloth (%d px)" % [lv, k1[2]])
		_check(c1[1] >= MIN_BONE, "%s: bone shows through the flesh (%d px)" % [lv, c1[1]])
		if lv == "hi":
			var p: Vector3 = fig.call("wound_point", 0)
			var close := p + Vector3(0.12, 0.06, 0.5)
			cam.transform = Transform3D(Basis.looking_at(p - close, Vector3.UP), close)
			var img := await _grab(vp)
			var cc := _classify(img, cam.unproject_position(p), CELL.x * 0.45)
			_check(cc[1] >= MIN_BONE * 8 and cc[0] >= MIN_FLESH * 8, "hi close-up: bone (%d px) through flesh (%d px)" % [cc[1], cc[0]])
			sheet.blit_rect(img, Rect2i(Vector2i.ZERO, CELL), Vector2i(CELL.x * 2, 0))
		vp.queue_free()
		await _frames(1)
	_save_img(sheet, "soldier_outfit_wound.png")


# ---- the dressing room and the arena (the player's look) ----

func _dressing(name: String, at: int, png: String) -> void:
	Figures.select("soldier_" + BODY, "original")
	Figures.select_outfit("")
	_app().call("set_gfx", "hi")
	var ds: Node = _app().call("push", load(DRESSING))
	await create_timer(1.0).timeout        # จอเปลี่ยนแบบจางบน hi: รอให้จางเสร็จก่อนถ่ายภาพ
	await _frames(4)
	var bs: Array = ds.call("outfit_buttons")
	_check(bs.size() == 3 and (bs[at] as Button).is_visible_in_tree() and (bs[0] as Button).button_pressed,
		"the dressing room shows the Outfit row with training shorts chosen")
	if bs.size() != 3:
		_app().call("pop")
		return
	(bs[at] as Button).pressed.emit()
	await _frames(8)
	var pf: Node3D = ds.call("preview_figure")
	_check(pf != null and str(pf.call("outfit_shown")) == name and str(ds.get("outfit_id")) == name,
		"%s dresses the preview (%s)" % [(bs[at] as Button).text, name])
	ds.set("spinning", false)
	await create_timer(0.5).timeout
	await _frames(4)
	_check(_app().call("current") == ds, "the dressing screen is on top for its picture")
	await _save(png)
	ds.call("use_selection")
	await _frames(6)
	_check(Figures.outfit() == name, "ใช้ตัวนี้ saves %s" % name, Figures.outfit())


func _arena(name: String, png: String) -> void:
	var arena: Node = _app().call("push", load(ARENA_SCREEN))
	await create_timer(1.0).timeout
	await _frames(20)
	var world: Node3D = arena.get("world")
	var player: Node3D = world.get("player")
	var fig: Node3D = player.call("figure")
	_check(fig != null and fig.get_script() == S and str(fig.get("body_id")) == BODY and str(fig.call("outfit_shown")) == name,
		"the arena player is %s in %s" % [BODY, name], str(fig))
	world.call("place_player", ArenaLayout.RESPAWN + Vector3(0, 0, -3), PI + 0.6, 0.6)
	player.call("set_mode", &"walk")
	var rig: Node3D = player.call("camera_rig")
	rig.call("set_view", 0.6, -0.12, 2.6)
	await _physics(6)
	player.rotation.y = float(player.get("face")) + 2.6
	await create_timer(0.5).timeout
	await _frames(4)
	_check(_app().call("current") == arena, "the arena is on top for its picture")
	await _save(png)
	_app().call("pop")
	await _frames(4)


# ---- the field armour (ใหม่ 0.18) ----

func _dressed(body: String, name: String, lv: String) -> Array:
	var vp := _viewport()
	var fig: Node3D = S.new()
	vp.add_child(fig)
	fig.call("setup", {"role": &"player", "level": lv, "seed": 0, "manual": true, "body": body, "outfit": name})
	fig.call("step", 0.0)
	var cam := Camera3D.new()
	cam.fov = 30.0
	vp.add_child(cam)
	cam.current = true
	_look(cam, Vector3(0.0, 0.95, 4.2), Vector3(0.0, 0.92, 0.0))
	return [vp, fig, cam]


func _look(cam: Camera3D, from: Vector3, at: Vector3) -> void:
	cam.transform = Transform3D(Basis.looking_at(at - from, Vector3.UP), from)


func _armour_lods() -> void:
	var sheet := Image.create(CELL.x * 3, CELL.y * LEVELS.size(), false, Image.FORMAT_RGBA8)
	for i in LEVELS.size():
		var lv := LEVELS[i]
		var imgs: Array[Image] = []
		var draws: Array[int] = []
		var at := {}
		var px := {}
		for k in 3:
			var d := _dressed(BODY, ["", "uniform", ARMOUR][k], lv)
			var fig: Node3D = d[1]
			var cam: Camera3D = d[2]
			var sk: Skeleton3D = fig.call("skeleton")
			if k == 0:
				var head := _bone(sk, "head")
				# ใบหน้าใต้กระบังหมวก (จมูกถึงคาง) · บนหัว = หมวก · มือ = ถุงมือ
				var pts := {"face": [head + Vector3(0.0, -0.045, 0.09), 0.026], "crown": [head + Vector3(0.0, 0.09, 0.09), 0.03],
					"hand_l": [_bone(sk, "handL"), 0.022], "trunk": [_bone(sk, "spine"), 0.07], "knee": [_bone(sk, "kneeL"), 0.035]}
				for key in pts:
					var p: Vector3 = pts[key][0]
					at[key] = cam.unproject_position(p)
					px[key] = float(pts[key][1]) / (cam.global_position.distance_to(p) * tan(deg_to_rad(cam.fov * 0.5))) * CELL.y * 0.5
			var m := await _measure_vp(d[0])
			draws.append(int(m[0]))
			imgs.append(await _grab(d[0]))
			if k == 2:
				_check(str(fig.call("outfit_shown")) == ARMOUR, "armour %s: worn" % lv)
				_check(int(m[1]) <= int(int((S.get("BUDGET") as Dictionary)[lv]) * 0.97), "armour %s: %d triangles drawn" % [lv, m[1]])
			sheet.blit_rect(imgs[k], Rect2i(Vector2i.ZERO, CELL), Vector2i(k * CELL.x, i * CELL.y))
			(d[0] as SubViewport).queue_free()
			await _frames(1)
		_check(draws == [1, 1, 1], "armour %s: one draw call, as bare and in the uniform" % lv, str(draws))
		var line := "armour %-4s" % lv
		for key in ["trunk", "knee", "crown", "hand_l", "face"]:
			var c := _diff(imgs[0], imgs[2], at[key], px[key])
			line += "  %s %.0f%%" % [key, c[0] * 100.0]
			if key == "face":
				_check(c[0] <= 0.35 and c[1] >= 0.9, "armour %s: the face stays the body's own (%.0f%% change)" % [lv, c[0] * 100.0])
			else:
				_check(c[0] >= 0.5, "armour %s: the %s is armoured or gloved (%.0f%% of its pixels change)" % [lv, key, c[0] * 100.0])
		print(line)
	_save_img(sheet, "soldier_armour_lods.png")


## แผลบนเกราะไหล่ = รอยบุบ (ไม่เห็นเนื้อ ไม่เห็นพื้นหลัง) · แผลบนผ้าต้นขา = ผ้าขาดเห็นเนื้อแดง
func _armour_wounds() -> void:
	var dir: String = S.call("folder", BODY)
	var sheet := Image.create(CELL.x * 2, CELL.y * 2, false, Image.FORMAT_RGBA8)
	for i in 2:
		var lv: String = ["hi", "mid"][i]
		for k in 2:
			var bone: StringName = [&"shoulderL", &"hipL"][k]
			var spot := _spot_of(dir, bone, [5, 5] if k == 0 else [1, 1], Vector3(1.0, 0.2, 0.6) if k == 0 else Vector3(0.0, 0.0, 1.0))
			_check(spot.size() == 3, "armour %s: a %s spot on the %s" % [lv, "plate" if k == 0 else "cloth", bone])
			if spot.size() != 3:
				continue
			var r := minf(0.045, float(spot[2]))
			var offset: Vector3 = (spot[0] as Vector3) - (spot[1] as Vector3) * r * 0.3
			var d := _dressed(BODY, ARMOUR, lv)
			var fig: Node3D = d[1]
			var cam: Camera3D = d[2]
			var sk: Skeleton3D = fig.call("skeleton")
			var centre := sk.global_transform * (sk.get_bone_global_pose(sk.find_bone(bone)) * offset)
			_look(cam, centre + (Vector3(0.9, 0.2, 1.1) if k == 0 else Vector3(0.2, 0.12, 1.4)), centre)
			var at := cam.unproject_position(centre)
			var rad := r / (cam.global_position.distance_to(centre) * tan(deg_to_rad(cam.fov * 0.5))) * CELL.y * 0.5
			var img0 := await _grab(d[0])
			var added := bool(fig.call("add_wound", bone, offset, r))
			var m1 := await _measure_vp(d[0])
			var img1 := await _grab(d[0])
			var c0 := _classify(img0, at, rad * 1.2)
			var c1 := _classify(img1, at, rad * 1.2)
			var core := _classify(img1, at, rad * CORE_R)
			var dark := [_luma(img0, at, rad * 0.45), _luma(img1, at, rad * 0.45)]
			print("armour wound %-4s %-6s draws %d  flesh %d -> %d  background in the middle %d  brightness %.3f -> %.3f" % [lv, bone, m1[0], c0[0], c1[0], core[2], dark[0], dark[1]])
			_check(added and int(m1[0]) == 3, "armour %s: the wound on the %s is placed, three draws" % [lv, bone], str(m1))
			_check(core[2] == 0, "armour %s: no background through the wound on the %s" % [lv, bone])
			if k == 0:
				_check(c1[0] - c0[0] < 30, "armour %s: a wound on the plate shows no flesh (%d -> %d px)" % [lv, c0[0], c1[0]])
				_check(dark[1] < dark[0] * 0.8, "armour %s: …but a dark dent (brightness %.3f -> %.3f)" % [lv, dark[0], dark[1]])
			else:
				_check(c1[0] - c0[0] >= MIN_FLESH, "armour %s: a wound on the trousers opens the cloth on flesh (%d -> %d px)" % [lv, c0[0], c1[0]])
			sheet.blit_rect(img1, Rect2i(Vector2i.ZERO, CELL), Vector2i(k * CELL.x, i * CELL.y))
			(d[0] as SubViewport).queue_free()
			await _frames(1)
	_save_img(sheet, "soldier_armour_wound.png")


func _armour_squad() -> void:
	var sheet := Image.create(CELL.x * SQUAD.size(), CELL.y * 2, false, Image.FORMAT_RGBA8)
	for i in SQUAD.size():
		var d := _dressed(SQUAD[i], ARMOUR, "hi")
		var cam: Camera3D = d[2]
		for k in 2:
			_look(cam, Vector3(0.9, 1.05, 4.1) if k == 0 else Vector3(-0.9, 1.05, -4.1), Vector3(0.0, 0.95, 0.0))
			sheet.blit_rect(await _grab(d[0]), Rect2i(Vector2i.ZERO, CELL), Vector2i(i * CELL.x, k * CELL.y))
		(d[0] as SubViewport).queue_free()
		await _frames(1)
	_save_img(sheet, "soldier_armour_squad.png")


## ท่าของคลิปทุกร่าง: พื้นหลังต้องไม่โผล่กลางตัว (สามเหลี่ยมใต้เกราะถูกตัดทิ้ง) เทียบกับภาพเดียวกันที่วาดด้านหลังผิวด้วย
func _armour_poses() -> void:
	var sheet := Image.create(CELL.x * POSES.size(), CELL.y * 2, false, Image.FORMAT_RGBA8)
	var solid := StandardMaterial3D.new()
	solid.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	solid.cull_mode = BaseMaterial3D.CULL_DISABLED
	solid.albedo_color = Color(1, 0, 1)
	for bi in SQUAD.size():
		var worst := 0
		var where := ""
		for i in POSES.size():
			var q: Array = POSES[i]
			for lv in ["hi", "lo"]:
				var d := _dressed(SQUAD[bi], ARMOUR, lv)
				# พื้นหลังสีที่ไม่มีในชุด (เหล็กในเงาสีใกล้ BG)
				var env := ((d[0] as SubViewport).get_child(0) as WorldEnvironment).environment
				env.background_color = KEY
				var fig: Node3D = d[1]
				var ap: AnimationPlayer = fig.call("animation_player")
				ap.play("humanoid/" + str(q[0]), 0.0)
				ap.seek(float(q[1]), true)
				var an := deg_to_rad(float(q[2]))
				var mid := _bone(fig.call("skeleton"), "spine")
				mid.y = float(q[3])
				_look(d[2], mid + Vector3(sin(an) * 4.4, 0.25, cos(an) * 4.4), mid)
				var img := await _grab(d[0])
				var mi: MeshInstance3D = fig.call("body")
				var keep := mi.material_override
				mi.material_override = solid
				var full := await _grab(d[0])
				mi.material_override = keep
				var holes := 0
				for y in range(2, CELL.y - 2):
					for x in range(2, CELL.x - 2):
						if _is_key(img.get_pixel(x, y)) and not _is_key(full.get_pixel(x, y)) and _inside(full, x, y):
							holes += 1
				if holes > worst:
					worst = holes
					where = "%s %s" % [q[0], lv]
				if bi == 1 or bi == 3:
					if lv == "hi":
						env.background_color = BG
						img = await _grab(d[0])
						sheet.blit_rect(img, Rect2i(Vector2i.ZERO, CELL), Vector2i(i * CELL.x, 0 if bi == 1 else CELL.y))
				(d[0] as SubViewport).queue_free()
				await _frames(1)
		_check(worst <= HOLE_PX, "armour %s: no gap in the body in %d poses (at most %d px of background inside it, %s)" % [
			SQUAD[bi] if SQUAD[bi] != "" else "base", POSES.size() * 2, worst, where])
	_save_img(sheet, "soldier_armour_poses.png")


## ด้านหลังของผิวที่คนนอกมองเห็น (ทุกร่างทุกระดับ 5 ท่า + ท่าอ่อนปวกเปียก 3 ท่าบน hi/mid, 6 ทิศ): เกมวาดหน้าเดียว เห็นด้านหลัง = รูหรือชิ้นที่กลับด้านใน-นอก
## (กล่องในไฟล์ที่มุมลบไขว้กันเคยกลับทั้งใบใน lo/min โดยเทสพื้นหลังข้างบนไม่เห็น)
func _armour_outside() -> void:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\nrender_mode unshaded, cull_disabled;\nvoid fragment() { ALBEDO = FRONT_FACING ? vec3(0.0) : vec3(1.0); }"
	var mat := ShaderMaterial.new()
	mat.shader = sh
	var world := World3D.new()
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color.BLACK
	var vps: Array[SubViewport] = []
	var cams: Array[Camera3D] = []
	for i in 6:
		var vp := SubViewport.new()
		vp.size = Vector2i(360, 360)
		vp.world_3d = world
		vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(vp)
		var cam := Camera3D.new()
		cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		cam.size = 2.3
		vp.add_child(cam)
		cam.current = true
		vps.append(vp)
		cams.append(cam)
	vps[0].add_child(env)
	for b in SQUAD:
		for lv in LEVELS:
			var fig: Node3D = S.new()
			vps[0].add_child(fig)
			fig.call("setup", {"body": b, "outfit": ARMOUR, "role": &"player", "level": lv, "manual": true, "seed": 0})
			(fig.call("body") as MeshInstance3D).material_override = mat
			var worst := 0
			var where := ""
			var sk: Skeleton3D = fig.call("skeleton")
			var poses: Array = [["idle", 0.0], ["run", 0.27], ["aim", 0.0], ["die_back", 1.2], ["die_knees", 0.9]]
			if lv == "hi" or lv == "mid":
				poses.append_array(LIMP)           # ล้มตามฟิสิกส์: ข้อไปไกลกว่าคลิป (มุมตายตัว เทสจึงได้ผลเดิมทุกครั้ง)
			for q: Array in poses:
				if q[1] is Dictionary:
					for bone: String in q[1]:
						var e: Vector3 = q[1][bone] * PI / 180.0
						var sw := Vector3(e.x, 0.0, e.z)
						sk.set_bone_pose_rotation(sk.find_bone(bone), (Quaternion(sw.normalized(), sw.length()) if sw.length() > 0.001 else Quaternion.IDENTITY)
							* Quaternion(Vector3.UP, e.y))
					fig.call("_drive")
				else:
					var ap: AnimationPlayer = fig.call("animation_player")
					ap.play("humanoid/" + str(q[0]), 0.0)
					ap.seek(float(q[1]), true)
				var mid := _bone(sk, "pelvis")
				for i in 6:
					_look(cams[i], mid + Vector3(0.0, 0.0, 4.0).rotated(Vector3.RIGHT, -0.15).rotated(Vector3.UP, i * PI / 3.0), mid)
				await _frames(1)
				await RenderingServer.frame_post_draw
				for i in 6:
					var img := vps[i].get_texture().get_image()
					img.convert(Image.FORMAT_L8)
					var n := img.get_data().count(255)
					if n > worst:
						worst = n
						where = "%s, view %d" % [q[0], i]
			_check(worst <= BACK_PX, "armour %s %s: no face seen from behind (at most %d px, %s)" % [b if b != "" else "base", lv, worst, where])
			fig.queue_free()
			await _frames(1)
	for vp in vps:
		vp.queue_free()
	await _frames(1)


## ดาดฟ้า ภารกิจ และการ์ดฮีโร่ "ธรรมดา": ตัวผู้เล่นใส่เกราะสนามที่เลือกไว้ (หญิง 1)
func _places() -> void:
	Figures.select_outfit(ARMOUR)
	Figures.select("soldier_f1", "original")
	_app().call("set_gfx", "hi")
	var menu: Node = _app().call("current")
	(menu.get_node("%PlayButton") as Button).pressed.emit()
	await create_timer(1.0).timeout
	await _frames(6)
	var hall: Node = _app().call("current")
	var world: Node3D = hall.get("world")
	var fig := (world.get("avatar") as Node3D).get("figure") as Node3D
	_check(fig != null and fig.get_script() == S and str(fig.call("outfit_shown")) == ARMOUR, "the deck avatar wears the field armour")
	world.call("place_avatar", Vector3(0.0, 0.0, 3.5), 0.6)
	(world.get("camera_rig") as Node3D).call("set_view", 0.2, -0.15, 3.2)
	await _physics(6)
	await _save("soldier_armour_deck.png")
	_app().call("pop")
	await _frames(4)
	var ms: Node = _app().call("push", load(MISSION))
	ms.call("start", Specs.make("purge", {"seed": 4040, "biome": "ruin", "faction": "traitors", "difficulty": "normal"}))
	for i in 600:
		if bool(ms.call("playing")):
			break
		await process_frame
	var w: Node3D = ms.call("world")
	var player: Node3D = w.get("player") if w != null else null
	fig = player.call("figure") if player != null else null
	_check(fig != null and fig.get_script() == S and str(fig.call("outfit_shown")) == ARMOUR, "the mission's player wears the field armour")
	if w != null and player != null:
		w.set("test_god", true)
		w.call("place_player", (w.get("layout") as Dictionary)["player_spawn"], 0.0)
		(player.call("camera_rig") as Node3D).call("set_view", 0.0, -0.12, 3.0)
		await _physics(4)
		await _save("soldier_armour_mission.png")
	if _app().call("current") == ms:
		_app().call("pop")
	await _frames(4)
	var heroes: Script = load("res://scenes/campaign/hero_loader.gd")
	var dirs: Variant = heroes.get("test_dirs")
	heroes.set("test_dirs", PackedStringArray(["res://tests/fixtures/none"]))
	var vp := SubViewport.new()
	vp.size = Vector2i(640, 360)
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)
	var h: Node3D = heroes.call("make", "normal")
	vp.add_child(h)
	h.call("setup", {"level": "hi", "sel": {"figure": "soldier_f1", "scheme": "original"}, "aspect": 640.0 / 360.0})
	h.call("set_active", true)
	h.call("seek", float(h.call("poster_t")))
	fig = h.get("figure")
	_check(fig != null and fig.get_script() == S and str(fig.call("outfit_shown")) == ARMOUR, "the \"normal\" hero card wears the field armour")
	if fig != null:
		var m := (fig.call("body") as MeshInstance3D).material_override as ShaderMaterial
		_check(m != null and m.shader.resource_path.get_file() == "gear.gdshader" and m != S.call("gear_material", S.call("folder", "f1")),
			"…lit by the card's own light on the plate shader")
	_save_img(await _grab(vp), "soldier_armour_hero.png")
	h.call("set_active", false)
	vp.queue_free()
	heroes.set("test_dirs", dirs)
	await _frames(1)


# ---- helpers ----

func _bone(sk: Skeleton3D, name: String) -> Vector3:
	return sk.global_transform * sk.get_bone_global_pose(sk.find_bone(name)).origin


## จุดลงแผลบนผ้า (ชนิด ≥ 1 ใน outfit_uniform_lo) ของอก ที่หันไปทาง want มากสุดและมีที่พอ (แบบ wound_spot)
func _cloth_spot(dir: String, want: Vector3, min_room: float) -> Array:
	var spots: Dictionary = S.call("wound_spots", dir, "uniform")
	var skin := load(dir + "skin.res") as Skin
	var bi := -1
	for i in skin.get_bind_count():
		if skin.get_bind_name(i) == &"chest":
			bi = i
	var bp := skin.get_bind_pose(bi)
	var a := (S.call("outfit_mesh", "uniform", "lo", dir) as ArrayMesh).surface_get_arrays(0)
	var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var cus: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
	var best := []
	var score := -INF
	for s: Array in spots.get(&"chest", []):
		if float(s[2]) < min_room:
			continue
		var d := (bp.basis.inverse() * (s[1] as Vector3)).dot(want.normalized())
		if d <= score:
			continue
		var p := bp.affine_inverse() * (s[0] as Vector3)
		for v in pos.size():
			if pos[v].distance_squared_to(p) < 1e-8:
				if cus[v * 4] > 0.5:
					score = d
					best = s
				break
	return best


## จุดลงแผลของกระดูก bone บนจุดยอดชนิด kinds[0]..kinds[1] ของเกราะ (lo) ที่หันไปทาง want มากสุด
func _spot_of(dir: String, bone: StringName, kinds: Array, want: Vector3) -> Array:
	var skin := load(dir + "skin.res") as Skin
	var bi := -1
	for i in skin.get_bind_count():
		if skin.get_bind_name(i) == bone:
			bi = i
	var bp := skin.get_bind_pose(bi)
	var a := (S.call("outfit_mesh", ARMOUR, "lo", dir) as ArrayMesh).surface_get_arrays(0)
	var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var cus: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
	var best := []
	var score := -INF
	for s: Array in (S.call("wound_spots", dir, ARMOUR) as Dictionary).get(bone, []):
		if float(s[2]) < SPOT_ROOM:
			continue
		var d := (bp.basis.inverse() * (s[1] as Vector3)).dot(want.normalized())
		if d <= score:
			continue
		var p := bp.affine_inverse() * (s[0] as Vector3)
		for v in pos.size():
			if pos[v].distance_squared_to(p) < 1e-8:
				var k := int(round(cus[v * 4]))
				if k >= int(kinds[0]) and k <= int(kinds[1]):
					score = d
					best = s
				break
	return best


func _luma(img: Image, at: Vector2, rad: float) -> float:
	var t := 0.0
	var n := 0
	for y in range(maxi(0, int(at.y - rad)), mini(img.get_height(), int(at.y + rad) + 1)):
		for x in range(maxi(0, int(at.x - rad)), mini(img.get_width(), int(at.x + rad) + 1)):
			if Vector2(x, y).distance_to(at) <= rad:
				t += img.get_pixel(x, y).get_luminance()
				n += 1
	return t / maxf(n, 1.0)


## จุดที่ห่างขอบเงาร่างอย่างน้อย 2 พิกเซล (ขอบแผ่นที่เห็นด้านหลังเป็นเส้น 1 พิกเซลไม่นับเป็นรู)
func _inside(full: Image, x: int, y: int) -> bool:
	for d: Vector2i in [Vector2i(2, 0), Vector2i(-2, 0), Vector2i(0, 2), Vector2i(0, -2), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]:
		if _is_key(full.get_pixel(x + d.x, y + d.y)):
			return false
	return true


func _is_key(c: Color) -> bool:
	return absf(c.r - KEY.r) < 0.04 and absf(c.g - KEY.g) < 0.04 and absf(c.b - KEY.b) < 0.04


## [share of pixels in the disc that change, share of disc pixels that are not background (in the bare image)]
func _diff(a: Image, b: Image, at: Vector2, rad: float) -> Array:
	var n := 0
	var ch := 0
	var body := 0
	for y in range(maxi(0, int(at.y - rad)), mini(a.get_height(), int(at.y + rad) + 1)):
		for x in range(maxi(0, int(at.x - rad)), mini(a.get_width(), int(at.x + rad) + 1)):
			if Vector2(x, y).distance_to(at) > rad:
				continue
			n += 1
			var p := a.get_pixel(x, y)
			var q := b.get_pixel(x, y)
			if absf(p.r - q.r) > CHANGE or absf(p.g - q.g) > CHANGE or absf(p.b - q.b) > CHANGE \
					or absf((p.r - p.g) - (q.r - q.g)) > WARM:
				ch += 1
			if not (absf(p.r - BG.r) < 0.02 and absf(p.g - BG.g) < 0.02 and absf(p.b - BG.b) < 0.02):
				body += 1
	return [float(ch) / maxf(n, 1.0), float(body) / maxf(n, 1.0)]


## [red-flesh, bone-white, background] pixels within rad of at (as tests/render/test_soldier_wounds.gd)
func _classify(img: Image, at: Vector2, rad: float) -> Array:
	var flesh := 0
	var bone := 0
	var bg := 0
	for y in range(maxi(0, int(at.y - rad)), mini(img.get_height(), int(at.y + rad) + 1)):
		for x in range(maxi(0, int(at.x - rad)), mini(img.get_width(), int(at.x + rad) + 1)):
			if Vector2(x, y).distance_to(at) > rad:
				continue
			var c := img.get_pixel(x, y)
			if (c.r >= 0.25 and c.g <= 0.45 * c.r and c.b <= 0.45 * c.r) or (c.r >= 0.07 and c.g <= 0.5 * c.r and c.b <= 0.5 * c.r):
				flesh += 1
			elif minf(c.r, minf(c.g, c.b)) >= 0.55 and c.b >= 0.75 * c.r and c.g >= 0.85 * c.r:
				bone += 1
			elif absf(c.r - BG.r) < 0.02 and absf(c.g - BG.g) < 0.02 and absf(c.b - BG.b) < 0.02:
				bg += 1
	return [flesh, bone, bg]


func _viewport() -> SubViewport:
	var vp := SubViewport.new()
	vp.size = CELL
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	vp.transparent_bg = false
	root.add_child(vp)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_COLOR
	we.environment.background_color = BG
	vp.add_child(we)
	return vp


func _grab(vp: SubViewport) -> Image:
	await _frames(2)
	await RenderingServer.frame_post_draw
	return vp.get_texture().get_image()


func _measure_vp(vp: SubViewport) -> Array:
	await _frames(3)
	var rid := vp.get_viewport_rid()
	var d := 0
	var p := 0
	for _i in 4:
		await process_frame
		d = maxi(d, RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE,
			RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME))
		p = maxi(p, RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE,
			RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME))
	return [d, p]


func _frames(n: int) -> void:
	for i in n:
		await process_frame


func _physics(n: int) -> void:
	for i in n:
		await physics_frame


func _app() -> Node:
	return root.get_node(^"App")


## ภาพทั้งจอ: ปิดโหมดประหยัด (low processor) สองสามเฟรมให้จอวาดใหม่ก่อน (แบบ _measure_main ของ test_soldier_wounds)
func _save(name: String) -> void:
	var idle := OS.low_processor_usage_mode
	OS.low_processor_usage_mode = false
	await _frames(4)
	await RenderingServer.frame_post_draw
	_save_img(root.get_viewport().get_texture().get_image(), name)
	OS.low_processor_usage_mode = idle


func _save_img(img: Image, name: String) -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(_out_dir))
	var path := _out_dir + "/" + name
	var err := img.save_png(path)
	_check(err == OK, "saved " + ProjectSettings.globalize_path(path) + " " + str(img.get_size()))


func _finish() -> void:
	var app := _app()
	app.call("set_touch", "auto")
	app.set("settings_file", str(app.get("SETTINGS_PATH")))
	Figures.store_path = ""
	Figures.pack_list = Figures.PACK_LIST
	Figures.pack_manifest = ArenaActors.PACK_MANIFEST
	DirAccess.remove_absolute(ProjectSettings.globalize_path(SETTINGS_FILE))
	if _fake != null:
		_fake.name = "NetFake"
		_fake.queue_free()
	if _real_net != null:
		_real_net.name = "Net"
	print("%s  %d passed, %d failed" % ["PASS " if _failed == 0 else "FAIL ", _passed, _failed])
	_done = true
	quit(0 if _failed == 0 else 1)


func _check(cond: bool, msg: String, detail: String = "") -> void:
	if cond:
		_passed += 1
		print("ok    " + msg)
	else:
		_failed += 1
		print("FAIL  " + msg + ("" if detail == "" else " " + detail.left(1500)))
