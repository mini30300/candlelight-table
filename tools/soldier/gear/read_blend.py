#!/usr/bin/env python3
"""อ่านทหารราบที่ปรับใน Blender กลับมา (.blend) เป็นข้อมูลดิบ .npz สำหรับ gear.py (ต้องใช้โมดูล bpy)

    python3 -I read_blend.py <ไฟล์.blend> <ปลายทาง.npz>

ไฟล์ .blend เป็นข้อมูลเท่านั้น: เปิดแบบ use_scripts=False ไม่รันสคริปต์ ไม่โหลดหน้าจอ · กรอบแกนแปลงเป็นของเกม
(x, z, -y) · ต่อชิ้น: จุด น้ำหนักต่อกระดูก สามเหลี่ยม และค่าต่อมุม (นอร์มอล สี UV วัสดุ) + ชื่อกระดูก/ตำแหน่งท่าผูก
"""
import sys
import bpy
import numpy as np


def base_chain(mat):
    """โหนดที่ต่อเข้าสีของวัสดุ (Base Color) ทุกตัว"""
    nt = mat.node_tree
    todo = [n.inputs["Base Color"] for n in nt.nodes if n.type == "BSDF_PRINCIPLED"]
    seen = []
    while todo:
        for ln in todo.pop().links:
            if ln.from_node not in seen:
                seen.append(ln.from_node)
                todo += list(ln.from_node.inputs)
    return seen


def tint(mat):
    """สีคูณคงที่ของวัสดุ (linear): ช่องสีของโหนดคูณที่ไม่มีอะไรต่อ"""
    t = np.ones(3)
    for n in base_chain(mat):
        if n.type == "MIX" and n.blend_type == "MULTIPLY":
            for i in (6, 7):
                if not n.inputs[i].is_linked:
                    t *= np.array(n.inputs[i].default_value[:3])
    return t


def colour_image(mat):
    """ชื่อภาพลายที่คูณสี ("" = ไม่มี)"""
    for n in base_chain(mat):
        if n.type == "TEX_IMAGE" and n.image is not None:
            return n.image.name
    return ""


def main(src, dst):
    bpy.ops.wm.open_mainfile(filepath=src, load_ui=False, use_scripts=False)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if len(arms) != 1:
        raise SystemExit("expected one armature, found %d" % len(arms))
    arm = arms[0]
    bones = [b.name for b in arm.data.bones]
    out = {"bones": np.array(bones), "heads": np.array([arm.matrix_world @ b.head_local for b in arm.data.bones])}
    out["heads"] = out["heads"][:, [0, 2, 1]] * np.array([1.0, 1.0, -1.0])
    names, mats = [], []
    for o in sorted((o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups), key=lambda o: o.name):
        m = o.data
        m.calc_loop_triangles()
        nv, nl, nt = len(m.vertices), len(m.loops), len(m.loop_triangles)
        mw = np.array(o.matrix_world)
        co = np.empty(nv * 3)
        m.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        lv = np.empty(nl, np.int64)
        m.loops.foreach_get("vertex_index", lv)
        ln = np.array([tuple(c.vector) for c in m.corner_normals]) @ np.linalg.inv(mw[:3, :3])
        tl = np.empty(nt * 3, np.int64)
        m.loop_triangles.foreach_get("loops", tl)
        tm = np.empty(nt, np.int64)
        m.loop_triangles.foreach_get("material_index", tm)
        col = np.ones((nl, 4))
        ca = m.color_attributes.get("Color")
        if ca is not None:
            v = np.empty(len(ca.data) * 4)
            ca.data.foreach_get("color_srgb", v)
            v = v.reshape(-1, 4)
            col = v[lv] if ca.domain == "POINT" else v
        uv = np.zeros((nl, 2))
        if m.uv_layers:
            v = np.empty(nl * 2)
            m.uv_layers[0].uv.foreach_get("vector", v)
            uv = v.reshape(-1, 2)
        W = np.zeros((nv, len(bones)))
        gi = [bones.index(g.name) if g.name in bones else -1 for g in o.vertex_groups]
        for i, vt in enumerate(m.vertices):
            for g in vt.groups:
                if gi[g.group] >= 0 and g.weight > 0:
                    W[i, gi[g.group]] += g.weight
        for i, s in enumerate(m.materials):
            if s is not None and s.name not in mats:
                mats.append(s.name)
        mm = np.array([mats.index(s.name) if s else -1 for s in m.materials] or [-1])
        swap, sg = [0, 2, 1], np.array([1.0, 1.0, -1.0])
        k = o.name
        names.append(k)
        out[k + "/v"] = co[:, swap] * sg
        out[k + "/lv"] = lv
        out[k + "/ln"] = ln[:, swap] * sg
        out[k + "/tri"] = tl.reshape(-1, 3)
        out[k + "/mat"] = mm[tm]
        out[k + "/col"] = col[:, :3]
        out[k + "/uv"] = uv
        out[k + "/w"] = W
    out["names"], out["mats"] = np.array(names), np.array(mats)
    out["tint"] = np.array([tint(bpy.data.materials[k]) for k in mats])
    out["map"] = np.array([colour_image(bpy.data.materials[k]) for k in mats])
    for im in bpy.data.images:
        if im.name in set(out["map"]):
            px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
            im.pixels.foreach_get(px)
            out["image/" + im.name] = px.reshape(im.size[1], im.size[0], 4)[..., :3]
    np.savez_compressed(dst, **out)
    print("%s: %d pieces, %d bones, %d triangles" % (src.split("/")[-1], len(names), len(bones),
                                                     sum(len(out[k + "/tri"]) for k in names)))


if __name__ == "__main__":
    main(*sys.argv[-2:])
