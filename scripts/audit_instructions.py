#!/usr/bin/env python3
"""
TokenWise — CLAUDE.md & SKILL.md Auditor

Scans a project for CLAUDE.md files and skill definitions,
reports token counts, and flags optimization opportunities.
Every token in these files is a fixed per-turn cost.

Zero external dependencies.
"""

import json
import os
import re
import sys
from pathlib import Path


def est_tokens(text):
    """~4 chars per token for English."""
    return max(1, len(text) // 4)


def find_instruction_files(project_dir):
    """Find all CLAUDE.md and SKILL.md files in a project."""
    project = Path(project_dir)
    seen_paths = set()
    files = []

    def add_file(file_type, filepath):
        resolved = filepath.resolve()
        if resolved not in seen_paths:
            seen_paths.add(resolved)
            files.append((file_type, filepath))

    # CLAUDE.md files
    for pattern in ["CLAUDE.md", "**/CLAUDE.md"]:
        for f in project.glob(pattern):
            add_file("CLAUDE.md", f)

    # SKILL.md files
    for f in project.glob(".claude/skills/**/SKILL.md"):
        add_file("SKILL.md", f)
    for f in project.glob(".claude/commands/*.md"):
        add_file("Command", f)

    # Global files
    home_claude = Path.home() / ".claude"
    if (home_claude / "CLAUDE.md").exists():
        add_file("Global CLAUDE.md", home_claude / "CLAUDE.md")
    for f in (home_claude / "commands").glob("*.md") if (home_claude / "commands").exists() else []:
        add_file("Global Command", f)

    return files


def audit_file(filepath):
    """Audit a single instruction file."""
    try:
        content = filepath.read_text(errors='replace')
    except OSError:
        return None

    lines = content.split('\n')
    tokens = est_tokens(content)
    findings = []

    # Size checks
    if tokens > 2000:
        findings.append({
            "severity": "HIGH",
            "msg": f"File is {tokens:,} tokens — loaded every turn. Target <500 for CLAUDE.md, <1,500 for SKILL.md.",
            "savings": tokens - 500,
        })
    elif tokens > 500:
        findings.append({
            "severity": "MEDIUM",
            "msg": f"File is {tokens:,} tokens. Review for sections that could be extracted or removed.",
            "savings": max(0, tokens - 500),
        })

    # Verbose patterns
    verbose_count = 0
    verbose_patterns = [
        r"(?i)\bit'?s important to note that\b",
        r"(?i)\bplease note that\b",
        r"(?i)\bin order to\b",
        r"(?i)\bmake sure (that )?(you |to )\b",
        r"(?i)\byou should always\b",
        r"(?i)\bthe following (is|are)\b",
        r"(?i)\bas mentioned (above|earlier|previously)\b",
    ]
    for pat in verbose_patterns:
        verbose_count += len(re.findall(pat, content))

    if verbose_count > 3:
        findings.append({
            "severity": "MEDIUM",
            "msg": f"Found {verbose_count} verbose phrases. Use imperative form instead.",
            "savings": verbose_count * 8,
        })

    # Long bullet lists
    bullet_run = 0
    max_bullet_run = 0
    for line in lines:
        if re.match(r'^\s*[-*•]\s', line):
            bullet_run += 1
            max_bullet_run = max(max_bullet_run, bullet_run)
        else:
            bullet_run = 0

    if max_bullet_run > 10:
        findings.append({
            "severity": "MEDIUM",
            "msg": f"Bullet list with {max_bullet_run} items. Convert to compact table.",
            "savings": max_bullet_run * 10,
        })

    # Code blocks
    code_blocks = re.findall(r'```[\s\S]*?```', content)
    code_tokens = sum(est_tokens(cb) for cb in code_blocks)
    if code_tokens > 500:
        findings.append({
            "severity": "MEDIUM",
            "msg": f"Code blocks total {code_tokens:,} tokens. Move examples to reference files.",
            "savings": code_tokens,
        })

    # Duplicate-ish content (naive: repeated 4+ word phrases)
    words = content.lower().split()
    if len(words) > 100:
        phrases = [' '.join(words[i:i+4]) for i in range(len(words) - 3)]
        phrase_counts = {}
        for p in phrases:
            phrase_counts[p] = phrase_counts.get(p, 0) + 1
        repeated = [p for p, c in phrase_counts.items() if c >= 3]
        if len(repeated) > 5:
            findings.append({
                "severity": "LOW",
                "msg": f"Found {len(repeated)} repeated phrases. Content may have redundancy.",
                "savings": len(repeated) * 4,
            })

    # Section analysis
    sections = []
    current_name = "(top)"
    current_lines = []
    for line in lines:
        if line.startswith('#'):
            if current_lines:
                sec_text = '\n'.join(current_lines)
                sections.append({
                    "name": current_name,
                    "tokens": est_tokens(sec_text),
                    "lines": len(current_lines),
                })
            current_name = line.strip('# ').strip()
            current_lines = []
        current_lines.append(line)
    if current_lines:
        sections.append({
            "name": current_name,
            "tokens": est_tokens('\n'.join(current_lines)),
            "lines": len(current_lines),
        })

    sections.sort(key=lambda s: s["tokens"], reverse=True)

    total_savings = sum(f["savings"] for f in findings)

    return {
        "path": str(filepath),
        "tokens": tokens,
        "lines": len(lines),
        "findings": findings,
        "sections": sections[:10],
        "potential_savings": total_savings,
    }


def audit_project(project_dir="."):
    """Audit all instruction files in a project."""
    files = find_instruction_files(project_dir)
    results = []
    total_tokens = 0
    total_savings = 0

    for file_type, filepath in files:
        result = audit_file(filepath)
        if result:
            result["type"] = file_type
            results.append(result)
            total_tokens += result["tokens"]
            total_savings += result["potential_savings"]

    return {
        "project": str(Path(project_dir).resolve()),
        "files_audited": len(results),
        "total_fixed_tokens": total_tokens,
        "total_potential_savings": total_savings,
        "per_turn_cost_note": f"These {total_tokens:,} tokens are loaded on EVERY turn. Over a 20-turn session, that's {total_tokens * 20:,} tokens just in fixed overhead.",
        "files": results,
    }


def format_audit(audit):
    """Format audit as readable Markdown."""
    header = [
        "# TokenWise Audit — CLAUDE.md & SKILL.md Files",
        "",
        f"**Project:** `{audit['project']}`",
    ]

    # Empty-state: no instruction files means no per-turn overhead to audit.
    if audit["files_audited"] == 0:
        return "\n".join(header + [
            "",
            "✅ **No instruction files found** — nothing is loaded on every turn from this project.",
            "",
            "Looked for `CLAUDE.md`, `.claude/skills/**/SKILL.md`, `.claude/commands/*.md`,"
            " and the global `~/.claude` equivalents.",
            "",
            "If you meant to audit a different project, pass its path:"
            " `audit_instructions.py /path/to/project`.",
        ])

    lines = header + [
        f"**Files audited:** {audit['files_audited']}",
        f"**Total fixed tokens (loaded every turn):** {audit['total_fixed_tokens']:,}",
        f"**Potential savings:** {audit['total_potential_savings']:,} tokens/turn",
        "",
        f"> {audit['per_turn_cost_note']}",
        "",
    ]

    for result in audit["files"]:
        severity_icon = "🔴" if any(f["severity"] == "HIGH" for f in result["findings"]) else "🟡" if result["findings"] else "✅"
        lines.append(f"## {severity_icon} {result['type']}: `{result['path']}`")
        lines.append(f"**{result['tokens']:,} tokens** / {result['lines']} lines")
        lines.append("")

        if result["findings"]:
            for f in result["findings"]:
                icon = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}[f["severity"]]
                lines.append(f"- {icon} {f['msg']} (save ~{f['savings']} tokens)")
        else:
            lines.append("- ✅ No issues found")

        lines.append("")

        # Top sections
        if result["sections"]:
            lines.append("**Largest sections:**")
            lines.append("| Section | Tokens |")
            lines.append("|---------|--------|")
            for s in result["sections"][:5]:
                lines.append(f"| {s['name'][:50]} | {s['tokens']:,} |")
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="TokenWise CLAUDE.md / SKILL.md Auditor")
    parser.add_argument("project_dir", nargs="?", default=".", help="Project directory to audit")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    audit = audit_project(args.project_dir)

    if args.json:
        print(json.dumps(audit, indent=2))
    else:
        print(format_audit(audit))
