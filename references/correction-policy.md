# Correction Policy

Use bounded self-correction:

- 3 extraction attempts per page.
- 2 crop/bbox correction attempts per visual.
- Deterministic validation after every correction.
- Human review when validation or LLM judge still fails.

Do not treat LLM-as-judge as absolute truth. Use it to focus correction, then pass artifacts through deterministic scripts again.
