# Qwen Worker Presets

Reusable `--task` templates tailored for Python Data/ML/LangChain/Cloud and AIGC video pipelines.

## 1. API JSON Sample → Pydantic v2 + SQLAlchemy Models

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Inspect the sample API JSON and generate: (1) Pydantic v2 BaseModel schemas with Field descriptions and Optional types where appropriate, and (2) SQLAlchemy 2.0 DeclarativeBase ORM models with sensible column types and indexes. Output valid Python only." \
  --in sample_response.json \
  --out schemas_and_models.py \
  --code-only
```

## 2. Large Log / API Payload → Compact JSON Summary

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --model qwen/qwen3-coder-flash \
  --task "Extract all errors, warnings, failed job IDs, and key metrics into a compact JSON object with keys: error_count, top_errors (list of {message, count}), failed_ids (list), and summary (max 3 sentences)." \
  --in run.log \
  --out log_summary.json \
  --json-only
```

## 3. Story Idea → Gemini + RunPod MiniMax H3 Storyboard JSON

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Convert the input story idea into a JSON array of 6 scenes for a vertical 9:16 short video. Each item must have: scene_id (int), duration_sec (int), gemini_image_prompt (photorealistic live-action anime style, 9:16 framing, lighting, camera angle), minimax_motion_prompt (camera movement and subject action), narration_zh (Traditional Chinese), and subtitle_en (concise English)." \
  --in story_idea.txt \
  --out storyboard.json \
  --json-only
```

## 4. FFmpeg Vertical Short Assembly Script

```bash
python3 ~/.gemini/config/skills/qwen-worker/scripts/qwen_worker.py \
  --task "Write a clean Python 3 script using subprocess + ffmpeg to: (1) scale/crop all mp4 clips in ./clips/ to 1080x1920 30fps, (2) concatenate them in filename order, (3) mix ./bgm.mp3 at -18dB with fade-out, and (4) burn in ./subtitles.srt using crisp white bold text with black outline, saving to ./final_short.mp4." \
  --out assemble_video.py \
  --code-only
```
