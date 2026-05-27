---
name: handoff
description: >
  Generate a compressed session handoff note for the current session.
  Captures state, decisions, next steps, and open questions so the next
  session can skip re-establishing context. Saves ~2K-5K tokens on restart.
  Use at end of a session or when approaching turn 15.
---

Generate a **Session Handoff Note** for the current session. This note will be
loaded at the start of the next session to avoid re-explaining context.

$ARGUMENTS

**Use this exact template:**

```markdown
## Session Handoff — [today's date] — [brief topic summary]

### Current State
- Branch: [current git branch if applicable]
- Files modified: [list key files touched this session]
- Last milestone: [last thing that worked / was completed]
- Build/test status: [passing/failing/unknown]

### Decisions Made
- [key decision 1 and brief rationale]
- [key decision 2 and brief rationale]

### Next Steps (priority order)
1. [most important next task]
2. [second priority]
3. [third priority]

### Open Questions
- [unresolved question 1]
- [unresolved question 2]

### Key Context (for next session)
- [any critical context the next session needs to know]
- [schema names, API endpoints, config values, etc.]
```

**Rules:**
- Be concise. Every word costs tokens in the next session.
- Include only information that would be expensive to re-derive.
- Use exact file paths, function names, and variable names — not descriptions.
- Skip obvious context that any developer would infer from the codebase.
- Target: <300 words total.
