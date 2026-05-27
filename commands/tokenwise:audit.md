---
name: tokenwise:audit
description: >
  Audit all CLAUDE.md and SKILL.md files in the project for token bloat.
  These files are loaded on EVERY turn — bloated instruction files silently
  multiply your token spend across an entire session. Use when you want to
  reduce fixed per-turn overhead.
allowed-tools: Bash(python3:*)
---

Run the TokenWise instruction file auditor on the current project.

Execute this command:
```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/audit_instructions.py .
```

$ARGUMENTS

Present the audit results as-is — they're already formatted. After showing results,
if there are HIGH severity findings, offer to help fix them:
- For bloated CLAUDE.md: offer to rewrite it in compressed form
- For large SKILL.md files: suggest extracting sections to references/ directory
- For verbose language: offer to convert to imperative/direct form

Key context: every token in these files is loaded on EVERY turn. A 2,000-token
CLAUDE.md in a 20-turn session costs 40,000 tokens in fixed overhead alone.
Compressing it to 400 tokens saves 32,000 tokens per session.
