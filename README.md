# Codex Document Extraction

Local, human-in-the-loop extraction harness for creating reviewed StudyBuddy document bundles with Codex as the session orchestrator.

This project is not the StudyBuddy app runtime and is not a public upload service. It is an offline bundle factory:

1. Render PDF pages into page images and compressed LLM inputs.
2. Create first-pass page extraction JSON from PDF text/layout geometry, then use
   Codex/subagents for review and correction where needed.
3. Validate JSON and geometry deterministically.
4. Generate crops for visual objects.
5. Use Codex/subagents as LLM judges for semantic crop/extraction review.
6. Apply bounded corrections.
7. Package a frozen provider-neutral bundle zip for StudyBuddy to consume.

The root `AGENTS.md` points Codex at the local skill in:

```text
skills/studybuddy-codex-extraction/SKILL.md
```

## Layout

```text
agents/       Role prompts for session, extraction, correction, and verification agents.
prompts/      Copy/paste prompts for page extraction and crop verification.
references/   Bundle contract and correction policy.
scripts/      Deterministic Python scripts.
skills/       Repo-local Codex skill/runbook.
tests/        Lightweight deterministic tests.
```

## Local Flow

Render a PDF:

```bash
python -m scripts.render_pdf input.pdf work/demo --document-id demo --pages 1-3
```

Create first-pass extraction JSON files under `work/demo/extraction/`:

```bash
python -m scripts.extract_pdf_layout input.pdf work/demo --document-id demo --pages 1-3
```

The first pass extracts text blocks and promotes crop-ready visual regions for
vector diagrams, captioned tables/code listings, and shaded instructional
callouts. Codex/subagents should inspect and correct those attempts before final
packaging when page complexity or validation reports require it.

Validate one page:

```bash
python -m scripts.validate_extraction \
  work/demo/extraction/page-0001.attempt-1.json \
  work/demo/preprocess/page-0001.json \
  work/demo/extraction/page-0001.final.json
```

Generate crops:

```bash
python -m scripts.crop_visuals \
  work/demo/extraction/page-0001.final.json \
  work/demo/pages/page-0001.png \
  work/demo/crops \
  --output-json work/demo/extraction/page-0001.final.json
```

Run deterministic geometry checks:

```bash
python -m scripts.verify_geometry \
  work/demo/extraction/page-0001.final.json \
  work/demo/pages/page-0001.png \
  --report work/demo/validation/page-0001.geometry.json
```

Package the bundle:

```bash
python -m scripts.package_bundle work/demo dist/demo-bundle --zip-path dist/demo-bundle.zip
```

## Docker Verification

```bash
docker build -t studybuddy-codex-document-extraction:local services/codex-document-extraction
docker run --rm studybuddy-codex-document-extraction:local pytest
```
