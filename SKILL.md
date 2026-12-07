---
name: qwen-worker
description: >-
  Delegate mechanical coding, boilerplate generation, large file summarization,
  and AIGC storyboard or FFmpeg script drafting to Qwen via OpenRouter. Use this
  skill when generating Python API/DB/ML/LangChain/cloud boilerplate, summarizing
  large logs or JSON payloads, or generating Gemini/RunPod MiniMax storyboard
  JSON and FFmpeg editing scripts file-to-file to save primary model tokens.
---

# Qwen Worker (OpenRouter Delegation)

Offload repetitive, well-scoped, file-to-file grunt work to Qwen on OpenRouter using [qwen_worker.py](./scripts/qwen_worker.py).

## When to Delegate (Use Qwen)

1. **Python Data / ML / LangChain / Cloud**
   - Generate Pydantic v2 models and SQLAlchemy / Tortoise / SQL schemas from a sample API JSON response.
   - Write CRUD, pagination, retry/backoff, and ETL boilerplate for API-to-DB pipelines.
   - Generate `pytest` unit tests, fixtures, and mock API payloads.
   - Add type hints and docstrings across multiple Python files (`--glob` + `--out-dir`).
   - Draft `Dockerfile`, GitHub Actions, Cloud Run / Lambda trigger YAML, and LangChain tool/schema boilerplate.
   - Summarize large API responses, CSVs, or execution logs into compact JSON.

2. **AIGC Pipeline (Gemini Image → RunPod MiniMax H3 Video → Editing)**
   - Expand a short story idea into structured `storyboard.json` (scene list, Gemini image prompts, RunPod MiniMax H3 motion prompts, narration text, and SRT timestamps).
   - Generate standard `ffmpeg` or `moviepy` scripts (concat clips, burn/mux `.srt` subtitles, mix background music with ducking, resize to 1080x1920).
   - Draft RunPod async job submission, status polling, and video download helper scripts.

## When NOT to Delegate (Keep on Primary Agent)

- System architecture, LangGraph/LangChain state machine design, or ML modeling strategy.
- Complex multi-file debugging, race conditions, or subtle bug fixes requiring deep repo context.
- Small edits under ~30 lines (faster and cheaper to edit directly).

## Token-Saving Rules

- **Always use `--out` or `--out-dir`**: Write Qwen's output straight to disk. Only use `--stdout` for very short summaries.
- **Use `--code-only` or `--json-only`**: Strips markdown fences and validates JSON automatically.
- **Verify without reading everything back**: Run `python3 -m py_compile <file>` or `pytest` instead of reading large generated files back into the primary context.

## Retry & Escalation Guardrail (Max 2 Attempts per Tier)

When a generated file fails verification (`py_compile`, `pytest`, or JSON validation), escalate cleanly instead of looping:

1. **Tier 1 — Qwen (`qwen-worker` via OpenRouter)**: Max **2 attempts**. On the 2nd attempt, include the exact verification error in `--task`; never blind-retry.
2. **Tier 2 — Low-tier Antigravity Gemini (`flash_lite`)**: If Qwen fails twice, stop calling Qwen and hand back to Antigravity via `invoke_subagent` with `Model="flash_lite"` (max **2 attempts**).
3. **Tier 3 — Mid-tier Antigravity Gemini (`flash`)**: If `flash_lite` fails twice, escalate via `invoke_subagent` with `Model="flash"` (max **2 attempts**).
4. **Tier 4 — Primary / High-tier Antigravity Model (`inherit` / `pro`)**: If `flash` still fails, the primary Antigravity model takes over directly (or delegates to `pro`) to finish and verify.

## Quick Commands

Default model is `qwen/qwen4-35b-a3b` (configured in `.env`). You can override with `--model` (e.g. `qwen/qwen3.7-flash` or `deepseek/deepseek-v4.1-flash-1017` for ultra-low-cost summarization).

Single-file Python boilerplate (e.g., Pydantic + SQLAlchemy from sample JSON):

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Generate Pydantic v2 models and SQLAlchemy ORM tables from this API payload" \
  --in sample_api.json \
  --out models.py \
  --code-only
```

AIGC storyboard JSON (using `qwen/qwen3.7-flash` override if desired):

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --model qwen/qwen3.7-flash \
  --task "Expand this concept into a 6-scene storyboard JSON with gemini_image_prompt, minimax_motion_prompt, narration, and duration_sec" \
  --in concept.txt \
  --out storyboard.json \
  --json-only
```

Batch processing (e.g., add docstrings/type hints across a directory):

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Add Google-style docstrings and Python 3.11+ type annotations without changing logic" \
  --glob "src/etl/*.py" \
  --out-dir "src/etl_typed" \
  --code-only
```

More ready-to-use prompt templates for your workflows are in [presets.md](./references/presets.md).
