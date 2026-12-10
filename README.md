# Brutal Council Agent

**Autonomous 10-Director Adversarial Review Engine, CLI Quality Gate, and Antigravity Plugin**

Most "AI reviewer agents" are a single polite prompt wrapped in a thin HTTP call. When a solo builder or team submits weak code, cluttered UI screenshots, bloated specs, or generic copy, single-pass assistants routinely inflate scores into the `7.8 - 8.5` comfort zone and let broken work ship.

**Brutal Council Agent** solves sycophancy in software, design, writing, and product engineering through a **4-stage asynchronous multi-director architecture** backed by deterministic math calibration, hard orthogonal veto locks, native multimodal screenshot inspection, and CI/CD exit gates.

| Component | Purpose | Source |
| :--- | :--- | :--- |
| Async Multi-Agent Engine | 4-stage `asyncio.gather()` orchestration across all 10 Directors | [`src/brutal_council/orchestrator.py`](src/brutal_council/orchestrator.py) |
| Calibration & Veto Gate | Domain weighting, `<= 5.0` orthogonal veto lock, groupthink damping | [`src/brutal_council/calibration.py`](src/brutal_council/calibration.py) |
| Multimodal & Code Router | Auto-detects domain/mode, loads code/diffs/trees, encodes PNG/JPEG | [`src/brutal_council/router.py`](src/brutal_council/router.py) |
| Multi-Provider Backends | Native async `httpx` adapters for Gemini, OpenAI-compat, Anthropic + Offline Forensic | [`src/brutal_council/providers/`](src/brutal_council/providers/) |
| Rich Terminal & PR Reports | Colored scorecards, Markdown PR comments, JSON output, CI `--gate` | [`src/brutal_council/cli.py`](src/brutal_council/cli.py) |
| Antigravity Plugin Bundle | Native `plugin.json`, geometric SVG badge, subagent `.md`, rules, skill | [`plugin.json`](plugin.json), [`agents/brutal-council.md`](agents/brutal-council.md) |
| Companion Methodology Skill | Universal skill specification and reference playbooks | [puzzlecracker18/brutal-council-skill](https://github.com/puzzlecracker18/brutal-council-skill) |

---

## 1. System Architecture (4-Stage Adversarial Pipeline)

Instead of asking one LLM call to "act like 10 directors" (which collapses into consensus bias inside one context window), `BrutalCouncilAgent` separates evaluation, cross-examination, math enforcement, and synthesis into isolated stages:

```mermaid
flowchart LR
    A["Input: Code, Diff, UI PNG, Repo, or Candidates"] --> B["Stage 0: Router (Auto Domain Weights & Mode)"]
    B --> C["Stage 1: 10 Concurrent Directors (asyncio.gather + Semaphore)"]
    C --> D["Stage 2: Devil's Advocate Attack & Orthogonal Clash Check"]
    D --> E["Stage 3: Deterministic Calibration & Hard Veto Lock"]
    E -- "Score < 7.5 or KILL" --> F["Stage 4: Auto-Rebuild Synthesis with Negative Constraints"]
    E -- "PASS (>= 8.0 and Zero Vetoes)" --> G["Ship Gate: Exit 0 / Rich / PR Markdown / JSON"]
    F --> G
```

### Why Deterministic Calibration (`Stage 3`) Matters
1. **Hard Orthogonal Veto Lock:** Even if 9 directors score `9.0/10`, a single `<= 5.0` veto from any director (such as `#5 Technical Realist` flagging SQL interpolation or `#2 Minimalist` flagging broken contrast) mathematically prevents `PASS` and caps the verdict at `CONDITIONAL` or `KILL`.
2. **Domain Calibration Profiles:** Code PRs heavily weight `technical_realist` (`1.9x`), `devils_advocate` (`1.7x`), and `longevity` (`1.4x`), while ignoring `hook_attention` (`0.3x`). Growth/social audits invert those weights so code critiques never read like copywriting advice.
3. **Groupthink / Inflation Damping:** If raw mean exceeds `8.35` while spread across all 10 directors sits below `1.2`, `calibration.py` emits an explicit sycophancy alert and applies mathematical damping.
4. **Auto-Rebuild Loop:** When `FILTER` or `AUDIT` fails cleanly (`KILL` or `< 7.5`), Stage 4 injects every killed defect as an explicit negative constraint to synthesize a hardened alternative.

---

## 2. Installation

### Standalone CLI & Python SDK

```bash
git clone https://github.com/puzzlecracker18/brutal-council-agent.git
cd brutal-council-agent
pip install -e .

# Verify environment & available backends
brutal-council doctor
```

### As an Antigravity Plugin

Clone directly into your Antigravity configuration plugins directory (or workspace `.agents/plugins/brutal-council`):

```bash
git clone https://github.com/puzzlecracker18/brutal-council-agent.git ~/.gemini/config/plugins/brutal-council
```

The repository ships a complete compliant plugin bundle (`plugin.json`, `assets/logo.svg`, `agents/brutal-council.md`, `rules/AGENTS.md`, and `skills/brutal-council/SKILL.md`).

---

## 3. CLI Usage Across Workflows

### Code & Pull Request Gate (`git diff` -> Exit Code)

```bash
# Audit an implementation file or PR diff in CI gate mode (0=PASS, 1=CONDITIONAL, 2=KILL)
git diff main | brutal-council gate --stdin --domain code_pr --format markdown

# Or use built-in zero-key Offline Forensic mode directly
brutal-council audit path/to/worker.py --provider offline --gate
```

### Multimodal UI Screenshot Critique (Gemini / OpenAI / Anthropic)

```bash
# Attach a real screenshot PNG/JPEG for pixel-level layout & contrast review
brutal-council audit docs/screenshots/dashboard.png --provider gemini --context "Student portal desktop view"
```

### Candidate Filtering (`FILTER` + Auto-Rebuild)

```bash
brutal-council filter \
  "Excited to share Flowify - our revolutionary seamless hub" \
  "Deleted 4 KPI boxes and rebuilt from 3 paper wireframes" \
  "CampusConnect UI walkthrough" \
  --domain growth_hooks
```

### Architecture Pre-Mortem (`PREMORTEM`)

```bash
# Simulate 6-month catastrophic production failure before executing a rollout
brutal-council premortem docs/redis-migration.md --domain software_architecture
```

### Supported LLM Providers

Set any standard environment key or run completely offline:

| Provider Flag | Env Variable | Default Model | Multimodal Screenshots |
| :--- | :--- | :--- | :--- |
| `--provider gemini` | `GEMINI_API_KEY` | `gemini-2.5-flash` | Yes (`inlineData`) |
| `--provider anthropic` | `ANTHROPIC_API_KEY` | `claude-3-7-sonnet-latest` | Yes (`base64` image) |
| `--provider openai` | `OPENAI_API_KEY` | `gpt-4o-mini` | Yes (`image_url`) |
| `--provider openrouter` | `OPENROUTER_API_KEY` | `google/gemini-2.5-flash` | Yes |
| `--provider groq` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Model dependent |
| `--provider deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | Text |
| `--provider ollama` | `--base-url http://localhost:11434/v1` | `llama3.2` | Model dependent |
| `--provider offline` | None required | `heuristic-engine-v1` | Metadata + prompt lint |

Use `--clustered` when calling strict rate-limited APIs to batch all 10 orthogonal directors across 3 parallel bloc requests instead of 10 concurrent calls.

---

## 4. Python SDK Example

```python
from brutal_council import BrutalCouncilAgent, CouncilConfig
from brutal_council.router import build_review_target

target = build_review_target(
    "src/payment_worker.py",
    mode="AUDIT",
    domain="code_pr",
    context="Handles Stripe webhook retries under burst load",
)

agent = BrutalCouncilAgent(
    CouncilConfig(
        provider="auto",       # Picks Gemini/Anthropic/OpenAI if keyed, else offline forensic
        max_concurrency=5,
        auto_rebuild=True,
    )
)

verdict = agent.evaluate_sync(target)
print(verdict.verdict, verdict.overall_score, verdict.calibration.veto_directors)
```

---

## 5. GitHub Actions CI Integration

Drop a verification gate straight into any repository workflow (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

```yaml
- name: Run Brutal Council Audit Gate
  run: python -m brutal_council gate src/ --provider offline --format markdown
```

Exit codes follow standard CI contracts: `0` (`PASS`), `1` (`CONDITIONAL`), `2` (`KILL`).

---

## 6. Running Tests

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests -v
```
