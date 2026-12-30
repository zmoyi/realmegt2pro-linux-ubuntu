#!/usr/bin/env python3
"""
从 Android 15 原厂 dtb0.dts 派生"混合 DTB"源码。

做法（参照 omnipha docs/sm8450-dtb-diff.md 第 16/18/19 节已验证的结论）：
  ABL 只接受以 stock dtb0 为底座的设备树；纯主线 DTB 会在 ~5s 内被判回 fastboot。
  所以这里保留 A15 原树整体结构（/soc 32-bit cells、__symbols__、reserved-memory），
  只做最小必要的"主线化"改动，让 vanilla 主线内核能绑上调试串口 / USB / 帧缓冲。

阶段 1 目标：内核能启动 + 有 USB gadget 控制台（ttyGS0）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if len(sys.argv) != 3:
    raise SystemExit("usage: build_hybrid_dts.py <stock-dtb0.dts> <output.dts>")
SRC = Path(sys.argv[1]).resolve()
DST = Path(sys.argv[2]).resolve()

text = SRC.read_text(encoding="utf-8", errors="surrogateescape")
orig_len = len(text)
log = []


def find_node(t, header):
    """按 '<tabs>header' 唯一定位一个节点块，返回 (start, end) 行边界。"""
    pat = r"\n\t+" + re.escape(header)
    hits = [m.start() for m in re.finditer(pat, t)]
    if len(hits) != 1:
        raise SystemExit("anchor %r 出现 %d 次，需唯一" % (header, len(hits)))
    idx = hits[0] + 1
    start = idx
    i = t.find("{", idx)
    depth = 0
    while True:
        c = t[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = t.find("\n", i) + 1
    return start, end


def patch_block(header, fn, desc):
    global text
    s, e = find_node(text, header)
    blk = text[s:e]
    new = fn(blk)
    if new == blk:
        raise SystemExit("补丁未生效: %s" % desc)
    text = text[:s] + new + text[e:]
    log.append(desc)


def disable_node(header, desc):
    def fn(blk):
        m = re.search(r'status = "[^"]*";', blk)
        if m:
            return blk[:m.start()] + 'status = "disabled";' + blk[m.end():]
        nl = blk.find("\n")
        return blk[:nl + 1] + '\t\t\tstatus = "disabled";\n' + blk[nl + 1:]
    patch_block(header, fn, desc)


# ---------------------------------------------------------------- 1. GCC 主线化
def gcc(blk):
    assert '"qcom,waipio-gcc\\0syscon"' in blk
    blk = blk.replace('"qcom,waipio-gcc\\0syscon"', '"qcom,gcc-sm8450"')
    # 删掉下游 rpmh-regulator 供电引用：主线没有对应驱动，fw_devlink 会永久阻塞 gcc
    for prop in ("vdd_cx-supply", "vdd_mxa-supply"):
        blk = re.sub(r'\t\t\t%s = <[^>]+>;\n' % prop, '', blk)
    old = "\t\t\t#reset-cells = <0x01>;\n\t\t\tphandle = <0x23>;\n"
    new = "\t\t\t#reset-cells = <0x01>;\n\t\t\t#power-domain-cells = <0x01>;\n\t\t\tphandle = <0x23>;\n"
    assert old in blk
    blk = blk.replace(old, new)
    # UFS PHY 的 rx/tx symbol 时钟是 gcc 分支时钟的父时钟（主线 sm8450.dtsi 同样写法）
    old_clk = ('\t\t\tclocks = <0x1f 0x00 0x20>;\n'
               '\t\t\tclock-names = "bi_tcxo\\0sleep_clk";\n')
    new_clk = ('\t\t\tclocks = <0x1f 0x00 0x20 &ufs_phy_ml 0x00 &ufs_phy_ml 0x01 &ufs_phy_ml 0x02>;\n'
               '\t\t\tclock-names = "bi_tcxo\\0sleep_clk\\0ufs_phy_rx_symbol_0_clk'
               '\\0ufs_phy_rx_symbol_1_clk\\0ufs_phy_tx_symbol_0_clk";\n')
    assert old_clk in blk, "gcc 缺 stock clocks 行"
    return blk.replace(old_clk, new_clk)


patch_block("clock-controller@100000 {", gcc,
            "gcc: qcom,waipio-gcc -> qcom,gcc-sm8450 (+#power-domain-cells, -vdd_cx/vdd_mxa-supply, +ufs phy clocks)")

# ------------------------------------------------------- 2. RPMh 时钟控制器主线化
def rpmhclk(blk):
    assert '"qcom,waipio-rpmh-clk"' in blk
    blk = blk.replace('"qcom,waipio-rpmh-clk"', '"qcom,sm8450-rpmh-clk"')
    old = "\t\t\t\t#clock-cells = <0x01>;\n"
    new = ("\t\t\t\t#clock-cells = <0x01>;\n"
           "\t\t\t\tclock-names = \"xo\";\n"
           "\t\t\t\tclocks = <0x279>;\n")  # 0x279 = /soc/clocks/xo_board
    assert old in blk and blk.count(old) == 1
    return blk.replace(old, new)


patch_block("qcom,rpmhclk {", rpmhclk, "rpmhclk: qcom,waipio-rpmh-clk -> qcom,sm8450-rpmh-clk (+xo)")

# --------------------------------------------- 3. apps_rsc tcs-config 10 -> 8 格
OLD_TCS = "qcom,tcs-config = <0x02 0x03 0x00 0x02 0x01 0x02 0x03 0x00 0x04 0x01>;"
NEW_TCS = "qcom,tcs-config = <0x02 0x03 0x00 0x02 0x01 0x02 0x03 0x00>;"
assert text.count(OLD_TCS) == 1
text = text.replace(OLD_TCS, NEW_TCS)
log.append("apps_rsc: tcs-config 10 格 -> 8 格（文档 §36 根因）")

# ------------------------------------------------------------------ 4. /chosen
BOOTARGS = (
    "earlycon=ttyMSM0,115200n8 console=tty0 console=ttyMSM0,115200n8 "
    "quiet loglevel=4 clk_ignore_unused pd_ignore_unused nokaslr "
    "panic=120 oops=panic"
)

def chosen(blk):
    blk = re.sub(r'bootargs = "[^"]*";', 'bootargs = "%s";' % BOOTARGS, blk, count=1)
    blk = re.sub(r'stdout-path = "[^"]*";', 'stdout-path = "framebuffer0";', blk, count=1)
    fb = (
        '\t\t#address-cells = <0x02>;\n'
        '\t\t#size-cells = <0x02>;\n'
        '\t\tranges;\n'
        '\t\tframebuffer0: framebuffer@b8000000 {\n'
        '\t\t\tcompatible = "simple-framebuffer";\n'
        '\t\t\treg = <0x00 0xb8000000 0x00 0x2b00000>;\n'
        '\t\t\twidth = <0x438>;\n'
        '\t\t\theight = <0x96c>;\n'
        '\t\t\tstride = <0x10e0>;\n'
        '\t\t\tformat = "a8r8g8b8";\n'
        '\t\t};\n'
    )
    # 追加到 /chosen 末尾（属性必须写在子节点之前）
    tail = "\t};\n"
    assert blk.endswith(tail)
    return blk[:-len(tail)] + fb + tail


patch_block("chosen {", chosen, "chosen: 主线 bootargs + stdout-path=framebuffer0 + simple-framebuffer")

# --------------------------------------------------------- 5. splash_region 保留区
def reserved(blk):
    node = (
        '\t\tsplash_region: memory@b8000000 {\n'
        '\t\t\treg = <0x00 0xb8000000 0x00 0x2b00000>;\n'
        '\t\t\tno-map;\n'
        '\t\t\tlabel = "cont_splash_region";\n'
        '\t\t};\n\n'
    )
    # 插在 reserved-memory 的属性之后、第一个子节点之前
    m = re.search(r'\t\tphandle = <[^>]+>;\n', blk)
    assert m, "reserved-memory 缺少 phandle 属性"
    return blk[:m.end()] + "\n" + node + blk[m.end():]


patch_block("reserved-memory {", reserved, "reserved-memory: + splash_region(0xb8000000, no-map)")

# ------------------------------------------------- 6. 停用原厂的下游 UART/USB 节点
disable_node("qcom,qup_uart@99c000 {", "disable stock qcom,qup_uart@99c000")
disable_node("ssusb@a600000 {", "disable stock ssusb@a600000")
disable_node("hsphy@88e3000 {", "disable stock hsphy@88e3000")

# ------------------------------------------------ 6.5 UFS：屏蔽原槽位 + 注入 -ml 节点
# A15 的 dtbo overlay 会按路径 `/soc/ufshc@1d84000`、`/soc/ufsphy_mem@1d87000`
# 覆盖这两个节点（塞入下游 compatible + 指向 PMIC LDO 的 vcc/vccq/vdd-hba-supply），
# 而主线没有对应 regulator/gdsc 驱动 -> ufshcd 永久 EPROBE_DEFER。
# 对策（同 omnipha）：原槽位节点改成无驱动的 compatible 让它永不绑定，
# 真正的控制器/PHY 用 -ml 新名字注入，overlay 按路径找不到就不会污染。


def ufshc(blk):
    old = 'compatible = "qcom,ufshc";'
    assert blk.count(old) == 1
    return blk.replace(old, 'compatible = "qcom,ufshc-disabled";')


patch_block("ufshc@1d84000 {", ufshc,
            "ufshc@1d84000: compatible -> qcom,ufshc-disabled（让 dtbo overlay 的 status=ok 也绑不上）")

UFS_NODES = """\
\t\tufs_phy_ml: phy-ml@1d87000 {
\t\t\tcompatible = "qcom,sm8450-qmp-ufs-phy";
\t\t\treg = <0x1d87000 0x1000>;
\t\t\tclock-names = "ref\\0ref_aux\\0qref";
\t\t\tclocks = <0x1f 0x00 0x23 0x9d 0x23 0x95>;
\t\t\tpower-domains = <0x23 0x02>;
\t\t\tresets = <&ufs_mem_hc_ml 0x00>;
\t\t\treset-names = "ufsphy";
\t\t\tvdda-phy-supply = <&ufs_vdda_phy>;
\t\t\tvdda-pll-supply = <&ufs_vdda_pll>;
\t\t\t#clock-cells = <0x01>;
\t\t\t#phy-cells = <0x00>;
\t\t\tlanes-per-direction = <0x02>;
\t\t\tstatus = "okay";
\t\t};

