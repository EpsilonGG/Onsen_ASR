# cohere-transcribe-2b

- 类别：asr
- 版本：cohere-transcribe-03-2026 (Japanese-capable base)
- 参数规模：2B
- 许可证：`apache-2.0`
- 官方来源：https://huggingface.co/CohereLabs/cohere-transcribe-03-2026
- 估算大小：~4GB+ BF16
- 建议云端使用：是
- 用途：High-accuracy Japanese ASR on cloud GPU

## 说明

Supports ja; no built-in timestamps or diarization. Local use on 8GB/no-AVX2 host is not recommended.

## 权重

本仓库**不包含模型权重**，也不在运行时自动下载。原因是权重体积大、GitHub 单文件限制以及项目 15GB 磁盘硬上限。

请在独立的安装阶段，从官方来源下载并校验权重；下载前确认许可证、实际大小、SHA-256 与目标运行环境。云端部署不改变模型许可证要求，尤其是 Sakura 的非商业条款。
