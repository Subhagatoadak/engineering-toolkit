# Engineering workflow
1. Establish baseline and review architectural boundaries and language standards.
2. Import a Markdown plan as a draft. Split into atomic requirements, include negative cases, NFR and integration checks, identify concrete source files and acceptance commands.
3. Human reviews and approves the contract. Do not allow agent to self-approve in CI.
4. Implement one requirement at a time using Claude or Codex; run targeted tests and static analysis.
5. Run engkit verify --execute in trusted environment. Evidence records command status and source digest. Gate fails if source changes while checks run.
6. Inspect findings, prioritize fixes, compare engkit history. Stop on repeated failure or lack of progress. Do not lower thresholds or rewrite tests to pass.
7. Run strict gate in independent CI and require the result before merge.
8. Any change invalidates previous evidence; re-run checks.

## Advanced integrations
Add reviewed commands to .engineering/policy.json checks array: {"id":"ruff","argv":["ruff","check","."]}. Other examples: mypy src, coverage run --branch -m pytest, coverage report --fail-under=85, bandit -r src, npm run lint, npm run typecheck, npm test, npm run test:mutation, import-linter/lint-imports, osv-scanner scan source -r ., pyperf check benchmark.json. Configure exit criteria in the actual tools; installing them does not activate checks. Use separate checks for branch coverage, mutation score, resource limits, performance regressions and architecture boundaries. Confirm commands against your versions. Time/space complexity estimates must be reviewed and benchmarked with representative input scales; dynamic calls and recursion are unknown. Temporal coupling, change impact and code ownership can be investigated with git log and reviewed dependency graphs; no automatic proof in v0.1.
