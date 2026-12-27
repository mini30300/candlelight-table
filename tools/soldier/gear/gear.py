#!/usr/bin/env python3
"""เกราะสนาม (field_armour): ชุดของทหารจากไฟล์ที่ปรับใน Blender -> เมชเดียวต่อระดับตามสัญญาชุดของ tools/soldier

    python3 -I gear.py --work <โฟลเดอร์งาน> [--body base,m2,...]     (ต้องมีโมดูล bpy + numpy + scipy)

อ่านจากโฟลเดอร์งาน: src_<ร่าง>.npz (read_blend.py) และ game_*.bin / game_*.json / pose_*.bin (gd/dump_game.gd)
เขียน: gear_<ร่าง>_<ระดับ>.bin (รูปแบบ generator/src/py/layers.py write_bin) + gear_<ร่าง>.json (รายงานและเกต) + detail.png
วิธี: ตัวตั้ง = ชุดสนามของเกมระดับเดียวกัน (outfit_uniform_<ระดับ>: ผ่านเกตผ้าทุกท่าแล้ว หน้า น้ำหนัก รอยต่อปากเดิม)
  1. สีใหม่ตามวัสดุของไฟล์ (เสื้อ กางเกง สายรัด รองเท้า) สีหน้า/ผมจากไฟล์ ถุงมือ = มือเดิมย้อมสี
  2. ผ้าใต้เกราะกดเข้าเท่าที่ไฟล์กดไว้
  3. ชิ้นเกราะ (Kit_*) ทีละชิ้น: จัดชนิดวัสดุ ลดสามเหลี่ยมตามระดับ ; ตราบนหมวกและอกของไฟล์ไม่นำมา (AGENTS.md กฎ 1) แทนด้วยบั้งเรียบ
  4. ทิ้งสามเหลี่ยมที่ไม่มีใครเห็นในทุกท่า (ยิงรังสีออกจากผิวในท่าของเกม ; hi/mid รวมท่าอ่อนปวกเปียกของร่างที่ล้มตามฟิสิกส์)
  5. เกต: งบ - 3 % พื้นรองเท้า CUSTOM0 กระดูก ชิ้นปิดก่อนตัด เกราะไม่ทะลุตัวทุกท่า
ไม่มีการสุ่ม: สร้างสองครั้งได้ไฟล์เท่ากันทุกไบต์
"""
import argparse
import json
import os
import sys
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BODIES = {"base": "soldier-man-1", "m2": "soldier-man-2", "m3": "soldier-man-3", "f1": "soldier-woman-1", "f2": "soldier-woman-2"}
LEVELS = ("hi", "mid", "lo", "min")
BUDGET = {"hi": 24000, "mid": 16000, "lo": 9000, "min": 5000}     # = SoldierFigure.BUDGET
MARGIN = 0.03
STATURE = {"base": 1.78, "m2": 1.86, "m3": 1.70, "f1": 1.60, "f2": 1.73}
# ชนิดวัสดุ (CUSTOM0.x) และเขตสี (CUSTOM0.y): ชุดเดียวกับ generator/src/py/outfits.py ; ถุงมือ = เขต 12
CLS = {"skin": 0, "cloth": 1, "leather": 2, "webbing": 3, "sole": 4, "plate": 5, "undersuit": 6, "hair": 7, "metal": 8}
REG = {"skin": 0, "shirt": 1, "trousers": 2, "webbing": 3, "boots": 4, "sole": 5, "hardware": 6, "hair": 7,
       "plate": 8, "trim": 9, "undersuit": 10, "visor": 11, "gloves": 12}
UNIFORM = {1: (0.405, 0.415, 0.285), 2: (0.305, 0.335, 0.212), 3: (0.200, 0.215, 0.140),
           4: (0.205, 0.140, 0.092), 5: (0.075, 0.070, 0.066), 6: (0.240, 0.235, 0.220)}     # = outfits.PALETTE["uniform"]
TINT = {1: "1_Shirt", 2: "2_Trousers", 3: "3_Webbing", 4: "4_Boots", 5: "5_Sole", 6: "6_Hardware"}
WOVEN = (CLS["cloth"], CLS["webbing"])                 # ลายผ้า (ช่อง R) ; ชนิดอื่นนอกจากผิว/ผม = รอยสึก (ช่อง G)
UV_CLOTH, UV_GEAR = 1.82, 3.03                         # รอบลายต่อเมตร (เท่าไฟล์ที่ส่งกลับ)
NO_FACE = (0.0, -8.0, 0.0, -8.0)                       # CUSTOM1 ของจุดที่ไม่ใช่หัว (ไม่มีหน้า)
GAIN = 1.18                                            # สีผ้าและเกราะสว่างขึ้น: แสงของเกมมืดกว่าแสงในภาพตัวอย่างของไฟล์
CAMO = 1.4                                             # ลายพรางชัดขึ้นจากไฟล์ (แสงของเกมกลืนลาย)
TUCK_SLOPE = 0.7                                       # กดลึกขึ้นได้ไม่เกินเท่านี้ต่อระยะตามผ้า (35 องศา)
KNEE_WIDE = 0.012                                      # สายหลังสนับเข่ากว้างขึ้น (ม.)
ELBOW_GAP = 0.034                                      # ปลอกแขนร่นขอบบนจากศอก (ม.)
TUCK_MM = 2.0                                          # ผ้าที่โผล่พ้นเกราะ: กดให้ต่ำกว่าผิวเกราะเท่านี้ (มม.) ลึกสุดไม่เกิน:
TUCK_MAX, TUCK_LEG, TUCK_UPARM, TUCK_BOOT = 32.0, 48.0, 12.0, 10.0      # ลำตัว/แขนล่าง ขากางเกง ใต้เกราะไหล่ หนังรองเท้า (ข้อเท้าไม่คอด)


def log(*a):
    print("[gear]", *a, flush=True)


def srgb(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - 0.055)


def linear(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


# ---------------- ไฟล์ ----------------

def read_bin(path):
    b = open(path, "rb").read()
    n = int.from_bytes(b[:4], "little")
    h = json.loads(b[4:4 + n])
    return {a["name"]: np.frombuffer(b, "<f4" if a["type"] == "f32" else "<i4", int(a["count"]), 4 + n + int(a["offset"]))
            .reshape([int(s) for s in a["shape"]]) for a in h["arrays"]}


def write_bin(path, arrays, meta):
    head, blobs, off = {"arrays": [], "meta": meta}, [], 0
    for name, a in arrays.items():
        a = np.ascontiguousarray(a)
        a = a.astype("<f4" if a.dtype.kind == "f" else "<i4")
        b = a.tobytes()
        head["arrays"].append({"name": name, "type": "f32" if a.dtype.kind == "f" else "i32", "count": int(a.size),
                               "shape": list(a.shape), "offset": off})
        blobs.append(b)
        off += len(b)
    hj = json.dumps(head).encode()
    with open(path, "wb") as f:
        f.write(len(hj).to_bytes(4, "little") + hj + b"".join(blobs))


# ---------------- เมช ----------------

def weld(V, tol=1e-5):
    q = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    return V[first], inv.ravel()


def comps(F, n):
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]]])
    _, lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)), directed=False)
    return lab[F[:, 0]]


def fnormals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-15)[:, None], a * 0.5


def corner_normals(V, F, angle=38.0):
    """นอร์มอลต่อมุม: เฉลี่ย (ถ่วงพื้นที่) เฉพาะหน้ารอบจุดที่เอียงต่างกันไม่เกิน angle"""
    fn, ar = fnormals(V, F)
    c = np.cos(np.radians(angle))
    of = [[] for _ in range(len(V))]
    for t, f in enumerate(F):
        for v in f:
            of[v].append(t)
    out = np.empty((len(F), 3, 3))
    for t, f in enumerate(F):
        for k, v in enumerate(f):
            ts = np.array(of[v])
            ts = ts[fn[ts] @ fn[t] >= c]
            n = (fn[ts] * ar[ts][:, None]).sum(0)
            out[t, k] = n / max(np.linalg.norm(n), 1e-15)
    return out


def edges(F):
    E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    return np.unique(E, axis=0, return_counts=True)


class Loft:
    """ทุกชิ้นของชุดเกราะในไฟล์เป็นวงหลายเหลี่ยมซ้อนกัน (rings × n จุด + ฝาหัวท้าย): อ่านวงกลับจากลำดับสามเหลี่ยม
    แล้วลดจำนวนจุดต่อวง/จำนวนวงได้ตรง ๆ โดยทรงไม่เบี้ยว ; ok = False เมื่อชิ้นไม่ใช่รูปนี้"""

    def __init__(self, V, F):
        self.ok = False
        i = next((i for i in range(4, len(F)) if len({F[0][0], F[1][2]} & set(F[i].tolist())) == 2), None)
        if i is None or i % 2:
            return
        n = i // 2 + 1
        for caps in (2 * (n - 2), 0):
            if (len(F) - caps) % (2 * n) == 0 and (len(F) - caps) > 0:
                break
        else:
            return
        st = (len(F) - caps) // (2 * n)
        rings = [F[0:2 * n:2, 0]] + [F[2 * n * j + 1:2 * n * (j + 1):2, 2] for j in range(st)]
        if len(np.unique(np.concatenate(rings))) != n * (st + 1) or len(V) != n * (st + 1):
            return
        for j in range(st):                                # ตรวจทุกแถบว่าตรงรูป
            a, b = rings[j], rings[j + 1]
            q = np.stack([a, np.roll(a, -1), np.roll(b, -1), a, np.roll(b, -1), b], 1).reshape(-1, 3)
            if not np.array_equal(q, F[2 * n * j:2 * n * (j + 1)]):
                return
        self.R, self.n, self.s, self.caps, self.ok = np.array(rings), n, st, caps > 0, True

    def build(self, X):
        """X (วง, จุดต่อวง, ค่า) -> จุดเรียงแถว + สามเหลี่ยม"""
        r, n = X.shape[:2]
        F = []
        for j in range(r - 1):
            for k in range(n):
                a, a1, b, b1 = j * n + k, j * n + (k + 1) % n, (j + 1) * n + k, (j + 1) * n + (k + 1) % n
                F += [(a, a1, b1), (a, b1, b)]
        if self.caps:
            z = (r - 1) * n
            F += [(0, k + 1, k) for k in range(1, n - 1)] + [(z, z + k, z + k + 1) for k in range(1, n - 1)]
        return X.reshape(r * n, -1), np.array(F, np.int64)

    def box(self, X, four):
        """กล่องลบมุม (4 วง × 8): แท่งแปดเหลี่ยม (four = False) หรือสี่เหลี่ยม ความหนาเท่าเดิม"""
        A = X[1].copy()
        B = X[2].copy()
        A[:, :3] += X[0, :, :3].mean(0) - X[1, :, :3].mean(0)
        B[:, :3] += X[3, :, :3].mean(0) - X[2, :, :3].mean(0)
        Y = np.stack([A, B])
        if four:
            e = np.linalg.norm(np.roll(Y[0], -1, 0)[:, :3] - Y[0][:, :3], axis=1)
            o = 0 if e[0::2].sum() < e[1::2].sum() else 1   # ขอบสั้น = มุมที่ลบ
            out = []
            for y in Y:
                k = np.arange(4) * 2 + o
                p, q, a, b = y[k % 8], y[(k + 1) % 8], y[(k - 1) % 8], y[(k + 2) % 8]
                c = (p + q) * 0.5                            # มุมจริง = ต่อขอบยาวสองข้างของมุมที่ลบออกไปชนกัน
                u, v = p[:, :3] - a[:, :3], q[:, :3] - b[:, :3]
                lu, lv = np.linalg.norm(u, axis=1, keepdims=True), np.linalg.norm(v, axis=1, keepdims=True)
                g = np.linalg.norm(q[:, :3] - p[:, :3], axis=1, keepdims=True) * 0.65
                pu, qv = p[:, :3] + u / np.maximum(lu, 1e-9) * g, q[:, :3] + v / np.maximum(lv, 1e-9) * g
                c[:, :3] = np.where(lu < g * 0.2, qv, np.where(lv < g * 0.2, pu, (pu + qv) * 0.5))
                out.append(c)
            Y = np.stack(out)
        return Y

    def thin(self, X, m, rows):
        """วงละ m จุด เลือก rows วง (หัวท้ายเสมอ) ; จุดใหม่อยู่บนขอบเดิม ขยายชดเชยมุมที่หาย"""
        if m >= self.n and rows >= self.s + 1:
            return X
        rows = min(rows, self.s + 1)
        j = np.unique(np.round(np.linspace(0, self.s, rows)).astype(int))
        X = X[j]
        n = self.n
        if m >= n:
            return X
        # สมมาตรซ้าย-ขวา: จุดแรกอยู่กลางตัว -> เริ่มที่จุดแรก ; ไม่งั้นเริ่มกึ่งกลางระหว่างจุดท้ายกับจุดแรก
        mid = abs(X[0, 0, 0]) < 1e-4 or n % 2 == 1
        t = (np.arange(m) * n / m) if mid else ((np.arange(m) + 0.5) * n / m - 0.5) % n
        i = np.floor(t).astype(int)
        f = (t - i)[None, :, None]
        Y = X[:, i % n] * (1 - f) + X[:, (i + 1) % n] * f
        c = X[:, :, :3].mean(1, keepdims=True)
        g = np.linalg.norm(X[:, :, :3] - c, axis=2).max(1) / np.maximum(np.linalg.norm(Y[:, :, :3] - c, axis=2).max(1), 1e-9)
        Y[:, :, :3] = c + (Y[:, :, :3] - c) * np.minimum(g, 1.09)[:, None, None]
        return Y


