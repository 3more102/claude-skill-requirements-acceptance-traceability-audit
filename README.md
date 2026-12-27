# Requirements Acceptance Traceability Audit — Claude Code skill

Offline deterministic helper to review normalized requirements, acceptance criteria and declared evidence mappings. A requirement being mapped to evidence is not the same as passing acceptance.

Copy `.claude/skills/requirements-acceptance-traceability-audit` into a project's `.claude/skills/` or personal `~/.claude/skills/`, with scripts/references. Invoke `/requirements-acceptance-traceability-audit examples/clean.json`. See [official Claude Code skills documentation](https://code.claude.com/docs/en/skills).

Run independently with Python 3.9+ from repository root:

```sh
python3 .claude/skills/requirements-acceptance-traceability-audit/scripts/audit.py examples/clean.json
python3 .claude/skills/requirements-acceptance-traceability-audit/scripts/audit.py examples/conflicts.json
python3 -m unittest discover -s tests -v
```

0 = complete declared required traceability, 1 = findings, 2 = malformed or unreadable data, 3 = pending/no required coverage review. See [manifest schema](.claude/skills/requirements-acceptance-traceability-audit/references/manifest.md). Output uses record positions and per-criterion mapping counts, not evidence content. No evidence-file reads, external requests, acceptance decision, factual verification or system pass claim. Native CLI tests use synthetic data; live Claude Code invocation not tested.