\t\tufs_mem_hc_ml: ufshc-ml@1d84000 {
\t\t\tcompatible = "qcom,sm8450-ufshc\\0qcom,ufshc\\0jedec,ufs-2.0";
\t\t\treg = <0x1d84000 0x3000>;
\t\t\tinterrupts = <0x00 0x109 0x04>;
\t\t\tphys = <&ufs_phy_ml>;
\t\t\tphy-names = "ufsphy";
\t\t\tlanes-per-direction = <0x02>;
\t\t\t#reset-cells = <0x01>;
\t\t\tresets = <0x23 0x19>;
\t\t\treset-names = "rst";
\t\t\tpower-domains = <0x23 0x02>;
\t\t\tclock-names = "core_clk\\0bus_aggr_clk\\0iface_clk\\0core_clk_unipro\\0ref_clk\\0tx_lane0_sync_clk\\0rx_lane0_sync_clk\\0rx_lane1_sync_clk";
\t\t\tclocks = <0x23 0x97 0x23 0x0a 0x23 0x96 0x23 0xa6 0x1f 0x00 0x23 0xa4 0x23 0xa0 0x23 0xa2>;
\t\t\tfreq-table-hz = <0x47868c0 0x11e1a300 0x00 0x00 0x00 0x00 0x47868c0 0x11e1a300 0x47868c0 0x11e1a300 0x00 0x00 0x00 0x00 0x00 0x00>;
\t\t\tstatus = "okay";
\t\t};

