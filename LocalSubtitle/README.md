# LocalSubtitle MVP

本地优先、模块化的日语音视频转录与日中翻译工具的第一版。当前目录：`E:\ASR\LocalSubtitle`。

> **重要：当前 MVP 的 `--backend mock` 只用于验证流程。生成的日语文本是固定测试文本，不是真实语音识别结果；中文字段一律为 `null`，绝不把日语原文复制成译文。**

---

## 1. 项目用途

目标流水线：

```text
音视频输入 → FFmpeg 预处理 → 日语 ASR → 原文校正 → 句级时间轴优化
          → Sakura 翻译 → 独立校对 → SRT / ASS / JSON 输出
```

MVP 只实现前半段直到 SRT/JSON 输出，并把后续模块以独立接口预留。架构按“方案 C”设计：本地控制业务规则与后处理，云端只可能承担未来的模型推理；第一版不实现任何云端能力。

三条核心边界：

- 模型推理（ASR / Align / Translate）与字幕处理（分句、边界、验证、导出）彻底分离。
- 日语原文、时间轴、中文译文独立存储；翻译不修改原文和时间轴。
- 分句、边界管理、时间轴验证和原文版本管理始终留在本地程序。

---

## 2. 当前实现状态

### 已实现并测试

- CLI：`transcribe`、`inspect`、`doctor`、`storage`、`cache list`、`cache clean`。
- FFprobe 媒体信息解析；FFmpeg 安全音频提取（不覆盖已有工作副本，不修改原始文件）。
- 统一 ASR 接口、Mock ASR、Factory；三个真实 ASR 适配器仅保留并明确报错。
- 日语标点分句（`。！？` 与 `!?`）、句级时间分配、静音间隙保留、重叠检测与可选微小重叠修正。
- 本地时间轴验证：负数、非有限值、`end <= start`、超出音频时长、异常重叠、空文本。
- 独立 Mock Alignment，明确标记为“非 Forced Alignment”。
- 本地术语字典校正，原始 ASR 文本另行保留。
- JSON / SRT 导出，UTF-8，稳定 segment ID，严格时间戳检查。
- 分阶段缓存、断点续跑、任务目录隔离、磁盘预算统计与安全缓存清理。

### 仅预留接口（不产生输出）

- 真实 ASR：Cohere-ja、Kotoba-Whisper、Qwen3-ASR。
- 真实对齐：wav2vec2-aligner-ja、Qwen3-ForcedAligner。
- 翻译：Sakura、Hy-MT2、翻译差异检查。
- ASS 导出、云端后端、VAD、复杂语义分句、多说话人重叠识别。

### 尚未实现

- 真实日语识别、真实 Forced Alignment、真实翻译。
- Web/GUI、数据库、账号系统、自动上传、运行时模型下载、云端服务。

---

## 3. Windows 安装步骤

### 3.1 创建虚拟环境

```bat
cd /d E:\ASR\LocalSubtitle
python -m venv .venv
.venv\Scripts\python.exe --version
```

本项目只依赖 Python 3.9+ 标准库。依赖安装命令保留但不安装任何包：

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3.2 FFmpeg / FFprobe

本 MVP **不会下载** FFmpeg、FFprobe 或 yt-dlp。当前已自动发现：

```text
E:\ASR\ffmpeg\ffmpeg.exe
```

也支持以下任一位置：

```text
E:\ASR\LocalSubtitle\tools\ffmpeg\bin\ffmpeg.exe
E:\ASR\LocalSubtitle\ffmpeg\ffmpeg.exe
E:\ASR\tools\ffmpeg\bin\ffmpeg.exe
```

也可以加入 `PATH`，或设置环境变量 `LOCALSUBTITLE_FFMPEG` / `LOCALSUBTITLE_FFPROBE`。yt-dlp 不参与本 MVP。

检查：

```bat
.venv\Scripts\python.exe main.py doctor
```

### 3.3 没有 ffprobe 时的降级路径（诚实说明）

当前工具包只有 `ffmpeg.exe`，没有 `ffprobe.exe`：

- `inspect` / `transcribe` 用 `ffmpeg -i` 的输出解析时长、音频流、视频流、采样率、声道和码率。
- `audio_info.json` 中 `ffprobe_version` 会写成 `ffmpeg-stderr-fallback`，`final.json` 的 `warnings` 会明确记录。
- 这不是 FFprobe 的 JSON 输出，不会伪装成 FFprobe 结果。

如果连 FFmpeg 也没有，且输入本身是 `.wav`：

- `inspect` 用 Python 标准库读取 WAV 头。
- `transcribe` 把该 WAV **逐字节复制**为工作副本，并在 `final.json` 中记录告警。
- 这不是 FFmpeg 提取，也不是 ASR 模型推理。

非 WAV 输入在完全没有 FFmpeg 时会明确失败。

---

## 4. CLI 使用方式

```bat
.venv\Scripts\python.exe main.py --help
.venv\Scripts\python.exe main.py transcribe --help
.venv\Scripts\python.exe main.py inspect "E:\ASR\LocalSubtitle\workspace\input\sample_ja.wav"
.venv\Scripts\python.exe main.py doctor
```

转录：

```bat
.venv\Scripts\python.exe main.py transcribe "input.mp4" --backend mock
.venv\Scripts\python.exe main.py transcribe "input.wav" --backend mock --output-dir "E:\ASR\LocalSubtitle\workspace\output"
```

复用任务目录与强制重跑：

