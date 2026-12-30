#!/usr/bin/env python3
"""
从 mainline sm8450.dtsi 单独编译出的数字 DTS（soctest.num.dts）里抽取显示子系统相关
节点，改写成"可注入混合 DTB 的片段"：

  * 节点名加 -ml 后缀（ABL 应用的 stock dtbo 是按 target-path 匹配的，改名后不会被污染）
  * 所有显式 phandle 换成 label（避免与 stock dtb0 里 0x1..0x600 的 phandle 冲突）
  * 跨节点 phandle 引用按 PHLINK 表换成 &label；按 cell 步长解析，避免把索引当 phandle
  * 丢掉落地的下游依赖（interconnect、DP、DSI1、PDC wakeup-parent）

输出：ml_nodes.inc（\\t\\t 缩进、可直接插进 /soc 末尾）
"""
import os
import re
import sys
from pathlib import Path

# 分阶段注入（serial 掉线时用于二分定位挂点）：
#   1 = tlmm + dispcc + rpmhpd           （无 smmu、无 mdss）
#   2 = + apps-smmu
#   3 = + mdss/dpu（不含 dsi/phy/panel）
#   4 = + dsi0/dsi0_phy
#   5 = + panel@0（完整）
STAGE = int(os.environ.get("GT2_DISP_STAGE", "5"))

if len(sys.argv) != 3:
    raise SystemExit("usage: generate_ml_nodes.py <numeric-sm8450.dts> <output-fragment.inc>")
SRC = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()

text = SRC.read_text(encoding="utf-8", errors="surrogateescape")

# ---------------------------------------------------------------- 抽取工具
def find_block(t, name):
    pat = re.compile(r"\n(\t+)" + re.escape(name) + r" \{")
    hits = list(pat.finditer(t))
    if len(hits) != 1:
        raise SystemExit("节点 %r 命中 %d 次" % (name, len(hits)))
    m = hits[0]
    i = t.index("{", m.start())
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
    return t[m.start() + 1:end]