"""

# ------------------------------------------------------- 7. 注入主线 -ml 子树
NEW_SOC_NODES = """\
\t\tgeniqup-ml@9c0000 {
\t\t\tcompatible = "qcom,geni-se-qup";
\t\t\treg = <0x9c0000 0x2000>;
\t\t\tclock-names = "m-ahb\\0s-ahb";
\t\t\tclocks = <0x23 0x86 0x23 0x87>;
\t\t\tdma-coherent;
\t\t\t#address-cells = <0x01>;
\t\t\t#size-cells = <0x01>;
\t\t\tranges;
\t\t\tstatus = "okay";

\t\t\tserial@99c000 {
\t\t\t\tcompatible = "qcom,geni-debug-uart";
\t\t\t\treg = <0x99c000 0x4000>;
\t\t\t\tclock-names = "se";
\t\t\t\tclocks = <0x23 0x64>;
\t\t\t\tinterrupts = <0x00 0x260 0x04>;
\t\t\t\tstatus = "okay";
\t\t\t};
\t\t};

\t\tusb1_hsphy: phy-ml@88e3000 {
\t\t\tcompatible = "qcom,sm8450-usb-hs-phy\\0qcom,usb-snps-hs-7nm-phy";
\t\t\treg = <0x88e3000 0x400>;
\t\t\t#phy-cells = <0x00>;
\t\t\tclocks = <0x1f 0x00>;
\t\t\tclock-names = "ref";
\t\t\tresets = <0x23 0x15>;
\t\t\tvdda-pll-supply = <&usb_vdda_pll_0p88>;
\t\t\tvdda18-supply = <&usb_vdda18_1p8>;
\t\t\tvdda33-supply = <&usb_vdda33_3p07>;
\t\t\tqcom,squelch-detector-bp = <0xfffff7d6>;
\t\t\tqcom,hs-disconnect-bp = <0x86c>;
\t\t\tqcom,hs-amplitude-bp = <0xa6e>;
\t\t\tqcom,pre-emphasis-duration-bp = <0x4e20>;
\t\t\tqcom,pre-emphasis-amplitude-bp = <0x9c40>;
\t\t\tqcom,hs-rise-fall-time-bp = <0xffffeffc>;
\t\t\tqcom,hs-crossover-voltage-microvolt = <0xffff86e8>;
\t\t\tqcom,hs-output-impedance-micro-ohms = <0x27ac40>;
\t\t\tqcom,ls-fs-output-impedance-bp = <0x00>;
\t\t\tstatus = "okay";
\t\t};

