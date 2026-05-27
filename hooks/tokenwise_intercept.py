#!/usr/bin/env python3
"""
TokenWise — UserPromptSubmit Hook (Plugin Version)

Fires on every prompt. Detects token waste, estimates savings,
and shows a concrete before/after comparison so the user can see
the value immediately. Only surfaces when savings are material.

Runs as pure Python — zero LLM calls, zero external dependencies.
All processing happens on your machine in <5 seconds.
Everything stays on your Max plan.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

# ─── Configuration ────────────────────────────────────────────────
MIN_SAVINGS_PCT = 20       # Minimum % reduction to surface advice
MIN_SAVINGS_TOKENS = 30    # Minimum absolute token savings to surface
SESSION_WARN_TURN = 10     # Soft session health warning
SESSION_ALERT_TURN = 15    # Hard session health warning

# ─── State tracking ──────────────────────────────────────────────
STATE_FILE = Path.home() / ".claude" / "tokenwise_session.json"


def load_state():
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text())
            if data.get("date") != datetime.now().strftime("%Y-%m-%d"):
                return new_state()
            return data
        except (json.JSONDecodeError, KeyError):
            return new_state()
    return new_state()


def new_state():
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "turn_count": 0,
        "total_input_tokens_est": 0,
        "total_tokens_saved": 0,
        "prior_topics": [],
    }


def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


# ─── Token estimation ────────────────────────────────────────────
def est_tokens(text):
    return max(1, len(text) // 4)


# ─── Prompt rewriter (deterministic, no LLM) ─────────────────────
def rewrite_prompt(prompt):
    """Deterministically rewrite the prompt for token efficiency.
    Returns (optimized_prompt, list_of_changes)."""
    optimized = prompt
    changes = []

    # 1. Strip preamble (iterate until no more matches)
    preamble_patterns = [
        (r"^(?:can you |could you |would you )(?:please )?(?:help me )?", ""),
        (r"^(?:i(?:'d| would) like you to |i need you to )", ""),
        (r"^(?:i was wondering if (?:you could )?|i've been thinking about )", ""),
        (r"^(?:please |hey |hi |hello |hey claude |hi claude )", ""),
        (r"^(?:so basically |basically |essentially )", ""),
        (r"^(?:help me |assist me (?:with |in )?)", ""),
    ]
    preamble_stripped = False
    for _ in range(3):  # Max 3 passes to avoid infinite loop
        matched_this_pass = False
        for pat, repl in preamble_patterns:
            new_text = re.sub(pat, repl, optimized, flags=re.IGNORECASE)
            if new_text != optimized:
                optimized = new_text.strip()
                if optimized:
                    optimized = optimized[0].upper() + optimized[1:]
                matched_this_pass = True
                preamble_stripped = True
                break
        if not matched_this_pass:
            break
    if preamble_stripped:
        changes.append("Removed preamble — start with action verb")

    # 2. Strip trailing hedging
    hedging_patterns = [
        (r"\s*(?:if that makes sense|if you know what i mean|does that make sense)\s*[?.]*\s*$", ""),
        (r"\s*(?:i think|maybe|perhaps|possibly)\s+(?:you could|we could|it would be good to)\s+", " "),
        (r"\s*(?:let me know (?:if|what) you think)\s*[?.]*\s*$", ""),
    ]
    for pat, repl in hedging_patterns:
        new_text = re.sub(pat, repl, optimized, flags=re.IGNORECASE).strip()
        if new_text != optimized:
            optimized = new_text
            changes.append("Removed hedging / filler phrases")
            break

    # 3. Compress verbose connectors
    verbose_replacements = [
        (r"\bin order to\b", "to"),
        (r"\bmake sure (?:that )?(?:you |to )", ""),
        (r"\bit is important to note that\b", "Note:"),
        (r"\bas I mentioned (?:earlier|above|before|previously)\b", ""),
        (r"\bas we discussed (?:earlier|above|before|previously)\b", ""),
        (r"\bthe reason (?:for this )?is (?:that |because )", "because"),
        (r"\bat this point in time\b", "now"),
        (r"\bdue to the fact that\b", "because"),
        (r"\bin the event that\b", "if"),
        (r"\bfor the purpose of\b", "to"),
    ]
    compression_applied = False
    for pat, repl in verbose_replacements:
        new_text = re.sub(pat, repl, optimized, flags=re.IGNORECASE)
        if new_text != optimized:
            optimized = new_text
            compression_applied = True
    if compression_applied:
        # Clean up double spaces
        optimized = re.sub(r"  +", " ", optimized).strip()
        changes.append("Compressed verbose phrases")

    # 4. Add output constraint if missing
    has_constraint = any(kw in optimized.lower() for kw in [
        "json only", "json format", "code only", "no explanation", "diff only",
        "diff format", "bullet points", "bulleted", "table format",
        "format:", "output:", "output format", "respond with only",
        "return only", "just the code", "just the function", "just the file",
        "no commentary", "be concise", "be brief", "one-liner", "one sentence",
        "as a list", "numbered list",
    ])
    if not has_constraint and est_tokens(optimized) > 15:
        # Detect if this is likely a code task
        code_signals = ["function", "class", "component", "endpoint", "api",
                        "script", "module", "refactor", "implement", "build",
                        "create", "generate", "write", ".py", ".ts", ".js", ".jsx"]
        is_code = any(s in optimized.lower() for s in code_signals)
        if is_code:
            optimized = optimized.rstrip("?. ") + ". Code only, no explanation."
            changes.append("Added output constraint: 'Code only, no explanation.'")
        else:
            optimized = optimized.rstrip("?. ") + ". Be concise."
            changes.append("Added output constraint: 'Be concise.'")

    return optimized, changes


# ─── Issue detection ──────────────────────────────────────────────
def detect_issues(prompt, state):
    """Returns list of (message, est_savings, is_session_warning)."""
    issues = []
    prompt_lower = prompt.lower()
    token_est = est_tokens(prompt)

    # Multiple action verbs → decomposition
    action_verbs = re.findall(
        r'\b(build|create|implement|add|write|generate|fix|refactor|update|modify|design|set up|configure|deploy|test)\b',
        prompt_lower
    )
    unique_verbs = list(dict.fromkeys(action_verbs))
    if len(unique_verbs) >= 3:
        saved = int(token_est * 0.4 * len(unique_verbs))
        issues.append((
            f"DECOMPOSE: {len(unique_verbs)} action verbs ({', '.join(unique_verbs[:4])}). Split into atomic turns for cheaper context.",
            saved, False
        ))

    # Large prompt (code pasting)
    if token_est > 500:
        saved = token_est - 30
        issues.append((
            f"LARGE PROMPT ({token_est} tokens): Reference files by path instead of pasting.",
            saved, False
        ))

    # Context rehashing
    context_words = ["architecture", "pattern", "hub-and-spoke", "orchestrator", "agent",
                     "schema", "canonical", "framework", "our system", "as i mentioned",
                     "as we discussed", "remember that", "like i said"]
    context_hits = sum(1 for w in context_words if w in prompt_lower)
    if context_hits >= 2:
        saved = int(token_est * 0.3)
        issues.append((
            "REHASHING: Re-explaining known context. Reference CLAUDE.md or prior turns.",
            saved, False
        ))

    # Session health (always bypass materiality)
    turn = state.get("turn_count", 0)
    if turn >= SESSION_ALERT_TURN:
        cumulative_waste = int(state.get("total_input_tokens_est", 0) * 0.3)
        issues.append((
            f"SESSION HEALTH: Turn {turn + 1}. Context bloat is costing ~{cumulative_waste} extra tokens/turn. Use /handoff + fresh session.",
            cumulative_waste, True
        ))
    elif turn >= SESSION_WARN_TURN:
        issues.append((
            f"SESSION LENGTH: Turn {turn + 1}. Approaching context bloat zone.",
            0, True
        ))

    return issues


# ─── Model routing ────────────────────────────────────────────────
def suggest_tier(prompt):
    prompt_lower = prompt.lower()
    tier_a = ["review", "architect", "design", "evaluate", "assess", "trade-off",
              "regulatory", "compliance", "sr 11-7", "complex debug", "system prompt",
              "judgment", "strategy", "governance"]
    tier_c = ["scaffold", "boilerplate", "template", "config", "rename", "typo",
              "commit message", "gitignore", "simple", "basic", "readme",
              "changelog", "format", "lint"]

    a = sum(2 for kw in tier_a if kw in prompt_lower)
    c = sum(2 for kw in tier_c if kw in prompt_lower)

    if a > c and a >= 4:
        return "A", "Opus recommended (high-judgment task)"
    elif c > a and c >= 4:
        return "C", "Haiku sufficient (mechanical task) → claude --model claude-haiku-4-5-20251001"
    return None, None


# ─── Main ─────────────────────────────────────────────────────────
def main():
    try:
        hook_input = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    prompt = hook_input.get("prompt", "")
    if not prompt or prompt.startswith("/"):
        sys.exit(0)

    # Load state
    state = load_state()
    state["turn_count"] = state.get("turn_count", 0) + 1
    original_tokens = est_tokens(prompt)
    state["total_input_tokens_est"] = state.get("total_input_tokens_est", 0) + original_tokens

    # Rewrite prompt
    optimized_prompt, changes = rewrite_prompt(prompt)
    optimized_tokens = est_tokens(optimized_prompt)
    rewrite_savings = original_tokens - optimized_tokens

    # Detect structural issues
    all_issues = detect_issues(prompt, state)
    tier, tier_advice = suggest_tier(prompt)

    # Calculate total savings (rewrite + structural)
    optimization_issues = [(msg, saved) for msg, saved, is_sw in all_issues if not is_sw]
    session_warnings = [(msg, saved) for msg, saved, is_sw in all_issues if is_sw]
    structural_savings = sum(saved for _, saved in optimization_issues)
    total_savings = rewrite_savings + structural_savings
    savings_pct = (total_savings / max(original_tokens, 1)) * 100

    # Update cumulative savings in state
    state["total_tokens_saved"] = state.get("total_tokens_saved", 0) + max(rewrite_savings, 0)

    # Track topics
    topic_words = [w for w in prompt.lower().split()[:10] if len(w) > 4]
    state["prior_topics"].append(" ".join(topic_words[:5]))
    if len(state["prior_topics"]) > 20:
        state["prior_topics"] = state["prior_topics"][-20:]

    save_state(state)

    # ── Materiality gate ────────────────────────────────────────────
    # The before/after shows whenever the rewrite made real changes (2+ changes,
    # OR 1 change with >5 token savings). Adding an output constraint alone saves
    # ~200 output tokens even though input change is small — that's material.
    output_savings_from_constraint = 200 if any("output constraint" in c.lower() for c in changes) else 0
    effective_savings = rewrite_savings + output_savings_from_constraint

    has_material_rewrite = len(changes) >= 2 or (len(changes) == 1 and effective_savings >= 20)
    has_material_issues = total_savings >= MIN_SAVINGS_TOKENS and savings_pct >= MIN_SAVINGS_PCT
    has_session_warning = len(session_warnings) > 0
    has_tier_advice = tier_advice is not None

    if not has_material_rewrite and not has_material_issues and not has_session_warning and not has_tier_advice:
        sys.exit(0)  # Clean prompt, no intervention

    # ── Build before/after display ──────────────────────────────────
    parts = ["[TokenWise]"]

    # Before/after comparison (only if rewrite changed something meaningful)
    if has_material_rewrite:
        parts.append("")
        parts.append(f"BEFORE ({original_tokens} tokens):")
        # Show first 150 chars of original to keep context light
        preview = prompt[:150] + ("..." if len(prompt) > 150 else "")
        parts.append(f'  "{preview}"')
        parts.append("")
        parts.append(f"AFTER ({optimized_tokens} tokens, ~{max(rewrite_savings,0)} saved):")
        opt_preview = optimized_prompt[:150] + ("..." if len(optimized_prompt) > 150 else "")
        parts.append(f'  "{opt_preview}"')
        parts.append("")
        parts.append("Changes: " + "; ".join(changes))

    # Structural issues (if material)
    if has_material_issues and optimization_issues:
        parts.append("")
        parts.append(f"Additional savings available (~{structural_savings} tokens):")
        for msg, saved in optimization_issues:
            parts.append(f"  • {msg}")

    # Session warnings (always shown)
    if has_session_warning:
        parts.append("")
        for msg, _ in session_warnings:
            parts.append(f"⚠ {msg}")

    # Model routing
    if has_tier_advice:
        parts.append(f"Model: {tier_advice}")

    # Session stats — show measured data when available
    cumulative_saved = state.get("total_tokens_saved", 0)
    measured_input = state.get("measured_input_tokens", 0)
    measured_output = state.get("measured_output_tokens", 0)

    if measured_input > 0:
        # Real data from transcript parsing
        parts.append(f"Session: turn {state['turn_count']} | measured: {measured_input:,} in / {measured_output:,} out | ~{cumulative_saved:,} saved by rewrites")
    else:
        parts.append(f"Session: turn {state['turn_count']}, ~{state['total_input_tokens_est']:,} tokens est., ~{cumulative_saved:,} saved today")

    output = {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "\n".join(parts),
        }
    }
    print(json.dumps(output))
    sys.exit(0)


if __name__ == "__main__":
    main()