# ---------------- ชิ้นเกราะ ----------------

def classify(piece, mat, rgb, ntri):
    """(ชนิด, เขต) ของชิ้น จากวัสดุและสีของไฟล์ ; None = ไม่นำมา (ชิ้นของตรา)"""
    c = tuple(int(round(x * 255)) for x in rgb)
    r, g, b = c
    if "webbing" in mat:
        if piece == "Kit_03_Guards" and (r - b) > 14 and r < 90:
            return "leather", "boots"
        return ("leather" if (r - b) > 30 and r < 90 else "webbing"), "webbing"
    if c == (236, 188, 109) or (c == (35, 36, 37) and ntri == 24) or (c == (215, 160, 80) and ntri == 60):
        return None
    if c in ((51, 55, 45), (35, 36, 37)):
        return "undersuit", "undersuit"
    if b >= g >= r:
        return "metal", "hardware"
    if c == (215, 160, 80):
        return "metal", "trim"
    if g > r and r < 130:
        return "plate", "plate"
    return "plate", "trim"


def uncross(c):
    """วงของกล่องในไฟล์ที่มุมลบใหญ่กว่าครึ่งความหนา (เส้นขอบไขว้กันเอง): เรียงจุดรอบวงใหม่ให้นูน ; ไม่งั้นด้านปลายกลับด้านใน-นอก
    (Blender วาดสองหน้าจึงไม่เห็น เกมวาดหน้าเดียวเห็นเป็นช่อง และกล่องสี่เหลี่ยมของระดับต่ำกลับทั้งใบ) ; คืน True เมื่อแก้"""
    lf = Loft(c["V"], c["F"])
    if not lf.ok or (lf.n, lf.s) != (8, 3):
        return False
    X = c["V"][lf.R]
    ax = X[-1].mean(0) - X[0].mean(0)
    e = np.roll(X[1], -1, 0) - X[1]
    if (np.cross(e, np.roll(e, -1, 0)) @ ax > -1e-12).all():
        return False
    r = X[1] - X[1].mean(0)
    u = r[0] / np.linalg.norm(r[0])
    v = np.cross(ax / np.linalg.norm(ax), u)
    o = np.argsort(np.round(np.arctan2(r @ v, r @ u) % (2 * np.pi), 9), kind="stable")
    V, W = c["V"].copy(), c["W"].copy()
    for ring in lf.R:
        V[ring], W[ring] = c["V"][ring[o]], c["W"][ring[o]]
    c["V"], c["W"], c["LN"] = V, W, None
    return True


def volume(V, F):
    """ปริมาตรมีเครื่องหมาย: ติดลบ = ชิ้นกลับด้านใน-นอก"""
    P = V - V.mean(0)
    return float(np.einsum("ij,ij->i", P[F[:, 0]], np.cross(P[F[:, 1]], P[F[:, 2]])).sum() / 6)


