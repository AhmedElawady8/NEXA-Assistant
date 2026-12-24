# Runtime components in the local Windows beta

The portable edition includes CPython 3.12.10 for Windows x64 from https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip with its LICENSE.txt. Python library versions are recorded in requirements.lock. See the corresponding package directories and dist-info licenses under python/packages.

The local engine is llama.cpp b13506 from https://github.com/ggml-org/llama.cpp/releases/tag/b13506. The selected inference files are from https://huggingface.co/unsloth/Qwen3-1.7B-GGUF and https://huggingface.co/Xenova/multilingual-e5-small. Upstream models are Qwen/Qwen3-1.7B and intfloat/multilingual-e5-small. The model formats are GGUF Q4_K_M and quantized ONNX. No fine-tuning was performed. Download locations and hashes are in setup.ps1. See notices/ in the Windows archive for associated license texts and upstream model cards.

Beta 9 also ships the text weights Qwen3.5-4B-Q4_K_M.gguf from https://huggingface.co/unsloth/Qwen3.5-4B-GGUF under Apache 2.0. Upstream model card and license from https://huggingface.co/Qwen/Qwen3.5-4B are in notices/qwen35-model.md and notices/qwen35.txt. No multimodal projector or cloud provider is used. The Qwen3-4B-Instruct-2507 comparator is referenced for reproducibility and is not included in the distribution. See v9-instruct9.json for its SHA-256.