```bat
.venv\Scripts\python.exe main.py transcribe "input.wav" --task-id task-001 --force
```

当前 `--backend` 只有 `mock` 能运行；指定 `cohere-ja` / `kotoba-whisper` / `qwen3-asr` 会得到明确的“未安装、不允许运行时下载”错误。

---

## 5. 输出目录说明

每个任务独立存放：

```text
workspace\tasks\task-001\
  metadata.json          输入文件哈希、配置快照、阶段版本
  audio_info.json        媒体与音频参数
  extraction.json        工作副本提取参数与告警
  audio\working.wav      工作音频（不修改原始文件）
  asr_raw.json           ASR 原始输出（含 mock 标记）
  aligned.json           Mock 对齐结果（明确非 forced alignment）
  segmentation.json      分句决策、重叠、验证结果
  corrected.json         校正后的日语原文 + 修改记录
  final.json             最终字幕数据与来源标记
  output.srt
  output.json
```

`--output-dir` 会额外写入 `task-id.srt` 和 `task-id.json`。`translated.json` 只有在翻译真正实现后才会生成；当前不会伪造。

原始音视频保留在原位置，不会被复制到模型或缓存目录。

---

## 6. 模型目录与按需安装

```text
models\
  asr\          Cohere-ja / Kotoba-Whisper / Qwen3-ASR 候选
  aligner\      wav2vec2-aligner-ja / Qwen3-ForcedAligner 候选
  vad\          预留
  translator\   Sakura / Hy-MT2 候选
```

`config\model_manifest.json` 记录候选名称、版本、来源、路径、估算大小、许可证与安装状态。

规则：

- 候选适配器全部保留；权重只安装当前测试的那一个。
- MVP 默认不安装任何翻译模型。
- 不允许运行时自动下载；模型不存在时明确报错。
- Sakura 1.5B GGUF 仓库标注 `cc-by-nc-sa-4.0`（非商业）；云端部署不改变许可。

---

## 7. 离线与网络策略

`config\offline.yaml`：

```yaml
enabled: true
allow_runtime_download: false
allow_cloud_fallback: false
```

- 正常运行不调用外部 API，不上传素材，不下载模型。
- `backend.mode` 只能是 `local`；填写 `cloud` 会在配置校验阶段拒绝。
- `translation.enabled: true` 在 MVP 中会被拒绝，避免配置看起来“已生效”但实际没有运行。
- 完全断网验证：拔网/防火墙阻断后运行 `doctor` 与 `transcribe --backend mock`。

---

## 8. 磁盘空间控制

预算：优先目标 **10GB**，硬上限 **15GB**，至少保留 1GB 运行缓冲。

```bat
.venv\Scripts\python.exe main.py storage
.venv\Scripts\python.exe main.py storage --check
.venv\Scripts\python.exe main.py cache list
.venv\Scripts\python.exe main.py cache clean
```

- `storage` 分别统计 `.venv`、`models`、`cache`、`workspace`、`logs`、`tools`、代码与配置。
- `storage --check` 超过硬上限或剩余空间不足时返回非零退出码。
- `cache clean` 只清理项目 `cache\` 与 `logs\*.tmp`，并明确展示范围、要求输入 `yes` 确认。
- 永不自动删除模型、任务中间结果、输入素材或 `logs\*.log`。
- Hugging Face / Torch / pip 缓存只做只读查询。

当前实际占用可在验收输出中看到；MVP 默认没有模型权重，占用远低于 10GB。

---

## 9. 测试方法

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖：配置解析与校验、FFprobe 解析、缺失工具错误、原始文件不被修改、Mock ASR、日语分句、时间戳合法性、负数/非正时长/超出音频时长、JSON/SRT 导出、UTF-8、完整 Mock Pipeline、中间结果缓存、磁盘预算与缓存清理安全边界。

依赖 FFmpeg 的真实提取测试在没有 FFmpeg 时会跳过，不会伪造成功。

---

## 10. 后续接入计划（按优先级）

1. **真实日语 ASR**：优先试 Kotoba-Whisper 量化版（约 444MB GGML q4_0，Apache-2.0），在本机实测 CPU 延迟与 CER；Cohere-ja（2B）与 Qwen3-ASR（约 4.7GB BF16，需 AVX2）暂不安装。
2. **VAD**：本地轻量 VAD，先做静音检测，不默认切片上传。
3. **wav2vec2-aligner-ja**：量化 CTC 强制对齐；检查前导静音、音频边界与日语分句兼容性。
4. **日语分句与时间轴控制**：字幕长度、真实停顿、多人重叠、切片 offset 回映射。
5. **Sakura 1.5B GGUF**：先确认非商业许可可用，再按量化版本与实测内存安装；顺序加载，不与 ASR 同时驻留。
6. **Hy-MT2 1.8B**：独立翻译对照与差异检查。
7. **CloudBackend**：统一接口下增加云端推理节点，本地继续掌管分句、校正、验证和导出。

---

## 11. 本机硬件备注

测试机：AMD Ryzen 7 PRO 3700U，4 核 8 线程，8GB 物理内存（系统可见约 5.88GB），Radeon Vega 集显，Windows 10，CPU **不支持 AVX2**（支持 AVX/SSE4.2）。

因此：默认 CPU 推理、不依赖 CUDA、不默认集显加速、不同时加载多个模型。真实模型是否可用必须以实际加载测试与峰值内存记录为准，不能只按文件大小判断。
