#!/usr/bin/env python3
"""Exercise extracted helper functions only, no privileged operations."""
from pathlib import Path as P
import subprocess as sp,tempfile,struct,os
assert __debug__
bb=P('../a12_fix2_unpack/tree/bin/busybox').resolve()
src=P('init').read_text()
assert src.count('# MAIN')==1
helpers=src.split('# MAIN')[0]
with tempfile.TemporaryDirectory() as temp:
    t=P(temp)
    for n in 'od tr grep mkdir ln cat readlink'.split(): (t/n).symlink_to(bb)
    with open('../noble/noble-r6.simg','rb') as f:
        hdr=struct.unpack('<I4H4I',f.read(28))
        assert hdr[0]==0xed26ff3a
        f.seek(hdr[3]);assert struct.unpack('<H',f.read(2))[0]==0xcac1
        f.seek(hdr[3]+hdr[4]); sb=f.read(4096)
    (t/'good').write_bytes(sb)
    for name,index in [('uuid',1128),('label',1144),('magic',1080)]:
        bad=bytearray(sb);bad[index]^=1;(t/name).write_bytes(bad)
    for d in 'sys/block/sda14 sys/block/sdb1 udc/dummy_udc.0 r/dev r/sys r/proc r/run r/usr/lib/systemd r/usr/sbin r/usr/lib/aarch64-linux-gnu'.split(): (t/d).mkdir(parents=True)
    for path in ['r/usr/lib/systemd/systemd','r/usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1']:
        (t/path).touch(0o755)
    for link,target in [('r/sbin','usr/sbin'),('r/lib','usr/lib'),('r/usr/lib/ld-linux-aarch64.so.1','aarch64-linux-gnu/ld-linux-aarch64.so.1'),('r/usr/sbin/init','../lib/systemd/systemd')]: (t/link).symlink_to(target)
    (t/'r/usr/lib/os-release').write_text('ID=ubuntu\n')
    (t/'r/etc').mkdir(exist_ok=True)
    (t/'r/etc/route-a-root').write_text('gt2pro-noble-arm64-r6\n')
    test=helpers+r"""
set -e
export PATH="$PWD"
case "$(command -v od)" in od|"$PWD/od") ;; *) exit 10 ;; esac
identity good
for f in uuid label magic; do if identity "$f"; then exit 11; fi; done
echo 'PASS ext4 sparse image; rejected three wrong signatures'
echo PARTNAME=metadata >sys/block/sda14/uevent
if partition sys/block; then exit 12; fi
printf 'DEVTYPE=partition\nPARTNAME=userdata\n' >sys/block/sdb1/uevent
[ "$(partition sys/block)" = sdb1 ]
printf 'DEVTYPE=partition\nPARTNAME=userdata\n' >sys/block/sda14/uevent
if partition sys/block; then exit 13; fi
echo 'PASS partition selection, missing and ambiguous cases'
if pick_udc udc; then exit 14; fi
mkdir udc/a600000.dwc3
[ "$(pick_udc udc)" = a600000.dwc3 ]
echo 'PASS physical UDC selection'
u=controllers/a600000.ssusb
mkdir -p "$u"
ln -s /mock/drivers/dwc3-msm "$u/driver"
for cur in host peripheral undefined; do
    echo "$cur" > "$u/mode"
    if role_request controllers; then exit 16; fi
    [ "$(cat "$u/mode")" = "$cur" ]
done
echo none > "$u/mode"
( log() { :; }; role_request controllers; [ "$REQUESTED" = 1 ] )
[ "$(cat "$u/mode")" = peripheral ]
echo 'PASS specific controller role request and blocked modes'
valid_tree r
echo 'ID=other' > r/usr/lib/os-release
if valid_tree r; then exit 15; fi
echo 'PASS root layout and distro checks'
for MODE in diag boot; do
    G="$PWD/test-$MODE"; NET=0; ACM=0
    "$PWD/mkdir" -p "$G/functions" "$G/configs"
    mkdir() { if [ "$1" = "$G" ]; then return 0; fi; "$PWD/mkdir" "$@"; }
    gadget
    [ "$NET" = 1 ]
    [ -L "$G/configs/c.1/rndis.usb0" ]
    if [ "$MODE" = diag ]; then [ "$ACM" = 1 ]; else [ "$ACM" = 0 ]; fi
    echo "PASS $MODE gadget file layout (mock filesystem)"
done
"""
    (t/'test.sh').write_text(test)
    sp.run(['qemu-aarch64-static',bb,'sh','test.sh'],cwd=t,check=True,timeout=20)
    assert sp.run(['qemu-aarch64-static',bb,'sh',P('init').resolve()],cwd=t,timeout=4).returncode==64
    print('PASS PID 1 guard')
    # Simulate only orchestration. Whitelist mocks for all side effects. No PID-1 or real device calls.
    main=src.split('# MAIN\n')[1].split('early\n',1)[1]
    main=main.replace('/bin/busybox mount -o move','mock_move').replace('exec /bin/busybox switch_root','mock_switch')
    assert 'exec /' not in main and 'reboot' not in main and '/bin/' not in main
    (t/'r/usr/lib/os-release').write_text('ID=ubuntu\n')
    mock=r"""
export PATH="$PWD"
MODE=$1
caseid=$2
R="$PWD/r"
log() { echo "LOG $*"; }
back() { echo FBL; exit 0; }
bad() { echo "STOP $*"; exit 0; }
gadget() { NET=1; }
load_group() { echo "load $1"; }
bind_usb() { [ "$caseid" != nousb ] || return 1; BOUND=1; }
mdev() { :; }
check_root() {
    [ "$caseid" != wrong ] || return 1
    ROOTDEV=/dev/ra-root
    if [ "$caseid" = changed ] && [ -n "$ROOTMM" ]; then ROOTMM=8:1; else ROOTMM=8:14; fi
}
mount() { echo "mount $*"; [ "$caseid" != mountfail ]; }
umount() { echo "umount $*"; }
sleep() { :; }
report() { :; }
snapshot() { :; }
chmod() { :; }
mock_move() { echo "MOVE $*"; }
mock_switch() { echo "SWITCH $*"; }
"""
    (t/'flow.sh').write_text(helpers+mock+main)
    for mode in ['diag','boot']:
        for case in ['normal','nousb','wrong','changed','mountfail']:
            p=sp.run(['qemu-aarch64-static',bb,'sh','flow.sh',mode,case],cwd=t,timeout=5,capture_output=True,text=True)
            print('mock',mode,case,'rc',p.returncode,p.stdout,p.stderr)
            assert p.returncode==0 and not p.stderr
            mounts=[x for x in p.stdout.splitlines() if x.startswith('mount ')]
            if case=='wrong':assert not mounts
            if mode=='diag':
                assert p.stdout.endswith('FBL\n') and len(mounts)<=1
                assert all('ro,noload,' in x for x in mounts)
            if mode=='boot' and case=='normal':
                assert 'remount,rw' in p.stdout and p.stdout.count('MOVE ')==4 and 'SWITCH' in p.stdout
            else:
                assert 'remount,rw' not in p.stdout and 'SWITCH' not in p.stdout and 'MOVE ' not in p.stdout
                if mode=='boot':assert 'STOP' in p.stdout
    print('PASS 10 mocked control flows')

