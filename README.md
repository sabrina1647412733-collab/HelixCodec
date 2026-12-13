<div align="center">

# HelixCodec

**DNA 分子信息存储编解码与纠错仿真平台**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square)
![三算法](https://img.shields.io/badge/三算法-RS·Fountain·Goldman-purple?style=flat-square) ![纠错仿真](https://img.shields.io/badge/纠错仿真-噪声注入-orange?style=flat-square) ![在线可玩](https://img.shields.io/badge/在线可玩-Workbench-brightgreen?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-30d158?style=flat-square)

> 把文件存进 DNA：三算法编解码，噪声注入纠错仿真，在线可玩。

[🌐 在线演示](http://47.114.60.34:8020)

</div>

---

## ✨ 特色

- 🧬 **三算法编解码**：Reed-Solomon 纠错码、DNA Fountain 喷泉码、Goldman 旋转三进制
- 🧪 **生化约束筛选**：GC 45%–55%、均聚物 ≤3、内切酶避让
- 📡 **噪声信道仿真**：合成/测序替换与插入删除错误注入
- 🖥️ **交互工作台**：A/T/C/G 四色高亮、三算法基准曲线对比
- ⌨️ **CLI + REST API**：命令行与 FastAPI 接口双通道

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 语言 | Python 3.10+ |
| 后端 | FastAPI |
| 算法 | GF(256) Reed-Solomon / Fountain / Goldman |
| 前端 | Web Workbench |

---

# HelixCodec — DNA 分子信息存储编解码与纠错仿真平台

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-30d158.svg)](LICENSE)

> **在线交互演示（Web Workbench）**：[http://47.114.60.34:8020](http://47.114.60.34:8020)（支持在线 DNA 编解码、A/T/C/G 四色高亮、噪声注入纠错仿真与三算法基准曲线对比）

**HelixCodec** 是一个面向生物计算研究与教学的开源 **DNA 分子信息存储编解码、生化约束筛选与合成/测序噪声纠错仿真平台**。项目纯 Python 透明实现了 **GF(256) Reed-Solomon 纠错码**、**DNA Fountain 喷泉码（Robust Soliton + PRNG 白化加扰 + 剥离译码 / GF(2) 高斯消元混合译码器）** 以及 **Goldman 旋转三进制无均聚物编码**，提供命令行工具（CLI）、FastAPI REST 接口与交互式暗色 Web 工作台。

---

## 系统架构

```mermaid
flowchart LR
    A["任意数字文件 / 文本载荷"] --> B["分块与 SHA-256 指纹"]
    B --> C{"编码方案选择"}
    C -->|naive_2bit| D1["2-bit 直接映射"]
    C -->|goldman_ternary| D2["旋转三进制无均聚物编码"]
    C -->|fountain_rs| D3["Luby 喷泉水滴 + PRNG 白化"]
    D1 & D2 & D3 --> E["GF(256) Reed-Solomon 内码校验"]
    E --> F["生化约束筛选器<br/>GC 45%-55% / Homopolymer <= 3 / 内切酶避让"]
    F --> G["DNA 寡核苷酸池 FASTA"]
    G --> H["合成与测序噪声信道仿真<br/>Substitution / Indel / Dropout"]
    H --> I["RS Berlekamp-Massey + Forney 纠错"]
    I --> J["剥离译码 + GF(2) 高斯消元"]
    J --> K["SHA-256 比特级无损核验"]
```

---

## 核心特性

1. **三套透明可比 DNA 编码算法**
   - `naive_2bit`：直接 2-bit 映射（`00→A, 01→C, 10→G, 11→T`），作为高密度无约束基线。
   - `goldman_ternary`：受 Goldman et al. (*Nature*, 2013) 启发的旋转三进制编码，数学上严格保证零均聚物（`max_homopolymer = 1`）。
   - `fountain_rs`：受 Erlich & Zielinski (*Science*, 2017) 启发的 DNA Fountain + GF(256) RS 混合码，引入 PRNG 载荷白化（解决 32 位种子头 `AAAA` 均聚物与重复文本 GC 偏斜）与 **Peeling + GF(2) 灭活高斯消元混合译码器**。
2. **纯 Python GF(256) Reed-Solomon 编解码器**（[helixcodec/rs.py](helixcodec/rs.py)）
   - 本原多项式 `0x11D`，完整实现伴随式计算、Berlekamp-Massey 错误定位多项式、钱搜索（Chien Search）与 Forney 纠错幅值算法，零黑盒依赖。
3. **生化约束分析与噪声信道仿真**
   - 实时统计 GC 含量分布直方图、最大均聚物长度、四碱基香农熵、常见限制性内切酶位点（`EcoRI` / `BamHI` / `HindIII` / `NotI`）及净存储密度（`bits/nt`）。
   - 支持可复现随机种子的碱基替换（Substitution）、插入/缺失（Indel）与寡核苷酸丢失（Dropout）联合仿真。
4. **CLI + Web 工作台一体化**
   - 无需前端构建步骤，安装 Python 依赖后一条命令即可同时启动 REST API 与 Apple 风格暗色 Web 工作台。

---

## 真实基准评测结果（1,024 B 载荷 · 每点 15 次蒙特卡洛重复 · Seed `202612`）

| 编码方案 | RS 校验 | 冗余度 | 净信息密度 (bits/nt) | GC 均值 | GC 通过率 (45–55%) | 最大均聚物 | 综合生化通过率 | 0.5% 替换恢复率 | 15% 丢链恢复率 | 25% 丢链恢复率 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `naive_2bit` | 0 B | 1.00× | **1.8824** | 57.19% | 28.1% | 8 nt | 0.0% | 0.0% | 0.0% | 0.0% |
| `goldman_ternary` | 4 B | 1.00× | 1.1228 | 50.08% | 96.9% | **1 nt** | 96.9% | 0.0% | 0.0% | 0.0% |
| **`fountain_rs`** | 4 B | 1.65× | 0.9660 | **49.91%** | **100.0%** | **3 nt** | **100.0%** | **100.0%** | **100.0%** | **93.3%** |

完整原始 JSON 评测记录保存在 [benchmarks/benchmark_results.json](benchmarks/benchmark_results.json)。

---

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 启动 Web 工作台与 API 服务
```bash
uvicorn helixcodec.api:app --host 127.0.0.1 --port 8020
```
打开浏览器访问：`http://127.0.0.1:8020`

### 3. 命令行（CLI）使用示例
```bash
# 将任意文件编码为满足生化约束的 DNA FASTA 序列池
python -m helixcodec encode sample.txt -o output.fasta --scheme fountain_rs --rs-nsym 4 --redundancy 1.65

# 注入 0.5% 碱基替换 + 10% 寡核苷酸丢失噪声并验证比特级恢复
python -m helixcodec simulate output.fasta --meta output.fasta.meta.json --sub-rate 0.005 --dropout-rate 0.10

# 无损解码还原原始文件
python -m helixcodec decode output.fasta --meta output.fasta.meta.json -o recovered.txt

# 复现三算法蒙特卡洛基准测试
python -m helixcodec benchmark --trials 15 -o benchmarks/benchmark_results.json
```

### 4. 运行单元测试
```bash
pytest -v
```

---

## 作者与许可
- 作者：苏钦晨（福州大学，学号 102400126）
- 课程：《生物计算》期末拓展开源项目（2026）
- 开源协议：[MIT License](LICENSE)
