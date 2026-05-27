# TOKENWISE
### Prompt Optimization Engine for Any LLM

**Save 20-60% of your token budget by optimizing every prompt before it hits the model.**

TokenWise rewrites your prompts for maximum token efficiency, routes tasks to the right model tier, tracks real usage, and shows you exactly where your tokens go. The optimized output works with **any LLM** — Claude, GPT, Gemini, Kimi, Gemma, Llama, Mistral, Deepseek, Grok, Qwen, or any other model.

Currently delivered as a Claude Code plugin with automatic interception. For all other platforms, use the `/optimize` command or standalone scripts to rewrite prompts before pasting them into your LLM of choice.

---

## What It Does

1. **REWRITE** — Strips preamble, compresses verbose language, adds output constraints
2. **BEFORE / AFTER** — Shows exactly what changed and how many tokens you saved
3. **MODEL ROUTING** — Recommends the cheapest model that can handle the task (5-10x savings)
4. **REAL TRACKING** — Measures actual token usage from Claude Code session transcripts
5. **SESSION HEALTH** — Warns when context bloat is multiplying your cost per turn
6. **AUDIT** — Scans instruction files (CLAUDE.md, SKILL.md) for hidden fixed-cost bloat

---

## Install (Claude Code)

### Quick start
```bash
claude --plugin-dir ~/path/to/tokenwise
```

### Permanent (shell alias)
```bash
echo 'alias claude="claude --plugin-dir ~/claude-plugins/tokenwise"' >> ~/.zshrc
source ~/.zshrc
```

### From GitHub
```bash
git clone https://github.com/YOUR_USERNAME/tokenwise.git ~/claude-plugins/tokenwise
claude --plugin-dir ~/claude-plugins/tokenwise
```

### Verify
Inside Claude Code, type `/hooks` — you should see **UserPromptSubmit** and **Stop** hooks registered.

---

## Usage by Platform

### Claude Code (automatic interception)

Just type normally. TokenWise screens every prompt in the background:

```
You: Can you help me build a React dashboard with auth, charts, and dark mode?

TokenWise injects optimization context automatically:
  [TokenWise]
  BEFORE (28 tokens): "Can you help me build a React dashboard with..."
  AFTER (18 tokens): "Build a React dashboard with auth, charts, dark mode. Code only."
  Changes: Removed preamble; Added output constraint
  Model: Sonnet recommended (feature work)
```

When your prompt is already clean, TokenWise stays silent.

**Commands inside Claude Code:**
- `/optimize <prompt>` — Full rewrite with analysis and model recommendation
- `/tw-report` — Real token usage report from session transcripts
- `/tw-audit` — Scan CLAUDE.md / SKILL.md for token bloat
- `/handoff` — Generate session handoff note for clean restarts

### ChatGPT / GPT-4o / GPT-4o-mini

1. Open Claude Code and run `/optimize <your prompt>`
2. Copy the optimized prompt from the output
3. Paste into ChatGPT

Or use the standalone script directly in your terminal:
```bash
python3 scripts/route_model.py --task "your task description"
```
This tells you which GPT model to use (GPT-4o for features, GPT-4o-mini for boilerplate).

**What transfers to ChatGPT:**
- Preamble removal (universal savings)
- Output constraints ("JSON only", "Code only, no explanation")
- Task decomposition (split multi-task prompts into atomic turns)
- Precision vocabulary (exact terms instead of vague descriptions)

### Gemini / Gemini 2.5 Pro / Gemini Flash

Same workflow — `/optimize` in Claude Code, copy the result, paste into Gemini.

**Gemini-specific routing advice from TokenWise:**
- Use **Gemini 2.5 Pro** for large file analysis (1M token context window — only model that handles 100K+ token inputs)
- Use **Gemini Flash** for structured data extraction, format conversion, and parsing (fast + cheap)
- Use **Gemini Pro** for general code generation and data pipelines

### Kimi (Moonshot AI)

Kimi supports long-context inputs (up to 2M tokens). TokenWise optimizations still apply:

1. Run `/optimize` to rewrite your prompt
2. Paste into Kimi's interface
3. Key benefit: even with Kimi's large context window, shorter prompts produce faster, more focused responses

**Kimi-specific tip:** Kimi excels at long document analysis. If TokenWise flags "LARGE PROMPT — reference by file path," that advice is for Claude Code. In Kimi, uploading the full document may actually be the right call — but the prompt itself should still be lean.

### Gemma / Llama / Mistral / Local Models

For open-source models running locally (via Ollama, vLLM, LM Studio, etc.):

1. Use the standalone scripts:
```bash
# Get model routing advice
python3 scripts/route_model.py --task "your task description"

# Estimate token count
python3 scripts/estimate_tokens.py "your prompt text"
```

2. Or run `/optimize` in Claude Code and copy the result

**Why it matters even more for local models:** Smaller models (7B-13B params) are more sensitive to prompt quality. A clean, directive-first prompt with output constraints produces dramatically better results from Gemma 2, Llama 3, or Mistral than a verbose conversational prompt. TokenWise's rewrites have outsized impact here.

### Cursor / Windsurf / Copilot / Other AI Code Editors

The optimization principles apply universally:

1. Run `/optimize` to get the rewritten prompt
2. Paste into your editor's AI chat
3. The model routing advice tells you which model tier to select in your editor's settings