\t\tusb-ml@a600000 {
\t\t\tcompatible = "qcom,sm8450-dwc3\\0qcom,snps-dwc3";
\t\t\treg = <0xa600000 0xfc100>;
\t\t\tclocks = <0x23 0x14 0x23 0xa9 0x23 0x0c 0x23 0xae 0x23 0xab 0x23 0xaf>;
\t\t\tclock-names = "cfg_noc\\0core\\0iface\\0sleep\\0mock_utmi\\0xo";
\t\t\tassigned-clocks = <0x23 0xab 0x23 0xa9>;
\t\t\tassigned-clock-rates = <0x124f800 0xbebc200>;
\t\t\tinterrupts-extended = <0x01 0x00 0x85 0x04 0x01 0x00 0x82 0x04 0x01 0x00 0x83 0x04 0x3d 0x0e 0x03 0x3d 0x0f 0x03 0x3d 0x11 0x04>;
\t\t\tinterrupt-names = "dwc_usb3\\0pwr_event\\0hs_phy_irq\\0dp_hs_phy_irq\\0dm_hs_phy_irq\\0ss_phy_irq";
\t\t\tpower-domains = <0x23 0x03>;
\t\t\tresets = <0x23 0x1a>;
\t\t\tsnps,dis_u2_susphy_quirk;
\t\t\tsnps,dis_u3_susphy_quirk;
\t\t\tsnps,dis_enblslpm_quirk;
\t\t\tsnps,dis-u1-entry-quirk;
\t\t\tsnps,dis-u2-entry-quirk;
\t\t\tqcom,select-utmi-as-pipe-clk;
\t\t\tdr_mode = "peripheral";
\t\t\tmaximum-speed = "high-speed";
\t\t\tphys = <&usb1_hsphy>;
\t\t\tphy-names = "usb2-phy";
\t\t\tstatus = "okay";
\t\t};

