# antigravity-qwen-worker

An Antigravity global skill (`qwen-worker`) that offloads mechanical, file-to-file coding, log/JSON summarization, and AIGC storyboard/FFmpeg script drafting to Qwen on OpenRouter—keeping your primary reasoning model's context clean and token costs low.

## Features

- **Zero-dependency Python 3 CLI** (`scripts/qwen_worker.py` using stdlib only).
- **File-to-File Workflow**: Writes output directly to `--out` or `--out-dir` and prints only a 1-line token/status summary to stdout.
- **Batch Mode**: Process directories in parallel with `--glob`, `--out-dir`, `--ext`, and `--workers`.
- **Clean Post-Processing**: `--code-only` (strips markdown fences) and `--json-only` (validates and pretty-prints JSON).
- **2-Attempt Escalation Guardrail**: Defined in `SKILL.md`—Qwen gets at most 2 attempts with exact verification errors before escalating through Antigravity (`flash_lite` → `flash` → primary/`pro`).

## Installation

Clone directly into your Antigravity global skills directory:

```bash
git clone https://github.com/<your-username>/antigravity-qwen-worker.git ~/.gemini/config/skills/qwen-worker
```

## Configuration

Option A — Store in the skill's `.env` file:

```bash
cd ~/.gemini/config/skills/qwen-worker
cp .env.example .env
chmod 600 .env
# Edit .env and set OPENROUTER_API_KEY="sk-or-v1-..."
```

Option B — Export in your shell (`~/.zshrc`):

```bash
export OPENROUTER_API_KEY="sk-or-v1-..."
export OPENROUTER_QWEN_MODEL="qwen/qwen4-35b-a3b"
```

## Quick Usage

### 1. In Antigravity Chat
Simply mention `qwen-worker` in your prompt:
- *"Use `qwen-worker` to generate Pydantic v2 and SQLAlchemy models from `sample_api.json` into `models.py`."*
- *"Use `qwen-worker` to summarize `run.log` into `log_summary.json`."*

### 2. Directly from the Terminal

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Generate Pydantic v2 models from this API payload" \
  --in sample_api.json \
  --out models.py \
  --code-only
```

See [references/presets.md](./references/presets.md) for more workflow-specific templates.
