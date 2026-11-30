# kotoba-whisper-v2.0

- 类别：asr
- 版本：v2.0
- 参数规模：756M
- 许可证：`apache-2.0`
- 官方来源：https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0
- 估算大小：1.52GB safetensors; GGML q4_0 ~444MB
- 建议云端使用：否（本地优先或可选）
- 用途：Preferred local CPU ASR candidate; cloud optional

## 说明

Japanese-specialized distilled Whisper. Measure CPU RTF/CER without AVX2 before use.

## 权重

本仓库**不包含模型权重**，也不在运行时自动下载。原因是权重体积大、GitHub 单文件限制以及项目 15GB 磁盘硬上限。

请在独立的安装阶段，从官方来源下载并校验权重；下载前确认许可证、实际大小、SHA-256 与目标运行环境。云端部署不改变模型许可证要求，尤其是 Sakura 的非商业条款。
