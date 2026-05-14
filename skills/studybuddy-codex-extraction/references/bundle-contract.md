# Bundle Contract

The final bundle is a provider-neutral directory that a StudyBuddy answering agent can inspect with Python.

Required files:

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

IDs must include document identity to avoid multi-document collisions:

```text
{document_id}-page-0001
{document_id}-p0001-text-0001
{document_id}-p0001-caption-0001
{document_id}-p0001-figure-0001
```

Final objects must include source and verification metadata:

```json
{
  "id": "demo-p0001-figure-0001",
  "type": "figure",
  "document_id": "demo",
  "page": 1,
  "bbox": {
    "model": [100, 100, 800, 600],
    "pixel": [120, 160, 960, 960],
    "pdf": [40.0, 53.0, 320.0, 320.0]
  },
  "crop_path": "crops/page-0001-figure-0001.png",
  "verification": {
    "schema": "passed",
    "geometry": "passed",
    "llm_judge": "passed",
    "needs_human_review": false
  }
}
```
