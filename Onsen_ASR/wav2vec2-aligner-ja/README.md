# wav2vec2-aligner-ja

- 类别：aligner
- 版本：language-specific CTC forced aligner
- 参数规模：CTC aligner
- 许可证：`verify exact checkpoint`
- 官方来源：https://github.com/CrispStrobe/CrispASR
- 估算大小：quantized GGUF typically hundreds of MB
- 建议云端使用：否（本地优先或可选）
- 用途：Forced alignment reference implementation

## 说明

Verify leading silence, audio boundaries and Japanese tokenization. Cloud optional.

## 权重

本仓库**不包含模型权重**，也不在运行时自动下载。原因是权重体积大、GitHub 单文件限制以及项目 15GB 磁盘硬上限。

请在独立的安装阶段，从官方来源下载并校验权重；下载前确认许可证、实际大小、SHA-256 与目标运行环境。云端部署不改变模型许可证要求，尤其是 Sakura 的非商业条款。
