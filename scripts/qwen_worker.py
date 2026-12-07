#!/usr/bin/env python3
"""Zero-dependency OpenRouter Qwen worker CLI for offloading mechanical tasks."""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "qwen/qwen4-35b-a3b"
DEFAULT_SYSTEM = (
    "You are a concise, precise engineering worker. "
    "Return only the directly usable output requested (code, JSON, or summary) "
    "without conversational filler."
)
SKILL_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

_FENCE_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*\n(.*?)\n```\s*$", re.DOTALL)


def load_dotenv(path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE lines from a .env file without external deps."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def resolve_config(args: argparse.Namespace) -> tuple[str | None, str]:
    """Resolve OpenRouter API key and model name from env or skill .env."""
    dotenv = load_dotenv(SKILL_ENV_PATH)
    api_key = os.environ.get("OPENROUTER_API_KEY") or dotenv.get("OPENROUTER_API_KEY")
    model = (
        args.model
        or os.environ.get("OPENROUTER_QWEN_MODEL")
        or dotenv.get("OPENROUTER_QWEN_MODEL")
        or DEFAULT_MODEL
    )
    return api_key, model


def strip_code_fences(text: str) -> str:
    """Remove outer triple-backtick markdown fences if present."""
    stripped = text.strip()
    match = _FENCE_RE.match(stripped)
    if match:
        return match.group(1).strip() + "\n"
    return stripped + "\n"


def post_process(content: str, code_only: bool, json_only: bool) -> str:
    """Apply optional --code-only or --json-only post-processing."""
    if json_only:
        cleaned = strip_code_fences(content).strip()
        parsed = json.loads(cleaned)
        return json.dumps(parsed, ensure_ascii=False, indent=2) + "\n"
    if code_only:
        return strip_code_fences(content)
    return content if content.endswith("\n") else content + "\n"


def build_user_prompt(task: str, input_paths: list[Path]) -> str:
    """Combine the task instruction with any input file contents."""
    if not input_paths:
        return task
    parts = [f"## Task\n{task}\n", "## Input Files"]
    for path in input_paths:
        text = path.read_text(encoding="utf-8")
        parts.append(f"### File: {path}\n```\n{text}\n```")
    return "\n\n".join(parts)


def call_openrouter(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> tuple[str, int, int]:
    """Send a chat completion request to OpenRouter and return (content, in_tok, out_tok)."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "antigravity-qwen-worker",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"OpenRouter HTTP {exc.code}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error calling OpenRouter: {exc.reason}") from exc

    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError(f"OpenRouter returned no choices: {json.dumps(body)[:300]}")
    content = choices[0].get("message", {}).get("content", "")
    if not content:
        raise RuntimeError("OpenRouter returned empty message content")

    usage = body.get("usage") or {}
    in_tok = int(usage.get("prompt_tokens", 0))
    out_tok = int(usage.get("completion_tokens", 0))
    return content, in_tok, out_tok


def process_one(
    *,
    api_key: str,
    model: str,
    task: str,
    input_paths: list[Path],
    out_path: Path | None,
    use_stdout: bool,
    system_prompt: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
    code_only: bool,
    json_only: bool,
) -> tuple[int, int, str]:
    """Execute one OpenRouter call and write output to file or stdout."""
    user_prompt = build_user_prompt(task, input_paths)
    raw, in_tok, out_tok = call_openrouter(
        api_key=api_key,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout=timeout,
    )
    processed = post_process(raw, code_only=code_only, json_only=json_only)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(processed, encoding="utf-8")
        return in_tok, out_tok, str(out_path)
    if use_stdout:
        sys.stdout.write(processed)
        return in_tok, out_tok, "stdout"
    raise RuntimeError("Either --out or --stdout must be specified")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Delegate mechanical coding/text tasks to Qwen via OpenRouter."
    )
    task_group = parser.add_mutually_exclusive_group(required=True)
    task_group.add_argument("--task", help="Task instruction string.")
    task_group.add_argument("--task-file", type=Path, help="Path to task instruction file.")

    parser.add_argument("--system", default=DEFAULT_SYSTEM, help="System prompt override.")
    parser.add_argument(
        "--model",
        default=None,
        help=f"OpenRouter model ID (default: env OPENROUTER_QWEN_MODEL or {DEFAULT_MODEL}).",
    )

    parser.add_argument(
        "--in",
        dest="inputs",
        nargs="*",
        type=Path,
        default=[],
        help="Input file(s) for single mode.",
    )
    parser.add_argument("--out", type=Path, default=None, help="Output file path (single mode).")
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print result to stdout (only for short summaries when --out is omitted).",
    )

    parser.add_argument("--glob", dest="glob_pattern", default=None, help="Input glob for batch mode.")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory for batch mode.")
    parser.add_argument(
        "--ext",
        default=None,
        help="Optional replacement file extension in batch mode (e.g. .py or .json).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Max concurrent requests in batch mode (default: 4).",
    )

    parser.add_argument("--code-only", action="store_true", help="Strip outer markdown code fences.")
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Strip fences, validate JSON, and pretty-print.",
    )
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature.")
    parser.add_argument("--max-tokens", type=int, default=8192, help="Max output tokens.")
    parser.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print a 1-line summary without calling OpenRouter.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    task = args.task if args.task is not None else args.task_file.read_text(encoding="utf-8").strip()
    if not task:
        print("ERR | Task instruction is empty", file=sys.stderr)
        return 2

    api_key, model = resolve_config(args)
    is_batch = args.glob_pattern is not None

    if is_batch:
        if args.out_dir is None:
            print("ERR | Batch mode (--glob) requires --out-dir", file=sys.stderr)
            return 2
        matched_paths = [Path(p) for p in sorted(glob.glob(args.glob_pattern, recursive=True)) if Path(p).is_file()]
        if not matched_paths:
            print(f"ERR | No files matched glob: {args.glob_pattern}", file=sys.stderr)
            return 2
        total_chars = sum(p.stat().st_size for p in matched_paths)
        if args.dry_run:
            key_state = "set" if api_key else "missing"
            print(
                f"DRY_RUN | mode=batch | model={model} | files={len(matched_paths)} | "
                f"input_bytes={total_chars} | out_dir={args.out_dir} | api_key={key_state}"
            )
            return 0
        if not api_key:
            print(
                f"ERR | OPENROUTER_API_KEY not set in environment or {SKILL_ENV_PATH}",
                file=sys.stderr,
            )
            return 2

        total_in = 0
        total_out = 0
        errors: list[str] = []

        def _run_item(src: Path) -> tuple[int, int, str]:
            out_name = src.with_suffix(args.ext).name if args.ext else src.name
            dest = args.out_dir / out_name
            return process_one(
                api_key=api_key,
                model=model,
                task=task,
                input_paths=[src],
                out_path=dest,
                use_stdout=False,
                system_prompt=args.system,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                timeout=args.timeout,
                code_only=args.code_only,
                json_only=args.json_only,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            future_map = {pool.submit(_run_item, p): p for p in matched_paths}
            for fut in concurrent.futures.as_completed(future_map):
                src = future_map[fut]
                try:
                    in_tok, out_tok, _ = fut.result()
                    total_in += in_tok
                    total_out += out_tok
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{src}: {exc}")

        if errors:
            for err in errors:
                print(f"ERR | {err}", file=sys.stderr)
            return 1
        print(
            f"OK | model={model} | files={len(matched_paths)} | "
            f"tokens={total_in}in/{total_out}out | out_dir={args.out_dir}"
        )
        return 0

    # Single mode
    for p in args.inputs:
        if not p.is_file():
            print(f"ERR | Input file not found: {p}", file=sys.stderr)
            return 2

    if args.out is None and not args.stdout:
        print("ERR | Single mode requires --out <path> (or --stdout for short output)", file=sys.stderr)
        return 2

    input_chars = sum(len(p.read_text(encoding="utf-8")) for p in args.inputs)
    target_label = str(args.out) if args.out is not None else "stdout"

    if args.dry_run:
        key_state = "set" if api_key else "missing"
        print(
            f"DRY_RUN | mode=single | model={model} | inputs={len(args.inputs)} | "
            f"input_chars={input_chars} | target={target_label} | api_key={key_state}"
        )
        return 0

    if not api_key:
        print(
            f"ERR | OPENROUTER_API_KEY not set in environment or {SKILL_ENV_PATH}",
            file=sys.stderr,
        )
        return 2

    try:
        in_tok, out_tok, wrote = process_one(
            api_key=api_key,
            model=model,
            task=task,
            input_paths=args.inputs,
            out_path=args.out,
            use_stdout=args.stdout,
            system_prompt=args.system,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
            code_only=args.code_only,
            json_only=args.json_only,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERR | {exc}", file=sys.stderr)
        return 1

    if args.out is not None:
        print(f"OK | model={model} | tokens={in_tok}in/{out_tok}out | wrote={wrote}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