def dome(V, host):
    """หมุด: โดมหกเหลี่ยม (6 สามเหลี่ยม) ขนาดเท่าหมุดเดิม หันตามผิวเกราะที่ใกล้สุด ฐานจมลงนิดเดียว"""
    c = V.mean(0)
    hit, n, _, _ = host.find_nearest(Vector(c))
    n = np.array(n)
    o = np.array(hit)
    r = float((V.max(0) - V.min(0)).max()) * 0.5
    top = max(float(((V - o) @ n).max()), 0.35 * r)
    a = np.cross(n, [0.0, 1.0, 0.0] if abs(n[1]) < 0.9 else [1.0, 0.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    t = np.arange(6) * np.pi / 3
    ring = o - n * 0.0006 + r * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b)
    P = np.vstack([ring, o + n * top])
    return P, np.array([(i, (i + 1) % 6, 6) for i in range(6)], np.int64), n, o


def kit(src, bones):
    """ชิ้นทั้งหมดของ Kit_*: เมชเชื่อมจุด + น้ำหนัก (ดัชนีกระดูกของเกม) + ชนิดวัสดุ ; และกรอบของตราที่ถอดออก"""
    out, badge = [], {}
    sb = [bones.index(b) for b in src["bones"]]
    for piece in ("Kit_01_Helmet", "Kit_02_Cuirass", "Kit_03_Guards"):
        v, lv, tri = src[piece + "/v"], src[piece + "/lv"], src[piece + "/tri"]
        P, inv = weld(v)
        F = inv[lv[tri]]
        Wv = np.zeros((len(P), len(bones)))
        Wv[inv[:, None], sb] = src[piece + "/w"]
        lab = comps(F, len(P))
        for c in np.unique(lab):
            m = lab == c
            used, Fc = np.unique(F[m], return_inverse=True)
            Fc = Fc.reshape(-1, 3)
            mat = str(src["mats"][src[piece + "/mat"][m][0]])
            rgb = src[piece + "/col"][tri[m]].reshape(-1, 3).mean(0)
            raw = rgb
            k = classify(piece, mat, raw, int(m.sum()))
            if k == ("metal", "hardware"):
                rgb = rgb * 0.5 + rgb.mean() * 0.5             # เหล็ก: แสงฟ้าของเกมทำให้ออกน้ำเงิน ลดสีลงครึ่งหนึ่ง
            V = P[used]
            if k == ("leather", "boots") and V[:, 1].min() > 0.35:
                k = ("leather", "webbing")                 # สายกระเป๋าข้างขา: แผล = รอยไหม้เหมือนกระเป๋า ไม่ขาด
            if piece == "Kit_02_Cuirass" and V[:, 2].max() < -0.2 and np.ptp(V[:, 1]) < 0.02 and np.ptp(V[:, 0]) > 0.15:
                continue                                   # สายบาง ๆ บนเป้: จมในเป้เกือบหมด เหลือเป็นเส้นขาด ๆ
            if k is None:
                b = badge.setdefault(piece, [])
                b.append((V, Wv[used]))
                continue
            _, cnt = edges(Fc)
            out.append({"piece": piece, "V": V, "F": Fc, "LN": src[piece + "/ln"][tri[m]], "W": Wv[used], "cls": CLS[k[0]],
                        "reg": REG[k[1]], "rgb": rgb, "size": float((V.max(0) - V.min(0)).max()),
                        "area": float(fnormals(V, Fc)[1].sum()), "open": int((cnt == 1).sum()), "soft": False,
                        "rivet": k[1] == "trim" and int(m.sum()) <= 32})
    crossed = sum(uncross(c) for c in out if not c["rivet"])
    head = {str(b): h for b, h in zip(src["bones"], src["heads"])}
    for c in out:                                          # ปลอกแขน: ร่นขอบบนลงจากศอก (งอแขนแล้วไม่จมในต้นแขน)
        for side in "LR":
            a, w = head["elbow" + side], head["wrist" + side]
            if np.argmax(c["W"].sum(0)) == bones.index("elbow" + side):
                ax = (w - a) / np.linalg.norm(w - a)
                t = (c["V"] - a) @ ax
                c["V"] = c["V"] + ax * (ELBOW_GAP * np.clip((0.23 - t) / 0.18, 0, 1))[:, None]
    plates = [c for c in out if c["piece"] == "Kit_01_Helmet" and c["cls"] == CLS["plate"] and 0.14 < c["size"] < 0.2]
    for c in out:                                          # ยอดซับหมวกโผล่ทะลุกระบังหมวกนิดเดียว (มีในไฟล์): กดลงใต้ผิว
        if c["piece"] == "Kit_01_Helmet" and c["cls"] == CLS["undersuit"] and c["size"] > 0.2:
            for d in plates:
                b = BVHTree.FromPolygons([tuple(p) for p in d["V"].tolist()], [tuple(int(i) for i in f) for f in d["F"]])
                for i, p in enumerate(c["V"]):
                    h, n, _, t = b.find_nearest(Vector(p), 0.006)
                    if h is not None and (Vector(p) - h).dot(n) > 0 and n[1] > 0.5:
                        c["V"][i] = np.array(h) - np.array(n) * 0.0025
    for piece in ("Kit_01_Helmet", "Kit_02_Cuirass", "Kit_03_Guards"):
        big = [c for c in out if c["piece"] == piece and c["size"] > 0.045 and not c["rivet"]]
        off = np.cumsum([0] + [len(c["V"]) for c in big])
        host = BVHTree.FromPolygons([tuple(p) for c in big for p in c["V"].tolist()],
                                    [tuple(int(i) + int(o) for i in f) for c, o in zip(big, off) for f in c["F"]])
        for c in out:
            if c["piece"] == piece and c["rivet"]:
                W = c["W"].mean(0)
                c["V"], c["F"], n, o = dome(c["V"], host)
                c["W"], c["LN"], c["open"] = np.tile(W, (7, 1)), None, 6
                nv = c["V"] - (o - n * 0.6 * c["size"])
                c["VN"] = nv / np.linalg.norm(nv, axis=1, keepdims=True)
    k = HELMET / max(c["size"] for c in out if c["piece"] == "Kit_01_Helmet" and c["cls"] == CLS["plate"])
    for c in out:                                          # ขนาดเทียบกับร่างหลัก: ทุกร่างต้องตัดชิ้นเดียวกันในระดับต่ำ
        c["rel"] = c["size"] * k
    if crossed:
        log("boxes with crossing bevels mended: %d" % crossed)
    return out, badge


def follow_boot(pieces, uni, n):
    """ปลอกแข้ง ลิ้น เชือก ห่วงบน: น้ำหนักของหนังรองเท้า/ขากางเกงใต้มัน (ของเกมระดับเดียวกัน) แทนการผูกแข็งกับเท้า
    ไม่งั้นตอนเหยียดปลายเท้าปลอกหลุดจากหน้าแข้ง ; ชิ้นเล็กใช้น้ำหนักเฉลี่ยทั้งชิ้น (ไม่บิด)"""
    P = uni["pos"].astype(float)
    m = np.flatnonzero(np.isin(np.round(uni["cus"][:, 1]), (REG["trousers"], REG["boots"])) & (P[:, 1] < 0.42))
    W = np.zeros((len(m), n))
    np.add.at(W, (np.arange(len(m))[:, None], uni["bones"][m]), uni["weights"][m])
    for c in pieces:
        if c["piece"] != "Kit_03_Guards" or c["V"][:, 1].max() > 0.30:
            continue
        s = np.sign(c["V"][:, 0].mean())
        q = np.flatnonzero(P[m, 0] * s > 0)
        w = transfer(P[m][q], W[q], c["V"], k=min(12, len(q)))
        c["W0"] = c.get("W0", c["W"])
        c["W"] = w if len(c["F"]) > 60 or c["size"] > 0.13 else np.tile(w.mean(0), (len(w), 1))
        c["soft"] = True


def follow_knee(pieces, uni, n):
    """สายรัดหลังสนับเข่า: ครึ่งหน้าติดแข็งกับแผ่นสนับ ครึ่งหลังตามผ้าขากางเกงใต้มัน ; ผูกแข็งทั้งวงแบบในไฟล์ พอยืนเข่าตรงหรืองอเข่า
    ผ้าข้อพับจะทะลุสายเป็นริ้ว"""
    P = uni["pos"].astype(float)
    for c in pieces:
        if c["piece"] != "Kit_03_Guards" or c["cls"] != CLS["undersuit"] or c["bp"] not in (4, 5) or c["loft"].n != 14:
            continue
        V = c.get("V0", c["V"])
        lo, hi = V.min(0), V.max(0)
        m = np.flatnonzero((np.round(uni["cus"][:, 1]) == REG["trousers"]) & (P[:, 0] * np.sign(V[:, 0].mean()) > 0)
                           & (P[:, 1] > lo[1] - 0.05) & (P[:, 1] < hi[1] + 0.05))
        W = np.zeros((len(m), n))
        np.add.at(W, (np.arange(len(m))[:, None], uni["bones"][m]), uni["weights"][m])
        w = transfer(P[m], W, V, k=min(16, len(m)))
        f = np.clip(((V[:, 2] - lo[2]) / (hi[2] - lo[2]) - 0.45) / 0.35, 0, 1)[:, None]      # 1 = ใต้แผ่นสนับ
        c["W0"], c["V0"] = c.get("W0", c["W"]), V
        c["W"] = c["W0"] * f + w * (1 - f)
        r = (V - (lo + hi) / 2) * [1.0, 0.0, 1.0]           # ยืนเข่าตรง ผ้าข้อพับดันออก: ครึ่งหลังกว้างขึ้นนิดหนึ่ง
        c["V"] = V + r / np.linalg.norm(r, axis=1, keepdims=True) * (1 - f) * KNEE_WIDE


def chin_strap(pieces, base, n):
    """สายรัดคาง: ท่อนล่างในไฟล์ตรงจากกรามเข้ากลางคาง จึงจมในเนื้อคาง เห็นเป็นสายขาดสองข้าง -> แบ่งเป็นสี่ท่อนย่อย พาดใต้คาง
    น้ำหนักตามผิวคางใต้มัน (อ้าปากแล้วสายไปด้วย)"""
    skin = np.round(base["cus"][:, 0]) == CLS["skin"]
    keep = skin[base["F"]].all(1) & (np.round(base["cus"][base["F"][:, 0], 3]) == 1)
    bvh = BVHTree.FromPolygons([tuple(p) for p in base["P"].tolist()], [tuple(int(i) for i in f) for f in base["F"][keep]])
    hv = np.unique(base["F"][keep])
    W = np.zeros((len(hv), n))
    np.add.at(W, (np.arange(len(hv))[:, None], base["B"][hv]), base["Wt"][hv])
    for c in pieces:
        if c["piece"] != "Kit_01_Helmet" or c["cls"] != CLS["leather"] or c["loft"].s not in (1, 4) or abs(c["V"][:, 0]).min() > 0.012:
            continue
        lf = c.setdefault("strap", c["loft"])
        V0, W0 = c.setdefault("strap_v", c["V"]), c.setdefault("strap_w", c["W"])
        X = V0[lf.R]
        if abs(X[0].mean(0)[0]) < abs(X[-1].mean(0)[0]):
            a, b = 1, 0
        else:
            a, b = 0, 1                                    # a = ปลายที่กราม, b = กลางคาง
        ca, cb = X[a].mean(0), X[b].mean(0)
        cb[0] = 0.0
        side = (ca - cb) / np.linalg.norm(ca - cb)
        d = np.array([0.0, -0.94, 0.34])
        d /= np.linalg.norm(d)
        fw = np.cross(side, d)
        fw /= np.linalg.norm(fw)
        rows = []
        for t in np.linspace(0, 1, 5):
            p = ca + (cb - ca) * t
            h = bvh.ray_cast(Vector(p + d * 0.06), Vector(-d), 0.09)[0]
            out = 0.0 if h is None else max(float((np.array(h) - p) @ d), 0.0)
            q = p + d * (out + 0.0012)
            k = np.arange(8) * np.pi / 4 + np.pi / 8
            rows.append(q + np.cos(k)[:, None] * fw * 0.0085 + np.sin(k)[:, None] * d * 0.0024)
        Y = np.array(rows)
        F = lf.build(Y)[1]
        V = Y.reshape(-1, 3)
        if volume(V, F) < 0:
            Y = Y[:, ::-1]
            V = Y.reshape(-1, 3)
        c["V"], c["F"], c["LN"] = V, F, None
        w = transfer(base["P"][hv], W, V, k=6)
        f = np.repeat(np.clip(np.linspace(0, 1, 5) * 1.6, 0, 1), 8)[:, None]
        c["W"] = W0.mean(0) * (1 - f) + w * f
        c["loft"] = Loft(V, F)
        assert c["loft"].ok


def under_helmet(pieces, base, lv, head):
    """หมวกไม่ตัดผมหรือหัว: จุดหัว/ผมที่อยู่นอกหมวกของระดับนี้ (มวยผม ผมหยิก) เก็บเข้าใต้หมวก 4 มม. ; ใต้ขอบหมวกสอบเข้าหาท้ายทอย
    หมวกกับจุดพวกนี้ผูกกระดูก head ทั้งคู่ จึงอยู่ใต้หมวกทุกท่า ; คืน (จำนวนจุด, มากสุด มม.)"""
    P, N = base["P"], base["N"]
    reg, part = np.round(base["cus"][:, 1]).astype(int), np.round(base["cus"][:, 3]).astype(int)
    hel = [c for c in pieces if c["piece"] == "Kit_01_Helmet"]
    for c in hel:
        lod(c, "hi")
    dome = max(hel, key=lambda c: len(c["F"]))
    D = lod(dome, lv)
    bvh = BVHTree.FromPolygons([tuple(p) for p in D[0].tolist()], [tuple(int(i) for i in f) for f in D[1]])
    zc = float(D[0][:, 2].mean())
    rim = float(D[0][:, 1].min())
    held = (base["Wt"] * (base["B"] == head)).sum(1) > 0.98
    v = np.flatnonzero((part == 1) & (P[:, 1] > rim - 0.09) & (P[:, 2] < zc + 0.10) & (held | (reg == REG["hair"])))
    far = [0, 0.0]
    for i in v.tolist():
        d = np.array([-P[i, 0], 0.0, zc - P[i, 2]])
        r = np.linalg.norm(d)
        if r < 0.02:
            continue
        d /= r
        lim = None
        for k in range(12):                                # ขอบหมวกแต่ละแนวสูงไม่เท่ากัน: ไล่ขึ้นจนเจอผนังโดม
            y = float(P[i, 1]) + k * 0.008
            o = np.array([0.0, y, zc]) - d * 0.30
            hit, n, _, t = bvh.ray_cast(Vector(o), Vector(d), 0.25)
            if hit is not None and n.dot(Vector(d)) < -0.25:
                lim = 0.30 - float(t) - 0.004
                break
        if lim is None:                                    # เหนือยอดโดม: ดูแนวดิ่ง
            up = bvh.ray_cast(Vector((P[i, 0], P[i, 1] + 0.3, P[i, 2])), Vector((0, -1, 0)), 0.3)[0]
            m = float(P[i, 1]) - (up[1] - 0.004) if up is not None else 0.0
            if m > 0:
                P[i, 1] -= m
                far = [far[0] + 1, max(far[1], m)]
            continue
        if k > 0:                                          # ใต้ขอบหมวก: ผมสอบลงหาท้ายทอย (ผิวหัวไม่ขยับ)
            if reg[i] != REG["hair"]:
                continue
            lim -= 0.004 + (y - float(P[i, 1])) * 0.55
        if r > lim:
            P[i, [0, 2]] = np.array([0.0, zc]) - d[[0, 2]] * lim
            N[i] = -d
            far = [far[0] + 1, max(far[1], float(r - lim))]
    return [far[0], round(far[1] * 1000, 1)]


def tuck(pieces, base, poses, frames, lv, rounds=5):
    """ผ้าที่โผล่พ้นผิวเกราะของส่วนร่างกายเดียวกัน (ท่าผูกและท่าของเกม): กดลงใต้ผิวเกราะ TUCK_MM ; ดูทั้งจุดผ้าและกลางขอบ/กลางสามเหลี่ยม
    (ผ้าที่พาดข้ามขอบแผ่นจากจุดนอกแผ่นถึงจะไม่ทะลุเป็นริ้ว) เทียบกับแผ่นของระดับนั้นเอง ; คืน (จำนวนจุด, มากสุด มม., เหลือโผล่กี่จุดตรวจในรอบท้าย)"""
    P0, N, B, Wt, F = base["P"].copy(), base["N"], base["B"], base["Wt"], base["F"]
    cls, part = np.round(base["cus"][:, 0]).astype(int), np.round(base["cus"][:, 3]).astype(int)
    big = []
    for c in pieces:
        if c["size"] > 0.04 and not c["rivet"] and c["piece"] != "Kit_01_Helmet":
            r = lod(c, lv)
            if r is not None and r[1].size:
                big.append((r[0], r[1], *top4(r[2]), c["bp"], c["bp"] in (2, 3) and c["size"] > 0.2))      # ท้าย: เกราะไหล่
    cap = np.select([cls == CLS["leather"], part >= 4], [TUCK_BOOT, TUCK_LEG], TUCK_MAX) / 1000.0
    bare = (cls == CLS["skin"]) | (np.round(base["cus"][:, 1]) == REG["gloves"])
    cap = np.minimum(cap, 0.6 * cKDTree(P0[bare]).query(P0)[0])    # ขอบผ้าติดผิว/ถุงมือไม่ขยับ (คอเสื้อ ปลายแขนไม่เปิดเป็นช่อง)
    can = np.isin(cls, (1, 2)) & (cap > 0.0005)
    near = np.zeros(len(P0), bool)                         # เฉพาะผ้าใกล้แผ่น (7 ซม. ในท่าผูก)
    for pt in sorted({g[4] for g in big}):
        for g in big:
            if g[4] == pt:
                m = np.flatnonzero(can & (part == pt) & ~near & np.all((P0 > g[0].min(0) - 0.07) & (P0 < g[0].max(0) + 0.07), 1))
                b = BVHTree.FromPolygons(g[0].tolist(), g[1].tolist())
                near[m] = [b.find_nearest(Vector(p), 0.07)[0] is not None for p in P0[m]]
    T = F[near[F].all(1) & (part[F] == part[F[:, :1]]).all(1)]
    v = np.flatnonzero(near)
    third = np.full((len(T), 3), 1 / 3.0)
    S = np.vstack([np.repeat(v[:, None], 3, 1), T, T, T, T])
    A = np.vstack([np.tile([1.0, 0.0, 0.0], (len(v), 1)), third] + [np.tile(w, (len(T), 1)) for w in ([.5, .5, 0.], [0., .5, .5], [.5, 0., .5])])
    sp = part[S[:, 0]]
    push = np.zeros(len(P0))
    _, wd = weld(P0)                                       # จุดซ้ำตำแหน่ง (ขอบสี/ลาย) ขยับพร้อมกัน
    E = np.unique(np.sort(np.vstack([wd[F[:, [0, 1]]], wd[F[:, [1, 2]]], wd[F[:, [2, 0]]]]), axis=1), axis=0)
    nw = int(wd.max()) + 1
    Pw, Nw, cw = np.zeros((nw, 3)), np.zeros((nw, 3)), np.full(nw, np.inf)
    Pw[wd] = P0
    np.add.at(Nw, wd, N)
    np.minimum.at(cw, wd, np.where(can, cap, 0.0))
    for _ in range(4):                                     # ทิศกด: นอร์มอลเฉลี่ยกับรอบข้าง (รอยยับไม่ทำให้จุดไขว้กัน)
        M = Nw.copy()
        np.add.at(M, E[:, 0], Nw[E[:, 1]])
        np.add.at(M, E[:, 1], Nw[E[:, 0]])
        Nw = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)
    D, el = Nw[wd], np.linalg.norm(Pw[E[:, 0]] - Pw[E[:, 1]], axis=1) * TUCK_SLOPE
    left, first = 0, 0.0
    todo = {(i, pt): np.flatnonzero(sp == pt).tolist() for i in [None] + list(frames) for pt in sorted({g[4] for g in big})}
    for rnd in range(rounds):
        need, soft = np.zeros(len(P0)), np.zeros(len(P0))  # soft = ใต้เกราะไหล่: กดได้น้อย แขนเสื้อที่ลอดออกมาไม่คอด
        P = P0 - D * push[:, None]
        left = 0
        for i in [None] + list(frames):
            if not any(v for (f, _), v in todo.items() if f == i):
                continue
            Q = P if i is None else poses.skin(P, B, Wt, i)
            if i is None:
                Nq = N
            else:
                M = np.einsum("nk,nkc->nc", Wt, poses.M[i][B])
                Nq = M[:, 0:3] * N[:, :1] + M[:, 3:6] * N[:, 1:2] + M[:, 6:9] * N[:, 2:3]
                Nq /= np.linalg.norm(Nq, axis=1, keepdims=True)
            X = np.einsum("nk,nkc->nc", A, Q[S])
            Y = np.einsum("nk,nkc->nc", A, Nq[S])
            Y /= np.maximum(np.linalg.norm(Y, axis=1, keepdims=True), 1e-9)
            for pt in sorted({g[4] for g in big}):
                if not todo[i, pt]:
                    continue
                vs, fs, o, out, sh = [], [], 0, [], []
                for g in big:
                    if g[4] == pt:
                        V = g[0] if i is None else poses.skin(g[0], g[2], g[3], i)
                        vs += V.tolist()
                        fs += (g[1] + o).tolist()
                        sh += [g[5]] * len(g[1])
                        o += len(V)
                cast = BVHTree.FromPolygons(vs, fs).ray_cast
                for j in todo[i, pt]:
                    nn = Vector(Y[j])
                    hit, fn, t, d = cast(Vector(X[j]), -nn, 0.05)
                    if hit is not None and fn.dot(nn) > 0.35:
                        left += 1
                        out.append(j)
                        w = soft if sh[t] else need
                        for q in S[j]:
                            if d > w[q]:
                                w[q] = d
                todo[i, pt] = out                          # ผ้าถูกกดเข้าอย่างเดียว: รอบถัดไปดูเฉพาะที่ยังโผล่
        first = max(first, float(need.max()))
        if not (need.any() or soft.any()):
            break
        pw, mm = np.zeros(nw), TUCK_MM / 1000.0
        np.maximum.at(pw, wd, np.maximum(np.where(need > 0, push + need + mm, push),
                                         np.where(soft > 0, np.minimum(push + soft + mm, TUCK_UPARM / 1000.0), 0.0)))
        pw = np.minimum(pw, cw)
        for _ in range(8):                                 # รอบ ๆ ลาดเข้าหากัน (ผ้าถูกรัด) ไม่ใช่ขั้นบันได
            q = pw.copy()
            np.maximum.at(q, E[:, 0], pw[E[:, 1]] - el)
            np.maximum.at(q, E[:, 1], pw[E[:, 0]] - el)
            pw = np.minimum(q, cw)
        push = pw[wd]
    base["P"] = P0 - D * push[:, None]
    turned = (fnormals(P0, F)[0] * fnormals(base["P"], F)[0]).sum(1) < -0.1
    base["F"] = np.where(turned[:, None], F[:, ::-1], F)   # สามเหลี่ยมที่พับกลับตรงรอยรัด: หันหน้าออก (เกมวาดหน้าเดียว)
    base["turned"] = turned
    return [int((push > 0).sum()), round(first * 1000, 1), int(left), int(turned.sum())]


