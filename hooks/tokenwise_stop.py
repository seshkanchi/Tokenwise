#!/usr/bin/env python3
"""
TokenWise — Stop Hook (Post-Response Token Capture)

Fires after every Claude response. Reads the session transcript
to capture actual token usage for the current turn and updates
the TokenWise state file with real measured data.

Lightweight — reads only the last few lines of the transcript.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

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
        "measured_input_tokens": 0,
        "measured_output_tokens": 0,
        "measured_cache_read": 0,
        "measured_turns": 0,
        "prior_topics": [],
    }


def main():
    try:
        hook_input = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    transcript_path = hook_input.get("transcript_path", "")
    if not transcript_path:
        sys.exit(0)

    transcript = Path(transcript_path)
    if not transcript.exists():
        sys.exit(0)

    # Read last 50 lines to find the most recent assistant message with usage
    try:
        with open(transcript, 'r', errors='replace') as f:
            # Seek to end, read backwards for efficiency on large files
            lines = f.readlines()
            recent_lines = lines[-50:] if len(lines) > 50 else lines
    except OSError:
        sys.exit(0)

    # Find the last assistant message with usage data
    last_usage = None
    last_model = None
    for line in reversed(recent_lines):
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
            if entry.get("type") == "assistant":
                msg = entry.get("message", {})
                usage = msg.get("usage", {})
                if usage.get("input_tokens", 0) > 0:
                    last_usage = usage
                    last_model = msg.get("model", "")
                    break
        except json.JSONDecodeError:
            continue

    if not last_usage:
        sys.exit(0)

    # Update state with measured data
    state = load_state()
    state["measured_input_tokens"] = state.get("measured_input_tokens", 0) + last_usage.get("input_tokens", 0)
    state["measured_output_tokens"] = state.get("measured_output_tokens", 0) + last_usage.get("output_tokens", 0)
    state["measured_cache_read"] = state.get("measured_cache_read", 0) + last_usage.get("cache_read_input_tokens", 0)
    state["measured_turns"] = state.get("measured_turns", 0) + 1
    state["last_model"] = last_model

    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))

    sys.exit(0)


if __name__ == "__main__":
    main()
