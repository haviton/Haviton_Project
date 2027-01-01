"""Читає модель .glb/.gltf з бібліотеки (роз'єми Sketchfab, Poly Pizza, власний файл) у вузли генератора."""

from __future__ import annotations

import base64
import json
import struct
from pathlib import Path
from urllib.parse import unquote

import numpy as np

TYPES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
FMT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}


def load(file: Path, G):
    try:
        return _Loader(Path(file), G).scene()
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error) as exc:
        G.LOG.append(f"! модель {Path(file).name}: {exc}")
        return None


class _Loader:
    def __init__(self, file, G):
        self.G, self.dir = G, file.parent
        raw, self.bin = file.read_bytes(), b""
        if raw[:4] == b"glTF":
            i, doc = 12, None
            while i + 8 <= len(raw):
                n, kind = struct.unpack("<II", raw[i:i + 8])
                if kind == 0x4E4F534A:
                    doc = json.loads(raw[i + 8:i + 8 + n])
                elif kind == 0x004E4942 and not self.bin:
                    self.bin = raw[i + 8:i + 8 + n]
                i += 8 + n
            self.d = doc
        else:
            self.d = json.loads(raw)
        if not isinstance(self.d, dict):
            raise ValueError("у файлі немає опису моделі")
        need = set(self.d.get("extensionsRequired") or []) - {"KHR_materials_unlit", "KHR_texture_transform", "KHR_mesh_quantization", "KHR_materials_pbrSpecularGlossiness"}
        if need:
            raise ValueError("стиснений формат " + ", ".join(sorted(need)))
        self.buf, self.tex, self.mat, self.mesh = {}, {}, {}, {}

    def uri(self, u):
        if u.startswith("data:"):
            return base64.b64decode(u.split(",", 1)[1])
        p = (self.dir / unquote(u)).resolve()
        if self.dir.resolve() not in p.parents:            # модель з інтернету не читає чужих тек
            raise ValueError("файл моделі поза її текою")
        return p.read_bytes()

    def buffer(self, i):
        if i not in self.buf:
            u = self.d["buffers"][i].get("uri")
            self.buf[i] = self.uri(u) if u else self.bin
        return self.buf[i]

    def view(self, i):
        v = self.d["bufferViews"][i]
        a = v.get("byteOffset", 0)
        return self.buffer(v["buffer"])[a:a + v["byteLength"]], v.get("byteStride", 0)

    def acc(self, i):
        a = self.d["accessors"][i]
        n, k, t = a["count"], TYPES[a["type"]], np.dtype(FMT[a["componentType"]])
        if "bufferView" in a:
            b, step = self.view(a["bufferView"])
            b, size = b[a.get("byteOffset", 0):], t.itemsize * k
            if step and step != size:
                r = np.frombuffer(b, "u1", (n - 1) * step + size)
                out = np.lib.stride_tricks.as_strided(r, (n, size), (step, 1)).copy().view(t).reshape(n, k)
            else:
                out = np.frombuffer(b, t, n * k).reshape(n, k)
        else:
            out = np.zeros((n, k), t)
        if "sparse" in a:
            s, out = a["sparse"], out.copy()
            ib, _ = self.view(s["indices"]["bufferView"])
            vb, _ = self.view(s["values"]["bufferView"])
            ix = np.frombuffer(ib[s["indices"].get("byteOffset", 0):], FMT[s["indices"]["componentType"]], s["count"])
            out[ix] = np.frombuffer(vb[s["values"].get("byteOffset", 0):], t, s["count"] * k).reshape(-1, k)
        if a.get("normalized") and t.kind in "ui":
            out = np.maximum(out.astype("f4") / np.iinfo(t).max, -1)
        return out

    def texture(self, info):
        if not info:
            return None
        t = self.d["textures"][info["index"]]
        src = t.get("source", ((t.get("extensions") or {}).get("EXT_texture_webp") or {}).get("source"))
        if src is None:
            return None
        if src not in self.tex:
            m, im = self.d["images"][src], self.G.Image()
            b = self.view(m["bufferView"])[0] if "bufferView" in m else self.uri(m["uri"])
            kind = "png" if b[:4] == b"\x89PNG" else "jpg" if b[:2] == b"\xff\xd8" else "webp"
            self.tex[src] = self.G.ImageTexture.create_from_image(im) if im._load(b, kind) == 0 else None
        return self.tex[src]

    def material(self, i):
        if i is None:
            return None
        if i not in self.mat:
            G, m, o = self.G, self.d["materials"][i], self.G.StandardMaterial3D()
            p = m.get("pbrMetallicRoughness") or {}
            sg = (m.get("extensions") or {}).get("KHR_materials_pbrSpecularGlossiness")
            c = (sg or {}).get("diffuseFactor") or p.get("baseColorFactor") or [1, 1, 1, 1]
            o.albedo_color = G.Color(*map(float, c)).linear_to_srgb()
            o.albedo_texture = self.texture((sg or {}).get("diffuseTexture") or p.get("baseColorTexture"))
            o.metallic = 0.0 if sg else float(p.get("metallicFactor", 1.0)) * (0.4 if p.get("metallicRoughnessTexture") else 1.0)
            o.roughness = 1.0 - float(sg.get("glossinessFactor", 0.5)) if sg else float(p.get("roughnessFactor", 1.0))
            e = m.get("emissiveFactor") or [0, 0, 0]
            if any(e) and not m.get("emissiveTexture"):
                o.emission_enabled, o.emission = True, G.Color(*map(float, e)).linear_to_srgb()
            o.transparency = {"BLEND": 1, "MASK": 2}.get(m.get("alphaMode"), 0)
            o.cull_mode = 2 if m.get("doubleSided") else 0
            o.shading_mode = 0 if "KHR_materials_unlit" in (m.get("extensions") or {}) else 1
            o.vertex_color_use_as_albedo = any("COLOR_0" in q["attributes"] for w in self.d["meshes"] for q in w["primitives"] if q.get("material") == i)
            self.mat[i] = o
        return self.mat[i]

    def build(self, i, skin):
        key = (i, skin)
        if key in self.mesh:
            return self.mesh[key]
        G, out = self.G, self.G.ArrayMesh()
        for p in self.d["meshes"][i]["primitives"]:
            if p.get("mode", 4) != 4 or "KHR_draco_mesh_compression" in (p.get("extensions") or {}):
                continue
            at = p["attributes"]
            v = self.acc(at["POSITION"]).astype("f4")
            n = self.acc(at["NORMAL"]).astype("f4") if "NORMAL" in at else None
            if skin is not None and "JOINTS_0" in at:
                v, n = self.pose(skin, v, n, self.acc(at["JOINTS_0"]).astype(int), self.acc(at["WEIGHTS_0"]).astype("f4"))
            ix = self.acc(p["indices"]).ravel().astype("<i4") if "indices" in p else np.arange(len(v), dtype="<i4")
            ix = ix[:len(ix) // 3 * 3].reshape(-1, 3)[:, [0, 2, 1]].ravel()          # glTF — проти годинникової, Godot — за нею
            if n is None:
                f = np.cross(v[ix[2::3]] - v[ix[0::3]], v[ix[1::3]] - v[ix[0::3]])
                n = np.zeros_like(v)
                np.add.at(n, ix, np.repeat(f, 3, axis=0))
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            a = G.Array([None] * G.Mesh.ARRAY_MAX)
            vec = lambda q: G.Vector3(float(q[0]), float(q[1]), float(q[2]))
            a[0], a[1], a[12] = G.NpArray(v.astype("<f4"), vec), G.NpArray(n.astype("<f4"), vec), G.NpArray(np.ascontiguousarray(ix, "<i4"), int)
            if "TEXCOORD_0" in at:
                a[4] = G.NpArray(self.acc(at["TEXCOORD_0"]).astype("<f4"), lambda q: G.Vector2(float(q[0]), float(q[1])))
            if "COLOR_0" in at:
                c = self.acc(at["COLOR_0"]).astype("<f4")
                c = np.hstack([c, np.ones((len(c), 1), "<f4")]) if c.shape[1] == 3 else c
                a[3] = G.NpArray(np.ascontiguousarray(c, "<f4"), lambda q: G.Color(*map(float, q)))
            out.add_surface_from_arrays(3, a)
            out.surface_set_material(out.get_surface_count() - 1, self.material(p.get("material")))
        self.mesh[key] = out
        return out

    def pose(self, skin, v, n, joints, weights):
        s = self.d["skins"][skin]
        inv = self.acc(s["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1) if "inverseBindMatrices" in s else np.tile(np.eye(4), (len(s["joints"]), 1, 1))
        mats = np.array([self.world(j) @ inv[k] for k, j in enumerate(s["joints"])])
        w = weights / np.maximum(weights.sum(1, keepdims=True), 1e-9)
        m = np.einsum("vk,vkij->vij", w, mats[joints])
        v = np.einsum("vij,vj->vi", m[:, :3, :3], v) + m[:, :3, 3]
        if n is not None:
            n = np.einsum("vij,vj->vi", m[:, :3, :3], n)
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        return v.astype("f4"), None if n is None else n.astype("f4")

    def local(self, i):
        n = self.d["nodes"][i]
        if "matrix" in n:
            return np.array(n["matrix"], float).reshape(4, 4).T
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3] = r * np.array(n.get("scale", [1, 1, 1]))
        m[:3, 3] = n.get("translation", [0, 0, 0])
        return m

    def world(self, i):
        if not hasattr(self, "up"):
            self.up = {c: k for k, n in enumerate(self.d["nodes"]) for c in n.get("children", [])}
        m, guard = self.local(i), 0
        while i in self.up and guard < 200:
            i, guard = self.up[i], guard + 1
            m = self.local(i) @ m
        return m

    def scene(self):
        G = self.G
        root = G.Node3D()
        root.name = "Scene"

        def add(i, dad, depth=0):
            n = self.d["nodes"][i]
            skin = n.get("skin")
            o = G.MeshInstance3D() if "mesh" in n else G.Node3D()
            o.name = str(n.get("name") or f"node_{i}").replace("/", "_")
            m = self.local(i)
            o.transform = G.Transform3D(G.Basis(*(G.Vector3(*map(float, m[:3, k])) for k in range(3))), G.Vector3(*map(float, m[:3, 3])))
            if "mesh" in n:
                o.mesh = self.build(n["mesh"], skin)
            if "mesh" in n and skin is not None:                 # вершини вже на своїх місцях у моделі
                o.transform = G.Transform3D.IDENTITY
                root.add_child(o)
                dummy = G.Node3D()
                dummy.name, dummy.transform = o.name + "_", G.Transform3D.IDENTITY
                o = dummy
            else:
                dad.add_child(o)
            if depth < 200:
                for c in n.get("children", []):
                    add(c, o, depth + 1)
        for i in self.d["scenes"][self.d.get("scene", 0)].get("nodes", []):
            add(i, root)
        return root
