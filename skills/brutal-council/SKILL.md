---
name: brutal-council
description: Run multi-stage 10-director adversarial reviews, candidate filtering, pre-mortems, UI audits, and CI quality gates via the brutal-council agent and CLI engine. Use whenever you need unvarnished critique, score calibration, veto enforcement, or automated PR/artifact auditing.
---

# Brutal Council Agent Runner

Use the `brutal-council` agent workflow to execute structured adversarial reviews either interactively (via the bundled `agents/brutal-council.md` persona) or deterministically through the Python multi-director CLI orchestrator (`python -m brutal_council`).

## CLI Quick Reference

```bash
# Audit a code file, README, diff, or UI screenshot
brutal-council audit path/to/target --format markdown

# Filter multiple candidates (kills weak options, auto-rebuilds if all < 7.5)
brutal-council filter "Option A" "Option B" "Option C" --domain growth_hooks

# Run a 6-month pre-mortem on a migration or launch spec
brutal-council premortem docs/migration-plan.md --domain software_architecture

# Pipe git diff straight into CI gate mode (exit 0=PASS, 1=CONDITIONAL, 2=KILL)
git diff main | brutal-council audit --stdin --domain code_pr --gate

# Check provider readiness (Gemini, OpenAI-compatible, Anthropic, Offline Forensic)
brutal-council doctor
```

## Calibration Standard

- `9-10`: `PASS (STANDOUT)` -- Rare (< 15%), zero blocking flaws.
- `8`: `PASS` -- Shippable high conviction.
- `6-7`: `CONDITIONAL` -- Blocked on named concrete fixes.
- `4-5`: `KILL (MEDIOCRE)` -- Derivative, bloated, or generic slop.
- `0-3`: `KILL (FATAL)` -- Broken logic, wrong problem, or critical vulnerability.