# ---------------- ตรา ----------------


def prism(poly, normal, depth, back):
    """แท่งจากรูปหลายเหลี่ยมนูน (ทวนเข็มเมื่อมองสวน normal) หนา depth ออกไป และจมลง back ; ไม่มีฝาหลัง (แนบเกราะ)"""
    n = len(poly)
    A, B = poly - normal * back, poly + normal * depth
    F = [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, n + j), (i, n + j, n + i)]
    return np.vstack([A, B]), np.array(F, np.int64)


def chevron(parts, kit_comps, piece):
    """บั้งเรียบแทนตราเดิม: แถบสองแถบพบกันตรงกลาง กว้างราว 0.62 ของตราเดิม วางบนผิวเกราะตรงนั้น"""
    V = np.vstack([p[0] for p in parts])
    W = np.vstack([p[1] for p in parts])
    lo, hi = V.min(0), V.max(0)
    w, h = (hi[0] - lo[0]) * 0.31, (hi[1] - lo[1])
    cy = (hi[1] + lo[1]) * 0.5
    host = np.vstack([c["V"] for c in kit_comps if c["piece"] == piece and c["size"] > 0.1])
    HF, off = [], 0
    for c in kit_comps:
        if c["piece"] == piece and c["size"] > 0.1:
            HF.append(c["F"] + off)
            off += len(c["V"])
    bvh = BVHTree.FromPolygons([tuple(p) for p in host], [tuple(int(i) for i in f) for f in np.vstack(HF)])

    def on(x, y):
        hit, nrm, _, _ = bvh.ray_cast(Vector((x, y, 1.0)), Vector((0, 0, -1.0)))
        return np.array(hit), np.array(nrm)
    arm, rise = w, h * 0.42                              # ครึ่งความกว้าง ; ปลายล่างต่ำกว่ายอด
    th = h * 0.36
    Vs, Fs, n = [], [], 0
    for s in (1.0, -1.0):
        q = np.array([[0.0, cy + rise], [0.0, cy + rise - th], [s * arm, cy - rise - th * 0.5 + th * 0.3], [s * arm, cy - rise + th * 0.8]])
        if s > 0:
            pass
        else:
            q = q[::-1]
        pts = [on(x, y) for x, y in q]
        poly = np.array([p[0] for p in pts])
        nr = np.array([p[1] for p in pts]).mean(0)
        nr /= np.linalg.norm(nr)
        if np.dot(np.cross(poly[1] - poly[0], poly[2] - poly[0]), nr) < 0:
            poly = poly[::-1]
        a, f = prism(poly, nr, 0.0035, 0.002)
        Vs.append(a)
        Fs.append(f + n)
        n += len(a)
    V2, F2 = np.vstack(Vs), np.vstack(Fs)
    d, i = cKDTree(V).query(V2, k=min(4, len(V)))
    ww = 1.0 / np.maximum(d, 1e-4)
    W2 = np.einsum("nk,nkb->nb", ww / ww.sum(1, keepdims=True), W[i])
    return {"piece": piece, "V": V2, "F": F2, "LN": None, "W": W2, "cls": CLS["metal"], "reg": REG["trim"],
            "rgb": np.array([215, 160, 80]) / 255.0, "size": float(2 * w), "area": float(fnormals(V2, F2)[1].sum()),
            "open": 8, "soft": False, "rivet": False, "badge": True}


def body_part(bone):
    """ส่วนร่างกายของกระดูก (= SoldierFigure.body_part)"""
    if bone.startswith(("neck", "head")):
        return 1
    side = 0 if bone.endswith("L") else 1
    if bone.startswith(("shoulder", "uparm", "elbow", "wrist", "hand")):
        return 2 + side
    if bone.startswith(("hip", "knee", "ankle", "toe", "heel")):
        return 4 + side
    return 0


# ระดับ: ขนาดต่ำสุดของชิ้นที่เก็บ (ม.) ; วงใหญ่ (จุดต่อวง, จำนวนวง) ของแผ่นใหญ่ โดม ปลอก ; จุดต่อวงของจาน/แถบ
HELMET = 0.279                                             # ม. หมวกของร่างหลัก (ชุดของร่างอื่นคือชุดเดียวกันย่อ/ขยาย)
KEEP = {"hi": 0.0, "mid": 0.018, "lo": 0.045, "min": 0.085}
SHELL = {"hi": (99, 99), "mid": (12, 5), "lo": (8, 3), "min": (6, 3)}
LINER = {"hi": (99, 99), "mid": (12, 4), "lo": (8, 2), "min": (6, 2)}
DOME = {"hi": (99, 99), "mid": (16, 5), "lo": (12, 4), "min": (8, 3)}
DISC = {"hi": 99, "mid": 12, "lo": 8, "min": 6}