"""


def soc(blk):
    # 追加到 /soc 末尾（/soc 自身的属性必须写在所有子节点之前）
    tail = "\t};\n"
    assert blk.endswith(tail)
    return blk[:-len(tail)] + UFS_NODES + NEW_SOC_NODES + ML_NODES + tail


# 阶段 3：显示子系统（tlmm / apps-smmu / dispcc / mdss+dpu+dsi+phy + panel / rpmhpd）
# 由 gen_ml_nodes.py 从 mainline sm8450.dtsi 的数字反编译结果生成，节点名统一带 -ml
# 后缀以避开本机 stock dtbo 的 target-path 覆盖。
# GT2_DISP_STAGE=0 时完全不注入显示子树（用于判定「内核 vs 设备树」）
DISP_STAGE = int(__import__("os").environ.get("GT2_DISP_STAGE", "5"))
ML_NODES = ""
if DISP_STAGE >= 1:
    ML_PATH = Path(__import__("os").environ.get("GT2_ML_NODES", str(ROOT / "ml_nodes.inc")))
    if not ML_PATH.is_file():
        raise SystemExit("missing ML node fragment; set GT2_ML_NODES or place ml_nodes.inc beside this script")
    ML_NODES = ML_PATH.read_text(encoding="utf-8") + "\n"


patch_block("soc {", soc, "soc: + ufs_phy_ml/ufs_mem_hc_ml, geniqup-ml/serial@99c000, phy-ml@88e3000, usb-ml@a600000, 显示子系统 -ml 子树")

# ------------------------------------------- 8. USB PHY 供电：always-on 占位
REG_NODES = """\
\tusb_vdda_pll_0p88: regulator-usb-vdda-pll {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "usb_vdda_pll_0p88";
\t\tregulator-min-microvolt = <880000>;
\t\tregulator-max-microvolt = <880000>;
\t\tregulator-always-on;
\t};

\tusb_vdda18_1p8: regulator-usb-vdda18 {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "usb_vdda18_1p8";
\t\tregulator-min-microvolt = <1800000>;
\t\tregulator-max-microvolt = <1800000>;
\t\tregulator-always-on;
\t};

\tusb_vdda33_3p07: regulator-usb-vdda33 {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "usb_vdda33_3p07";
\t\tregulator-min-microvolt = <3072000>;
\t\tregulator-max-microvolt = <3072000>;
\t\tregulator-always-on;
\t};

\tufs_vdda_phy: regulator-ufs-vdda-phy {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "ufs_vdda_phy";
\t\tregulator-min-microvolt = <912000>;
\t\tregulator-max-microvolt = <912000>;
\t\tregulator-always-on;
\t};

\tufs_vdda_pll: regulator-ufs-vdda-pll {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "ufs_vdda_pll";
\t\tregulator-min-microvolt = <1200000>;
\t\tregulator-max-microvolt = <1200000>;
\t\tregulator-always-on;
\t};

