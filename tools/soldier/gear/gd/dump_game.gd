extends SceneTree
## ถอดข้อมูลทหารจากเกมให้ gear.py (รัน headless ในโปรเจกต์เกม ไม่เขียนอะไรลงเกม): GEAR_WORK=<โฟลเดอร์งาน>
##   game_<ร่าง>_<เมช>.bin = body_<ระดับ> และ outfit_uniform_<ระดับ> (แบบไฟล์ของ generator/src/py/layers.py write_bin)
##   game_<ร่าง>.json      = กระดูกใน Skin + เมทริกซ์ผูก + S
##   pose_<ร่าง>.bin       = เมทริกซ์ผิว (ท่าของเกม × bind) ทุก 2 เฟรม (30 fps) ของทุกท่าใน clips.res หลังตัวขับกระดูกช่วยของเกมจริง
##                           แล้วต่อด้วยท่าอ่อนปวกเปียก LIMP ท่า (ล้มตามฟิสิกส์บน hi/mid พาข้อไปไกลกว่าคลิป): มุมข้อกระจายใน LIMP_K ของช่วง
##                           ข้อร่างฟิสิกส์ (SoldierRagdoll.LIMITS) ด้วยลำดับคงที่ (Halton) ไม่ใช้ฟิสิกส์ ผลจึงซ้ำเดิมทุกครั้ง
const BODIES: PackedStringArray = ["", "m2", "m3", "f1", "f2"]
const LEVELS: PackedStringArray = ["hi", "mid", "lo", "min"]
const NAMES := {Mesh.ARRAY_VERTEX: "pos", Mesh.ARRAY_NORMAL: "nrm", Mesh.ARRAY_COLOR: "col", Mesh.ARRAY_CUSTOM0: "cus",
	Mesh.ARRAY_CUSTOM1: "face", Mesh.ARRAY_BONES: "bones", Mesh.ARRAY_WEIGHTS: "weights", Mesh.ARRAY_INDEX: "idx"}
const FPS := 30.0
const LIMP := 48
const LIMP_K := 0.75
const PRIMES: PackedInt32Array = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101,
	103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181]

var _out := OS.get_environment("GEAR_WORK")
var _started := false


func _process(_d: float) -> bool:
	if not _started:
		_started = true
		_run()
	return false


func _run() -> void:
	await process_frame
	var F: GDScript = load("res://scenes/arena/soldier_figure.gd")
	for id in BODIES:
		var dir: String = F.folder(id)
		var tag := id if id != "" else "base"
		for lv in LEVELS:
			for k in ["body_" + lv, "outfit_uniform_" + lv]:
				_mesh(load(dir + k + ".res") as ArrayMesh, "%s/game_%s_%s.bin" % [_out, tag, k])
		var f: Node3D = F.new()
		root.add_child(f)
		f.setup({"body": id, "role": &"player", "level": "hi", "manual": true, "seed": 1})
		var sk: Skeleton3D = f.skeleton()
		var ap: AnimationPlayer = f.animation_player()
		var skin: Skin = f.body().skin
		var info := {"S": sk.motion_scale, "bones": [], "binds": [], "clips": []}
		var bi := PackedInt32Array()
		for i in skin.get_bind_count():
			info["bones"].append(String(skin.get_bind_name(i)))
			info["binds"].append(_arr(skin.get_bind_pose(i)))
			bi.append(sk.find_bone(skin.get_bind_name(i)))
		var lib := load("res://assets/figures/soldier/clips.res") as AnimationLibrary
		var fl := FileAccess.open("%s/pose_%s.bin" % [_out, tag], FileAccess.WRITE)
		for n in lib.get_animation_list():
			var a := lib.get_animation(n)
			var fr := int(round(a.length * FPS))
			var cnt := 0
			for k in range(0, fr + 1, 2):
				ap.play("humanoid/" + String(n), 0.0)
				ap.seek(minf(k / FPS, a.length), true)
				for i in bi.size():
					fl.store_buffer(PackedFloat32Array(_arr(sk.get_bone_global_pose(bi[i]) * skin.get_bind_pose(i))).to_byte_array())
				cnt += 1
			info["clips"].append([String(n), cnt])
		var limits: Dictionary = (load("res://scenes/arena/soldier_ragdoll.gd") as GDScript).get_script_constant_map()["LIMITS"]
		for k in LIMP:
			var d := 0
			for j: String in limits:
				for side in ["L", "R"] if sk.find_bone(j) < 0 else [""]:
					var a := Vector3.ZERO
					for ax in 3:
						var rg: Array = limits[j]["xyz"[ax]]
						a[ax] = deg_to_rad(lerpf(float(rg[0]), float(rg[1]), _halton(k + 1, PRIMES[d])) * LIMP_K)
						d += 1
					if side == "R":
						a = Vector3(a.x, -a.y, -a.z)
					var sw := Vector3(a.x, 0.0, a.z)
					var q := Quaternion(sw.normalized(), sw.length()) if sw.length() > 1e-6 else Quaternion.IDENTITY
					sk.set_bone_pose_rotation(sk.find_bone(j + side), q * Quaternion(Vector3.UP, a.y))
			f.call("_drive")
			for i in bi.size():
				fl.store_buffer(PackedFloat32Array(_arr(sk.get_bone_global_pose(bi[i]) * skin.get_bind_pose(i))).to_byte_array())
		info["limp"] = LIMP
		fl.close()
		var j := FileAccess.open("%s/game_%s.json" % [_out, tag], FileAccess.WRITE)
		j.store_string(JSON.stringify(info))
		j.close()
		print("dump %s: %d bones, %d clips" % [tag, bi.size(), (info["clips"] as Array).size()])
		f.queue_free()
		await process_frame
	quit()


## แถวละ 3: แกน x y z แล้วตำแหน่ง
func _arr(t: Transform3D) -> Array:
	return [t.basis.x.x, t.basis.x.y, t.basis.x.z, t.basis.y.x, t.basis.y.y, t.basis.y.z, t.basis.z.x, t.basis.z.y, t.basis.z.z,
		t.origin.x, t.origin.y, t.origin.z]


func _mesh(m: ArrayMesh, path: String) -> void:
	var a := m.surface_get_arrays(0)
	var head := {"arrays": [], "meta": {}}
	var blob := PackedByteArray()
	for i: int in NAMES:
		if a[i] == null:
			continue
		var b := PackedByteArray()
		var w := 4
		var type := "f32"
		if a[i] is PackedVector3Array:
			b = (a[i] as PackedVector3Array).to_byte_array()
			w = 3
		elif a[i] is PackedColorArray:
			b = (a[i] as PackedColorArray).to_byte_array()
		elif a[i] is PackedFloat32Array:
			b = (a[i] as PackedFloat32Array).to_byte_array()
		else:
			b = PackedInt32Array(a[i]).to_byte_array()
			type = "i32"
			w = 3 if i == Mesh.ARRAY_INDEX else 4
		head["arrays"].append({"name": NAMES[i], "type": type, "count": b.size() / 4, "shape": [b.size() / 4 / w, w], "offset": blob.size()})
		blob.append_array(b)
	var hj := JSON.stringify(head).to_utf8_buffer()
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_32(hj.size())
	f.store_buffer(hj)
	f.store_buffer(blob)
	f.close()


func _halton(i: int, base: int) -> float:
	var f := 1.0
	var r := 0.0
	while i > 0:
		f /= base
		r += f * (i % base)
		i /= base
	return r