def lod(c, lv):
    """ชิ้น c ที่ระดับ lv -> (จุด, สามเหลี่ยม, น้ำหนัก, ใช้นอร์มอลเดิม) ; None = ไม่มีในระดับนี้"""
    V, F, W = c["V"], c["F"], c["W"]
    if c["rivet"]:
        return (V, F, W, True) if lv == "hi" else None
    if c.get("badge"):
        return V, F if lv != "min" else F[(F % 8 >= 4).all(1)], W, False      # min: หน้าบั้งแผ่นเดียว
    if c["rel"] < KEEP[lv] or lv == "lo" and c["piece"] == "Kit_01_Helmet" and c["cls"] == CLS["undersuit"] and 0.1 < c["rel"] < 0.14:
        return None                                        # lo: ยางรองครอบหู (อยู่ในครอบหู)
    if lv == "min" and ((c["cls"] in (CLS["undersuit"], CLS["leather"]) and (c["rel"] < 0.14 or c["piece"] == "Kit_03_Guards" and c["bp"] in (2, 3)))
                        or np.allclose(c["rgb"] * 255, (140, 133, 100), atol=1)):
        return None                                        # ยางรอง สายหนังเล็ก ฝากระเป๋า: กลืนกับชิ้นหลักในระดับต่ำสุด
    lf = c.get("loft") or Loft(V, F)
    c["loft"] = lf
    if not lf.ok:
        return (V, F, W, True) if lv in ("hi", "mid") else None
    X = np.concatenate([V, W], 1)[lf.R]
    d = np.sort(np.ptp(V, axis=0))
    if (lf.n, lf.s) == (8, 3):
        if lv == "hi" and c["size"] > 0.075:
            return V, F, W, True
        four = lv in ("lo", "min") and not (c["cls"] == CLS["undersuit"] and c["bp"] in (4, 5)) or (lv == "hi" and d[0] < 0.0055) or (lv == "mid" and c["size"] <= 0.075)
        Y = lf.box(X, four)
        if lv in ("lo", "min") and not four and c["cls"] == CLS["undersuit"] and c["size"] > 0.1:
            o = Y[:, :, :3].mean((0, 1))                    # ยางรองสนับเข่า: เล็กกว่าแผ่นที่ลดเหลี่ยมแล้ว
            Y[:, :, :3] = o + (Y[:, :, :3] - o) * 0.92
    elif lf.s == 1:
        if lv == "hi":
            return V, F, W, True
        Y = lf.thin(X, DISC[lv], 2)
    else:
        if lv == "hi":
            return V, F, W, True
        if lv == "lo" and c["cls"] == CLS["undersuit"] and c["bp"] in (2, 3):
            return None                                    # ซับในเกราะไหล่: โผล่พ้นโดมที่เหลือแปดเหลี่ยม
        m, r = (DOME if lf.n >= 20 and lf.s > 4 else LINER if c["cls"] == CLS["undersuit"] or not lf.caps else SHELL)[lv]
        if not lf.caps:                                    # ปกเกราะเปิดหัวท้าย: ผนังในต้องอยู่ (มองลงคอเสื้อเห็น)
            r = 5 if lf.s >= 4 else {"mid": 4, "lo": 4, "min": 3}[lv]
            m = {"mid": 18, "lo": 12, "min": 9}[lv]         # วงแคบกว่านี้คอเสื้อโผล่ทะลุปก
        if (lf.n, lf.s) == (12, 3) and lv in ("lo", "min"):  # แผ่นสนับเข่า: มุมมนครบ (lo) / มุมละสองจุด (min) ไม่งั้นมุมยางรองโผล่
            X = X if lv == "lo" else X[:, [0, 2, 3, 5, 6, 8, 9, 11]]
            Y = X[[0, 1, 3] if r == 3 else slice(None)]
        else:
            Y = lf.thin(X, m, r)
    Z, G = lf.build(Y)
    return Z[:, :3], G, Z[:, 3:], False


def twins(pieces, bones):
    """ชิ้นขวาที่เป็นเงากระจกของชิ้นซ้าย: ใช้เมชของชิ้นซ้ายกลับด้าน (ซ้าย-ขวาเท่ากันพอดีทุกระดับ)"""
    sw = np.array([bones.index(b[:-1] + {"L": "R", "R": "L"}[b[-1]]) if b[-1] in "LR" else i for i, b in enumerate(bones)])
    for c in pieces:
        if c["V"][:, 0].max() >= 0:
            continue
        Q = c["V"] * [-1.0, 1.0, 1.0]
        for d in pieces:
            if d["V"][:, 0].min() > 0 and len(d["V"]) == len(Q) and d["cls"] == c["cls"] and np.allclose(d["rgb"], c["rgb"]) \
                    and cKDTree(d["V"]).query(Q)[0].max() < 5e-4:
                c["twin"] = d
                break
    return sw


def shells(pieces, lv):
    """ผิวของแผ่นใหญ่ (วงหลายชั้น) ระดับ lv ต่อชิ้นส่วนไฟล์: ใช้ดูว่าชิ้นเล็กที่วางบนแผ่นจมหรือไม่"""
    out = {}
    for piece in ("Kit_01_Helmet", "Kit_02_Cuirass", "Kit_03_Guards"):
        vs, fs, o = [], [], 0
        for c in pieces:
            lf = c.get("loft")
            if c["piece"] != piece or lf is None or not lf.ok or lf.s < 2 or (lf.n, lf.s) == (8, 3):
                continue
            r = lod(c, lv)
            if r is None:
                continue
            vs += [tuple(p) for p in r[0].tolist()]
            fs += [tuple(int(i) + o for i in f) for f in r[1]]
            o += len(r[0])
        out[piece] = BVHTree.FromPolygons(vs, fs)
    return out


def proud(c, V, full, low):
    """ชิ้นเล็กบนแผ่นที่ลดเหลี่ยมแล้ว: ยกออกเท่าที่แผ่นเหลี่ยมหยาบกลืนมัน (เทียบกับระดับเต็ม) ; แผ่นยื่นได้ไม่เกิน 1.5 ซม."""
    f, w = full[c["piece"]], low[c["piece"]]
    n = np.zeros(3)
    push = 0.0
    for p in V:
        h, nn, _, _ = f.find_nearest(Vector(p))
        a = (Vector(p) - h).dot(nn)
        if a > 0.0008:
            h2, n2, _, _ = w.find_nearest(Vector(p))
            b = (Vector(p) - h2).dot(n2)
            n += np.array(n2)
            push = max(push, min(a, 0.004) - b)
    if push <= 0 or np.linalg.norm(n) < 1e-6:
        return V
    return V + n / np.linalg.norm(n) * min(push, 0.015)


def top4(W):
    i = np.argsort(-W, axis=1, kind="stable")[:, :4]
    w = np.take_along_axis(W, i, axis=1)
    w[w < 0.004] = 0.0
    w /= w.sum(1, keepdims=True)
    return np.where(w > 0, i, 0), w


# ---------------- ลายผ้า / รอยสึก ----------------

def detail_image(src, size=512):
    """ภาพลายสองช่อง (ต่อเนื่องทุกขอบ): ช่องแรก = ผ้าลายพราง ช่องสอง = รอยสึกของเกราะ ; ค่า = ความสว่าง / ค่าเฉลี่ย × 0.75
    คืน (ภาพ size×size×2 ค่า 0..1, สีเฉลี่ย sRGB ของแต่ละช่อง)"""
    out, mean = [], []
    for key in ("weave", "shell"):
        name = [k for k in src.files if k.startswith("image/") and key in k][0]
        im = linear(src[name].astype(float))
        n = im.shape[0]
        x = (np.arange(size) + 0.5) * n / size - 0.5
        i0 = np.floor(x).astype(int)
        f = (x - i0)[:, None, None]
        row = im[i0 % n] * (1 - f) + im[(i0 + 1) % n] * f
        g = (x - i0)[None, :, None]
        im = row[:, i0 % n] * (1 - g) + row[:, (i0 + 1) % n] * g
        m = srgb(im.mean((0, 1)))
        lum = srgb(im @ np.array([0.30, 0.59, 0.11]))
        lum = 1.0 + (lum / lum.mean() - 1.0) * (CAMO if key == "weave" else 1.0)
        out.append(np.clip(lum * 0.75, 0, 1))
        mean.append(m)
    return np.dstack(out), np.array(mean)


def sample(img, uv):
    """ค่าลายที่ uv (เกลี่ยวง ~1.5 ซม.: สีต่อจุดยอดของ lo/min)"""
    n = img.shape[0]
    acc = np.zeros((len(uv), 2))
    k = 0
    for du in np.linspace(-0.02, 0.02, 5):
        for dv in np.linspace(-0.02, 0.02, 5):
            i = np.floor((uv + (du, dv)) * n).astype(int) % n
            acc += img[i[:, 1], i[:, 0]]
            k += 1
    return acc / k / 0.75


def box_axis(N):
    return np.argmax(np.abs(N) * np.array([1.0, 0.85, 1.0]), axis=1)


def box_uv(P, ax, s):
    """พิกัดลายแบบกล่อง (ท่าผูก): แกนที่หน้าหันไปมากสุดกำหนดสองแกนที่เหลือ"""
    u = np.where(ax == 0, P[:, 2], P[:, 0]) * s
    v = np.where(ax == 1, P[:, 2], P[:, 1]) * s
    return np.c_[u + ax * 0.37, -v + ax * 0.21]


def dome_uv(c, P):
    """พิกัดลายของโดม (หมวก เกราะไหล่): คลี่จากยอดออกไปรอบตัว ไม่มีรอยต่อ (แบบกล่องทิ้งขอบสี่เหลี่ยมบนโดม) ; None = ไม่ใช่โดม"""
    lf = c.get("loft")
    if c["cls"] != CLS["plate"] or c["piece"] == "Kit_02_Cuirass" or lf is None or not lf.ok or lf.n < 16 or lf.s < 5:
        return None
    R = c["V"][lf.R]
    m = R.mean(1)
    r = np.linalg.norm(R - m[:, None], axis=2).mean(1)
    top, rim = (0, -1) if r[0] < r[-1] else (-1, 0)
    ax = m[top] - m[rim]
    T = np.linalg.norm(ax)
    ax, H = ax / T, r.max()
    e = np.cross(ax, [0.0, 0.0, 1.0])
    e /= np.linalg.norm(e)
    f = np.cross(ax, e)
    d = P - m[rim]
    t = np.maximum(d @ ax, 0) / T
    x, y = d @ e, d @ f
    h = np.maximum(np.hypot(x, y), 1e-9)
    q = np.arctan2(h / H, t) * np.sqrt((H * H + T * T) / 2) / h
    return np.c_[x * q, y * q] * UV_GEAR + 0.5


# ---------------- ชุดต่อระดับ ----------------

def match_shirt(src, uni, bones):
    """จุดเสื้อของไฟล์ (กดเข้าใต้เกราะ: ย้ายเฉพาะ x z) -> จุดเดิมของชุดสนาม hi ; คืน (จุดเดิม, ระยะย้าย)"""
    P, W = uni["pos"].astype(float), np.zeros((len(uni["pos"]), len(bones)))
    np.add.at(W, (np.arange(len(P))[:, None], uni["bones"]), uni["weights"])
    sb = [bones.index(b) for b in src["bones"]]
    v = src["Shirt/v"]
    w = np.zeros((len(v), len(bones)))
    w[:, sb] = src["Shirt/w"]
    m = np.flatnonzero(np.round(uni["cus"][:, 1]) == REG["shirt"])
    key = np.c_[P[m, 1] * 40.0, W[m] * 2.0, P[m][:, [0, 2]] * 1.0]
    d, i = cKDTree(key).query(np.c_[v[:, 1] * 40.0, w * 2.0, v[:, [0, 2]] * 1.0])
    ok = np.abs(P[m[i], 1] - v[:, 1]) < 2e-4
    D = np.zeros((len(P), 3))
    D[m[i[ok]]] = v[ok] - P[m[i[ok]]]
    return P[m], D[m], float(ok.mean())


def source_check(src, uni, bones):
    """ไฟล์ที่ส่งกลับมายังเป็นร่างของเกมไหม (ไม่นับ Kit_* และเสื้อซึ่งกดเข้าใต้เกราะ): จุดเดิมต้องอยู่ที่เดิมและน้ำหนักเดิม ;
    จุดที่เหลือ = จุดบนแนวตัดที่ตัวส่งออก .blend เพิ่มไว้ ต้องอยู่บนผิวเดิม ; ชุดใช้เมชและน้ำหนักของเกมเสมอ ไฟล์ที่ไม่ตรง = หยุด"""
    W = np.zeros((len(uni["pos"]), len(bones)))
    np.add.at(W, (np.arange(len(W))[:, None], uni["bones"]), uni["weights"])
    tree, sb = cKDTree(uni["pos"]), [bones.index(b) for b in src["bones"]]
    skin = BVHTree.FromPolygons([tuple(p) for p in uni["pos"].tolist()], [tuple(f) for f in uni["idx"].tolist()])
    dw, off, n, same = 0.0, [], 0, 0
    for k in src["names"]:
        if str(k).startswith("Kit_") or k == "Shirt":
            continue
        v = src["%s/v" % k]
        d, i = tree.query(v, k=4)                          # จุดซ้ำตำแหน่ง (ขอบผ้า): เทียบกับตัวที่น้ำหนักใกล้สุด
        w = np.zeros((len(d), len(bones)))
        w[:, sb] = src["%s/w" % k]
        e = np.where(d < d[:, :1] + 1e-5, np.abs(W[i] - w[:, None]).max(2), np.inf).min(1)
        m = d[:, 0] < 1e-4
        n, same = n + len(m), same + int(m.sum())
        dw = max(dw, float(e[m].max()) if m.any() else 0.0)
        off += [0.0] * int(m.sum()) + [skin.find_nearest(Vector(p))[3] for p in v[~m]]
    off = float(np.percentile(off, 99))
    return {"verts": n, "same": same, "weight_diff": round(dw, 4), "off_mm": round(off * 1000, 2), "bones": len(sb),
            "pass": bool(same >= 0.8 * n and dw < 0.01 and off < 0.002)}


