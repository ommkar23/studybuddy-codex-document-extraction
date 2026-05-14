# Crop Verification Prompt

Judge whether this crop correctly captures the intended visual object from the full page.

Return only JSON:

```json
{
  "verdict": "pass|fail",
  "reason": "short concrete reason",
  "corrected_bbox": null,
  "confidence": 0.0,
  "needs_human_review": false
}
```

Fail if the crop cuts off meaningful content, includes the wrong object, misses labels/caption, or is too broad to cite cleanly.