---

## The Optimization Rules (Apply to Every LLM)

These rules improve output quality and reduce token cost on **any** model:

| Rule | What It Does | Why It's Universal |
|------|-------------|-------------------|
| **Directive-first** | Strips "Can you help me..." preamble | Every model processes preamble tokens for zero value |
| **Output constraints** | Adds "Code only. No explanation." | Every model generates less when explicitly constrained |
| **Decomposition** | Splits multi-task prompts into atomic turns | Every model performs better on focused, single tasks |
| **Precision vocabulary** | "Add retry with exponential backoff" vs "make it try again" | Every model maps precise terms to better patterns |
| **Scope lock** | "Only modify fetch(). Do not change other files." | Every model over-generates without explicit boundaries |
| **Reference not repeat** | Point to files/context instead of re-explaining | Reduces input tokens regardless of provider |

---

## Model Routing Guide

TokenWise recommends models across providers:

| Task Type | Claude | GPT | Gemini | Open Source |
|-----------|--------|-----|--------|-------------|
| Architecture / design decisions | Opus | 4o | 2.5 Pro | — |
| Complex debugging | Opus | 4o | 2.5 Pro | — |
| Feature implementation | Sonnet | 4o | 2.5 Pro | Llama 3 70B |
| React / TypeScript | Sonnet | 4o | 2.5 Pro | — |
| Documentation | Sonnet | 4o | 2.5 Pro | Llama 3 70B |
| Boilerplate / scaffolding | Haiku | 4o-mini | Flash | Gemma 2 9B |
| Format conversion | Haiku | 4o-mini | Flash | Gemma 2 9B |
| Large file analysis (100K+) | — | — | 2.5 Pro (1M ctx) | — |
| Data extraction / parsing | Haiku | 4o-mini | Flash | Mistral 7B |

---

## FAQ

**Can Claude Code switch models mid-session?**

No. You're locked to one model per session. TokenWise's routing advice helps you plan which model to start your next session with. The workflow: finish your current task, run `/handoff` to capture state, exit, then start a new session with the recommended model (`claude --model claude-haiku-4-5-20251001`). Over a weekend sprint, running 3 lean Haiku sessions instead of 1 long Opus session saves dramatically more.

**Does switching models between sessions destroy my context?**

Yes — a new session starts from zero context regardless of model. That's why `/handoff` exists. It generates a compressed summary (~200 tokens) of your decisions, state, and next steps. You paste it into the new session. You lose raw history but keep critical context at a fraction of the cost. Note: Claude Opus, Sonnet, and Haiku all share 200K context windows, so window size isn't the constraint — session continuity is.

**Does TokenWise work with ChatGPT / Gemini / Kimi / local models?**

Yes. The prompt optimization rules are universal — stripping preamble, adding output constraints, decomposing tasks, and using precise vocabulary improve output on every LLM. The Claude Code plugin auto-intercepts prompts. For other platforms, use `/optimize` to get the rewritten prompt and copy-paste it.

**Does TokenWise use my tokens to optimize?**

The automatic hook (passive interception) is pure Python — zero LLM calls, zero token cost. The `/optimize` command uses one Claude turn to do the full rewrite, which costs tokens but typically saves 3-5x that amount by preventing verbose responses and clarification round-trips.

**What if TokenWise stays silent on my prompt?**

That means your prompt is already efficient. TokenWise only speaks up when estimated savings exceed both 20% and 30 tokens. Clean, directive-first prompts with output constraints pass through silently.

---

## Business Outcome

For a Claude Max user doing a 50-turn weekend build sprint:

- **Without TokenWise:** All Opus, verbose prompts → ~$37.50 equivalent → **blows budget by 5.7x**
- **With TokenWise:** Mixed routing, lean prompts → ~$7.50 equivalent → **fits with margin**
- **Net effect:** 3-5x more productive output from the same plan

---

## Plugin Structure

```
tokenwise/
├── .claude-plugin/
│   ├── plugin.json             # Plugin manifest
│   └── marketplace.json        # Local marketplace config
├── hooks/
│   ├── hooks.json              # Hook registration
│   ├── tokenwise_intercept.py  # Pre-prompt optimization (UserPromptSubmit)
│   └── tokenwise_stop.py       # Post-response token capture (Stop)
├── commands/
│   ├── optimize.md             # /optimize — full prompt rewrite
│   ├── handoff.md              # /handoff — session transition note
│   ├── tw-report.md            # /tw-report — usage report
│   └── tw-audit.md             # /tw-audit — instruction file audit
├── scripts/
│   ├── token_tracker.py        # JSONL transcript parser
│   └── audit_instructions.py   # CLAUDE.md/SKILL.md auditor
└── README.md
```

## Configuration

Edit `hooks/tokenwise_intercept.py`:

```python
MIN_SAVINGS_PCT = 20       # Minimum % to surface advice
MIN_SAVINGS_TOKENS = 30    # Minimum absolute token savings
SESSION_WARN_TURN = 10     # Soft session health warning
SESSION_ALERT_TURN = 15    # Hard session health warning
```

## Requirements

- Python 3.8+
- Claude Code (for automatic interception) — any version with hooks support
- Works on macOS, Linux, WSL
- No external Python dependencies

## License

MIT