def cut_path(blk, path):
    """按名字路径逐层进入并删除一个子节点（含其前面的空行）。"""
    name = path[0]
    pat = re.compile(r"\n(\t+)" + re.escape(name) + r" \{")
    hits = list(pat.finditer(blk))
    if len(hits) != 1:
        raise SystemExit("子节点 %r 命中 %d 次" % (name, len(hits)))
    m = hits[0]
    i = blk.index("{", m.start())
    depth = 0
    while True:
        c = blk[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    end = blk.find("\n", i) + 1
    if len(path) > 1:
        inner = blk[m.start() + 1:end]
        new_inner = cut_path(inner, path[1:])
        return blk[:m.start() + 1] + new_inner + blk[end:]
    start = m.start()
    while start > 1 and blk[start - 1] == "\n" and blk[start - 2] == "\n":
        start -= 1
    return blk[:start] + blk[end:]


def keep_props_only(blk):
    """只保留节点自身的属性（depth 1 的非子节点行），删掉所有子节点。"""
    lines = blk.split("\n")
    out = []
    depth = 0
    for ln in lines:
        opens, closes = ln.count("{"), ln.count("}")
        if depth == 0 or opens == 0 and depth <= 1:
            out.append(ln)
        depth += opens - closes
    return "\n".join(out)

# 跨节点引用：standalone dtb 里的 phandle -> 混合 DTB 里的 label
PHLINK = {
    "0x43": "&gcc_ml",
    "0x3c": "&rpmhcc_ml",
    "0x3d": "&xo_board_ml",
    "0x42": "&apps_smmu_ml",
    "0x63": "&rpmhpd_ml",
    "0xcc": "&mdss_dsi0_phy_ml",
    "0xc1": "&dispcc_ml",
    "0xc3": "&mdss_ml",
    "0x91": "&tlmm_ml",
    # rpmhpd OPP 节点（required-opps 用）
    "0x37": "&rpmhpd_opp_l30",
    "0xc7": "&rpmhpd_opp_l38",
    "0x38": "&rpmhpd_opp_l40",
    "0x39": "&rpmhpd_opp_l80",
    "0xc8": "&rpmhpd_opp_lc0",
    "0x94": "&rpmhpd_opp_l100",
    # 本次不做的硬件：DSI1 PHY / USB QMP PHY(DP) -> 0 占位（保持 clocks 位置）
    "0xcf": "0x00",
    "0x41": "0x00",
}

# 每个 provider 自己的 cell 数（clocks/resets/power-domains 等的 index 宽度）
CELLS = {
    "0x43": 1,   # gcc
    "0x3c": 1,   # rpmhcc
    "0x3d": 0,   # sleep_clk（fixed-clock，没有 index cell）
    "0x42": 2,   # apps_smmu
    "0x63": 1,   # rpmhpd
    "0xcc": 1,   # mdss_dsi0_phy
    "0xc1": 1,   # dispcc
    "0xc3": 0,   # mdss（interrupt-parent 用，0 cell）
    "0x91": 3,   # tlmm（gpio-ranges: phandle + 3）
    "0xcf": 1,   # mdss_dsi1_phy（本次不用）
    "0x41": 1,   # usb qmpphy（DP，本次不用）
}
# 单 phandle 属性
SINGLE = {"operating-points-v2", "remote-endpoint", "required-opps", "phys", "interrupt-parent"}
# 需要 phandle 解析的属性（按 CELLS 消费索引）
WALK = {"clocks", "assigned-clocks", "assigned-clock-parents", "resets", "power-domains",
        "iommus", "gpio-ranges"}
DROP_PROPS = {"interconnects", "interconnect-names", "wakeup-parent", "reg-name"}

NODES = [
    dict(src="iommu@15000000", new="smmu-ml@15000000", label="apps_smmu_ml", drop=[], stage=2),
    dict(src="clock-controller@af00000", new="clock-controller-ml@af00000", label="dispcc_ml", drop=[], stage=1),
    dict(src="display-subsystem@ae00000", new="display-subsystem-ml@ae00000", label="mdss_ml",
         drop=[["displayport-controller@ae90000"], ["dsi@ae96000"], ["phy@ae96400"],
               ["display-controller@ae01000", "ports", "port@1"],
               ["display-controller@ae01000", "ports", "port@2"]], stage=3),
    dict(src="pinctrl@f100000", new="pinctrl-ml@f100000", label="tlmm_ml", drop="__ALL__", stage=1),
]

# 低于某阶段时要额外删掉的东西
if STAGE < 4:
    for spec in NODES:
        if spec["src"] == "display-subsystem@ae00000":
            spec["drop"] = spec["drop"] + [["dsi@ae94000"], ["phy@ae94400"]]
# 没有 SMMU 时 mdss 不能写 iommus（否则 phandle 解析失败）
if STAGE < 2:
    DROP_PROPS = DROP_PROPS | {"iommus"}
# 没有注入 DSI 时 dispcc 的 dsi0 PHY 父时钟也不存在
if STAGE < 4:
    PHLINK["0xcc"] = "0x00"

used_labels = set()

# 固定 label（PHLINK 里引用的名字必须和这里一致）
PREFERRED = {"phy@ae94400": "mdss_dsi0_phy_ml"}


def label_for(node_name):
    if node_name in PREFERRED and PREFERRED[node_name] not in used_labels:
        used_labels.add(PREFERRED[node_name])
        return PREFERRED[node_name]
    base = "ml_" + re.sub(r"[^0-9a-zA-Z]+", "_", node_name).strip("_")
    n, i = base, 0
    while n in used_labels or (n + "_dsi") in used_labels:
        i += 1
        n = "%s_%d" % (base, i)
    used_labels.add(n)
    return n


def transform(blk, new_name, label, drops):
    indent = re.match(r"\t+", blk).group(0)
    first_nl = blk.index("\n")
    blk = indent + label + ": " + new_name + " {" + blk[first_nl:]
    used_labels.add(label)

    if drops == "__ALL__":
        blk = keep_props_only(blk)
    else:
        for p in drops:
            blk = cut_path(blk, p)

    # --- 收集本子树内的 phandle -> label ---
    lines = blk.split("\n")
    stack = []          # [(indent_len, node_name)]
    pmap = {}
    for idx, ln in enumerate(lines):
        m = re.match(r"(\t+)(?:([A-Za-z0-9_]+): )?([^\s:{]+) \{$", ln)
        if m:
            stack.append((len(m.group(1)), m.group(3), m.group(2)))
            continue
        mc = re.match(r"(\t+)\};$", ln)
        if mc:
            ind = len(mc.group(1))
            while stack and stack[-1][0] >= ind:
                stack.pop()
            continue
        mp = re.match(r"^(\t+)phandle = <(0x[0-9a-f]+)>;$", ln)
        if mp:
            ph = mp.group(2)
            if stack:
                node_name, existing = stack[-1][1], stack[-1][2]
            else:
                node_name, existing = new_name, label
            if existing:
                pmap[ph] = "&" + existing
            else:
                lbl = label_for(node_name)
                pmap[ph] = "&" + lbl
                # 给该节点加上 label
                for j in range(idx - 1, -1, -1):
                    mj = re.match(r"(\t+)([^\s:{]+) \{$", lines[j])
                    if mj and len(mj.group(1)) == len(mp.group(1)) - 1:
                        lines[j] = mj.group(1) + lbl + ": " + mj.group(2) + " {"
                        stack[-1] = (stack[-1][0], node_name, lbl)
                        break
            lines[idx] = None
            continue
    blk = "\n".join(x for x in lines if x is not None)

    # --- 引用替换：按 cell 步长解析 ---
    out = []
    for ln in blk.split("\n"):
        mprop = re.match(r"^(\t+)([a-z0-9,%-]+) = <([^>]*)>;$", ln)
        if not mprop:
            mprop_any = re.match(r"^(\t+)([a-z0-9,%-]+) = ", ln)
            if mprop_any and mprop_any.group(2) in DROP_PROPS:
                continue
            out.append(ln)
            continue
        prop = mprop.group(2)
        if prop in DROP_PROPS:
            continue
        cells = mprop.group(3).split()
        if prop in SINGLE:
            tok = cells[0]
            rep = pmap.get(tok) or PHLINK.get(tok)
            if rep is None:
                raise SystemExit("%s 属性里出现未映射 phandle %s: %s" % (prop, tok, ln.strip()))
            cells[0] = rep
        elif prop in WALK:
            i = 0
            while i < len(cells):
                tok = cells[i]
                if tok == "0x00":
                    for k in range(i, min(i + 2, len(cells))):
                        cells[k] = "0x00"
                    i += 2
                    continue
                rep = pmap.get(tok) or PHLINK.get(tok)
                if rep is None:
                    raise SystemExit("%s 属性里出现未映射 phandle %s: %s" % (prop, tok, ln.strip()))
                ncells = CELLS.get(tok, 1)
                cells[i] = rep
                if rep == "0x00":
                    for k in range(i + 1, min(i + 1 + ncells, len(cells))):
                        cells[k] = "0x00"
                i += 1 + ncells
        ln = "%s%s = <%s>;" % (mprop.group(1), prop, " ".join(cells))
        out.append(ln)
    blk = "\n".join(out)

    blk = blk.replace('status = "disabled";', 'status = "okay";')
    return blk


blocks, report = [], []
for spec in NODES:
    if spec["stage"] > STAGE:
        continue
    raw = find_block(text, spec["src"])
    nb = transform(raw, spec["new"], spec["label"], spec["drop"])
    blocks.append(nb)
    report.append("%-28s -> %-30s label=%s" % (spec["src"], spec["new"], spec["label"]))

# 给 DSI0 的输出端点加 label（面板要用；standalone 里无人引用所以没有 phandle）
for i, b in enumerate(blocks):
    if "display-subsystem-ml" in b:
        old = "\t\t\t\t\tport@1 {\n\t\t\t\t\t\treg = <0x01>;\n\n\t\t\t\t\t\tendpoint {\n\t\t\t\t\t\t};"
        new = ("\t\t\t\t\tport@1 {\n\t\t\t\t\t\treg = <0x01>;\n\n"
               "\t\t\t\t\t\tmdss_dsi0_out_ml: endpoint {\n\t\t\t\t\t\t};")
        if old in b:
            blocks[i] = b.replace(old, new)
            report.append("dsi0 port@1 endpoint -> mdss_dsi0_out_ml")
        break

# 面板节点：挂到 DSI0 控制器下（reg = 0），供电用混合 DTB 里新建的 regulator label
PANEL = """\
\t\t\t\tpanel@0 {
\t\t\t\t\tcompatible = "samsung,s6e3hc3-amb670yf07";
\t\t\t\t\treg = <0x00>;
\t\t\t\t\tvddio-supply = <&vreg_l12c_1p8>;
\t\t\t\t\tvci-supply = <&vreg_l13c_3p0>;
\t\t\t\t\textvdd-supply = <&extvdd_fixed>;
\t\t\t\t\tavdd-supply = <&display_panel_avdd>;
\t\t\t\t\treset-gpios = <&tlmm_ml 0x03 0x01>;
\t\t\t\t};
"""
for i, b in enumerate(blocks):
    if STAGE >= 5 and "display-subsystem-ml" in b:
        anchor = '\t\t\t\tstatus = "okay";\n\n\t\t\t\tports {'
        assert b.count(anchor) == 1
        blocks[i] = b.replace(anchor,
                              '\t\t\t\tstatus = "okay";\n\n' + PANEL + '\n\t\t\t\tports {', 1)
        report.append("dsi@ae94000: + panel@0 (s6e3hc3)")
        break

# 注意：stock A15 的 /soc 是 1/1 地址格式（#address-cells/size-cells = 1），
# 主线 sm8450.dtsi 抽出来的 reg 也是 <addr size> 两格，天然对齐 —— 不要再转 2/2。
SOC_CHILDREN = ("smmu-ml@15000000", "clock-controller-ml@af00000",
                "display-subsystem-ml@ae00000", "pinctrl-ml@f100000")
for i, b in enumerate(blocks):
    head = b.split("\n")[0]
    if not any(n in head for n in SOC_CHILDREN):
        continue
    m = re.search(r"^(\t+)reg = <([^>]*)>;$", b, re.M)
    if not m:
        continue
    cells = m.group(2).split()
    if len(cells) == 4 and cells[0] == "0x00" and cells[2] == "0x00":
        b = (b[:m.start()] + "%sreg = <%s %s>;" % (m.group(1), cells[1], cells[3])
             + b[m.end():])
        blocks[i] = b
        report.append("reg 4->2 格: " + head.strip())
    elif len(cells) == 2:
        report.append("reg(1/1) ok: " + head.strip())
    else:
        raise SystemExit("%s 的 reg 无法处理: %s" % (head.strip(), m.group(2)))

# mdss 子树：主线用 2/2 地址格（mdp/dsi/phy 的 reg 是 4 格一组），
# 这里改成 1/1 与 stock /soc 对齐（否则子设备地址翻译不到）。
for i, b in enumerate(blocks):
    if "display-subsystem-ml" not in b.split("\n")[0]:
        continue
    b = b.replace("\t\t\t#address-cells = <0x02>;", "\t\t\t#address-cells = <0x01>;", 1)
    b = b.replace("\t\t\t#size-cells = <0x02>;", "\t\t\t#size-cells = <0x01>;", 1)
    out = []
    for ln in b.split("\n"):
        m = re.match(r"^(\t{4,})reg = <([^>]*)>;$", ln)
        if m:
            cells = m.group(2).split()
            if len(cells) % 4 == 0 and all(cells[k] == "0x00" for k in range(0, len(cells), 2)
                                           if k + 1 < len(cells)):
                newc = []
                for k in range(0, len(cells), 4):
                    newc += [cells[k + 1], cells[k + 3]]
                ln = "%sreg = <%s>;" % (m.group(1), " ".join(newc))
                report.append("mdss 子节点 reg 4->2: " + " ".join(newc))
        out.append(ln)
    blocks[i] = "\n".join(out)
    break

# 调试开关：GT2_NO_DISPCC_PD=1 时摘掉 dispcc 的 power-domains/required-opps
if os.environ.get("GT2_NO_DISPCC_PD") == "1":
    for i, b in enumerate(blocks):
        if "clock-controller-ml" in b and ": " in b.split("\n")[0]:
            blocks[i] = "\n".join(
                l for l in b.split("\n")
                if not re.match(r"^\t+(power-domains|required-opps) = ", l))
            report.append("dispcc: power-domains/required-opps 已摘除（调试）")
            break

RPMHPD = """\
\t\trpmhpd_ml: power-controller-ml {
\t\t\tcompatible = "qcom,sm8450-rpmhpd";
\t\t\t#power-domain-cells = <0x01>;
\t\t\toperating-points-v2 = <&rpmhpd_opp_table_ml>;

\t\t\trpmhpd_opp_table_ml: opp-table {
\t\t\t\tcompatible = "operating-points-v2";

\t\t\t\topp1 {
\t\t\t\t\topp-level = <0x10>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_l30: opp2 {
\t\t\t\t\topp-level = <0x30>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_l38: opp3 {
\t\t\t\t\topp-level = <0x38>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_l40: opp4 {
\t\t\t\t\topp-level = <0x40>;
\t\t\t\t};

\t\t\t\topp5 {
\t\t\t\t\topp-level = <0x50>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_l80: opp6 {
\t\t\t\t\topp-level = <0x80>;
\t\t\t\t};

\t\t\t\topp7 {
\t\t\t\t\topp-level = <0x90>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_lc0: opp8 {
\t\t\t\t\topp-level = <0xc0>;
\t\t\t\t};

\t\t\t\topp9 {
\t\t\t\t\topp-level = <0xe0>;
\t\t\t\t};

\t\t\t\trpmhpd_opp_l100: opp10 {
\t\t\t\t\topp-level = <0x100>;
\t\t\t\t};

\t\t\t\topp11 {
\t\t\t\t\topp-level = <0x140>;
\t\t\t\t};

\t\t\t\topp12 {
\t\t\t\t\topp-level = <0x150>;
\t\t\t\t};

\t\t\t\topp13 {
\t\t\t\t\topp-level = <0x180>;
\t\t\t\t};

\t\t\t\topp14 {
\t\t\t\t\topp-level = <0x1a0>;
\t\t\t\t};
\t\t\t};
\t\t};
"""

OUT.write_text("\n".join(blocks) + "\n" + RPMHPD, encoding="utf-8")
print("wrote %s (%d B)" % (OUT, OUT.stat().st_size))
for r in report:
    print("  " + r)