def transfer(A, X, B, k=4):
    d, i = cKDTree(A).query(B, k=k)
    w = 1.0 / np.maximum(d, 1e-5) ** 2
    return np.einsum("nk,nk...->n...", w / w.sum(1, keepdims=True), X[i])


def cloth(src, uni_hi, uni, bones, lv, mean, press):
    """ตัวตั้ง: ชุดสนามระดับเดียวกัน สีของไฟล์ ถุงมือ หน้า/ผมของไฟล์ ผ้าใต้เกราะกดเข้า"""
    P, F = uni["pos"].astype(float).copy(), uni["idx"][:, ::-1].astype(np.int64)
    C, cus = uni["col"][:, :3].astype(float).copy(), uni["cus"].astype(float).copy()
    reg, cls, part = np.round(cus[:, 1]).astype(int), np.round(cus[:, 0]).astype(int), np.round(cus[:, 3]).astype(int)
    tints = {str(m): t for m, t in zip(src["mats"], src["tint"])}
    for r, key in TINT.items():
        t = [v for m, v in tints.items() if m.endswith(key)][0]
        k = 0 if r in (1, 2, 3) else 1
        C[reg == r] = C[reg == r] / np.array(UNIFORM[r]) * srgb(t) * mean[k] * GAIN
    # หน้า คอ ผม: สีของไฟล์ที่จุดเดียวกัน (hi) ; ระดับอื่น = สีเดิม × อัตราที่เปลี่ยนของจุด hi ใกล้สุด
    head = (cls == 0) & (part <= 1)
    hv, hc = [], []
    for k in ("Head_Neck", "Hair"):
        if k + "/v" in src.files:
            hv.append(src[k + "/v"][src[k + "/lv"]])
            hc.append(src[k + "/col"])
    hv, hc = np.vstack(hv), np.vstack(hc)
    d, i = cKDTree(uni_hi["pos"]).query(hv)
    ok = d < 5e-5
    new = uni_hi["col"][:, :3].astype(float).copy()
    new[i[ok]] = hc[ok]
    hh = np.flatnonzero((np.round(uni_hi["cus"][:, 0]) == 0) & (np.round(uni_hi["cus"][:, 3]) <= 1))
    if lv == "hi":
        C[head] = new[head]
    else:
        C[head] = np.clip(C[head] + transfer(uni_hi["pos"][hh], new[hh] - uni_hi["col"][hh, :3], P[head]), 0, 1)
    # ถุงมือ = ผิวมือเดิม: สีหนังของไฟล์ × เงาซอกนิ้วเดิม
    hand = (cls == 0) & (part >= 2)
    lum = C[hand] @ np.array([0.30, 0.59, 0.11])
    ao = np.clip(lum / np.percentile(lum, 70), 0.60, 1.08)
    C[hand] = (src["Hands/col"].mean(0) * mean[0])[None] * ao[:, None]
    cus[hand, 0], cus[hand, 1], cus[hand, 2] = CLS["webbing"], REG["gloves"], 0.0
    # ผ้าใต้เกราะ: กดเข้าตามไฟล์
    sm = reg == REG["shirt"]
    P[sm] += transfer(press[0], press[1], uni["pos"][sm].astype(float))
    face = uni["face"].astype(float).copy() if "face" in uni else None
    if face is not None:
        face[part != 1] = NO_FACE
    return {"P": P, "F": F, "N": uni["nrm"].astype(float).copy(), "C": C, "cus": cus, "B": uni["bones"].astype(np.int64),
            "Wt": uni["weights"].astype(float), "face": face, "comp": np.full(len(F), -1), "duv": np.full((len(P), 2), np.nan)}


def gear_mesh(pieces, lv, bones, mean, sw):
    """ชิ้นเกราะของระดับนี้ต่อเป็นเมชเดียว (จุดแยกตามนอร์มอล)"""
    acc = {k: [] for k in ("P", "N", "C", "cus", "B", "Wt", "F", "comp", "duv")}
    n = 0
    stat = []
    for c in pieces:
        lod(c, lv)                                         # อ่านวงของทุกชิ้นก่อน (c["loft"])
    full, low = (shells(pieces, "hi"), shells(pieces, lv)) if lv != "hi" else (None, None)
    for ci, c in enumerate(pieces):
        r = lod(c.get("twin", c), lv)
        if r is None:
            stat.append(0)
            continue
        V, F, W, own = r
        if "twin" in c:
            c = c["twin"]
        lf = c.get("loft")
        if full is not None and c["size"] < 0.2 and np.ptp(c["V"], axis=0).min() < 0.022 and (c.get("badge") or lf is not None and lf.ok and (lf.s == 1 or (lf.n, lf.s) == (8, 3))):
            V = proud(c, V, full, low)
        LN = c["VN"][F] if "VN" in c else c["LN"] if own and c["LN"] is not None else corner_normals(V, F, 40.0 if lv in ("hi", "mid") else 55.0)
        stat.append(len(F))
        key = np.c_[F.ravel(), np.round(LN.reshape(-1, 3) * 200).astype(np.int64)]
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        vi = F.ravel()[first]
        N = LN.reshape(-1, 3)[first]
        B, wt = top4(W[vi])
        X = V[vi]
        uv = dome_uv(c, X)
        acc["duv"].append(np.full((len(X), 2), np.nan) if uv is None else uv)
        if "twin" in pieces[ci]:
            X, N, F = X * [-1.0, 1.0, 1.0], N * [-1.0, 1.0, 1.0], F[:, ::-1]
            inv = inv.reshape(-1, 3)[:, ::-1]
            B, wt = top4(W[vi][:, sw])
        cus = np.tile([float(c["cls"]), float(c["reg"]), 0.0, float(pieces[ci]["bp"])], (len(vi), 1))
        k = 0 if c["cls"] in WOVEN else 1
        acc["P"].append(X)
        acc["N"].append(N / np.linalg.norm(N, axis=1, keepdims=True))
        acc["C"].append(np.tile(np.asarray(c["rgb"]) * mean[k] * GAIN, (len(vi), 1)))
        acc["cus"].append(cus)
        acc["B"].append(B)
        acc["Wt"].append(wt)
        acc["F"].append(inv.ravel().reshape(-1, 3) + n)
        acc["comp"].append(np.full(len(F), ci))
        n += len(vi)
    out = {k: np.concatenate(v) for k, v in acc.items()}
    out["stat"] = stat
    return out


def join(a, b):
    n = len(a["P"])
    m = {k: np.concatenate([a[k], b[k]]) for k in ("P", "N", "C", "cus", "B", "Wt", "comp", "duv")}
    m["F"] = np.vstack([a["F"], b["F"] + n])
    m["face"] = None if a["face"] is None else np.vstack([a["face"], np.tile(NO_FACE, (len(b["P"]), 1))])
    return m


def pack(m, lv, img):
    """ใส่ UV (hi/mid แยกจุดที่แกนลายเปลี่ยน) หรือย้อมลายลงจุดยอด (lo/min) แล้วทิ้งจุดที่ไม่ใช้"""
    F = m["F"]
    fn, _ = fnormals(m["P"], F)
    ax = box_axis(fn)
    cls = np.round(m["cus"][:, 0]).astype(int)
    s = np.where(np.isin(np.round(m["cus"][:, 1]).astype(int), (1, 2)), UV_CLOTH, UV_GEAR)
    if lv in ("hi", "mid"):
        own = ~np.isnan(m["duv"][:, 0])                                 # โดม: พิกัดของตัวเอง
        plain = np.isin(cls, (0, 7)) | own                              # ผิว/ผม: ไม่มีลาย ไม่ต้องแยก
        a = np.where(plain[F], 0, ax[:, None])
        key = F.ravel() * 3 + a.ravel()
        uq, inv = np.unique(key, return_inverse=True)
        vi, va = uq // 3, uq % 3
        out = {k: m[k][vi] for k in ("P", "N", "C", "cus", "B", "Wt")}
        out["face"] = m["face"][vi]
        out["uv"] = np.where(own[vi][:, None], m["duv"][vi], np.where(plain[vi][:, None], 0.0, box_uv(m["P"][vi], va, s[vi])))
        out["F"] = inv.ravel().reshape(-1, 3)
    else:
        used, inv = np.unique(F, return_inverse=True)
        out = {k: m[k][used] for k in ("P", "N", "C", "cus", "B", "Wt")}
        out["face"] = None if m["face"] is None else m["face"][used]
        out["F"] = inv.ravel().reshape(-1, 3)
        va = box_axis(out["N"])
        duv = m["duv"][used]
        d = sample(img, np.where(np.isnan(duv), box_uv(out["P"], va, s[used]), duv))
        c2 = cls[used]
        t = np.where(np.isin(c2, WOVEN), d[:, 0], d[:, 1])
        t = np.where(np.isin(c2, (0, 7)), 1.0, t)
        out["C"] = out["C"] * t[:, None]
        out["uv"] = None
    out["C"] = np.clip(out["C"], 0, 1)
    out["comp"] = m["comp"]
    return out


# ---------------- ท่าของเกม ----------------

class Poses:
    def __init__(self, work, tag):
        self.info = json.load(open(os.path.join(work, "game_%s.json" % tag)))
        a = np.fromfile(os.path.join(work, "pose_%s.bin" % tag), "<f4").astype(float).reshape(-1, len(self.info["bones"]), 12)
        self.M, self.clip, o = a, {}, 0
        for n, c in self.info["clips"]:
            self.clip[n] = (o, int(c))
            o += int(c)
        self.n = o                                         # เฟรมของคลิป ; ต่อจากนั้น = ท่าอ่อนปวกเปียก (ล้มตามฟิสิกส์ hi/mid)
        self.limp = list(range(o, o + int(self.info.get("limp", 0))))

    def skin(self, P, B, W, i):
        M = self.M[i]
        T = np.einsum("nk,nkc->nc", W, M[B])
        return T[:, 0:3] * P[:, :1] + T[:, 3:6] * P[:, 1:2] + T[:, 6:9] * P[:, 2:3] + T[:, 9:12]

    def pick(self, per):
        """เฟรมตัวแทน: per เฟรมต่อท่า (หัว-ท้ายเสมอ) เรียงให้ท่าที่ต่างกันมากมาก่อน"""
        out = []
        for k in range(per):
            for n, (o, c) in self.clip.items():
                f = o + int(round((c - 1) * k / max(per - 1, 1)))
                if f not in out:
                    out.append(f)
        return out

    def name(self, i):
        for n, (o, c) in self.clip.items():
            if o <= i < o + c:
                return "%s %.2f s" % (n, (i - o) * 2 / 30.0)
        return "?"


