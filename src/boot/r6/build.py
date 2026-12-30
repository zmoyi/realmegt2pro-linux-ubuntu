#!/usr/bin/env python3
"""WSL host build only. Does not use adb, flash, change slots or touch devices."""
import hashlib, struct, stat, subprocess as sp, tempfile, difflib, sys, shlex, os
from pathlib import Path as P
from collections import defaultdict
out=P(__file__).resolve().parent
os.chdir(out)
ra=out.parent
mods=ra/'a12_work/vendor_tree/lib/modules'
kernel=ra/'a12_fix2_unpack/kernel'
bb=ra/'a12_fix2_unpack/tree/bin/busybox'
old=ra/'init_a12_fix2'
H=lambda b:hashlib.sha256(b).hexdigest()
def run(args,data=None,quiet=False):
    args=list(map(str,args))
    print('+',shlex.join(args),'stdin:',len(data or b''),flush=True)
    p=sp.run(args,input=data,capture_output=True)
    print('rc',p.returncode,'out:',(H(p.stdout),len(p.stdout)) if quiet else p.stdout.decode(errors='replace'),'stderr:',p.stderr.decode(errors='replace'),flush=True)
    p.check_returncode()
    return p.stdout
assert __debug__
for src,digest in [(kernel,'c1a57ef0e2803e8c0598de50e30ae64eb49d634ddb672466ca3b0d78a1747642'),(bb,'52151e7f322f926b64049cdaa1410dc3ea6485525e0624b05813791c219ae933'),(old,'5b9147a4217a178609e0b18341c2ad91b0eb495d04767cef480cfd78cfc276ed'),(mods/'modules.dep','4dd98234df47bd1a422bf728bb9d4edd1f4efbb025e7de043c07a1c56e24c0de'),(mods/'modules.softdep','2fef9f244d4caa0761382bec0e9220fb7338854598cd2d07323dfb4d4b0e68a7')]:
    assert H(src.read_bytes())==digest,src
    print('baseline',src,digest)
init=P('init').read_bytes()
assert init.startswith(b'#!/bin/sh\n') and b'\r' not in init
P('init.diff').write_text(''.join(difflib.unified_diff(old.read_text().splitlines(True),init.decode().splitlines(True),'init_a12_fix2','r6/init')))
def norm(x):return P(x).stem.replace('-','_')
files={norm(x):x for x in mods.glob('*.ko')}
hard={norm(l.split(':')[0]):list(map(norm,l.split(':')[1].split())) for l in (mods/'modules.dep').read_text().splitlines() if ':' in l}
pre=defaultdict(list)
post=defaultdict(list)
for line in (mods/'modules.softdep').read_text().splitlines():
    if not line.startswith('softdep '):continue
    _,name,*tokens=line.replace('pre:','pre: ').replace('post:','post: ').split()
    for t in tokens:
        if t in ['pre:','post:']: seq=pre if t=='pre:' else post
        else:seq[norm(name)].append(norm(t))
block={norm(l.split()[1]) for l in (mods/'modules.blocklist').read_text().splitlines() if l.startswith('blocklist ')}
order=[]; visiting=set()
def visit(m,soft=False):
    if m in order:return
    if soft and m=='qcom_tlmm_vm_irqchip' and m not in files:
        print('missing vendor soft dependency, not supplied:',m);return
    assert m in files and m in hard and m not in block and m not in visiting,m
    visiting.add(m)
    for d in pre[m]:visit(d,True)
    for d in hard[m]:visit(d)
    visiting.remove(m);order.append(m)
    for d in post[m]:
        if d in order:print('post already present (hard dependency takes precedence):',m,d)
        else:visit(d,True)
base=(ra/'a12_work/load_top.list').read_text().splitlines()
assert base[32]=='arm_smmu' and base[46]=='ufs_qcom' and base[62]=='dwc3-msm'
groups={'common':base[:33]+['qti-fixed-regulator','stub-regulator','pinctrl-spmi-gpio','socinfo','nvmem_qcom-spmi-sdam','reboot-mode','qcom-reboot-reason','qpnp-power-on'],
        'usb':['phy-generic','eud','qrtr','msm-geni-se','i2c-msm-geni']+base[47:63],
        'storage':base[33:47]}
groups['common'] += ['llcc-qcom','msm_dma_iommu_mapping','msm_qmp','dispcc-waipio','qcom-dcvs','qcom-cpufreq-hw','qcom_gic_intr_routing']

for group,roots in groups.items():
    start=len(order)
    for n in roots:visit(norm(n))
    names=[files[m].stem for m in order[start:]]
    print(group,len(names),' '.join(names))
    P(group+'.list').write_text(''.join(n+'\n' for n in names))
for i,m in enumerate(order):
    assert all(x in order[:i] for x in hard[m]+pre[m] if x in files),(i,m)
