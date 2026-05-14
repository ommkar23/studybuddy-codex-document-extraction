# Page Extraction Prompt

Extract this StudyBuddy page image into strict JSON. Use the schema from `agents/extraction-agent.md`.

Requirements:

- Return only JSON.
- Use normalized bboxes from 0 to 1000.
- Extract visible text verbatim.
- Capture figures, tables, charts, diagrams, radiographs, photos, labels, legends, captions, and arrows.
- Include uncertainty in `warnings`.
- Set `document_id` and `page` exactly as provided by the session agent.