def sphere(n):
    i = np.arange(n) + 0.5
    ph, th = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** 0.5) * i
    return np.c_[np.cos(th) * np.sin(ph), np.cos(ph), np.sin(th) * np.sin(ph)]


def visible(m, poses, frames, todo=None, far=0.6, ndir=60):
    """ต่อสามเหลี่ยม: จำนวนท่าใน frames ที่มีรังสีจากผิวออกไปไกลกว่า far โดยไม่ชนด้านหน้าของอะไร (= คนนอกมองเห็นได้)
    ด้านหลังของผิวไม่บัง (เกมไม่วาดด้านหลัง) ; todo = เฉพาะสามเหลี่ยมนี้ (m["F"] ที่ไม่อยู่ใน todo ยังบัง)"""
    F, P = m["F"], m["P"]
    hits = np.zeros(len(F), int)
    todo = np.arange(len(F)) if todo is None else todo
    D = sphere(ndir)
    grid = {}
    for k in range(1, 9):                                  # จุดตัวอย่างในสามเหลี่ยม: ชิ้นใหญ่ใช้จุดถี่ขึ้น (~2 ซม.)
        g = [((i + 0.12) / (k + 0.36), (j + 0.12) / (k + 0.36)) for i in range(k + 1) for j in range(k + 1 - i)]
        grid[k] = np.array([(1 - a - b, a, b) for a, b in g])
    big = np.clip(np.ceil(np.sqrt(2 * fnormals(P, F)[1]) / 0.022), 1, 8).astype(int)
    hide = m.get("hide", np.ones(len(F), bool))            # สามเหลี่ยมที่นับเป็นสิ่งบัง
    poly = [tuple(f) for f in F[hide].tolist()]
    last = {}
    for turn, fi in enumerate(frames):
        V = P if fi is None else poses.skin(P, m["B"], m["Wt"], fi)
        bvh = BVHTree.FromPolygons([tuple(p) for p in V.tolist()], poly)
        fn, _ = fnormals(V, F)
        T = V[F]
        cast = bvh.ray_cast

        def free(o, d):
            go = far
            for _ in range(6):
                h, n, _, t = cast(o, d, go)
                if h is None:
                    return True
                if n.dot(d) > 0:
                    return False
                o, go = h + d * 0.0004, go - t - 0.0004    # ด้านหลังของผิว: มองทะลุ
                if go <= 0:
                    return True
            return False

        for t in todo.tolist():
            n = fn[t]
            org = grid[big[t]] @ T[t] + n * 0.0006
            if t in last:                                  # ทิศที่เห็นในท่าก่อนหน้า มักยังเห็น
                j, k = last[t]
                if D[k] @ n > 0.08 and free(Vector(org[j]), Vector(D[k])):
                    hits[t] += 1
                    continue
            ks = np.flatnonzero(D @ n > 0.08)
            done = False
            st = 1 if len(org) <= 3 else 2 if len(org) <= 10 else 4
            for j in range(turn % st, len(org), st):       # จุดและทิศหมุนเวียนต่อท่า: ช่องที่เปิดค้างถูกพบในท่าถัด ๆ ไป
                o = Vector(org[j])
                for k in ks[(j + turn) % 5::5].tolist():
                    if free(o, Vector(D[k])):
                        hits[t] += 1
                        last[t] = (j, k)
                        done = True
                        break
                if done:
                    break
    return hits


def grow(F, keep, can, welded, room):
    """เผื่อขอบ: เพิ่มเพื่อนบ้านของสามเหลี่ยมที่เห็น (ใช้จุดร่วมกัน) เท่าที่งบเหลือ room ; คนที่ใช้จุดร่วมมากสุดก่อน"""
    f = welded[F]
    v = np.zeros(f.max() + 1, bool)
    v[f[keep & can]] = True
    n = np.where(can & ~keep, v[f].sum(1), 0)
    o = np.argsort(-n, kind="stable")
    o = o[n[o] > 0][:max(room, 0)]
    out = keep.copy()
    out[o] = True
    return out


def put_back(keep, see, hole, ar, lim):
    """คืนสามเหลี่ยมที่กลายเป็นรูในท่าตรวจ (เห็นบ่อย/ใหญ่ก่อน) โดยแลกกับที่เผื่อขอบไว้ ; แก้ keep ในที่"""
    back = np.flatnonzero(hole)
    back = back[np.argsort(-hole[back] * ar[back], kind="stable")]
    spare = np.flatnonzero(keep & ~see)
    need = max(0, len(back) + int(keep.sum()) - lim)
    if need:
        keep[spare[::-1][:need]] = False
    keep[back[:max(lim - int(keep.sum()), 0)]] = True
    return back


# ---------------- เกต ----------------

SHARE_MAX = 0.12           # แผ่นแข็ง: ด้านนอกที่จมใต้ผ้า/ผิวของส่วนเดียวกันเกิน 3 มม. ได้ไม่เกินส่วนนี้ของพื้นที่ (ขอบแผ่นลงร่องข้อพับ)
DEEP_MM, DEEP_HELMET = 8.0, 25.0   # หน้าของแผ่นที่ไม่ติดขอบ จมได้ไม่เกินนี้ (มม.) ; หมวก: ท้ายทอยตอนหงายหน้าสุดในท่าล้ม
HOLES_MAX = 60             # สามเหลี่ยมที่ตัดแล้วกลับเห็นในท่าที่ไม่ได้ใช้เลือก (ก่อนคืน) ; มากกว่านี้ = เลือกท่าน้อยไป
SOLE_MM = 1.5


def posed(pieces, base, poses, step=3):
    """ทุก step เฟรมที่บันทึก (2/30 วิ) ของทุกคลิป ระดับเต็ม: แผ่นแข็งแต่ละแผ่นกับผ้า/ผิวของส่วนร่างกายเดียวกัน
    share = สัดส่วนพื้นที่ด้านนอกที่จมเกิน 3 มม. ; deep = จมลึกสุดของกลางแผ่น (หน้าที่เพื่อนบ้านทุกหน้าอยู่นอกตัวในท่าผูก)
    + arms = จุดแขน/มือที่ลึกสุดในเกราะลำตัว (คลิปทำไว้กับตัวที่ไม่ใส่เกราะ) เทียบกับในเสื้อเดิม"""
    F, part = base["F"], np.round(base["cus"][:, 3]).astype(int)
    fp = np.where(base["turned"], -1, part[F[:, 0]])       # สามเหลี่ยมที่หันหน้าใหม่ (รอยพับใต้ขอบแผ่น) บอกด้านนอกไม่ได้
    S = [c for c in pieces if c["reg"] == REG["plate"] and c["size"] > 0.1]
    st = [dict(share=0.0, deep=0.0, at="", at2="") for _ in S]
    torso = [c for c in pieces if c["bp"] == 0 and c["cls"] == CLS["plate"] and c["size"] > 0.25]
    arm = np.flatnonzero((part == 2) | (part == 3))
    arms = [0.0, ""]
    for i in [None] + list(range(0, poses.n, step)):
        Q = base["P"] if i is None else poses.skin(base["P"], base["B"], base["Wt"], i)
        name = "bind" if i is None else poses.name(i)
        T = {}
        for k, c in enumerate(S):
            if c["bp"] not in T:
                T[c["bp"]] = BVHTree.FromPolygons([tuple(x) for x in Q.tolist()], [tuple(f) for f in F[fp == c["bp"]].tolist()])
            tr = T[c["bp"]]
            V = c["V"] if i is None else poses.skin(c["V"], *top4(c["W"]), i)
            fn, ar = fnormals(V, c["F"])
            ct = V[c["F"]].mean(1)
            d = np.zeros(len(ar))
            for t in range(len(ar)):
                h, n, _, _ = tr.ray_cast(Vector(ct[t] + fn[t] * 0.0003), Vector(fn[t]), 0.1)
                if h is not None and n.dot(Vector(fn[t])) > 0:
                    d[t] = tr.find_nearest(Vector(ct[t]))[3]
            r = st[k]
            if i is None:
                r["vis"] = d < 0.0005
                if c["bp"] == 0 and c["loft"].caps:        # ฝาบน-ล่างของวงรอบลำตัวอยู่ในตัว ไม่ใช่ด้านนอก
                    r["vis"][-2 * (c["loft"].n - 2):] = False
                bad = np.zeros(len(V), bool)
                bad[c["F"][~r["vis"]]] = True
                r["mid"] = r["vis"] & ~bad[c["F"]].any(1)
                continue
            a = float((ar * (d > 0.003) * r["vis"]).sum() / max((ar * r["vis"]).sum(), 1e-9))
            if a > r["share"]:
                r["share"], r["at"] = a, name
            m = float(np.where(r["mid"], d, 0).max())
            if m > r["deep"]:
                r["deep"], r["at2"] = m, name
        if i is not None:
            for c in torso:
                V = poses.skin(c["V"], *top4(c["W"]), i)
                H = ConvexHull(V).equations
                q = Q[arm][np.all((Q[arm] > V.min(0)) & (Q[arm] < V.max(0)), 1)]
                if len(q):
                    m = float((-(q @ H[:, :3].T + H[:, 3]).max(1)).max())
                    if m > arms[0]:
                        arms = [m, name]
    out = [{"piece": c["piece"][7:], "at_y": round(float(c["V"][:, 1].mean()), 2), "side": "LR "[0 if c["V"][:, 0].min() > 0 else 1 if c["V"][:, 0].max() < 0 else 2],
            "share_pct": round(r["share"] * 100, 1), "share_at": r["at"], "mid_mm": round(r["deep"] * 1000, 1), "mid_at": r["at2"]} for c, r in zip(S, st)]
    return {"plates": out, "frames": len(range(0, poses.n, step)), "arms_in_torso_plates_mm": round(arms[0] * 1000, 1), "arms_at": arms[1],
            "pass": all(o["share_pct"] <= SHARE_MAX * 100 and o["mid_mm"] <= (DEEP_HELMET if o["piece"] == "Helmet" else DEEP_MM) for o in out)}


def level_gates(lv, out, uni, pieces, bones, holes):
    P = out["P"].astype(np.float32)
    cus = np.round(out["cus"]).astype(int)
    g = {"budget": len(out["F"]) <= limit(lv), "soles": abs(float(P[:, 1].min())) * 1000 <= SOLE_MM,
         "custom0": bool(np.isin(cus[:, 0], list(CLS.values())).all() and np.isin(cus[:, 1], list(REG.values())).all() and np.isin(cus[:, 3], range(6)).all()),
         "weights": bool(np.abs(out["Wt"].sum(1) - 1).max() < 1e-3), "holes": holes["tris"] <= HOLES_MAX}
    if lv == "min":
        helper = [i for i, b in enumerate(bones) if b.endswith(("_halfL", "_halfR", "_twistL", "_twistR")) or b.startswith(("clavicle", "head_"))]
        g["min_bones"] = not np.isin(out["B"][out["Wt"] > 0], helper).any()
    if out["face"] is not None:
        def seam(f):
            return int((np.abs(f[:, 0] + f[:, 1] - 24.0) < 0.5).sum())
        g["mouth_seam"] = seam(out["face"]) == seam(uni["face"])
    closed, out_ok = [], []
    for c in pieces:                                       # ก่อนตัดส่วนที่มองไม่เห็น: ทุกชิ้นปิดสนิท ยกเว้นหมุด บั้ง (ฐานแนบแผ่น) และปกเกราะ (เปิดหัวท้ายแบบในไฟล์)
        r = lod(c, lv)
        if r is not None and not (c["rivet"] or c.get("badge") or c["open"]):
            closed.append(bool((edges(weld(r[0])[1][r[1]])[1] == 2).all()) if lv != "hi" else bool((edges(r[1])[1] == 2).all()))
            out_ok.append(volume(r[0], r[1]) > 0)
    g["closed"], g["outside_out"] = all(closed), all(out_ok)
    return {k: bool(v) for k, v in g.items()}


