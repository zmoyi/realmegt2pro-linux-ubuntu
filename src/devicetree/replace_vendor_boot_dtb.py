#!/usr/bin/env python3
"""重打 vendor_boot：替换 dtb0，保留其余数据（支持 dtb 变大或变小）。
用法：python replace_vendor_boot_dtb.py <stock_vendor_boot> <new_dtb0> <out_img>
"""
import struct
import hashlib
import sys
from pathlib import Path

if len(sys.argv) != 4:
    raise SystemExit("usage: replace_vendor_boot_dtb.py <stock-vendor_boot.img> <new-dtb0.dtb> <output.img>")
STOCK = Path(sys.argv[1]).resolve()
DTB0 = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3]).resolve()
HDR = struct.Struct("<8s5I2048sI16sIIQ4I")
DTB_SIZE_OFF = 2100


def sha(b):
    return hashlib.sha256(b).hexdigest()


stock = STOCK.read_bytes()
hyb = DTB0.read_bytes()

(magic, version, page, kaddr, raddr, vrsize, cmdline,
 tags, name, hsize, dtbsize, dtbaddr, vrts, vrtn, vrte, bcs) = HDR.unpack_from(stock, 0)
assert magic == b"VNDRBOOT", magic
al = lambda x: (x + page - 1) // page * page
voff = al(hsize)
doff = voff + al(vrsize)
toff = al(doff + dtbsize)

stock_dtbs = []
off = doff
for i in range(4):
    assert stock[off:off + 4] == b"\xd0\x0d\xfe\xed", "stock dtb%d magic" % i
    tot = struct.unpack_from(">I", stock, off + 4)[0]
    stock_dtbs.append(stock[off:off + tot])
    off += tot
assert off - doff == dtbsize

new_dtbs = [hyb] + stock_dtbs[1:]
new_dtbsize = sum(len(d) for d in new_dtbs)
print("dtb0: %d -> %d B; new dtb_size=%d (was %d)" % (len(stock_dtbs[0]), len(hyb), new_dtbsize, dtbsize))

head = bytearray(stock[:voff])
struct.pack_into("<I", head, DTB_SIZE_OFF, new_dtbsize)
vramdisk = stock[voff:voff + vrsize]
tail = stock[toff:]
dtb_blob = b"".join(new_dtbs)
new_toff = al(doff + len(dtb_blob))

body = bytes(head) + vramdisk
body += b"\x00" * (doff - len(body))
body += dtb_blob
body += b"\x00" * (new_toff - len(body))

overflow = (new_toff + len(tail)) - len(stock)
footer = tail[-64:]
mid = tail[:-64]
if overflow > 0:
    q = len(mid.rstrip(b"\x00"))
    assert len(mid) - overflow - q >= 0, "zero padding insufficient"
    body += mid[:q] + b"\x00" * (len(mid) - overflow - q) + footer
elif overflow == 0:
    body += tail
else:
    body += mid
    pad = len(stock) - len(body) - 64
    assert pad >= 0, "negative pad"
    body += b"\x00" * pad + footer
assert len(body) == len(stock), (len(body), len(stock))

# --- verify ---
g = HDR.unpack_from(body, 0)
assert g[0] == b"VNDRBOOT" and g[5] == vrsize and g[9] == hsize
assert g[10] == new_dtbsize and g[11] == dtbaddr
assert body[voff:voff + vrsize] == vramdisk
rebuilt, off2 = [], doff
for i in range(4):
    assert body[off2:off2 + 4] == b"\xd0\x0d\xfe\xed"
    tot = struct.unpack_from(">I", body, off2 + 4)[0]
    rebuilt.append(body[off2:off2 + tot])
    off2 += tot
assert off2 - doff == new_dtbsize and rebuilt[0] == hyb
for i in range(1, 4):
    assert rebuilt[i] == stock_dtbs[i]
assert body[-64:] == stock[-64:], "AVB footer not at end"
if overflow > 0:
    # overflow 时 tail 的零填充被压缩了 overflow 字节，比较时同样截断
    assert body[new_toff:new_toff + len(mid) - overflow] == mid[:len(mid) - overflow], "tail content changed"
else:
    assert body[new_toff:new_toff + len(mid)] == mid, "tail content changed"

OUT.write_bytes(body)
print("output: %s (%d B, sha256 %s)" % (OUT, len(body), sha(body)))
print("dtb0 sha256 %s" % sha(hyb)[:16])

