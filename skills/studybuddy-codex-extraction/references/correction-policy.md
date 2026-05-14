# Correction Policy

Use bounded correction.

- Maximum extraction attempts per page: 3.
- Maximum bbox correction attempts per visual: 2.
- Never broaden retries across unrelated pages because one page failed.
- Preserve all attempts for auditability.
- Mark `needs_human_review: true` when the model cannot produce valid JSON, crop geometry remains bad, or semantic verification repeatedly fails.

Correction agents may modify:

- malformed JSON structure
- missing required fields
- bbox coordinates
- object kind labels
- caption links
- reading order
- warnings and review flags

Correction agents must not:

- invent unseen text
- remove failed objects just to pass validation
- change document/page identity
- erase validation or judge failures without a passing re-check
