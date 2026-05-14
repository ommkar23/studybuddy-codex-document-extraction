---
name: studybuddy-codex-extraction
description: "Use when Codex is running local, human-in-the-loop document extraction for StudyBuddy in services/codex-document-extraction: render PDFs, ask multimodal subagents to extract page JSON, validate/crop/package artifacts, run deterministic and LLM-as-judge checks, apply bounded corrections, and produce frozen bundle zips for StudyBuddy."
---

# StudyBuddy Codex Extraction

Use this skill as the operating runbook for offline bundle creation. Keep the human in the loop, but let deterministic checks and LLM-as-judge reports drive self-correction.

## Workflow

1. Create a work directory under `work/{document_id}`.
2. Run `scripts/render_pdf.py` to create `pages/`, `llm_input/`, and `preprocess/`.
3. Run `scripts/extract_pdf_layout.py` to create first-pass `extraction/page-XXXX.attempt-1.json` files from PDF text and layout geometry.
4. For complex pages, use `agents/extraction-agent.md` or `prompts/page-extraction.md` with the page image to review or correct the first-pass JSON.
5. Run `scripts/validate_extraction.py`.
6. If validation fails, use `agents/correction-agent.md` with the validator errors and previous JSON. Retry at most 2 times before marking human review.
7. Run `scripts/crop_visuals.py`.
8. Run `scripts/verify_geometry.py`.
9. Use `agents/verification-agent.md` to judge crops that deterministic checks cannot fully verify. Save the judge result to `validation/page-XXXX.judge.json`.
10. Correct only failed fields or bboxes, then re-run validation and crop generation.
11. Run `scripts/package_bundle.py` to produce the final bundle directory and zip.

## Guardrails

- Do not invent text. Extract visible text verbatim or mark `warnings`.
- Do not silently pass bad pages. Use `needs_human_review` when bounded correction fails.
- Keep page/object IDs stable and document-scoped.
- Run deterministic scripts after every model-created or model-corrected JSON change.
- Keep raw attempts. Do not overwrite `attempt-N.json`; only overwrite `final.json` after validation.
- Do not call external APIs from scripts for extraction. Codex/subagents provide the multimodal judgment in-session.

## Resources

- Read `references/bundle-contract.md` when changing output schema or packaging.
- Read `references/correction-policy.md` when deciding retry limits and human-review states.
- Use role prompts in `agents/` for Codex subagents.
- Use copy/paste prompts in `prompts/` for extraction and verification.
