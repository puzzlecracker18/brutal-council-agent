"""Rich terminal scorecard & forensic report renderer."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from brutal_council.models import CouncilVerdict


def _verdict_style(verdict: str) -> str:
    if verdict == "PASS":
        return "bold bright_green"
    if verdict == "CONDITIONAL":
        return "bold yellow"
    return "bold bright_red"


def render_console(verdict_obj: CouncilVerdict, console: Console | None = None) -> None:
    """Print an editorial, high-contrast Rich report to terminal."""
    out = console or Console()
    cal = verdict_obj.calibration
    v_style = _verdict_style(verdict_obj.verdict)

    header = Text()
    header.append(f"VERDICT: {verdict_obj.verdict}", style=v_style)
    header.append(f"   SCORE: {verdict_obj.overall_score:.1f} / 10\n", style="bold white")
    header.append(
        f"Target: {verdict_obj.target_title}  |  Mode: {verdict_obj.mode}  |  "
        f"Domain: {verdict_obj.domain}\n",
        style="dim",
    )
    header.append(
        f"Engine: {verdict_obj.provider_used} ({verdict_obj.model_used})  |  "
        f"Raw Mean: {cal.raw_mean:.2f}  |  Spread: {cal.spread:.1f}  |  "
        f"Latency: {verdict_obj.latency_ms}ms",
        style="cyan",
    )

    out.print()
    out.print(Panel(header, title="BRUTAL COUNCIL ADJUDICATION", border_style=v_style.replace("bold ", "")))
    out.print(Panel(verdict_obj.executive_diagnosis, title="Executive Diagnosis", border_style="white"))

    if cal.inflation_warning:
        out.print(Panel(cal.inflation_warning, title="CALIBRATION ALERT", border_style="yellow"))
    if cal.slop_warnings:
        out.print(
            Panel(
                "Generic phrases flagged: " + ", ".join(cal.slop_warnings),
                title="ANTI-SLOP SELF-AUDIT",
                border_style="yellow",
            )
        )

    if verdict_obj.candidates:
        ctable = Table(title="Candidate Filter & Kill List", show_lines=True)
        ctable.add_column("Rank", justify="center", width=6)
        ctable.add_column("Candidate", style="bold")
        ctable.add_column("Score", justify="right", width=7)
        ctable.add_column("Verdict", width=13)
        ctable.add_column("Council Reasoning")
        for c in verdict_obj.candidates:
            reason = c.kill_reason or c.sharpest_objection
            ctable.add_row(
                f"#{c.rank}",
                c.name,
                f"{c.score:.1f}",
                Text(c.verdict, style=_verdict_style(c.verdict)),
                reason,
            )
        out.print(ctable)

    dtable = Table(title="10-Director Orthogonal Scorecard", show_lines=True)
    dtable.add_column("Director", style="bold", width=28)
    dtable.add_column("Score", justify="right", width=7)
    dtable.add_column("Vote", width=13)
    dtable.add_column("Sharpest Objection & Required Fix")
    for ev in sorted(verdict_obj.director_evaluations, key=lambda x: x.score):
        vote_label = f"{ev.vote} [VETO]" if ev.veto_triggered else ev.vote
        body = f"[bold]Objection:[/bold] {ev.top_objection}"
        if ev.evidence_ref:
            body += f"\n[dim]Ref: {ev.evidence_ref}[/dim]"
        if ev.concrete_fix:
            body += f"\n[cyan]Fix:[/cyan] {ev.concrete_fix}"
        dtable.add_row(
            ev.director_name,
            f"{ev.score:.1f}",
            Text(vote_label, style=_verdict_style(ev.vote)),
            body,
        )
    out.print(dtable)

    if verdict_obj.cross_exam:
        ce = verdict_obj.cross_exam
        ce_lines = [f"Frontrunner Attacked: {ce.frontrunner_target}", ce.devils_advocate_attack]
        if ce.orthogonal_clashes:
            ce_lines.append("\nOrthogonal Clashes:")
            ce_lines.extend(f"  - {c}" for c in ce.orthogonal_clashes)
        out.print(Panel("\n".join(ce_lines), title="Stage 2: Devil's Advocate Cross-Examination", border_style="red"))

    if verdict_obj.required_fixes:
        fix_text = "\n".join(f"{idx}. {line}" for idx, line in enumerate(verdict_obj.required_fixes, start=1))
        out.print(Panel(fix_text, title="Mandatory Fix Checklist", border_style="bright_red"))

    if verdict_obj.rebuilt_candidate:
        rb = verdict_obj.rebuilt_candidate
        rb_body = f"[bold]{rb.title}[/bold] (Projected: {rb.projected_score:.1f}/10)\n\n{rb.proposal}"
        out.print(Panel(rb_body, title="Stage 4: Auto-Rebuild Proposal", border_style="green"))
    out.print()
