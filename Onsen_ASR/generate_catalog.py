"""Generate per-model metadata folders for the Onsen_ASR catalog.

No model weights are downloaded or stored here. GitHub has file-size limits
and the project has a strict 15GB disk budget, so each folder contains only
source, license, size and cloud-recommendation metadata.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

MODELS = [
    {
        "name": "cohere-transcribe-2b",
        "category": "asr",
        "version": "cohere-transcribe-03-2026 (Japanese-capable base)",
        "source_url": "https://huggingface.co/CohereLabs/cohere-transcribe-03-2026",
        "license": "apache-2.0",
        "params": "2B",
        "estimated_size": "~4GB+ BF16",
        "cloud_recommended": True,
        "role": "High-accuracy Japanese ASR on cloud GPU",
        "notes": "Supports ja; no built-in timestamps or diarization. Local use on 8GB/no-AVX2 host is not recommended.",
    },
    {
        "name": "kotoba-whisper-v2.0",
        "category": "asr",
        "version": "v2.0",
        "source_url": "https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0",
        "license": "apache-2.0",
        "params": "756M",
        "estimated_size": "1.52GB safetensors; GGML q4_0 ~444MB",
        "cloud_recommended": False,
        "role": "Preferred local CPU ASR candidate; cloud optional",
        "notes": "Japanese-specialized distilled Whisper. Measure CPU RTF/CER without AVX2 before use.",
    },
    {
        "name": "qwen3-asr-1.7b",
        "category": "asr",
        "version": "Qwen3-ASR-1.7B",
        "source_url": "https://huggingface.co/Qwen/Qwen3-ASR-1.7B",
        "license": "apache-2.0",
        "params": "~2.35B",
        "estimated_size": "~4.7GB BF16; ~2.1GB at 4-bit",
        "cloud_recommended": True,
        "role": "Multilingual ASR on cloud GPU",
        "notes": "Common deployment guidance requires AVX2 and recommends 16GB RAM; not viable on the current local host.",
    },
    {
        "name": "wav2vec2-aligner-ja",
        "category": "aligner",
        "version": "language-specific CTC forced aligner",
        "source_url": "https://github.com/CrispStrobe/CrispASR",
        "license": "verify exact checkpoint",
        "params": "CTC aligner",
        "estimated_size": "quantized GGUF typically hundreds of MB",
        "cloud_recommended": False,
        "role": "Forced alignment reference implementation",
        "notes": "Verify leading silence, audio boundaries and Japanese tokenization. Cloud optional.",
    },
    {
        "name": "qwen3-forced-aligner",
        "category": "aligner",
        "version": "to verify",
        "source_url": "to verify",
        "license": "to verify",
        "params": "to verify",
        "estimated_size": "to verify",
        "cloud_recommended": False,
        "role": "Multilingual alignment comparison candidate",
        "notes": "Reserved; no installation or verification performed.",
    },
    {
        "name": "sakura-1.5b",
        "category": "translator",
        "version": "Sakura-1.5B-Qwen2.5-v1.0-GGUF",
        "source_url": "https://huggingface.co/SakuraLLM/Sakura-1.5B-Qwen2.5-v1.0-GGUF",
        "license": "cc-by-nc-sa-4.0 (non-commercial)",
        "params": "1.5B",
        "estimated_size": "quantized GGUF, about 1-2GB",
        "cloud_recommended": False,
        "role": "Local-first ACGN translation candidate",
        "notes": "Non-commercial restriction applies in cloud deployments too.",
    },
    {
        "name": "sakura-7b",
        "category": "translator",
        "version": "Sakura-7B-Qwen2.5-v1.0-GGUF",
        "source_url": "https://huggingface.co/SakuraLLM/Sakura-7B-Qwen2.5-v1.0-GGUF",
        "license": "cc-by-nc-sa-4.0 (non-commercial)",
        "params": "7B",
        "estimated_size": "8-10GB VRAM recommended",
        "cloud_recommended": True,
        "role": "Higher-quality ACGN translation on cloud GPU",
        "notes": "Non-commercial only. Verify exact model card before deployment.",
    },
    {
        "name": "sakura-14b",
        "category": "translator",
        "version": "Sakura-14B-Qwen2.5-v1.0-GGUF",
        "source_url": "https://huggingface.co/SakuraLLM/Sakura-14B-Qwen2.5-v1.0-GGUF",
        "license": "cc-by-nc-sa-4.0 (non-commercial)",
        "params": "14B",
        "estimated_size": "11-16GB VRAM recommended",
        "cloud_recommended": True,
        "role": "High-quality ACGN translation on cloud GPU",
        "notes": "Non-commercial only. Verify exact model card before deployment.",
    },
    {
        "name": "hy-mt2-1.8b",
        "category": "translator",
        "version": "Hy-MT2-1.8B-GGUF",
        "source_url": "https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF",
        "license": "apache-2.0",
        "params": "1.8B",
        "estimated_size": "Q4_K_M ~1.13GB; 1.25-bit ~440MB",
        "cloud_recommended": False,
        "role": "Lightweight independent translation comparison",
        "notes": "Supports 33 languages including Japanese; Apache-2.0 allows commercial use.",
    },
    {
        "name": "hy-mt2-7b",
        "category": "translator",
        "version": "Hy-MT2-7B-GGUF",
        "source_url": "https://huggingface.co/tencent/Hy-MT2-7B-GGUF",
        "license": "apache-2.0",
        "params": "7B",
        "estimated_size": "quantized GGUF, multiple sizes",
        "cloud_recommended": True,
        "role": "Higher-quality translation on cloud GPU",
        "notes": "Apache-2.0. Suitable where commercial use is required.",
    },
    {
        "name": "hy-mt2-30b-a3b",
        "category": "translator",
        "version": "Hy-MT2-30B-A3B",
        "source_url": "https://huggingface.co/tencent/Hy-MT2-30B-A3B",
        "license": "apache-2.0",
        "params": "30B-A3B MoE",
        "estimated_size": "large; cloud GPU required",
        "cloud_recommended": True,
        "role": "High-demand cloud translation",
        "notes": "Apache-2.0. Recommended only for cloud scenarios with sufficient VRAM.",
    },
]


def write_folder(model: dict) -> None:
    folder = ROOT / model["name"]
    folder.mkdir(parents=True, exist_ok=True)
    metadata = {
        "name": model["name"],
        "category": model["category"],
        "version": model["version"],
        "source_url": model["source_url"],
        "license": model["license"],
        "params": model["params"],
        "estimated_size": model["estimated_size"],
        "cloud_recommended": model["cloud_recommended"],
        "role": model["role"],
        "weights_included": False,
        "notes": model["notes"],
    }
    (folder / "model.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    readme = f"""# {model['name']}