# ---------------- สร้าง ----------------

def limit(lv):
    return int(BUDGET[lv] * (1.0 - MARGIN))


def build(work, tag, levels, per):
    t0 = time.time()
    src = np.load(os.path.join(work, "src_%s.npz" % BODIES[tag]))
    poses = Poses(work, tag)
    bones = poses.info["bones"]
    hy = {str(b): float(h[1]) for b, h in zip(src["bones"], src["heads"])}
    poses.face_y = (hy["neck"] + 0.015, hy["head_browL"] + 0.012)
    img, mean = detail_image(src)
    if tag == "base":
        np.round(img * 255).astype(np.uint8).tofile(os.path.join(work, "detail.bin"))
    uni_hi = read_bin(os.path.join(work, "game_%s_outfit_uniform_hi.bin" % tag))
    A, D, frac = match_shirt(src, uni_hi, bones)
    same = source_check(src, uni_hi, bones)
    log("%-4s file against the game's body: %s ; shirt points matched %.1f %%" % (tag, same, frac * 100))
    if not same["pass"] or frac < 0.8:
        raise SystemExit("%s: the file is not the game's current body (export it again, or put the plates on that one)" % tag)
    pieces, badge = kit(src, bones)
    for piece, parts in sorted(badge.items()):
        pieces.append(chevron(parts, pieces, piece))
    for c in pieces:
        c["bp"] = body_part(bones[np.bincount(np.argmax(c["W"], 1), minlength=len(bones)).argmax()])
    for c in pieces:
        if not (c["rivet"] or c.get("badge")):
            c["loft"] = Loft(c["V"], c["F"])
    sw = twins(pieces, bones)
    rep = {"body": tag, "source": same, "levels": {}, "shirt_matched": frac, "pieces": len(pieces),
           "badge_pieces_dropped": sum(len(v) for v in badge.values())}
    for lv in levels:
        uni = read_bin(os.path.join(work, "game_%s_outfit_uniform_%s.bin" % (tag, lv)))
        base = cloth(src, uni_hi, uni, bones, lv, mean, (A, D))
        hair = under_helmet(pieces, base, lv, bones.index("head"))
        follow_boot(pieces, uni, len(bones))
        follow_knee(pieces, uni, len(bones))
        chin_strap(pieces, base, len(bones))
        tk = tuck(pieces, base, poses, poses.pick(max(per, 2)), lv)
        g = gear_mesh(pieces, lv, bones, mean, sw)
        m = join(base, g)
        n0, k0 = len(base["F"]), len(g["F"])
        train = [None] + poses.pick(per)
        seen = visible(m, poses, train)
        _, wd = weld(m["P"])
        isc = m["comp"] < 0
        ar = fnormals(m["P"], m["F"])[1]
        face_seam = np.zeros(len(m["F"]), bool) if m["face"] is None else (np.abs(m["face"][m["F"]][:, :, :2].sum(2) - 24.0) < 0.5).any(1)
        head = isc & (np.round(m["cus"][m["F"][:, 0], 3]) == 1) & (np.round(m["cus"][m["F"][:, 0], 1]) == 0)
        see = seen > 0
        if lv in ("hi", "mid"):                            # ร่างล้มตามฟิสิกส์พาข้อไปไกลกว่าคลิป: ที่เปิดให้เห็นในท่านั้นเก็บไว้ด้วย
            more = visible(m, poses, poses.limp, np.flatnonzero(~see))
            see |= more > 0
            seen = np.where(seen > 0, seen + 1000, more)
        # หน้าและรอยต่อปากอยู่ครบเสมอ (ขยับด้วยกระดูกหน้า ซึ่งท่าของคลิปไม่มี)
        tri = m["P"][m["F"]]
        front = head & (tri[:, :, 2].min(1) > 0.03) & (tri[:, :, 1].min(1) > poses.face_y[0]) & (tri[:, :, 1].max(1) < poses.face_y[1])
        see |= front | face_seam
        over = int(see.sum()) - (limit(lv) - 10)
        dropped = []
        if over > 0:                                       # เกินงบ: ทิ้งสามเหลี่ยมที่เห็นในท่าน้อยสุดและเล็กสุดก่อน
            o = np.lexsort((ar, np.where(see & ~front & ~face_seam, seen, 10 ** 6)))[:over]
            see[o] = False
            dropped = [int(over), int(seen[o].max() % 1000), round(float(ar[o].sum() * 1e4), 1)]
        keep = grow(m["F"], see, isc, wd, limit(lv) - 10 - int(see.sum()))
        # ตรวจกับท่าที่ไม่ได้ใช้เลือก แล้วคืนสามเหลี่ยมที่กลายเป็นรู (ถ้างบเหลือ)
        test = [i for i in range(3, poses.n, 9) if i not in train]
        hole = visible(dict(m, hide=keep), poses, test, np.flatnonzero(~keep))
        back = put_back(keep, see, hole, ar, limit(lv))
        audit = [i for i in range(7, poses.n, 11) if i not in train and i not in test]
        left = visible(dict(m, hide=keep), poses, audit, np.flatnonzero(~keep))
        holes = {"frames": len(audit), "tris": int((left > 0).sum()), "tri_frames": int(left.sum()),
                 "cm2": round(float(ar[left > 0].sum() * 1e4), 2)}
        where = [[int(m["comp"][t])] + [round(float(x), 3) for x in tri[t].mean(0)] + [round(float(ar[t] * 1e4), 1), int(left[t])]
                 for t in np.flatnonzero(left)]
        put_back(keep, see | (hole > 0), left, ar, limit(lv))
        m["F"], m["comp"] = m["F"][keep], m["comp"][keep]
        nc, nk = int((m["comp"] < 0).sum()), int((m["comp"] >= 0).sum())
        out = pack(m, lv, img)
        g = level_gates(lv, out, uni, pieces, bones, holes)
        if lv == "hi":
            rep["posed"] = posed(pieces, base, poses)
        rep["levels"][lv] = {"tris": len(out["F"]), "verts": len(out["P"]), "limit": limit(lv), "cloth": [n0, nc], "gear": [k0, nk], "tucked": tk, "hair_under_helmet": hair, "over_budget_dropped": dropped,
                             "put_back": int(len(back)), "holes": holes, "where": where, "gates": g}
        bad = [k for k, v in g.items() if not v]
        log("%-4s %-3s %5d tris (limit %d) %5d verts %s ; cloth %d -> %d, gear %d -> %d ; over %s back %d holes %s ; %.0f s" % (
            tag, lv, len(out["F"]), limit(lv), len(out["P"]), "PASS" if not bad else "FAIL " + ",".join(bad), n0, nc, k0, nk, dropped,
            len(back), holes, time.time() - t0))
        arr = {"pos": out["P"], "nrm": out["N"], "col": np.c_[out["C"], np.ones(len(out["P"]))], "cus": out["cus"],
               "bones": out["B"], "weights": out["Wt"], "idx": out["F"][:, ::-1]}
        if out["face"] is not None:
            arr["face"] = out["face"]
        if out["uv"] is not None:
            arr["uv"] = out["uv"]
        write_bin(os.path.join(work, "gear_%s_%s.bin" % (tag, lv)), arr,
                  {"body": tag, "level": lv, "tris": len(out["F"]), "verts": len(out["P"]), "height": float(uni["pos"][:, 1].max())})
    if "posed" in rep:
        p = rep["posed"]
        log("%-4s posed %s ; worst plate %s ; arms in torso plates %.0f mm (%s)" % (tag, "PASS" if p["pass"] else "FAIL",
            max(p["plates"], key=lambda o: o["share_pct"]), p["arms_in_torso_plates_mm"], p["arms_at"]))
    rep["pass"] = all(all(v["gates"].values()) for v in rep["levels"].values()) and rep.get("posed", {"pass": True})["pass"]
    return rep


def record(work, path, game):
    """BUILT.txt: ตัวเลข เกต และแฮชของไฟล์ในเกม"""
    import hashlib
    L = ["Outfit field_armour (เกราะสนาม / Field armour), built by tools/soldier/gear/import_gear.sh. Do not edit the files by hand.",
         "One mesh per level on the game's own uniform mesh; gates: triangles <= budget - 3 %, soles at y = 0 +- 1.5 mm, CUSTOM0,",
         "weights, min on the 23 game bones, mouth seam whole, plates closed and right side out before the hidden faces are cut, holes",
         "in unused poses.", ""]
    for tag in BODIES:
        p = os.path.join(work, "gear_%s.json" % tag)
        if not os.path.exists(p):
            continue
        r = json.load(open(p))
        d = os.path.join(game, "soldier" if tag == "base" else "soldier_" + tag)
        L.append("%s: %s, %d pieces (%d badge parts of the file left out)" % (tag, "PASS" if r["pass"] else "FAIL", r["pieces"], r["badge_pieces_dropped"]))
        if "source" in r:
            q = r["source"]
            L.append("  the file's body is the game's: %d of %d points (shirt aside) in place with weights within %.4f, the rest (cut lines of our own "
                     "export) within %.2f mm of its surface (99 %%) ; %d bones" % (q["same"], q["verts"], q["weight_diff"], q["off_mm"], q["bones"]))
        for lv, v in r["levels"].items():
            f = os.path.join(d, "outfit_field_armour_%s.res" % lv)
            b = open(f, "rb").read()
            L.append("  %-3s %5d tris (limit %5d) %5d verts %7d bytes  cloth %d of %d, gear %d of %d ; cut faces seen in %d other poses: %d (put back)  %s"
                     % (lv, v["tris"], v["limit"], v["verts"], len(b), v["cloth"][1], v["cloth"][0], v["gear"][1], v["gear"][0], v["holes"]["frames"],
                        v["holes"]["tris"], hashlib.sha256(b).hexdigest()[:16]))
        if "posed" in r:
            q = r["posed"]
            w = sorted(q["plates"], key=lambda o: -o["share_pct"])[:3]
            L.append("  plates against their own body part (%d poses of the 26 clips): most of a plate under the cloth: %s ; middle of a plate at most %.1f mm"
                     % (q["frames"], ", ".join("%s%s y %.2f %.1f %% (%s)" % (o["piece"], " " + o["side"] if o["side"] != " " else "", o["at_y"], o["share_pct"],
                                                                         o["share_at"]) for o in w), max(o["mid_mm"] for o in q["plates"])))
            L.append("  arms inside the chest plates at most %.0f mm (%s): the clips were made for the bare body" % (q["arms_in_torso_plates_mm"], q["arms_at"]))
        L.append("")
    open(path, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--body", default=",".join(BODIES))
    ap.add_argument("--level", default=",".join(LEVELS))
    ap.add_argument("--poses", type=int, default=5, help="ท่าต่อคลิปที่ใช้หาสามเหลี่ยมที่มองไม่เห็น")
    ap.add_argument("--record", help="เขียนบันทึกผลจากโฟลเดอร์งานลงไฟล์นี้ (ใช้คู่ --game)")
    ap.add_argument("--game")
    a = ap.parse_args()
    if a.record:
        record(a.work, a.record, a.game)
        return
    ok = True
    for tag in a.body.split(","):
        rep = build(a.work, tag, a.level.split(","), a.poses)
        json.dump(rep, open(os.path.join(a.work, "gear_%s.json" % tag), "w"), indent=1, ensure_ascii=False)
        ok &= rep["pass"]
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
