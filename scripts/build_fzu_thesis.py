"""Generate 300 DPI publication figures and FZU-formatted undergraduate thesis (.docx) for HelixCodec."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
BENCH_PATH = ROOT / "benchmarks" / "benchmark_results.json"
FIG_DIR = ROOT / "docs" / "figures"
OUT_DOCX = ROOT / "docs" / "102400126_苏钦晨_生物计算_HelixCodec课程论文.docx"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def make_figures(bench: dict) -> list[Path]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    summary = bench["summary"]
    labels = ["2-bit 基线", "Goldman\n无均聚物三进制", "DNA Fountain\n+ RS(255)"]
    densities = [s["net_density_bits_per_nt"] for s in summary]
    passes = [s["overall_pass_rate"] * 100.0 for s in summary]

    # Fig 1: Density vs Overall Biochemical Compliance
    fig, ax1 = plt.subplots(figsize=(6.8, 3.8), dpi=300)
    x = [0, 1, 2]
    w = 0.34
    b1 = ax1.bar([i - w / 2 for i in x], densities, width=w, color="#2E5B88", label="净信息密度 (bits/nt)")
    ax1.set_ylabel("净信息密度 (bits/nt)", color="#2E5B88", fontsize=10)
    ax1.set_ylim(0, 2.3)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in b1:
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.05, f"{bar.get_height():.3f}", ha="center", va="bottom", fontsize=8.5, color="#2E5B88")

    ax2 = ax1.twinx()
    b2 = ax2.bar([i + w / 2 for i in x], passes, width=w, color="#2E8B57", label="生化约束综合通过率 (%)")
    ax2.set_ylabel("生化约束综合通过率 (%)", color="#2E8B57", fontsize=10)
    ax2.set_ylim(0, 118)
    for bar in b2:
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2.2, f"{bar.get_height():.1f}%", ha="center", va="bottom", fontsize=8.5, color="#2E8B57")

    ax1.set_title("三种 DNA 编码方案的净信息密度与生化约束通过率对比", fontsize=11, pad=12)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.5, frameon=True)
    fig.tight_layout()
    f1 = FIG_DIR / "fig1_density_constraints.png"
    fig.savefig(f1, dpi=300)
    plt.close(fig)

    # Fig 2: Substitution Sweep
    sub = bench["substitution_sweep"]
    xs = [r["sub_rate"] * 100.0 for r in sub]
    fig, ax = plt.subplots(figsize=(6.8, 3.7), dpi=300)
    ax.plot(xs, [r["fountain_rs"] * 100 for r in sub], "-o", color="#1E8449", lw=2.2, label="DNA Fountain + RS(255)")
    ax.plot(xs, [r["goldman_ternary"] * 100 for r in sub], "--s", color="#2E5B88", lw=1.8, label="Goldman 无均聚物三进制")
    ax.plot(xs, [r["naive_2bit"] * 100 for r in sub], ":^", color="#C0392B", lw=1.8, label="2-bit 基线编码")
    ax.set_xlabel("碱基替换错误率 (%)", fontsize=10)
    ax.set_ylabel("比特级精确恢复率 (%)", fontsize=10)
    ax.set_ylim(-5, 108)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.set_title("不同碱基替换噪声水平下的文件比特级恢复率对比（15 次蒙特卡洛重复）", fontsize=10.5, pad=10)
    ax.legend(fontsize=8.8)
    fig.tight_layout()
    f2 = FIG_DIR / "fig2_substitution_recovery.png"
    fig.savefig(f2, dpi=300)
    plt.close(fig)

    # Fig 3: Dropout Sweep
    drp = bench["dropout_sweep"]
    xd = [r["dropout_rate"] * 100.0 for r in drp]
    fig, ax = plt.subplots(figsize=(6.8, 3.7), dpi=300)
    ax.plot(xd, [r["fountain_rs"] * 100 for r in drp], "-o", color="#1E8449", lw=2.2, label="DNA Fountain + RS(255)")
    ax.plot(xd, [r["goldman_ternary"] * 100 for r in drp], "--s", color="#2E5B88", lw=1.8, label="Goldman 无均聚物三进制")
    ax.plot(xd, [r["naive_2bit"] * 100 for r in drp], ":^", color="#C0392B", lw=1.8, label="2-bit 基线编码")
    ax.set_xlabel("寡核苷酸丢失率 (%)", fontsize=10)
    ax.set_ylabel("比特级精确恢复率 (%)", fontsize=10)
    ax.set_ylim(-5, 108)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.set_title("不同寡核苷酸丢失率下的文件比特级恢复率对比（15 次蒙特卡洛重复）", fontsize=10.5, pad=10)
    ax.legend(fontsize=8.8)
    fig.tight_layout()
    f3 = FIG_DIR / "fig3_dropout_recovery.png"
    fig.savefig(f3, dpi=300)
    plt.close(fig)

    return [f1, f2, f3]


def set_run_font(run, cn="宋体", en="Times New Roman", size_pt=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)


def add_body_p(doc, text, indent=True, space_after=0, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        set_run_font(r0, cn="黑体", size_pt=12, bold=True)
    r = p.add_run(text)
    set_run_font(r, cn="宋体", size_pt=12)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.5
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_run_font(r, cn="黑体", size_pt=16, bold=True)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    set_run_font(r, cn="黑体", size_pt=14, bold=True)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    set_run_font(r, cn="黑体", size_pt=12, bold=True)
    return p


def add_three_line_table(doc, caption: str, headers: list[str], rows: list[list[str]]):
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(10)
    cap.paragraph_format.space_after = Pt(4)
    r = cap.add_run(caption)
    set_run_font(r, cn="黑体", size_pt=10.5, bold=True)

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
        '</w:tblBorders>'
    )
    tbl_pr.append(borders)

    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell._tc.get_or_add_tcPr().append(
            parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>')
        )
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        rr = p.add_run(h)
        set_run_font(rr, cn="黑体", size_pt=9.5, bold=True)

    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            p = table.cell(i, j).paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            rr = p.add_run(val)
            set_run_font(rr, cn="宋体", size_pt=9.5)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(6)


def add_figure(doc, img_path: Path, caption: str, width_cm: float = 14.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(img_path), width=Cm(width_cm))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(2)
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(caption)
    set_run_font(r, cn="宋体", size_pt=10.5)


def build_docx():
    bench = json.loads(BENCH_PATH.read_text(encoding="utf-8"))
    f1, f2, f3 = make_figures(bench)

    doc = docx.Document()
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.54)
        sec.bottom_margin = Cm(2.54)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.8)
        sec.different_first_page_header_footer = True
        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = hdr.add_run("福州大学《生物计算》课程论文 — HelixCodec：DNA 分子信息存储编解码与纠错仿真平台")
        set_run_font(hr, cn="宋体", size_pt=9, color=(100, 100, 100))

    # ==================== COVER PAGE ====================
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(36)
    r = p.add_run("福 州 大 学")
    set_run_font(r, cn="黑体", size_pt=26, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(36)
    r = p.add_run("《生物计算》课程期末论文")
    set_run_font(r, cn="黑体", size_pt=18, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run("HelixCodec：基于喷泉码与 Reed-Solomon 纠错的\nDNA 分子信息存储编解码与噪声仿真平台设计与实现")
    set_run_font(r, cn="黑体", size_pt=17, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(54)
    r = p.add_run("HelixCodec: Design and Implementation of a Fountain-Code and\nReed-Solomon Based DNA Molecular Storage Codec and Channel Simulation Platform")
    set_run_font(r, cn="Times New Roman", en="Times New Roman", size_pt=12, bold=True)

    cover_rows = [
        ("学生姓名：", "苏钦晨"),
        ("学　　号：", "102400126"),
        ("课程名称：", "生物计算"),
        ("所在单位：", "福州大学"),
        ("开源仓库：", "https://github.com/sabrina1647412733-collab/HelixCodec"),
        ("在线演示：", "http://47.114.60.34:8020"),
        ("完成日期：", "2026 年 12 月"),
    ]
    for k, v in cover_rows:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.line_spacing = 1.65
        rk = cp.add_run(k)
        set_run_font(rk, cn="黑体", size_pt=13, bold=True)
        rv = cp.add_run(v)
        set_run_font(rv, cn="宋体", size_pt=13)

    doc.add_page_break()

    # ==================== CHINESE ABSTRACT ====================
    add_h1(doc, "摘  要")
    add_body_p(
        doc,
        "随着全球数字数据量呈指数级增长，传统硅基与磁介质存储在物理密度上限、能耗与长期保存寿命方面正面临严峻瓶颈。脱氧核糖核酸（DNA）凭借高达约 215 PB/g 的理论信息存储密度、无需持续供电以及长达数千年的化学稳定性，成为下一代冷数据存储与生物计算领域最具潜力的介质之一。然而，DNA 化学合成与高通量测序过程并非理想无噪信道，其高度受限于 GC 含量平衡（通常要求处于 45%–55%）、均聚物连串长度抑制（通常要求不超过 3–4 nt）以及限制性内切酶识别位点规避等生化约束；同时，聚合酶链式反应（PCR）扩增偏倚和测序误差会引发碱基替换（Substitution）、插入缺失（Indel）与整链寡核苷酸丢失（Dropout），导致原始数字载荷的比特级重构极具挑战。"
    )
    add_body_p(
        doc,
        "针对现有 DNA 存储编解码工具普遍存在算法黑盒化、生化约束分析与信道容错评测割裂、缺乏交互式可视化实验平台等问题，本文设计并实现了一个完全开源、可复现的 DNA 分子信息存储编解码与纠错仿真平台 HelixCodec。平台采用纯 Python 透明实现了三套典型 DNA 编码方案：（1）作为理论密度上界参照的 2-bit 直接映射基线（naive_2bit）；（2）受 Goldman 旋转三进制思想启发的严格无均聚物编码（goldman_ternary）；（3）融合 Luby 喷泉码（Robust Soliton 度分布）、PRNG 白化加扰、GF(256) Reed-Solomon（RS）内码纠错与生化约束筛选的混合编码方案（fountain_rs）。在译码侧，平台创新性地实现了“剥离译码（Peeling）+ GF(2) 高斯消元（灭活译码）”两阶段混合译码器，有效克服了中小规模数据块下传统 LT 喷泉码易陷入 2-core 环路而译码停滞的缺陷。此外，系统构建了命令行工具（CLI）、FastAPI REST 接口与高通透暗色 Web 交互工作台，支持任意文件与 FASTA 序列池双向转换、四色碱基语法高亮、实时噪声注入追踪及自动化蒙特卡洛基准评测。"
    )
    add_body_p(
        doc,
        "在 1,024 字节标准测试载荷、每噪声点 15 次固定种子蒙特卡洛重复实验中，HelixCodec 取得了清晰的定量对比结果：naive_2bit 虽具备最高的净信息密度（1.8824 bits/nt），但其最大均聚物达 8 nt，生化约束综合通过率为 0.0%；goldman_ternary 严格实现了零均聚物（max_run = 1 nt）与 96.9% 的生化通过率（净密度 1.1228 bits/nt），但因缺乏链级冗余在丢链噪声下恢复率骤降；fountain_rs 在保持 0.9660 bits/nt 净密度的同时实现了 100.0% 的生化约束通过率（GC 均值 49.91%，max_run = 3 nt），在 0.5% 碱基替换率与 15% 寡核苷酸丢失率下均达到 100.0% 的 SHA-256 比特级精确恢复，即使在 25% 整链丢失下仍维持 93.3% 的完全恢复率。全套系统通过 6 项核心单元测试与 API 集成测试，为生物计算教学、编码算法消融对比与 DNA 存储原型验证提供了透明、轻量的开源基础设施。"
    )
    add_body_p(doc, "生物计算；DNA 信息存储；喷泉码；Reed-Solomon 纠错码；生化约束；噪声信道仿真", indent=False, bold_prefix="关键词：")

    doc.add_page_break()

    # ==================== ENGLISH ABSTRACT ====================
    add_h1(doc, "Abstract")
    add_body_p(
        doc,
        "As global digital data grows exponentially, conventional magnetic and silicon-based storage media face severe bottlenecks in volumetric density, energy consumption, and long-term durability. Deoxyribonucleic acid (DNA) has emerged as a promising next-generation archival medium in bio-computing due to its theoretical density of ~215 PB/g, zero standby power, and multi-millennial chemical stability. Nevertheless, DNA synthesis and high-throughput sequencing constitute a noisy biochemical channel governed by strict sequence constraints—including balanced GC content (typically 45%–55%), bounded homopolymer runs (<= 3–4 nt), and avoidance of restriction-enzyme motifs—while PCR amplification bias and sequencing chemistry introduce base substitutions, insertions/deletions (indels), and whole-oligo dropouts."
    )
    add_body_p(
        doc,
        "To address the lack of transparent, reproducible, and interactive open-source platforms integrating DNA coding, biochemical screening, and channel error simulation, this paper presents HelixCodec, a modular DNA molecular storage codec and error-correction simulation workbench. Implemented transparently in pure Python without opaque C bindings, HelixCodec provides three comparative codecs: (1) a 2-bit direct mapping baseline (naive_2bit); (2) a Goldman-inspired rotating ternary code (goldman_ternary) mathematically guaranteeing zero homopolymers; and (3) a hybrid DNA Fountain + GF(256) Reed-Solomon codec (fountain_rs) incorporating Robust Soliton droplet generation, deterministic PRNG payload whitening, strict biochemical screening, and a two-stage Peeling + GF(2) Gaussian-elimination hybrid decoder that resolves small-K 2-core decoding stalls. HelixCodec further integrates a command-line interface (CLI), FastAPI service, and a modern interactive web workbench supporting arbitrary file-to-FASTA conversion, four-color nucleotide inspection, mutation diff tracing, and automated Monte Carlo benchmarking."
    )
    add_body_p(
        doc,
        "Across 15-trial Monte Carlo benchmarks on a 1,024-byte payload (fixed seed 202612), naive_2bit achieves 1.8824 bits/nt net density but 0.0% biochemical compliance (max homopolymer 8 nt); goldman_ternary guarantees max_run = 1 nt and 96.9% compliance at 1.1228 bits/nt yet fails under oligo dropout; fountain_rs achieves 100.0% biochemical compliance (mean GC 49.91%, max_run = 3 nt) at 0.9660 bits/nt, sustaining 100.0% bit-exact SHA-256 recovery under both 0.5% base substitution and 15% oligo dropout, and 93.3% recovery even at 25% dropout."
    )
    add_body_p(doc, "Bio-computing; DNA Data Storage; Fountain Codes; Reed-Solomon Error Correction; Biochemical Constraints; Channel Simulation", indent=False, bold_prefix="Keywords: ")

    doc.add_page_break()

    # ==================== TABLE OF CONTENTS ====================
    add_h1(doc, "目  录")
    toc_lines = [
        "摘  要",
        "Abstract",
        "第 1 章 绪论",
        "    1.1 研究背景与意义",
        "    1.2 DNA 分子信息存储国内外研究现状",
        "    1.3 现有工具的局限性与本文主要工作",
        "第 2 章 DNA 信息存储的生化约束与信道模型",
        "    2.1 DNA 化学合成与高通量测序流程概述",
        "    2.2 核心生化约束的数学表征",
        "    2.3 合成与测序复合噪声信道建模",
        "第 3 章 HelixCodec 系统总体设计与核心算法实现",
        "    3.1 系统总体架构与模块划分",
        "    3.2 三种 DNA 编码方案的算法设计",
        "    3.3 纯 Python GF(256) Reed-Solomon 内码纠错器实现",
        "    3.4 喷泉码 PRNG 白化与混合译码器（剥离 + GF(2) 高斯消元）",
        "    3.5 命令行工具（CLI）、REST API 与 Web 交互工作台实现",
        "第 4 章 实验设计与基准评测结果分析",
        "    4.1 实验环境与可复现蒙特卡洛评测协议",
        "    4.2 净信息密度与生化约束合规性对比分析",
        "    4.3 碱基替换噪声下的纠错恢复性能分析",
        "    4.4 寡核苷酸丢失下的抗删除性能分析",
        "    4.5 关键工程发现与消融讨论",
        "第 5 章 总结与展望",
        "    5.1 本文主要工作总结",
        "    5.2 系统局限性与未来改进方向",
        "参考文献",
        "附录  开源仓库目录结构与复现说明",
    ]
    for line in toc_lines:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.45
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(line)
        is_ch = line.startswith("第 ") or line in ("摘  要", "Abstract", "参考文献", "附录  开源仓库目录结构与复现说明")
        set_run_font(r, cn="黑体" if is_ch else "宋体", size_pt=11.5, bold=is_ch)

    doc.add_page_break()

    # ==================== CHAPTER 1 ====================
    add_h1(doc, "第 1 章 绪论")

    add_h2(doc, "1.1 研究背景与意义")
    add_body_p(
        doc,
        "人类社会正全面步入以大模型训练、多组学测序、遥感观测与物联网感知为代表的“泽字节（Zettabyte）”数据时代。国际数据公司（IDC）预测，全球每年新产生的数据总量已突破 175 ZB，其中超过 70% 属于访问频率低但需长期归档保存的“冷数据”（如科学原始观测数据、历史文献档案、基因数据库与医疗影像归档）。然而，当前主流的磁盘、磁带与固态闪存介质在物理尺度上正逼近超顺磁极限与光刻工艺极限：磁带存储介质的理论保存寿命通常仅 10–30 年，需要周期性迁移；大型数据中心为维持温湿度与电力供应消耗了全球约 2% 的电能。如何寻找一种在存储密度、保存寿命与绿色能耗上实现数量级跃升的新型信息载体，已成为信息科学与生物计算交叉领域的重大科学问题。"
    )
    add_body_p(
        doc,
        "脱氧核糖核酸（Deoxyribonucleic Acid, DNA）作为自然界历经数十亿年演化优化的遗传信息载体，天然具备作为高密度分子存储介质的独特优势。首先，单个脱氧核糖核苷酸（A、T、C、G）在香农信息论意义下最高可承载 2 bits 信息，考虑实际分子质量与物理封装空间后，DNA 的理论存储密度高达约 215 PB/g（2.15 × 10^17 字节/克），比现代磁带高出约 6 个数量级，理论上仅需数公斤 DNA 即可容纳全人类现存的数字信息。其次，在干燥低温避光条件下，DNA 分子的半衰期可达数百年至数千年，且静态保存期间无需消耗任何电能。最后，只要生命科学与现代医学持续发展，DNA 测序与合成技术就不会像软盘或磁带驱动器那样过时，具备天然的“跨世纪可读性”。"
    )
    add_body_p(
        doc,
        "尽管 DNA 存储前景广阔，将二进制比特流可靠地写入核酸分子并无损读出并非简单的字符替换。DNA 化学合成（如亚磷酰胺固相合成与芯片并行合成）、PCR 指数扩增与高通量测序（如 Illumina 边合成边测序与 Nanopore 纳米孔测序）共同构成了一个高度非对称、带有严格生化约束的噪声通信信道。因此，面向 DNA 分子信道的编码理论、纠错算法与可复现仿真平台，正是生物计算学科连接信息论、离散数学与分子生物学的核心枢纽。"
    )

    add_h2(doc, "1.2 DNA 分子信息存储国内外研究现状")
    add_body_p(
        doc,
        "现代高通量 DNA 信息存储的工程突破始于 2012 年。Church 等人在《Science》发表的里程碑式工作中，采用 1 bit/nt 的简单映射（A/C 表示 0，G/T 表示 1）成功将一部 5.27 Mb 的书籍编码为 54,898 条 159 nt 的寡核苷酸链并完成测序读出。该方法通过允许编码器在两个候选碱基间自由选择来人工规避均聚物和极端 GC 含量，但净信息密度偏低且缺乏系统级纠错码，解码阶段仍出现少量比特错误。"
    )
    add_body_p(
        doc,
        "2013 年，Goldman 等人在《Nature》提出了一种经典的无均聚物旋转三进制编码（Rotating Ternary Code）：先利用霍夫曼编码将字节流压缩为三进制序列（Trit），再依据前一个碱基从其余三种碱基中查表选取当前碱基。该方案从数学构造上彻底消除了任意长度大于 1 的均聚物连串，并通过四重重叠切片（4-fold overlapping chunks）应对单链丢失，但四重重叠带来了高达 75% 的冗余开销，有效密度降至约 0.33 bits/nt。2015 年，Grass 等人在《Angewandte Chemie》首次引入外码与内码级联的 Reed-Solomon（RS）乘积纠错结构，并在二氧化硅纳米微球中完成了加速老化实验，证明了 DNA 在模拟千年保存条件下的零误码恢复能力。"
    )
    add_body_p(
        doc,
        "2017 年，Erlich 与 Zielinski 在《Science》提出“DNA Fountain（DNA 喷泉码）”架构，将通信领域的 Luby Transform（LT）喷泉码与生化约束筛选器结合：编码器依据鲁棒孤子分布（Robust Soliton Distribution）不断生成携带随机种子与数据块异或和的水滴（Droplets），在拼接 Reed-Solomon 校验字节后映射为 DNA 序列；若某条候选序列不满足 GC 含量（45%–55%）或最大均聚物（≤ 3 nt）约束，则直接丢弃并继续生成下一水滴，直至获得足够数量的合规寡核苷酸。该工作将实际净信息密度推进至 1.57 bits/nt（接近生化约束下的香农容量极限约 1.98 bits/nt），同时天然具备优异的抗寡核苷酸丢失能力。此后，Organick 等人（Nature Biotechnology, 2018）实现了 200 MB 规模的随机访问 DNA 存储，Anavy 等人（Nature Biotechnology, 2019）则探索了复合字母表（Composite DNA Letters）以进一步突破单碱基 2 bits 的逻辑密度限制。国内清华大学、天津大学、东南大学与华大基因等团队近年来也在动态 DNA 存储、纠删码优化及纳米孔实时译码方向取得了重要进展。"
    )

    add_h2(doc, "1.3 现有工具的局限性与本文主要工作")
    add_body_p(
        doc,
        "调研现有 DNA 存储开源代码库可以发现，多数研究原型存在以下三方面不足：（1）底层有限域与纠错码常依赖外部 C/C++ 编译扩展，跨平台部署困难，且算法内部过程对学习者呈黑盒状态；（2）编码器、生化约束评估器与测序噪声仿真器分散在不同脚本中，缺少在同一载荷与固定随机种子下的标准化横向基准评测；（3）几乎全部以纯命令行脚本为主，缺乏直观的四色碱基序列检视、突变位点高亮追踪与参数实时交互实验界面。"
    )
    add_body_p(
        doc,
        "针对上述痛点，本文设计并完整实现了开源生物计算平台 HelixCodec，主要贡献如下：（1）采用纯 Python 从零透明实现了 GF(256) Reed-Solomon 编解码器（含伴随式、Berlekamp-Massey、钱搜索与 Forney 纠错算法）以及 naive_2bit、goldman_ternary、fountain_rs 三套可比 DNA 编码方案；（2）针对中小载荷下 DNA Fountain 易遭遇 32 位种子头产生 AAAA 均聚物及剥离译码陷入 2-core 环路的问题，引入了确定性 PRNG 载荷白化与“剥离译码 + GF(2) 高斯消元”混合译码器；（3）构建了覆盖碱基替换、插入缺失与寡核苷酸丢失的可复现噪声信道仿真器及自动化蒙特卡洛基准评测引擎；（4）交付了集 CLI、FastAPI 服务与 Apple 级暗色 Web 工作台于一体的零构建依赖开源系统，并完成了严谨的定量对比实验与单元测试验证。"
    )

    # ==================== CHAPTER 2 ====================
    add_h1(doc, "第 2 章 DNA 信息存储的生化约束与信道模型")

    add_h2(doc, "2.1 DNA 化学合成与高通量测序流程概述")
    add_body_p(
        doc,
        "一个完整的 DNA 分子信息存储闭环包含五个核心阶段：数字编码（Encoding）、寡核苷酸化学合成（Synthesis）、分子池保存与 PCR 扩增（Storage & PCR）、高通量测序读出（Sequencing）以及数字译码与校验（Decoding）。由于当前亚磷酰胺固相合成技术的单步偶联效率约为 99.0%–99.5%，当单条寡核苷酸长度超过 200–300 nt 时，全长正确产物的比例呈指数衰减（0.995^200 ≈ 36.7%）。因此，实用 DNA 存储系统通常将待存储文件切分为若干短数据块，编码为长度约 120–200 nt 的短寡核苷酸池（Oligo Pool）进行并行合成与测序。"
    )

    add_h2(doc, "2.2 核心生化约束的数学表征")
    add_body_p(
        doc,
        "为抑制化学合成失败、PCR 扩增偏倚（Amplification Bias）及测序滑移错误，进入合成池的每条 DNA 序列 S = (s_1, s_2, ..., s_L) ∈ {A, C, G, T}^L 必须满足多项生化约束。HelixCodec 在 constraints.py 模块中对以下四项指标进行了精确建模与自动化检测："
    )
    add_body_p(
        doc,
        "（1）GC 含量平衡（GC Content）：鸟嘌呤（G）与胞嘧啶（C）之间形成三条氢键，而腺嘌呤（A）与胸腺嘧啶（T）之间仅形成两条氢键。若局部或整链 GC 含量过高（> 55%），DNA 双链解链温度（Tm）过高，易形成稳定的二级发夹结构（Hairpin）并阻碍 DNA 聚合酶延伸；若 GC 含量过低（< 45%），双链热稳定性不足，同样导致 PCR 扩增效率骤降。整链 GC 含量定义为：GC(S) = (N_G + N_C) / L，标准合成筛选窗口设定为 GC(S) ∈ [0.45, 0.55]。"
    )
    add_body_p(
        doc,
        "（2）均聚物最大连串长度（Maximum Homopolymer Run）：连续相同的碱基（如 AAAA 或 GGGGG）在边合成边测序和纳米孔测序中极易引起信号饱和与碱基滑移（Slippage），造成插入或缺失错误。定义最大均聚物长度 R_max(S) = max{r | ∃i, s_i = s_{i+1} = ... = s_{i+r-1}}。HelixCodec 默认设定筛选阈值为 R_max(S) ≤ 3 nt，并专门提供数学上保证 R_max(S) = 1 nt 的旋转三进制编码作为对照。"
    )
    add_body_p(
        doc,
        "（3）限制性内切酶位点规避（Restriction Motif Avoidance）：在分子生物学下游操作中，若编码序列意外包含常见限制性内切酶识别序列（如 EcoRI 的 GAATTC、BamHI 的 GGATCC、HindIII 的 AAGCTT、NotI 的 GCGGCCGC），可能在酶切或文库构建过程中被错误截断。筛选器对上述位点进行全链扫描并主动剔除命中序列。"
    )
    add_body_p(
        doc,
        "（4）香农信息熵与净存储密度（Shannon Entropy & Net Density）：设四碱基在寡核苷酸池中的经验频率为 p_b (b ∈ {A, C, G, T})，则序列池的一阶香农熵 H = -Σ p_b log_2(p_b)（理论最大值 2.0 bits/nt，越接近 2.0 说明四碱基分布越均衡）。系统的实际净信息密度定义为 ρ_net = (8 × B_orig) / N_total（单位：bits/nt），其中 B_orig 为原始载荷字节数，N_total 为编码后寡核苷酸池的总碱基数。该指标综合反映了编码映射、块索引头、纠错校验字节与喷泉冗余的总体空间效率。"
    )

    add_h2(doc, "2.3 合成与测序复合噪声信道建模")
    add_body_p(
        doc,
        "真实 DNA 存储信道同时包含“碱基级错误”与“链级丢失”两类退化机制。参考 Illumina 与芯片合成的经验错误统计（典型替换率 0.1%–1.0%，PCR 后链丢失率 5%–20%），HelixCodec 在 channel.py 中构建了由固定随机种子驱动的可复现复合信道仿真器，包含三个独立可控参数：（1）寡核苷酸丢失率 p_drop：每条寡核苷酸链以概率 p_drop 在扩增或测序采样中整链丢失；（2）碱基替换率 p_sub：存活链上的每个碱基以概率 p_sub 等概率突变为其余三种碱基之一；（3）插入缺失率 p_indel：每个位点以 p_indel / 2 的概率发生碱基删除或随机碱基插入。仿真器不仅输出含噪寡核苷酸池，还精确记录总丢链数、替换数、受影响链数以及前 12 条样本链的逐碱基差异位点索引，供前端工作台可视化高亮追踪。"
    )

    # ==================== CHAPTER 3 ====================
    add_h1(doc, "第 3 章 HelixCodec 系统总体设计与核心算法实现")

    add_h2(doc, "3.1 系统总体架构与模块划分")
    add_body_p(
        doc,
        "为兼顾科研可复现性、代码可读性与工程实用性，HelixCodec 采用高内聚、低耦合的四层架构设计：（1）有限域与生化约束基础层（rs.py、constraints.py），纯 Python 实现 GF(256) 算术、RS 编解码与生化筛选器；（2）DNA 编解码与信道仿真核心层（codecs.py、channel.py、benchmark.py），统一封装三套 DNA 编解码器、复合噪声信道与蒙特卡洛基准评测管线；（3）服务与命令行接口层（cli.py、api.py），提供标准的 encode / decode / simulate / benchmark 子命令及 FastAPI REST 接口；（4）Web 交互展示层（web/dist/），以零前端构建依赖的方式由 FastAPI 直接托管，呈现高通透暗色毛玻璃风格的编解码实验室、噪声信道仿真器与基准评测竞技场。"
    )

    add_h2(doc, "3.2 三种 DNA 编码方案的算法设计")
    add_body_p(
        doc,
        "为系统研究“编码密度—生化合规性—抗噪容错性”之间的帕累托权衡，HelixCodec 在同一帧结构与校验接口下实现了三种代表性方案："
    )
    add_body_p(
        doc,
        "（1）2-bit 直接映射基线（naive_2bit）：将原始字节流按固定 chunk_size 切分为 K 个数据块，每块前置 2 字节大端块序号（支持最多 65,535 块），可选附加 RS 校验字节，再按 00→A、01→C、10→G、11→T 直接转换。该方案速度最快且净密度接近 2.0 bits/nt 上限，但不对序列施加任何生化约束，面对零字节填充或重复文本极易产生长均聚物与严重 GC 偏斜。"
    )
    add_body_p(
        doc,
        "（2）Goldman 旋转三进制编码（goldman_ternary）：将帧内每个字节（0–255）展开为固定 6 位三进制数（3^6 = 729 ≥ 256），随后引入状态转移旋转映射表：设前一碱基为 prev，当前三进制位 t ∈ {0, 1, 2} 仅从 {A, C, G, T} \\ {prev} 的其余三个碱基中按循环顺序选取（例如 prev=A 时 0→C, 1→G, 2→T）。由于每一步输出碱基必然不同于前一位碱基，该算法从数学构造上 100% 保证全池任意位置均无均聚物（max_run ≡ 1 nt），且四碱基分布高度均匀。其代价在于每字节需 6 个碱基（理论上限 8/6 = 1.333 bits/nt），且因差分编码特性，单碱基替换可能触发非法相同碱基转移。"
    )
    add_body_p(
        doc,
        "（3）DNA Fountain + GF(256) RS 混合编码（fountain_rs）：首先基于块数 K 构造鲁棒孤子分布（Robust Soliton Distribution，参数 c = 0.1, δ = 0.05）的累积概率表。编码循环中，每生成一个新的 32 位伪随机种子 s，即按该分布抽取度数 d ∈ [1, K] 并无放回采样 d 个数据块索引，对对应数据块执行逐字节异或得到水滴载荷。将 4 字节种子头与白化后的载荷拼接，附加 nsym 字节 GF(256) RS 内码校验后转为 2-bit DNA 序列，最后送入 screen_oligo 生化筛选器检验 GC 范围、均聚物上限与限制性内切酶位点；仅全部合规的序列被收入最终寡核苷酸池，直至达到目标冗余条数 ceil(K × redundancy)。"
    )

    add_h2(doc, "3.3 纯 Python GF(256) Reed-Solomon 内码纠错器实现")
    add_body_p(
        doc,
        "DNA 喷泉码虽能高效抵御整链丢失，但一旦单条水滴内发生哪怕 1 个碱基替换（对应 1 字节错误），若不经内码纠错直接参与异或剥离，错误会迅速污染整张译码图。因此，HelixCodec 在 rs.py 中完整实现了定义在伽罗瓦域 GF(2^8)（本原多项式 P(x) = x^8 + x^4 + x^3 + x^2 + 1，即 0x11D）上的系统型 Reed-Solomon 码。系统预计算 512 项指数表 EXP 与 256 项对数表 LOG，使有限域乘除法均在 O(1) 时间内完成。"
    )
    add_body_p(
        doc,
        "编码阶段，针对指定校验字节数 nsym（偶数，最大纠错能力 t = nsym / 2 字节），构造生成多项式 G(x) = Π_{i=0}^{nsym-1} (x - α^i)（α = 2），通过多项式长除求余并将余式拼接至数据尾部。译码阶段执行标准的四步代数译码流程：（1）伴随式计算：评估接收码字多项式在 α^0, ..., α^{nsym-1} 处的取值 S_1, ..., S_{nsym}，若全为零则无错直接返回；（2）Berlekamp-Massey 迭代：求取最小阶错误定位多项式 Λ(x)；（3）钱搜索（Chien Search）：遍历码字位置检验 Λ(α^{-i}) = 0，精确定位全部错误字节下标；（4）Forney 纠错幅值计算：构造错误评估多项式 Ω(x) = S(x)Λ(x) mod x^{nsym}，由于生成根起始幂次 fcr = 0，分子因子 X_i 与分母形式导数 Λ'(X_i^{-1}) 中的 X_i 恰好约去，从而精确求得每处错误幅值 e_i = Ω(X_i^{-1}) / Π_{j≠i}(1 - X_j X_i^{-1}) 并执行异或修正。修正后再次验证全伴随式归零，若错误字节超过 t 则安全拒收该条损坏寡核苷酸，交由外层喷泉码通过冗余水滴自动补齐。"
    )

    add_h2(doc, "3.4 喷泉码 PRNG 白化与混合译码器设计")
    add_body_p(
        doc,
        "在实际工程实现与单元测试验证过程中，本文发现并解决了传统教学级 DNA Fountain 实现中的两个关键瓶颈："
    )
    add_body_p(
        doc,
        "（1）确定性 PRNG 载荷白化与 32 位种子混洗：若采用连续递增的小整数（如 1, 2, 3, ...）按大端序打包为 4 字节种子头，其最高字节恒为 0x00，对应 DNA 序列起始必为 AAAA（4 连均聚物），会直接触发 max_run ≤ 3 的生化过滤导致 100% 水滴被拒绝；同时，重复性较高的文本载荷经少量块异或后仍易出现局部 GC 失衡。为此，HelixCodec 采用黄金比例乘法哈希步进（步长 0x6D2B79F5）在完整 32 位空间均匀采样种子，并利用基于种子的确定性伪随机掩码对水滴载荷执行异或白化（Whitening），译码时依据恢复出的种子头精确去白化。该机制零额外存储开销，使水滴生化筛选通过率大幅跃升，并保证了序列池的香农熵接近 2.0 极限。"
    )
    add_body_p(
        doc,
        "（2）“剥离译码 + GF(2) 高斯消元”两阶段混合译码器：经典的置信传播剥离译码（Belief Propagation / Peeling）仅在数据块数 K 较大（如 K ≥ 500）时具有渐近低开销特性；当 K 较小（如 K = 15–50）且叠加链丢失时，剩余度数 ≥ 2 的水滴极易形成 2-core 环路导致纯剥离译码提前停滞（例如仅解出 11/26 块），即使此时方程组在二元域 GF(2) 上已经满秩。借鉴现代 RaptorQ 码的灭活译码思想，HelixCodec 在快速剥离阶段结束后，自动将尚未解出的未知块压缩为紧凑的比特掩码矩阵，在 GF(2) 上执行按位异或前向消元与回代求解。实验证明，只要存活有效水滴数略高于 K，混合译码器即可实现近乎 100% 的满秩精确重构。"
    )

    add_h2(doc, "3.5 命令行工具、REST API 与 Web 交互工作台实现")
    add_body_p(
        doc,
        "在软件工程层面，HelixCodec 同时提供三类用户入口：（1）CLI 工具（python -m helixcodec）：支持 encode、decode、simulate 与 benchmark 四个标准子命令，输出标准 FASTA 序列文件与附带 SHA-256 指纹的元数据 JSON，便于脚本化批量处理大文件；（2）FastAPI 后端（helixcodec/api.py）：暴露 /api/encode、/api/simulate、/api/benchmark 与 /api/presets 接口，并对输入参数执行严格的 Pydantic 边界校验；（3）交互式暗色 Web 工作台（web/dist/）：参考现代桌面专业软件的暗色毛玻璃与同心圆角设计语言，将 A、T、C、G 四碱基以高辨识度四色语义高亮呈现，提供 GC 含量十区间直方图、碱基比例条、噪声突变位点逐碱基标红以及三算法基准曲线实时绘制功能。前端采用纯原生 ES 模块实现，无需 Node.js 编译构建，克隆仓库后仅需安装 Python 依赖即可一键运行。"
    )

    # ==================== CHAPTER 4 ====================
    add_h1(doc, "第 4 章 实验设计与基准评测结果分析")

    add_h2(doc, "4.1 实验环境与可复现蒙特卡洛评测协议")
    add_body_p(
        doc,
        "全部实验均在本地 Windows 11 工作站（Python 3.12.14，FastAPI 0.115+，pytest 8.3.5）上完成。为保证结果完全可复现，所有基准测试均采用固定随机种子（seed = 202612）和统一的 1,024 字节标准科学文本载荷（SHA-256 前缀 3f0442e2...），分块大小统一设定为 chunk_size = 32 B（K = 32 块），生化合规标准统一设定为 GC ∈ [45%, 55%] 且 max_homopolymer ≤ 3 nt。在噪声耐受度测试中，分别沿碱基替换率（0.0%、0.2%、0.5%、1.0%、1.5%、2.0%）与寡核苷酸丢失率（0%、5%、10%、15%、20%、25%）两个维度进行网格扫描，每个参数点独立执行 15 次蒙特卡洛重复实验，严格以“解码还原文件的 SHA-256 哈希与原始载荷完全一致”作为单次成功判据。"
    )

    add_h2(doc, "4.2 净信息密度与生化约束合规性对比分析")
    s_rows = []
    for s in bench["summary"]:
        s_rows.append([
            s["label"],
            f"{s['rs_nsym']} B",
            f"{s['redundancy']:.2f}×",
            f"{s['oligo_count']} 条 / {s['total_nt']} nt",
            f"{s['net_density_bits_per_nt']:.4f}",
            f"{s['gc_mean']*100:.2f}%",
            f"{s['max_homopolymer']} nt",
            f"{s['overall_pass_rate']*100:.1f}%",
            f"{s['shannon_entropy']:.4f}",
        ])
    add_three_line_table(
        doc,
        "表 4-1  三种 DNA 编码方案的净信息密度与生化约束合规性实测对比（1,024 B 载荷）",
        ["编码方案", "RS校验", "冗余度", "链数/总碱基", "净密度(bits/nt)", "GC均值", "最大均聚物", "综合通过率", "香农熵"],
        s_rows,
    )
    add_figure(doc, f1, "图 4-1  三种 DNA 编码方案的净信息密度与生化约束综合通过率对比")
    add_body_p(
        doc,
        "由表 4-1 与图 4-1 可见，三种编码方案在密度与生化合规性之间呈现显著的权衡关系。naive_2bit 仅需 4,352 nt 即可编码 1,024 B 载荷，净信息密度高达 1.8824 bits/nt（接近 2.0 bits/nt 理论上限），但由于 ASCII 英文文本的高位比特分布高度不均，其平均 GC 含量偏高至 57.19%，最大均聚物达到 8 nt，导致 GC 通过率仅 28.1%，综合生化通过率为 0.0%，在真实核酸合成中极易产生大量合成失败链。"
    )
    add_body_p(
        doc,
        "goldman_ternary 通过旋转三进制状态机将最大均聚物严格锁定在 1 nt，且香农熵高达 1.9999 bits/nt（几乎达到绝对均匀分布），GC 均值 50.08%，综合生化通过率跃升至 96.9%，净密度为 1.1228 bits/nt。fountain_rs 则在引入 4 字节 RS 校验与 1.65× 喷泉冗余后，净密度为 0.9660 bits/nt（共生成 53 条 160 nt 寡核苷酸链），凭借主动筛选器与 PRNG 白化机制实现了 100.0% 的 GC 与均聚物双重通过率（GC 均值 49.91%，最大均聚物 3 nt，限制性内切酶位点命中数 0），且编码耗时仅 82.75 ms，完全满足实用交互与化学合成规范要求。"
    )

    add_h2(doc, "4.3 碱基替换噪声下的纠错恢复性能分析")
    sub_rows = [
        [f"{r['sub_rate']*100:.1f}%", f"{r['naive_2bit']*100:.1f}%", f"{r['goldman_ternary']*100:.1f}%", f"{r['fountain_rs']*100:.1f}%"]
        for r in bench["substitution_sweep"]
    ]
    add_three_line_table(
        doc,
        "表 4-2  不同碱基替换率下三种方案的比特级精确恢复率（15 次蒙特卡洛重复）",
        ["碱基替换率", "2-bit 基线编码", "Goldman 无均聚物三进制", "DNA Fountain + RS(255)"],
        sub_rows,
    )
    add_figure(doc, f2, "图 4-2  碱基替换错误率与文件比特级精确恢复率关系曲线")
    add_body_p(
        doc,
        "如表 4-2 与图 4-2 所示，在无噪信道（0.0%）下三种方案均能 100.0% 无损恢复原始载荷。但一旦注入 0.2% 的碱基替换噪声（平均每条 136–228 nt 的寡核苷酸链约出现 0.3–0.5 个碱基错误），naive_2bit 因缺乏纠错码立即降至 0.0% 恢复率。值得关注的是，配备了 4 字节 RS 校验的 goldman_ternary 在 0.2% 替换率下同样跌至 0.0%，其深层机理在于旋转三进制的“差分状态转移”特性：只要替换后的碱基恰好与相邻碱基相同（发生概率约 1/3），就会在映射层触发非法均聚物异常并导致整链被丢弃，而在无喷泉冗余的 1.0× 链数下，丢弃任意 1 条链即无法重构全部 32 块数据。相比之下，fountain_rs 凭借“GF(256) RS 内码纠正单链内 ≤ 2 字节错误 + 喷泉码冗余容忍超限坏链”的双层保护机制，在 0.2% 与 0.5% 替换率下均保持 100.0% 的完全恢复率，在高达 1.0% 的严苛替换噪声下仍维持 86.7% 的无损恢复率，充分验证了内外码级联架构的优越性。"
    )

    add_h2(doc, "4.4 寡核苷酸丢失下的抗删除性能分析")
    drp_rows = [
        [f"{r['dropout_rate']*100:.0f}%", f"{r['naive_2bit']*100:.1f}%", f"{r['goldman_ternary']*100:.1f}%", f"{r['fountain_rs']*100:.1f}%"]
        for r in bench["dropout_sweep"]
    ]
    add_three_line_table(
        doc,
        "表 4-3  不同寡核苷酸丢失率下三种方案的比特级精确恢复率（15 次蒙特卡洛重复）",
        ["寡核苷酸丢失率", "2-bit 基线编码", "Goldman 无均聚物三进制", "DNA Fountain + RS(255)"],
        drp_rows,
    )
    add_figure(doc, f3, "图 4-3  寡核苷酸丢失率与文件比特级精确恢复率关系曲线")
    add_body_p(
        doc,
        "在 PCR 扩增偏倚引起的寡核苷酸整链丢失实验中（表 4-3、图 4-3），naive_2bit 与 goldman_ternary 因每条链唯一对应一个原始数据块，在 5% 丢失率下全文件幸存概率理论上界仅为 (1 - 0.05)^32 ≈ 19.4%（实测均为 20.0%），到 10% 丢失率时完全崩溃（0.0%）。而 fountain_rs 凭借 1.65× 无速率喷泉水滴与 GF(2) 混合高斯消元译码，在 5%、10%、15% 丢链率下连续实现 100.0% 比特级精确恢复；即便在极端 20% 与 25% 整链丢失（平均丢失约 13 条链）条件下，仍以 93.3% 的高成功率完整还原原始文件。"
    )

    add_h2(doc, "4.5 关键工程发现与消融讨论")
    add_body_p(
        doc,
        "在 HelixCodec 开发与自动化测试（6 项核心 pytest 用例全通过）过程中，有两个关键消融发现对生物计算工程实践极具参考价值：其一，未引入 PRNG 白化与 32 位种子混洗前，大端序小整数种子头恒定产生的 AAAA 均聚物会导致严格生化筛选（max_run ≤ 3）几乎全军覆没；引入确定性白化后，水滴筛选一次通过率显著提升且零存储开销。其二，在 K = 26–32 的中小块数区间，纯置信传播剥离译码在叠加 10% 丢链后因 2-core 环路停滞仅能解出约 42% 的数据块；加入仅 40 行代码的 GF(2) 高斯消元回退后，译码恢复率直接跃升至 100%，且对 K ≤ 200 的数据规模计算延迟控制在毫秒级。这一现象直观印证了有限长喷泉码理论中“灭活译码”的必要性。"
    )

    # ==================== CHAPTER 5 ====================
    add_h1(doc, "第 5 章 总结与展望")

    add_h2(doc, "5.1 本文主要工作总结")
    add_body_p(
        doc,
        "围绕生物计算领域的前沿课题——DNA 分子信息存储，本文从底层数学原理到全栈软件工程完整设计并开源了 HelixCodec 编解码与纠错仿真平台。系统透明实现了 GF(256) Reed-Solomon 纠错码、三种对比 DNA 编码方案、生化约束分析器、合成与测序复合噪声信道仿真器以及 CLI / REST API / Apple 暗色风格交互式 Web 工作台。通过 15 次蒙特卡洛重复基准实验，定量刻画了 2-bit 基线、Goldman 无均聚物三进制与 DNA Fountain + RS 在净存储密度、生化约束合规率、抗碱基替换与抗寡核苷酸丢失维度的全面表现，并验证了 PRNG 白化与 GF(2) 混合译码器的关键价值。项目代码结构清晰、测试完备、文档齐全，已具备直接作为生物计算教学实验与科研原型的实用价值。"
    )

    add_h2(doc, "5.2 系统局限性与未来改进方向")
    add_body_p(
        doc,
        "客观审视当前版本的 HelixCodec，仍有三方面值得在未来版本中深入演进：（1）抗插入/缺失（Indel）同步纠错能力：目前内码采用字节对齐的 Reed-Solomon 码，擅长纠正碱基替换但难以直接纠正破坏帧长度的 Indel 错误；后续可引入 Varshamov-Tenengolts（VT）码、水印码（Watermark Codes）或基于多序列比对（MSA）的共识序列重构模块，进一步提升对 Nanopore 长读长测序高 Indel 噪声的鲁棒性。（2）热力学二级结构预测：当前筛选器主要聚焦 GC 含量、均聚物与常见内切酶位点，未来可集成最小自由能（MFE）发夹结构评估与引物二聚体检测，使筛选标准更贴近真实芯片合成工艺。（3）大规模文件并行流式编解码：当前纯 Python 实现适合教学演示与百 KB 级原型验证，未来可通过 Numba/Rust 加速有限域乘法与 GF(2) 稀疏矩阵消元，支持 MB 至 GB 级大文件的高速编解码。"
    )

    doc.add_page_break()

    # ==================== REFERENCES ====================
    add_h1(doc, "参考文献")
    refs = [
        "[1] Church G M, Gao Y, Kosuri S. Next-generation digital information storage in DNA[J]. Science, 2012, 337(6102): 1628.",
        "[2] Goldman N, Bertone P, Chen S, et al. Towards practical, high-capacity, low-maintenance information storage in synthesized DNA[J]. Nature, 2013, 494(7435): 77-80.",
        "[3] Grass R N, Heckel R, Puddu M, et al. Robust chemical preservation of digital information on DNA in silica with error-correcting codes[J]. Angewandte Chemie International Edition, 2015, 54(8): 2552-2555.",
        "[4] Erlich Y, Zielinski D. DNA Fountain enables a robust and efficient storage architecture[J]. Science, 2017, 355(6328): 950-954.",
        "[5] Organick L, Ang S D, Chen Y J, et al. Random access in large-scale DNA data storage[J]. Nature Biotechnology, 2018, 36(3): 242-248.",
        "[6] Anavy L, Vaknin I, Atar O, et al. Data storage in DNA with fewer synthesis cycles using composite DNA letters[J]. Nature Biotechnology, 2019, 37(10): 1229-1236.",
        "[7] Ceze L, Nivala J, Strauss K. Molecular digital data storage using DNA[J]. Nature Reviews Genetics, 2019, 20(8): 456-466.",
        "[8] Luby M. LT codes[C]//Proceedings of the 43rd Annual IEEE Symposium on Foundations of Computer Science (FOCS). IEEE, 2002: 271-280.",
        "[9] Shokrollahi A. Raptor codes[J]. IEEE Transactions on Information Theory, 2006, 52(6): 2551-2567.",
        "[10] Reed I S, Solomon G. Polynomial codes over certain finite fields[J]. Journal of the Society for Industrial and Applied Mathematics, 1960, 8(2): 300-304.",
        "[11] Berlekamp E R. Algebraic Coding Theory[M]. New York: McGraw-Hill, 1968.",
        "[12] Forney G D. On decoding BCH codes[J]. IEEE Transactions on Information Theory, 1965, 11(4): 549-557.",
        "[13] Heckel R, Mikutis G, Grass R N. A characterization of the DNA data storage channel[J]. Scientific Reports, 2019, 9(1): 9663.",
        "[14] Press W H, Hawkins J A, Jones S K, et al. HEDGES error-correcting code for DNA storage corrects indels and allows sequence constraints[J]. Proceedings of the National Academy of Sciences (PNAS), 2020, 117(31): 18489-18496.",
        "[15] Shannon C E. A mathematical theory of communication[J]. Bell System Technical Journal, 1948, 27(3): 379-423.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.4
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.left_indent = Pt(21)
        p.paragraph_format.first_line_indent = Pt(-21)
        r = p.add_run(ref)
        set_run_font(r, cn="宋体", size_pt=10.5)

    # ==================== APPENDIX ====================
    add_h1(doc, "附  录  开源仓库结构与复现说明")
    add_body_p(
        doc,
        "HelixCodec 全部源代码、单元测试、蒙特卡洛基准评测脚本与 Web 工作台均以 MIT 协议开源。核心目录结构如下：helixcodec/rs.py（纯 Python GF(256) Reed-Solomon 编解码器）、helixcodec/constraints.py（GC 含量、均聚物、内切酶位点与香农熵分析）、helixcodec/codecs.py（三种 DNA 编解码器与混合译码器）、helixcodec/channel.py（合成与测序复合噪声信道仿真）、helixcodec/benchmark.py（蒙特卡洛基准测试引擎）、helixcodec/cli.py（命令行接口）、helixcodec/api.py（FastAPI 服务）、web/dist/（零构建依赖交互式 Web 工作台）、tests/test_helixcodec.py（单元测试与 API 集成测试）。"
    )
    add_body_p(
        doc,
        "复现步骤：（1）安装依赖：pip install -r requirements.txt；（2）运行全部测试：pytest -v；（3）复现本文表 4-1 至表 4-3 基准数据：python -m helixcodec benchmark --trials 15 -o benchmarks/benchmark_results.json；（4）启动 Web 交互工作台：uvicorn helixcodec.api:app --host 127.0.0.1 --port 8020，浏览器访问 http://127.0.0.1:8020（或直接访问已部署的在线演示平台 http://47.114.60.34:8020）即可实时体验。"
    )

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)

    # Count total Chinese + non-whitespace characters
    total_chars = sum(len(p.text.strip()) for p in doc.paragraphs)
    cn_chars = sum(1 for p in doc.paragraphs for ch in p.text if "\u4e00" <= ch <= "\u9fff")
    print(f"Saved thesis: {OUT_DOCX}")
    print(f"Total chars (excl. tables): {total_chars} | Chinese chars: {cn_chars}")


if __name__ == "__main__":
    build_docx()
