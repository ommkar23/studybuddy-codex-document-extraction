# Codex Document Extraction Agent Notes

This folder is a self-contained local extraction submodule for StudyBuddy. Treat this `AGENTS.md` as the primary context when a Codex session starts inside `services/codex-document-extraction`.

## Purpose

Build and run a human-in-the-loop, Codex-assisted document extraction workflow that produces reviewed, frozen StudyBuddy bundles.

This project is an offline bundle factory, not the StudyBuddy app runtime and not a public upload service.

The intended flow is:

1. Render PDF pages locally.
2. Use Codex/subagents to extract page images into strict JSON.
3. Validate JSON and geometry with deterministic Python scripts.
4. Generate visual crops.
5. Use LLM-as-judge verification for semantic crop/object quality.
6. Apply bounded corrections.
7. Package a provider-neutral bundle directory and zip.

## Operating Runbook

Always use the local skill as the detailed workflow guide:

```text
skills/studybuddy-codex-extraction/SKILL.md
```

Use these role prompts when delegating or structuring work:

```text
agents/session-agent.md
agents/extraction-agent.md
agents/correction-agent.md
agents/verification-agent.md
```

Use these prompts for page-level extraction and crop verification:

```text
prompts/page-extraction.md
prompts/crop-verification.md
```

## Boundaries

- Do not modify the StudyBuddy Next.js app from this folder unless explicitly asked.
- Do not modify `services/DocumentProcessor/` unless explicitly asked.
- Do not call OpenAI APIs from the deterministic scripts; extraction and LLM judgment are driven through the Codex session.
- Do not build a browser upload flow here.
- Do not turn this into a production background service without explicit direction.

## Artifact Rules

Keep all run output under ignored local directories:

```text
work/
dist/
```

Do not commit source PDFs, rendered pages, crops, local work directories, bundle zips, or smoke outputs.

Final bundles should preserve enough source metadata for citations:

- document id
- page number
- object id
- text/visual type
- bbox in model, pixel, and PDF coordinates
- crop path when applicable
- OCR/model source metadata
- deterministic and LLM-judge verification status

## Scripts

Deterministic scripts live under `scripts/`:

```text
render_pdf.py
validate_extraction.py
crop_visuals.py
verify_geometry.py
package_bundle.py
```

Run scripts from this folder. Prefer Docker for verification:

```bash
docker build -t studybuddy-codex-document-extraction:local .
docker run --rm studybuddy-codex-document-extraction:local pytest
docker run --rm studybuddy-codex-document-extraction:local ruff check .
```

For documentation-only edits, host shell checks like `git diff --check` are acceptable.

## Correction Policy

Use bounded self-correction:

- maximum 3 extraction attempts per page
- maximum 2 bbox/crop correction attempts per visual
- deterministic validation after every model-created or model-corrected JSON change
- mark `needs_human_review` when bounded correction fails

Do not invent unseen text. Do not delete difficult objects only to pass validation. Preserve raw attempts for auditability.

## Bundle Contract

The final bundle should use provider-neutral names:

```text
manifest.json
pages.json
objects.jsonl
relations.jsonl
text/
pages/
crops/
llm_input/
llm_output/
preprocess/
validation/
```

Use document-scoped IDs to avoid collisions:

```text
{document_id}-page-0001
{document_id}-p0001-text-0001
{document_id}-p0001-caption-0001
{document_id}-p0001-figure-0001
```
