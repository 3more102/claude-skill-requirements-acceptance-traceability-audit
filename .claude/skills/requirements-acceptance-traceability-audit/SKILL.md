---
name: requirements-acceptance-traceability-audit
description: Audit an explicit local requirements-to-acceptance-criteria-to-evidence mapping for missing coverage, unassessed mappings, duplicate IDs and ambiguous references. Use to review declared traceability, not to verify evidence truth or approve a system.
---
# Requirements acceptance traceability audit

1. Confirm the intended scope, normalized requirement and criterion IDs, required flags, evidence availability and explicit link-review states. Read [manifest schema](references/manifest.md). Require a caller-declared inventory; do not infer acceptance tests or evidence judgments from prose.
2. Run `python3 <this-skill-directory>/scripts/audit.py <caller-selected-manifest.json>`. The read-only helper validates exact references and counts accepted mappings to available evidence. It does not open evidence files, follow links, execute tests or judge the content.
3. Exit 0 means complete declared required traceability with no findings; 1 means coverage/integrity findings; 2 means invalid/unreadable input; 3 means unassessed required criteria or no required criteria and no other findings. Distinguish missing mappings from pending review. A criterion is traceable if at least one unique accepted link references available evidence; this is a declared mapping status, not criterion acceptance or test success.
4. Explain unresolved requirements and evidence using 1-based record positions. Do not mark a system passed, claim validated acceptance, grant approval, or modify the manifest based on mapping results. No evidence truth, authenticity, relevance, completeness or required-status correctness is inferred.

Keep evidence and requirement details local; do not upload or read unrelated files.
