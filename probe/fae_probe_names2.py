# Read-only: lists Cordycep's loaded asset pools and samples each pool's asset headers,
# resolving pointers to text, to find which pools hold model / image names.
# Run from Blender's Python console: exec(open(r"...fae_probe_pools.py").read())
import ctypes, json, os, struct
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else r"X:\COD 3D\ToolsMW4\S1R\Furious Auto Exporter\probe"
HERE = r"X:\COD 3D\ToolsMW4\S1R\Furious Auto Exporter\probe"
CORDY = r"X:\COD 3D\ToolsMW4\S1R\Cordycep-2.9.6.0"
POOLS, STRIDE, NODE = 512, 40, 96
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = wintypes.HANDLE
k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
out = {}
try:
    import subprocess
    tl = subprocess.run('tasklist /FI "IMAGENAME eq Cordycep.CLI.exe" /FO CSV /NH', capture_output=True, text=True, shell=True).stdout
    pid = int(tl.split(",")[1].strip('"'))
    csi = open(os.path.join(CORDY, "Data", "CurrentHandler.csi"), "rb").read()
    pools_addr, strings_addr = struct.unpack_from("<QQ", csi, 8)
    out["state"] = {"pid": pid, "game": csi[:8].rstrip(b"\0").decode("ascii", "replace"),
                    "pools": hex(pools_addr), "strings": hex(strings_addr), "csi_len": len(csi),
                    "csi_mtime": os.path.getmtime(os.path.join(CORDY, "Data", "CurrentHandler.csi"))}
    st = {"pid": pid}
    h = k32.OpenProcess(0x0410, False, pid)
    if not h:
        raise RuntimeError("open failed %d" % ctypes.get_last_error())

    def rd(addr, size):
        buf = ctypes.create_string_buffer(size); n = ctypes.c_size_t()
        ok = k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(n))
        if not ok and not n.value:
            raise OSError("read 0x%x" % addr)
        return buf.raw[:n.value]

    def cstr(addr):
        if not (0x10000 < addr < 0x7FFFFFFFFFFF):
            return None
        try:
            data = rd(addr, 128)
        except OSError:
            return None
        s = data.split(b"\0", 1)[0]
        if len(s) < 3:
            return None
        try:
            t = s.decode("ascii")
        except UnicodeDecodeError:
            return None
        return t if all(32 <= ord(c) < 127 for c in t) else None

    def nodes(pool, limit=400000):
        root, end = struct.unpack("<QQ", rd(pools_addr + pool * STRIDE, 16))
        node, n = root, 0
        while node and n < limit:
            f = struct.unpack("<12Q", rd(node, NODE))
            header, temp, nxt = f[0], f[1], f[2]
            key, hsize = f[4], f[6]
            if header and not temp:
                yield key, header, hsize
            node = nxt; n += 1


    want = {8: 8, 57: 8, 98: 16, 114: 8, 70: 32, 208: None, 236: 8, 116: 8, 170: 8, 112: 80, 120: 32, 272: 72}
    names = {}
    for p, off in want.items():
        lst = []
        for key, header, hsize in nodes(p):
            if off is None:
                data = rd(header, min(hsize, 256))
                txt = []
                for o in range(0, len(data) - 7, 8):
                    v = struct.unpack_from("<Q", data, o)[0]
                    t = cstr(v)
                    if t:
                        txt.append([o, t])
                lst.append([hex(key), hsize, txt, data.hex()])
            else:
                try:
                    v = struct.unpack("<Q", rd(header + off, 8))[0]
                except OSError:
                    continue
                lst.append([hex(key), cstr(v)])
        names[p] = lst
    out["names"] = names
except Exception:
    import traceback
    out["error"] = traceback.format_exc()
os.makedirs(HERE, exist_ok=True)
json.dump(out, open(os.path.join(HERE, "names.json"), "w"))
print("FAE names done:", {k: len(v) for k, v in out.get("names", {}).items()}, out.get("error", "")[-300:])
