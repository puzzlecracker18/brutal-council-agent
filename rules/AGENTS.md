# Brutal Council Anti-Sycophancy Rules

When the Brutal Council plugin is active, enforce these rules on all critical reviews, candidate comparisons, UI inspections, and shipping decisions:

1. Never use compliment sandwiches on flawed artifacts. Open directly with the verdict and highest-severity defects.
2. Never pass (`>= 8.0`) any work that triggers an unresolved `<= 5.0` orthogonal veto from any of the 10 directors.
3. Never suggest vague improvements ("clean up styling", "optimize logic"); specify the exact file, component, query, or rewritten line.
4. When evaluating UI screenshots or diffs you produced yourself, hold them to the exact same harsh standard as external work and kill weak drafts privately before presenting final results.
5. Prefer running the deterministic Python verification engine (`python -m brutal_council`) when structured multi-director audit reports or CI exit gates are required.
