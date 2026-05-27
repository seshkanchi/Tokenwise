---
name: tokenwise:report
description: >
  Generate a TokenWise usage report showing real token consumption from
  session transcripts, model breakdown with cost estimates, optimization
  stats, and actionable savings recommendations. Use when you want to
  see where your tokens are going or how much TokenWise has saved you.
allowed-tools: Bash(python3:*)
---

Run the TokenWise token tracker to generate a usage report from real session data.

Execute this command:
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/token_tracker.py --hours 24
```

If the user specified a different time window (e.g., "last 48 hours", "this week"),
adjust the `--hours` parameter accordingly. "This week" = 168 hours.

$ARGUMENTS

Present the report as-is — it's already formatted. After showing the report,
offer 1-2 specific, actionable suggestions based on the data. For example:
- If Opus usage is high: "You used Opus for X turns — switching mechanical tasks to Haiku could save ~$Y"
- If long sessions detected: "2 sessions exceeded 15 turns. Use /handoff to keep sessions lean."
- If avg input/turn is high: "Context is heavy at Xk tokens/turn. Consider /compact or shorter sessions."
