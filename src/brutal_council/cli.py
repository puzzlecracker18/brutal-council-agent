"""Command-line interface for running Brutal Council audits, filters, and CI gates."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from brutal_council.calibration import gate_exit_code
from brutal_council.directors import DIRECTORS, DOMAIN_WEIGHTS
from brutal_council.models import CouncilConfig, DomainId
from brutal_council.orchestrator import BrutalCouncilAgent
from brutal_council.providers import detect_available_providers
from brutal_council.renderers import render_console, render_markdown
from brutal_council.router import build_review_target

DOMAIN_CHOICES: list[DomainId] = list(DOMAIN_WEIGHTS.keys())  # type: ignore[arg-type]


def _add_shared_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--domain", choices=DOMAIN_CHOICES, default=None, help="Domain calibration lens (default: auto-detected).")
    p.add_argument("--provider", default="auto", help="Backend: auto, gemini, openai, openrouter, groq, deepseek, anthropic, ollama, offline.")
    p.add_argument("--model", default=None, help="Override provider model ID.")
    p.add_argument("--base-url", default=None, help="Custom OpenAI-compatible base URL (e.g., Ollama / vLLM).")
    p.add_argument("--api-key", default=None, help="Explicit API key (defaults to provider environment variables).")
    p.add_argument("--image", default=None, help="Optional PNG/JPEG/WEBP screenshot path for multimodal visual critique.")
    p.add_argument("--context", default="", help="Additional evaluation context or target audience notes.")
    p.add_argument("--stdin", action="store_true", help="Read review target content from stdin (e.g., git diff).")
    p.add_argument("--format", choices=["rich", "markdown", "json"], default="rich", help="Output presentation format.")
    p.add_argument("--gate", action="store_true", help="Return non-zero exit code unless verdict is PASS (1=CONDITIONAL, 2=KILL).")
    p.add_argument("--no-rebuild", action="store_true", help="Disable automatic Stage 4 REBUILD synthesis on KILL/<7.5.")
    p.add_argument("--clustered", action="store_true", help="Batch 10 directors into 3 parallel API calls to save rate quota.")
    p.add_argument("--max-concurrency", type=int, default=5, help="Max concurrent director API calls (default: 5).")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brutal-council",
        description="Autonomous 10-director adversarial review agent & quality gate.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Forensic critique of a file, diff, screenshot, directory, or prompt.")
    p_audit.add_argument("target", nargs="?", default=None, help="File path, directory, image path, or inline text.")
    _add_shared_args(p_audit)

    p_filter = sub.add_parser("filter", help="Rank and ruthlessly kill weak entries from N competing candidates.")
    p_filter.add_argument("candidates", nargs="*", help="Inline candidate strings to evaluate.")
    p_filter.add_argument("--candidates-file", type=Path, default=None, help="File with one candidate per line.")
    _add_shared_args(p_filter)

    p_pm = sub.add_parser("premortem", help="Run a 6-month catastrophic failure pre-mortem on a plan or spec.")
    p_pm.add_argument("target", nargs="?", default=None, help="Plan path or text.")
    _add_shared_args(p_pm)

    p_gate = sub.add_parser("gate", help="Strict CI/CD gate audit (always sets exit code 0=PASS, 1=CONDITIONAL, 2=KILL).")
    p_gate.add_argument("target", nargs="?", default=None, help="Artifact path or inline text.")
    _add_shared_args(p_gate)

    sub.add_parser("directors", help="Display all 10 Directors and their veto triggers.")
    sub.add_parser("doctor", help="Inspect environment configuration and available AI backends.")
    return parser


def _cmd_directors() -> int:
    console = Console()
    table = Table(title="The 10 Orthogonal Directors", show_lines=True)
    table.add_column("#", justify="right", width=3)
    table.add_column("Director", style="bold", width=28)
    table.add_column("Mandate")
    table.add_column("Primary Veto Triggers")
    for spec in DIRECTORS:
        table.add_row(str(spec.index), spec.name, spec.mandate, "; ".join(spec.veto_triggers))
    console.print(table)
    return 0


def _cmd_doctor() -> int:
    console = Console()
    avail = detect_available_providers()
    table = Table(title="Brutal Council Runtime Diagnostics", show_lines=True)
    table.add_column("Provider", style="bold")
    table.add_column("Ready")
    table.add_column("Auth Source / Notes")
    notes = {
        "gemini": "GEMINI_API_KEY / GOOGLE_API_KEY (supports screenshots)",
        "openai": "OPENAI_API_KEY (gpt-4o-mini / vision)",
        "openrouter": "OPENROUTER_API_KEY",
        "groq": "GROQ_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY (supports screenshots)",
        "offline": "Built-in zero-key static heuristic & anti-slop engine",
    }
    for name, ok in avail.items():
        table.add_row(name, "READY" if ok else "NOT SET", notes[name])
    console.print(table)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "directors":
        return _cmd_directors()
    if args.command == "doctor":
        return _cmd_doctor()

    stdin_text = sys.stdin.read() if getattr(args, "stdin", False) else ""
    candidates: list[str] = []
    if args.command == "filter":
        candidates.extend(args.candidates or [])
        if args.candidates_file:
            lines = Path(args.candidates_file).read_text(encoding="utf-8").splitlines()
            candidates.extend(ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#"))
        target_arg = stdin_text or None
    else:
        target_arg = stdin_text if stdin_text else args.target

    mode_map = {"audit": "AUDIT", "filter": "FILTER", "premortem": "PREMORTEM", "gate": "GATE"}
    review_target = build_review_target(
        target_arg,
        mode=mode_map[args.command],
        domain=args.domain,
        candidates=candidates,
        image_path=args.image,
        context=args.context,
    )

    config = CouncilConfig(
        provider=args.provider,
        model=args.model,
        base_url=args.base_url,
        api_key=args.api_key,
        max_concurrency=args.max_concurrency,
        auto_rebuild=not args.no_rebuild,
        clustered_panel=args.clustered,
    )
    agent = BrutalCouncilAgent(config=config)
    verdict = agent.evaluate_sync(review_target)

    if args.format == "json":
        print(verdict.model_dump_json(indent=2))
    elif args.format == "markdown":
        print(render_markdown(verdict))
    else:
        render_console(verdict)

    if args.gate or args.command == "gate":
        return gate_exit_code(verdict.verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
