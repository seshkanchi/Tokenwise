# TokenWise — LLM Token Optimization Plugin for Claude Code

**Save 20-60% of your token budget by optimizing every prompt before it hits the model.**

TokenWise is a Claude Code plugin that intercepts your prompts, detects token waste patterns, rewrites them for efficiency, and shows you the before/after difference — all in real time, all running on your existing Max plan.

## What It Does

Every prompt you type passes through TokenWise's `UserPromptSubmit` hook. In under 5 seconds, with zero LLM calls, it:

1. **Rewrites your prompt** — strips preamble, compresses verbose phrases, adds output constraints
2. **Shows before/after** — so you can see exactly what changed and how many tokens you saved
3. **Flags structural issues** — decomposition opportunities, code pasting, context rehashing
4. **Recommends the right model** — routes Tier A (Opus), B (Sonnet), or C (Haiku) based on task complexity
5. **Tracks session health** — warns when context bloat means you should start fresh

When your prompt is already clean, TokenWise stays silent. Zero noise.

### Example Output

```
[TokenWise]

BEFORE (52 tokens):
  "I was wondering if you could help me build the authentication module,
   implement the JWT token flow, add password hashing, create the login
   and signup endpoints, and also write tests..."

AFTER (45 tokens, ~7 saved):
  "Build the authentication module, implement the JWT token flow, add
   password hashing, create the login and signup endpoints. Code only,
   no explanation."

Changes: Removed preamble — start with action verb; Added output constraint

Additional savings available (~104 tokens):
  • DECOMPOSE: 5 action verbs (build, implement, add, create). Split into
    atomic turns for cheaper context.

Model: Sonnet recommended (feature implementation)
Session: turn 3, ~1,240 tokens used, ~85 saved today
```

## Install

### One command (from GitHub):

```bash
claude /plugin install https://github.com/YOUR_USERNAME/tokenwise
```

### Or from a local directory:

```bash
git clone https://github.com/YOUR_USERNAME/tokenwise.git
claude --plugin-dir ./tokenwise
```

### Or manually:

```bash
git clone https://github.com/YOUR_USERNAME/tokenwise.git
# Copy to your Claude Code plugins directory
cp -r tokenwise ~/.claude/plugins/tokenwise
```

## Included Commands

### `/optimize <prompt>`

Full prompt optimization with detailed analysis. Use when you want the complete rewrite experience before sending a prompt.

```
/optimize Can you help me build a React dashboard with auth, charts, dark mode,
          responsive layout, and a deploy config for Vercel?
```

Returns: model recommendation, token estimate, rewritten prompt, decomposed follow-up queue.

### `/handoff`

Generates a compressed session handoff note. Use at the end of a session or when approaching turn 15 to enable a clean restart.

```
/handoff
```

Returns: structured handoff note with state, decisions, next steps, and open questions.

## How It Works

```
You type prompt
       │
       ▼
UserPromptSubmit hook fires (every prompt, automatic)
       │
       ▼
tokenwise_intercept.py (pure Python, <5 sec, zero dependencies)
  ├── Rewrites: strip preamble, compress phrases, add output constraints
  ├── Detects: decomposition needed, code pasting, context rehashing
  ├── Routes: Tier A/B/C model recommendation
  ├── Tracks: session turn count, cumulative tokens, savings
  └── Gates: only surfaces when savings ≥20% AND ≥30 tokens
       │
       ▼
Claude sees your original prompt + TokenWise context
       │
       ▼
Response (on your Max plan, same as always)
```

**Key design decisions:**
- **No LLM calls.** The hook is pure Python regex + heuristics. Your token budget goes to your actual work, not to optimizing your work.
- **Materiality gate.** Only surfaces advice when savings exceed both 20% and 30 tokens. No nagging on already-decent prompts.
- **Session warnings bypass the gate.** Context bloat warnings always fire because they address cumulative cost.
- **Non-blocking.** If the hook crashes or times out (5 sec limit), Claude Code ignores it and processes your prompt normally.

## Configuration

Edit the top of `hooks/tokenwise_intercept.py`:

```python
MIN_SAVINGS_PCT = 20       # Minimum % reduction to surface advice
MIN_SAVINGS_TOKENS = 30    # Minimum absolute token savings
SESSION_WARN_TURN = 10     # Soft session health warning
SESSION_ALERT_TURN = 15    # Hard session health warning
```

## Plugin Structure

```
tokenwise/
├── .claude-plugin/
│   └── plugin.json          # Plugin manifest (name, version, description)
├── hooks/
│   ├── hooks.json            # Hook registration (UserPromptSubmit)
│   └── tokenwise_intercept.py # The interceptor (pure Python)
├── commands/
│   ├── optimize.md           # /optimize slash command
│   └── handoff.md            # /handoff slash command
└── README.md
```

## Requirements

- Claude Code (any recent version with hooks support)
- Python 3.8+
- Claude Max plan (or any Claude plan — everything runs through your existing subscription)

## License

MIT