print('hard+available pre dependencies OK',len(order))
assert order.index('nvmem_qcom_spmi_sdam') < order.index('qcom_reboot_reason')
apps='sh mount umount mknod mkdir mdev ln grep sed tr cat insmod sleep kill readlink uname ip timeout head tail dmesg od rm chmod switch_root sync test [ echo printf ls'.split()
run(['dash','-n','init'])
q=['qemu-aarch64-static',bb]
ap=run(q+['--list'],quiet=True).decode().split()
assert not set(apps)-set(ap),set(apps)-set(ap)
run(q+['sh','-n','init'])
run(['clang','-target','aarch64-linux-gnu','-fuse-ld=lld','-nostdlib','-static','-Wl,--build-id=none','to-fbl.S','-o','to-fbl'])
run(['llvm-objdump','-d','to-fbl'])
fbl=P('to-fbl').read_bytes()
assert fbl[18:20]==b'\xb7\x00' and b'bootloader\0' in fbl
def archive(mode):
    buf=bytearray();expected={}
    def add(name,mask,payload=b''):
        assert name not in expected
        expected[name]=(mask,H(payload))
        n=name.encode()+b'\0'
        fields=[len(expected),mask,0,0,2 if stat.S_ISDIR(mask) else 1,0,len(payload),0,0,0,0,len(n),0]
        buf.extend(b'070701'+b''.join(b'%08x'%x for x in fields)+n)
        buf.extend(b'\0'*(-len(buf)%4));buf.extend(payload);buf.extend(b'\0'*(-len(buf)%4))
    for d in 'bin dev proc sys run tmp sbin root mnt mnt/root lib lib/modules routea'.split():add(d,0o40755)
    add('init',0o100755,init);add('bin/busybox',0o100755,bb.read_bytes());add('bin/to-fbl',0o100755,fbl)
    for app in apps:add('bin/'+app,0o120777,b'busybox')
    for m in order:
        src=files[m];content=src.read_bytes()
        assert content==(ra/'a12_fix2_unpack/tree/lib/modules'/src.name).read_bytes(),src
        add('lib/modules/'+src.name,0o100644,content)
    for group in groups:add('routea/'+group+'.list',0o100644,P(group+'.list').read_bytes())
    add('routea/mode',0o100644,(mode+'\n').encode())
    add('TRAILER!!!',0)
    buf.extend(b'\0'*(-len(buf)%512))
    return bytes(buf),expected
def check(raw,expected):
    off=0;seen={}
    while raw[off:off+6]==b'070701':
        f=[int(raw[j:j+8],16) for j in range(off+6,off+110,8)]
        name=raw[off+110:off+109+f[11]].decode()
        off=(off+110+f[11]+3)&~3
        assert name not in seen
        seen[name]=(f[1],H(raw[off:off+f[6]]))
        off=(off+f[6]+3)&~3
    assert seen==expected and not any(raw[off:])
    print('verified cpio entries',len(seen),H(raw))
cmd='console=ttyMSM0,115200n8 loglevel=6 panic=5 net.ifnames=0'
with tempfile.TemporaryDirectory(prefix='routea-') as tmp:
    t=P(tmp)
    for mode in ('diag','boot'):
        raw,meta=archive(mode)
        rd=t/'ramdisk.lz4';rd.write_bytes(run(['lz4','-l','-9','-c'],raw,True))
        img=P('boot_r6_'+mode+'.img')
        run(['mkbootimg','--header_version','4','--kernel',kernel,'--ramdisk',rd,'--cmdline',cmd,'--os_version','12.0.0','--os_patch_level','2026-02','--output',t/img])
        b=(t/img).read_bytes()
        assert b[:8]==b'ANDROID!' and len(b)<201326592 and struct.unpack_from('<I',b,40)[0]==4
        ks,rs=struct.unpack_from('<II',b,8)
        assert b[44:1580].split(b'\0')[0]==cmd.encode() and b[4096:4096+ks]==kernel.read_bytes()
        r=(4096+ks+4095)&~4095
        raw2=run(['lz4','-d','-c'],b[r:r+rs],True)
        assert raw2==raw
        check(raw2,meta)
        run(['cpio','-it','--quiet'],raw2,True)
        img.write_bytes(b)
        print('verified boot',mode,len(b),H(img.read_bytes()))
run(['python3','verify.py'])
P('r5-r6.diff').write_text(''.join(''.join(difflib.unified_diff((ra/'r5'/name).read_text().splitlines(True),P(name).read_text().splitlines(True),'r5/'+name,'r6/'+name)) for name in ('init','build.py','common.list','verify.py')))
names='init r5-r6.diff init.diff build.py verify.py to-fbl.S to-fbl common.list usb.list storage.list boot_r6_diag.img boot_r6_boot.img'.split()
P('SHA256SUMS').write_text(''.join(H(P(n).read_bytes())+'  '+n+'\n' for n in names))
run(['sha256sum','-c','SHA256SUMS'])
print('ALL OFFLINE CHECKS PASSED. No phone was used.')