- 类别：{model['category']}
- 版本：{model['version']}
- 参数规模：{model['params']}
- 许可证：`{model['license']}`
- 官方来源：{model['source_url']}
- 估算大小：{model['estimated_size']}
- 建议云端使用：{'是' if model['cloud_recommended'] else '否（本地优先或可选）'}
- 用途：{model['role']}

## 说明

{model['notes']}

## 权重

本仓库**不包含模型权重**，也不在运行时自动下载。原因是权重体积大、GitHub 单文件限制以及项目 15GB 磁盘硬上限。

请在独立的安装阶段，从官方来源下载并校验权重；下载前确认许可证、实际大小、SHA-256 与目标运行环境。云端部署不改变模型许可证要求，尤其是 Sakura 的非商业条款。
"""
    (folder / "README.md").write_text(readme, encoding="utf-8", newline="\n")


def write_root_readme() -> None:
    lines = [
        "# Onsen_ASR model catalog",
        "",
        "按模型分类的开源 ASR / Aligner / Translator 候选清单。",
        "本仓库只保存元数据与来源信息，**不保存任何模型权重**，也不会自动下载。",
        "",
        "| 模型 | 类别 | 建议云端 | 许可证 | 来源 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for model in MODELS:
        lines.append(
            f"| [{model['name']}]({model['name']}/README.md) | {model['category']} | "
            f"{'是' if model['cloud_recommended'] else '否'} | {model['license']} | "
            f"[link]({model['source_url']}) |"
        )
    lines.extend(
        [
            "",
            "## 使用原则",
            "",
            "- 权重只在独立安装阶段从官方来源获取，并核对许可证与哈希。",
            "- 云端只承担 ASR / Forced Alignment / 翻译推理；分句、校正、时间轴验证和字幕导出留在本地。",
            "- 不把大型二进制文件提交到本仓库；`.gitignore` 已阻断常见权重格式。",
        ]
    )
    (ROOT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    for entry in MODELS:
        write_folder(entry)
    write_root_readme()
    print(f"Generated {len(MODELS)} model folders in {ROOT}")
