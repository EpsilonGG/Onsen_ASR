# Onsen_ASR model catalog

按模型分类的开源 ASR / Aligner / Translator 候选清单。
本仓库只保存元数据与来源信息，**不保存任何模型权重**，也不会自动下载。

| 模型 | 类别 | 建议云端 | 许可证 | 来源 |
| --- | --- | --- | --- | --- |
| [cohere-transcribe-2b](cohere-transcribe-2b/README.md) | asr | 是 | apache-2.0 | [link](https://huggingface.co/CohereLabs/cohere-transcribe-03-2026) |
| [kotoba-whisper-v2.0](kotoba-whisper-v2.0/README.md) | asr | 否 | apache-2.0 | [link](https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0) |
| [qwen3-asr-1.7b](qwen3-asr-1.7b/README.md) | asr | 是 | apache-2.0 | [link](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) |
| [wav2vec2-aligner-ja](wav2vec2-aligner-ja/README.md) | aligner | 否 | verify exact checkpoint | [link](https://github.com/CrispStrobe/CrispASR) |
| [qwen3-forced-aligner](qwen3-forced-aligner/README.md) | aligner | 否 | to verify | [link](to verify) |
| [sakura-1.5b](sakura-1.5b/README.md) | translator | 否 | cc-by-nc-sa-4.0 (non-commercial) | [link](https://huggingface.co/SakuraLLM/Sakura-1.5B-Qwen2.5-v1.0-GGUF) |
| [sakura-7b](sakura-7b/README.md) | translator | 是 | cc-by-nc-sa-4.0 (non-commercial) | [link](https://huggingface.co/SakuraLLM/Sakura-7B-Qwen2.5-v1.0-GGUF) |
| [sakura-14b](sakura-14b/README.md) | translator | 是 | cc-by-nc-sa-4.0 (non-commercial) | [link](https://huggingface.co/SakuraLLM/Sakura-14B-Qwen2.5-v1.0-GGUF) |
| [hy-mt2-1.8b](hy-mt2-1.8b/README.md) | translator | 否 | apache-2.0 | [link](https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF) |
| [hy-mt2-7b](hy-mt2-7b/README.md) | translator | 是 | apache-2.0 | [link](https://huggingface.co/tencent/Hy-MT2-7B-GGUF) |
| [hy-mt2-30b-a3b](hy-mt2-30b-a3b/README.md) | translator | 是 | apache-2.0 | [link](https://huggingface.co/tencent/Hy-MT2-30B-A3B) |

## 使用原则

- 权重只在独立安装阶段从官方来源获取，并核对许可证与哈希。
- 云端只承担 ASR / Forced Alignment / 翻译推理；分句、校正、时间轴验证和字幕导出留在本地。
- 不把大型二进制文件提交到本仓库；`.gitignore` 已阻断常见权重格式。
