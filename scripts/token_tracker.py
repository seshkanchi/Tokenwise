#!/usr/bin/env python3
"""
TokenWise — Real Token Tracker

Parses Claude Code session transcripts (~/.claude/projects/*/*.jsonl)
to extract actual token usage. Used by the /tokenwise:report command
and the Stop hook to record real per-session data.

Zero external dependencies. Reads local files only.
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

CLAUDE_DIR = Path.home() / ".claude"
PROJECTS_DIR = CLAUDE_DIR / "projects"
STATE_FILE = CLAUDE_DIR / "tokenwise_session.json"

# Approximate cost per 1K tokens (input/output) by model family
MODEL_COSTS = {
    "opus": {"input": 0.015, "output": 0.075},
    "sonnet": {"input": 0.003, "output": 0.015},
    "haiku": {"input": 0.0008, "output": 0.004},
}


def get_model_tier(model_id):
    """Map model ID string to tier name."""
    if not model_id:
        return "sonnet"
    model_lower = model_id.lower()
    if "opus" in model_lower:
        return "opus"
    elif "haiku" in model_lower:
        return "haiku"
    return "sonnet"


def find_session_files(hours_back=24):
    """Find all JSONL transcript files modified within the time window."""
    if not PROJECTS_DIR.exists():
        return []

    cutoff = datetime.now().timestamp() - (hours_back * 3600)
    session_files = []

    for project_dir in PROJECTS_DIR.iterdir():
        if not project_dir.is_dir():
            continue
        for f in project_dir.glob("*.jsonl"):
            if f.stat().st_mtime >= cutoff:
                session_files.append(f)

    return sorted(session_files, key=lambda f: f.stat().st_mtime, reverse=True)


def parse_session(filepath):
    """Parse a single JSONL session file for token usage data."""
    session = {
        "file": str(filepath),
        "session_id": filepath.stem,
        "project": filepath.parent.name,
        "turns": 0,
        "total_input": 0,
        "total_output": 0,
        "total_cache_read": 0,
        "total_cache_write": 0,
        "models_used": defaultdict(lambda: {"turns": 0, "input": 0, "output": 0}),
        "tools_used": defaultdict(int),
        "first_timestamp": None,
        "last_timestamp": None,
    }

    try:
        with open(filepath, 'r', errors='replace') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                entry_type = entry.get("type", "")
                timestamp = entry.get("timestamp")

                if timestamp:
                    if session["first_timestamp"] is None:
                        session["first_timestamp"] = timestamp
                    session["last_timestamp"] = timestamp

                # Assistant messages contain usage data
                if entry_type == "assistant":
                    msg = entry.get("message", {})
                    usage = msg.get("usage", {})
                    model = msg.get("model", "")

                    input_tokens = usage.get("input_tokens", 0)
                    output_tokens = usage.get("output_tokens", 0)
                    cache_read = usage.get("cache_read_input_tokens", 0)
                    cache_write = usage.get("cache_creation_input_tokens", 0)

                    if input_tokens > 0 or output_tokens > 0:
                        session["turns"] += 1
                        session["total_input"] += input_tokens
                        session["total_output"] += output_tokens
                        session["total_cache_read"] += cache_read
                        session["total_cache_write"] += cache_write

                        tier = get_model_tier(model)
                        session["models_used"][tier]["turns"] += 1
                        session["models_used"][tier]["input"] += input_tokens
                        session["models_used"][tier]["output"] += output_tokens

                    # Count tool uses
                    content = msg.get("content", [])
                    if isinstance(content, list):
                        for block in content:
                            if isinstance(block, dict) and block.get("type") == "tool_use":
                                tool_name = block.get("name", "unknown")
                                session["tools_used"][tool_name] += 1

    except (OSError, IOError):
        pass

    return session


def estimate_cost(session):
    """Estimate dollar cost for a session."""
    total_cost = 0.0
    for tier, data in session["models_used"].items():
        costs = MODEL_COSTS.get(tier, MODEL_COSTS["sonnet"])
        input_cost = (data["input"] / 1000) * costs["input"]
        output_cost = (data["output"] / 1000) * costs["output"]
        total_cost += input_cost + output_cost
    return total_cost


def generate_report(hours_back=24):
    """Generate a comprehensive usage report."""
    files = find_session_files(hours_back)

    if not files:
        return {
            "period": f"Last {hours_back}h",
            "sessions": 0,
            "message": "No session transcripts found. This is normal if you haven't used Claude Code recently, or if transcripts are in a different location."
        }

    sessions = [parse_session(f) for f in files]
    sessions = [s for s in sessions if s["turns"] > 0]  # Filter empty

    # Aggregate stats
    total_sessions = len(sessions)
    total_turns = sum(s["turns"] for s in sessions)
    total_input = sum(s["total_input"] for s in sessions)
    total_output = sum(s["total_output"] for s in sessions)
    total_cache_read = sum(s["total_cache_read"] for s in sessions)
    total_cache_write = sum(s["total_cache_write"] for s in sessions)
    total_cost = sum(estimate_cost(s) for s in sessions)

    # Model breakdown
    model_agg = defaultdict(lambda: {"turns": 0, "input": 0, "output": 0, "cost": 0.0})
    for s in sessions:
        for tier, data in s["models_used"].items():
            model_agg[tier]["turns"] += data["turns"]
            model_agg[tier]["input"] += data["input"]
            model_agg[tier]["output"] += data["output"]
            costs = MODEL_COSTS.get(tier, MODEL_COSTS["sonnet"])
            model_agg[tier]["cost"] += (data["input"] / 1000) * costs["input"]
            model_agg[tier]["cost"] += (data["output"] / 1000) * costs["output"]

    # Tool breakdown
    tool_agg = defaultdict(int)
    for s in sessions:
        for tool, count in s["tools_used"].items():
            tool_agg[tool] += count

    # What-if analysis: if all Opus turns used Sonnet
    opus_data = model_agg.get("opus", {"turns": 0, "input": 0, "output": 0, "cost": 0.0})
    if opus_data["turns"] > 0:
        sonnet_equivalent = (
            (opus_data["input"] / 1000) * MODEL_COSTS["sonnet"]["input"] +
            (opus_data["output"] / 1000) * MODEL_COSTS["sonnet"]["output"]
        )
        opus_savings_potential = opus_data["cost"] - sonnet_equivalent
    else:
        opus_savings_potential = 0.0

    # Session health: flag long sessions
    long_sessions = [s for s in sessions if s["turns"] > 15]

    # Average tokens per turn (measures context growth)
    avg_input_per_turn = total_input / max(total_turns, 1)

    # Load TokenWise state for optimization stats
    tw_state = {}
    if STATE_FILE.exists():
        try:
            tw_state = json.loads(STATE_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            pass

    return {
        "period": f"Last {hours_back}h",
        "generated_at": datetime.now().isoformat(),
        "sessions": total_sessions,
        "turns": total_turns,
        "tokens": {
            "input": total_input,
            "output": total_output,
            "cache_read": total_cache_read,
            "cache_write": total_cache_write,
            "total": total_input + total_output,
        },
        "cost_estimate_usd": round(total_cost, 4),
        "model_breakdown": {
            tier: {
                "turns": d["turns"],
                "tokens": d["input"] + d["output"],
                "cost_usd": round(d["cost"], 4),
            }
            for tier, d in sorted(model_agg.items())
        },
        "top_tools": dict(sorted(tool_agg.items(), key=lambda x: x[1], reverse=True)[:10]),
        "avg_input_per_turn": int(avg_input_per_turn),
        "long_sessions": len(long_sessions),
        "opus_downgrade_savings_usd": round(opus_savings_potential, 4),
        "cache_hit_rate": round(
            total_cache_read
            / max(total_input + total_cache_read + total_cache_write, 1)
            * 100,
            1,
        ),
        "tokenwise_stats": {
            "prompts_optimized_today": tw_state.get("turn_count", 0),
            "tokens_saved_today": tw_state.get("total_tokens_saved", 0),
        },
    }


def format_report(report):
    """Format report as readable Markdown for the /tokenwise:report command."""
    if report.get("sessions", 0) == 0:
        return f"# TokenWise Report — {report['period']}\n\n{report.get('message', 'No data.')}"

    t = report["tokens"]
    lines = [
        f"# TokenWise Report — {report['period']}",
        f"*Generated: {report.get('generated_at', 'now')}*",
        "",
        "## Overview",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Sessions | {report['sessions']} |",
        f"| Total turns | {report['turns']} |",
        f"| Total tokens | {t['total']:,} |",
        f"| Input tokens | {t['input']:,} |",
        f"| Output tokens | {t['output']:,} |",
        f"| Cache hit rate | {report['cache_hit_rate']}% |",
        f"| Avg input/turn | {report['avg_input_per_turn']:,} |",
        f"| Est. cost | ${report['cost_estimate_usd']:.2f} |",
        "",
    ]

    # Model breakdown
    lines.append("## Model Usage")
    lines.append("| Model | Turns | Tokens | Est. Cost |")
    lines.append("|-------|-------|--------|-----------|")
    for tier, data in report.get("model_breakdown", {}).items():
        bar = "█" * max(1, data["turns"] // 3)
        lines.append(f"| {tier.title()} | {data['turns']} {bar} | {data['tokens']:,} | ${data['cost_usd']:.2f} |")

    if report.get("opus_downgrade_savings_usd", 0) > 0.01:
        lines.append("")
        lines.append(f"💡 **If Opus turns had used Sonnet: saved ~${report['opus_downgrade_savings_usd']:.2f}**")

    # Session health
    if report.get("long_sessions", 0) > 0:
        lines.append("")
        lines.append(f"⚠ **{report['long_sessions']} session(s) exceeded 15 turns** — consider shorter sessions with /handoff")

    # Top tools
    if report.get("top_tools"):
        lines.append("")
        lines.append("## Top Tool Calls")
        lines.append("| Tool | Calls |")
        lines.append("|------|-------|")
        for tool, count in list(report["top_tools"].items())[:8]:
            lines.append(f"| {tool} | {count} |")

    # TokenWise optimization stats
    tw = report.get("tokenwise_stats", {})
    if tw.get("prompts_optimized_today", 0) > 0:
        lines.append("")
        lines.append("## TokenWise Optimization")
        lines.append(f"- Prompts screened today: {tw['prompts_optimized_today']}")
        lines.append(f"- Tokens saved by rewriting: ~{tw['tokens_saved_today']:,}")

    # Context growth warning
    avg_input = report.get("avg_input_per_turn", 0)
    if avg_input > 50000:
        lines.append("")
        lines.append(f"🔴 **Average input per turn is {avg_input:,} tokens** — heavy context load. Use /compact more aggressively or keep sessions shorter.")
    elif avg_input > 30000:
        lines.append("")
        lines.append(f"🟡 **Average input per turn is {avg_input:,} tokens** — moderate context load. Watch for growth in long sessions.")

    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="TokenWise Real Token Tracker")
    parser.add_argument("--hours", type=int, default=24, help="Hours to look back")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    report = generate_report(args.hours)

    if args.json:
        # Convert defaultdicts for JSON serialization
        print(json.dumps(report, indent=2, default=str))
    else:
        print(format_report(report))
