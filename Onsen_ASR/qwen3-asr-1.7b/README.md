# qwen3-asr-1.7b

- 类别：asr
- 版本：Qwen3-ASR-1.7B
- 参数规模：~2.35B
- 许可证：`apache-2.0`
- 官方来源：https://huggingface.co/Qwen/Qwen3-ASR-1.7B
- 估算大小：~4.7GB BF16; ~2.1GB at 4-bit
- 建议云端使用：是
- 用途：Multilingual ASR on cloud GPU

## 说明

Common deployment guidance requires AVX2 and recommends 16GB RAM; not viable on the current local host.

## 权重

本仓库**不包含模型权重**，也不在运行时自动下载。原因是权重体积大、GitHub 单文件限制以及项目 15GB 磁盘硬上限。

请在独立的安装阶段，从官方来源下载并校验权重；下载前确认许可证、实际大小、SHA-256 与目标运行环境。云端部署不改变模型许可证要求，尤其是 Sakura 的非商业条款。