\textvdd_fixed: regulator-extvdd {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "extvdd_fixed";
\t\tregulator-min-microvolt = <1200000>;
\t\tregulator-max-microvolt = <1200000>;
\t\tregulator-always-on;
\t\tregulator-boot-on;
\t};

\tdisplay_panel_avdd: regulator-panel-avdd {
\t\tcompatible = "regulator-fixed";
\t\tregulator-name = "display_panel_avdd";
\t\tregulator-min-microvolt = <5500000>;
\t\tregulator-max-microvolt = <5500000>;
\t\tgpio = <&tlmm_ml 0x40 0x00>;
\t\tenable-active-high;
\t\tregulator-boot-on;
\t};

"""

# 阶段 0：不注入显示供电占位（panel avdd 引用 &tlmm_ml，会解析失败）
if DISP_STAGE < 1:
    REG_NODES = REG_NODES.split("\textvdd_fixed:")[0]


def mem(blk):
    return blk + "\n" + REG_NODES

patch_block("memory {", mem, "root: + USB/UFS/面板 always-on 稳压器（extvdd、panel avdd@gpio64）")

# --------------------------------------- 9. apps_rsc：注入主线风格 RPMH 调节器容器
# 原厂把每一路都写成 /soc/rsc@17a00000/rpmh-regulator-<资源名>（compatible
# "qcom,rpmh-vrm-regulator"），这是下游绑定，7.3 的 qcom-rpmh-regulator 只认
# "qcom,<pmic>-rpmh-regulators" 容器 + qcom,pmic-id 的写法。这里按主线方式补一套
# 容器（节点名必须是 smps<N>/ldo<N>，驱动据此查 cmd-db 资源），电压取原厂值：
#   ldo5 880mV(UFS PHY) ldo6 1.2V(UFS PLL) ldo7 2.504V(UFS vcc)
#   ldo9 1.2V(UFS vccq) smps12 1.256V(vccq parent)
# 不写 regulator-initial-mode：让驱动从硬件读回当前模式，避免覆盖 bootloader 状态。
REGULATOR_NODES = """\t\t\tregulators {
\t\t\t\tcompatible = "qcom,pm8350-rpmh-regulators";
\t\t\t\tqcom,pmic-id = "b";

\t\t\t\tvreg_s12b_1p25: smps12 {
\t\t\t\t\tregulator-name = "vreg_s12b_1p25";
\t\t\t\t\tregulator-min-microvolt = <0x12ad40>;
\t\t\t\t\tregulator-max-microvolt = <0x155cc0>;
\t\t\t\t};

\t\t\t\tvreg_l5b_0p88: ldo5 {
\t\t\t\t\tregulator-name = "vreg_l5b_0p88";
\t\t\t\t\tregulator-min-microvolt = <0xd6d80>;
\t\t\t\t\tregulator-max-microvolt = <0xdea80>;
\t\t\t\t};

\t\t\t\tvreg_l6b_1p2: ldo6 {
\t\t\t\t\tregulator-name = "vreg_l6b_1p2";
\t\t\t\t\tregulator-min-microvolt = <0x124f80>;
\t\t\t\t\tregulator-max-microvolt = <0x124f80>;
\t\t\t\t};

\t\t\t\tvreg_l7b_2p5: ldo7 {
\t\t\t\t\tregulator-name = "vreg_l7b_2p5";
\t\t\t\t\tregulator-min-microvolt = <0x263540>;
\t\t\t\t\tregulator-max-microvolt = <0x263540>;
\t\t\t\t};

\t\t\t\tvreg_l9b_1p2: ldo9 {
\t\t\t\t\tregulator-name = "vreg_l9b_1p2";
\t\t\t\t\tregulator-min-microvolt = <0x124f80>;
\t\t\t\t\tregulator-max-microvolt = <0x124f80>;
\t\t\t\t};
\t\t\t};

