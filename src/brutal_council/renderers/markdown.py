"""Clean zero-emoji Markdown formatter suitable for GitHub PRs and CI reports."""

from __future__ import annotations

from brutal_council.models import CouncilVerdict


def render_markdown(verdict_obj: CouncilVerdict) -> str:
    """Format a CouncilVerdict as clean, scannable Markdown."""
    cal = verdict_obj.calibration
    lines: list[str] = [
        f"## Brutal Council Verdict: `{verdict_obj.verdict}` ({verdict_obj.overall_score:.1f} / 10)",
        "",
        f"- **Target:** `{verdict_obj.target_title}`",
        f"- **Mode / Domain:** `{verdict_obj.mode}` / `{verdict_obj.domain}`",
        f"- **Engine:** `{verdict_obj.provider_used}` (`{verdict_obj.model_used}`) in `{verdict_obj.latency_ms}ms`",
        f"- **Calibration Metrics:** Raw Mean `{cal.raw_mean:.2f}`, Weighted `{cal.weighted_score:.2f}`, Spread `{cal.spread:.1f}`, Consensus Index `{cal.consensus_index:.2f}`",
        "",
        "### Executive Diagnosis",
        verdict_obj.executive_diagnosis,
        "",
    ]

    if cal.veto_directors:
        lines.append(f"**Orthogonal Vetoes Triggered (`PASS` Blocked):** {', '.join(cal.veto_directors)}")
        lines.append("")
    if cal.inflation_warning:
        lines.append(f"**Calibration Warning:** {cal.inflation_warning}")
        lines.append("")

    if verdict_obj.candidates:
        lines.extend([
            "### Candidate Leaderboard",
            "| Rank | Candidate | Score | Verdict | Sharpest Objection / Kill Reason |",
            "| :---: | :--- | :---: | :--- | :--- |",
        ])
        for c in verdict_obj.candidates:
            reason = (c.kill_reason or c.sharpest_objection).replace("|", "\\|")
            lines.append(f"| #{c.rank} | {c.name.replace('|', '\\|')} | {c.score:.1f} | `{c.verdict}` | {reason} |")
        lines.append("")

    lines.extend([
        "### 10-Director Scorecard",
        "| Director | Score | Vote | Objection | Concrete Fix |",
        "| :--- | :---: | :--- | :--- | :--- |",
    ])
    for ev in sorted(verdict_obj.director_evaluations, key=lambda x: x.score):
        vote = f"`{ev.vote} [VETO]`" if ev.veto_triggered else f"`{ev.vote}`"
        obj = ev.top_objection.replace("|", "\\|")
        fix = (ev.concrete_fix or "--").replace("|", "\\|")
        lines.append(f"| {ev.director_name} | {ev.score:.1f} | {vote} | {obj} | {fix} |")
    lines.append("")

    if verdict_obj.cross_exam:
        ce = verdict_obj.cross_exam
        lines.extend([
            "### Stage 2: Devil's Advocate Cross-Examination",
            f"- **Frontrunner Attacked:** {ce.frontrunner_target}",
            f"- **Attack:** {ce.devils_advocate_attack}",
        ])
        for clash in ce.orthogonal_clashes:
            lines.append(f"- **Clash:** {clash}")
        lines.append("")

    if verdict_obj.required_fixes:
        lines.append("### Required Fixes")
        for idx, fix in enumerate(verdict_obj.required_fixes, start=1):
            lines.append(f"{idx}. {fix}")
        lines.append("")

    if verdict_obj.rebuilt_candidate:
        rb = verdict_obj.rebuilt_candidate
        lines.extend([
            f"### Stage 4: Auto-Rebuild Proposal (`{rb.title}` -- Projected `{rb.projected_score:.1f}/10`)",
            rb.proposal,
            "",
        ])

    return "\n".join(lines).strip() + "\n"
