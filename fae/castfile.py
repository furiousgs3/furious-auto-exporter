"""Minimal reader/writer for the Cast format (github.com/dtzxporter/Cast).

Written from the published spec. Nodes keep their properties as typed arrays so a
file can be loaded, edited and saved back without understanding every node type.
"""
import struct
from array import array
from dataclasses import dataclass, field

MAGIC = 0x74736163

class Id:
    ROOT = 0x746F6F72; MODEL = 0x6C646F6D; MESH = 0x6873656D; HAIR = 0x72696168
    BLENDSHAPE = 0x68736C62; SKELETON = 0x6C656B73; BONE = 0x656E6F62
    IKHANDLE = 0x64686B69; CONSTRAINT = 0x74736E63; MATERIAL = 0x6C74616D
    FILE = 0x656C6966; COLOR = 0x726C6F63; INSTANCE = 0x74736E69; METADATA = 0x6174656D

# property id -> (array typecode, components per element)
_TYPES = {
    b"b\x00": ("B", 1), b"h\x00": ("H", 1), b"i\x00": ("I", 1), b"l\x00": ("Q", 1),
    b"f\x00": ("f", 1), b"d\x00": ("d", 1), b"2v": ("f", 2), b"3v": ("f", 3), b"4v": ("f", 4),  # stored little-endian ("v3" -> "3v")
}
_STR = b"s\x00"


@dataclass
class Prop:
    kind: bytes                 # 2-byte property id as stored, e.g. b"3v"
    values: object              # array.array, or str for strings
    count: int = 1              # number of elements

    def value(self):
        if self.kind == _STR:
            return self.values
        code, comps = _TYPES[self.kind]
        if comps == 1:
            return self.values[0] if self.count == 1 else self.values
        return tuple(self.values[:comps]) if self.count == 1 else self.values


@dataclass
class Node:
    id: int
    hash: int = 0
    props: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

    def get(self, name, default=None):
        p = self.props.get(name)
        return default if p is None else p.value()

    def set_str(self, name, text):
        self.props[name] = Prop(_STR, text, 1)

    def set_int(self, name, kind, value):
        code, _ = _TYPES[kind]
        self.props[name] = Prop(kind, array(code, [value]), 1)

    def set_array(self, name, kind, values):
        code, comps = _TYPES[kind]
        arr = values if isinstance(values, array) and values.typecode == code else array(code, values)
        self.props[name] = Prop(kind, arr, len(arr) // comps)

    def of(self, node_id):
        return [c for c in self.children if c.id == node_id]


def _read_node(buf, off):
    nid, size, nhash, pcount, ccount = struct.unpack_from("<IIQII", buf, off)
    end = off + size
    off += 24
    node = Node(nid, nhash)
    for _ in range(pcount):
        kind = bytes(buf[off:off + 2])
        name_len, count = struct.unpack_from("<HI", buf, off + 2)
        off += 8
        name = bytes(buf[off:off + name_len]).decode("utf-8")
        off += name_len
        if kind == _STR:
            z = buf.index(b"\x00", off)
            node.props[name] = Prop(kind, bytes(buf[off:z]).decode("utf-8", "replace"), 1)
            off = z + 1
        else:
            code, comps = _TYPES[kind]
            arr = array(code)
            nbytes = arr.itemsize * comps * count
            arr.frombytes(buf[off:off + nbytes])
            node.props[name] = Prop(kind, arr, count)
            off += nbytes
    for _ in range(ccount):
        child, off = _read_node(buf, off)
        node.children.append(child)
    return node, end


def load(path):
    buf = open(path, "rb").read()
    magic, version, roots, _flags = struct.unpack_from("<IIII", buf, 0)
    if magic != MAGIC:
        raise ValueError(f"{path} is not a .cast file")
    off, out = 16, []
    for _ in range(roots):
        node, off = _read_node(buf, off)
        out.append(node)
    return out


def _node_bytes(node):
    body = bytearray()
    for name, p in node.props.items():
        nb = name.encode("utf-8")
        if p.kind == _STR:
            data = p.values.encode("utf-8") + b"\x00"
            count = 1
        else:
            data = p.values.tobytes()
            count = p.count
        body += p.kind + struct.pack("<HI", len(nb), count) + nb + data
    for c in node.children:
        body += _node_bytes(c)
    return struct.pack("<IIQII", node.id, 24 + len(body), node.hash, len(node.props), len(node.children)) + body


def save(path, roots):
    with open(path, "wb") as fh:
        fh.write(struct.pack("<IIII", MAGIC, 1, len(roots), 0))
        for r in roots:
            fh.write(_node_bytes(r))