"""
# PM8350C：显示屏供电 L12C(1.8V vddio) / L13C(3.0V vci) / L3C(触摸 vdd)
PM8350C_NODES = """\t\t\tregulators-c {
\t\t\t\tcompatible = "qcom,pm8350c-rpmh-regulators";
\t\t\t\tqcom,pmic-id = "c";

\t\t\t\tvreg_l3c_3p0: ldo3 {
\t\t\t\t\tregulator-name = "vreg_l3c_3p0";
\t\t\t\t\tregulator-min-microvolt = <0x2dc6c0>;
\t\t\t\t\tregulator-max-microvolt = <0x326a40>;
\t\t\t\t};

\t\t\t\tvreg_l12c_1p8: ldo12 {
\t\t\t\t\tregulator-name = "vreg_l12c_1p8";
\t\t\t\t\tregulator-min-microvolt = <0x1b7740>;
\t\t\t\t\tregulator-max-microvolt = <0x1b7740>;
\t\t\t\t};

\t\t\t\tvreg_l13c_3p0: ldo13 {
\t\t\t\t\tregulator-name = "vreg_l13c_3p0";
\t\t\t\t\tregulator-min-microvolt = <0x2dc6c0>;
\t\t\t\t\tregulator-max-microvolt = <0x2dc6c0>;
\t\t\t\t};
\t\t\t};

"""


def apps_rsc(blk):
    tail = "\t\t};\n"
    assert blk.endswith(tail)
    return blk[:-len(tail)] + REGULATOR_NODES + PM8350C_NODES + tail


patch_block("rsc@17a00000 {", apps_rsc,
            "apps_rsc: + 主线风格 pm8350(b) 与 pm8350c 调节器容器（UFS 5 路 + 显示 L3C/L12C/L13C）")

# ------------------------------------------- 10.5 ramoops：改成固定 reg，让 pstore 能抓 panic
# stock 节点用 alloc-ranges + size，新版 ramoops 驱动只认 reg（否则 -EINVAL）。
# 0xa7c5c000 是 stock 分配器每轮都稳定给出的地址（2304 KiB 区域，非 reusable）。
def ramoops(blk):
    blk = blk.replace(
        "\t\t\talloc-ranges = <0x00 0x00 0xffffffff 0xffffffff>;\n",
        "\t\t\treg = <0x00 0xa7c5c000 0x00 0x240000>;\n")
    blk = blk.replace("\t\t\tsize = <0x00 0x240000>;\n", "")
    blk = blk.replace("\t\t\tpmsg-size = <0x200000>;\n",
                      "\t\t\trecord-size = <0x40000>;\n\t\t\tecc-size = <0x00>;\n")
    assert "reg = <0x00 0xa7c5c000" in blk and "record-size" in blk
    return blk


patch_block("ramoops_region {", ramoops,
            "ramoops_region: alloc-ranges -> reg(0xa7c5c000, 2.25M) + record-size 256K（pstore 可读 panic）")

# ------------------------------------------- 10. 给 stock 节点加 label（供 -ml 子树引用）
def add_label(header, label, desc):
    global text
    pat = re.compile(r"\n(\t+)" + re.escape(header))
    hits = [m.start() for m in re.finditer(pat, text)]
    if len(hits) != 1:
        raise SystemExit("label 锚点 %r 命中 %d 次" % (header, len(hits)))
    i = hits[0] + 1
    text = text[:i] + label + ": " + text[i:]
    log.append(desc)


add_label("clock-controller@100000 {", "gcc_ml", "label: gcc_ml")
add_label("qcom,rpmhclk {", "rpmhcc_ml", "label: rpmhcc_ml")
add_label("xo_board {", "xo_board_ml", "label: xo_board_ml")


# ---------------------------------------------------------------------- 输出
DST.write_text(text, encoding="utf-8", errors="surrogateescape")
print("source : %s (%d B)" % (SRC, orig_len))
print("output : %s (%d B)" % (DST, len(text)))
for i, d in enumerate(log, 1):
    print("  [%d] %s" % (i, d))

