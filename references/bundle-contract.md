# Bundle Contract

The final bundle mirrors the DocumentProcessor provider-neutral contract while adding verification artifacts.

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

The bundle should be suitable for sandbox exploration by a StudyBuddy answering agent. Final answers should be able to cite document id, page, object id, bbox, crop path, OCR/model version, and verification status.
