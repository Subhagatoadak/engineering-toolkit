# Engineering Toolkit (engkit)

Local-first, agent-neutral software engineering assurance for Claude Code, Codex and CI. No new IDE, web application, cloud server or API key. The agent writes code; independent checks determine whether its claims are supported.

## Quick start (macOS/Linux, Python 3.11+)
```sh
git clone https://github.com/Subhagatoadak/engineering-toolkit.git
cd engineering-toolkit
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[mcp,analysis]'
cd /path/to/your/project
engkit init
engkit install --agent both
engkit analyze
engkit plan import PLAN.md
# Review and edit .engineering/plan.json: concrete acceptance commands and source paths.
engkit plan approve
engkit verify --execute
engkit gate --execute
```
Use the absolute engkit executable printed by the installer if your agent does not inherit the virtual environment PATH. Restart the agents, approve project hooks and review MCP registration. For Claude run `claude mcp add --transport stdio engkit -- /absolute/path/to/engkit mcp --root /absolute/project/path`. For Codex run `codex mcp add engkit -- /absolute/path/to/engkit mcp --root /absolute/project/path` (use a distinct server name for each project). MCP is optional; CLI checks work without it. MCP is read-only and does not execute repository commands.

## Commands
- `engkit analyze`: Python AST syntax, decision complexity, approximate cognitive complexity, nesting, heuristic Big-O, placeholder findings, imports and cycles.
- `engkit baseline`: save existing static finding IDs for review (does not waive findings automatically).
- `engkit plan import PLAN.md`: draft requirements from Markdown list items; deliberately leaves acceptance criteria incomplete.
- `engkit plan approve`: validate contract and record its hash after human review.
- `engkit verify --execute`: run reviewed acceptance commands; evidence tied to worktree digest; without execution, never claims tests passed.
- `engkit gate --execute`: strict exit code, static analysis + current contract evidence + configured quality commands.
- `engkit history`: verification history and convergence; `engkit report`: latest evidence with freshness indicator.
- `engkit install --agent both`: project skills, instructions and opt-in Stop hook; preserves existing config or refuses conflicts.
- `engkit hook --event stop`: bounded feedback (one automatic continuation per stop cycle), not a security boundary.
- `engkit mcp --root PATH`: optional stdio server.

Additional engineering commands: `engkit architecture` (configured import restrictions), `engkit impact src/module.py` (reverse dependency reachability), `engkit temporal` (Git co-change history), `engkit remediate` (fresh evidence-based correction tasks). Define architecture rules in policy: `{"architecture_rules":[{"id":"domain-no-db","from":"src/domain/*","deny":"src/db/*"}]}`. Rules match best-effort resolved Python import paths, not runtime calls.

## Reliable local installation and large repositories

On macOS, keep the runtime outside iCloud Documents and separate from application environments. For example, from the toolkit checkout run:
```sh
python3.12 -m venv "$HOME/.local/share/engkit/venv"
"$HOME/.local/share/engkit/venv/bin/python" -m pip install '.[mcp,analysis]'
"$HOME/.local/share/engkit/venv/bin/python" -I -m engkit.cli --help
```
Use a regular install, not editable. Substitute a supported installed Python interpreter if needed. In each project rerun the installer with this interpreter to replace the old toolkit Stop hook (unrelated hooks are retained). Register MCP with the same absolute interpreter and arguments `-I -m engkit.cli mcp --root /absolute/project`. Re-register an existing MCP entry only if it points to an outdated runtime. Review hook settings and reload the agent. Python 3.15 is not tested.

```sh
engkit analyze --summary
engkit analyze --output
```
No artificial source-line cap; all eligible Python files are attempted. The output flag writes full JSON to .engkit/analysis.json and returns totals. Parser, memory and filesystem limits still apply; failed files are reported. MCP analyze_complexity now returns summary and scan_id; get_analysis_page retrieves functions, findings, imports, dependency_edges, cycles, time_complexity or space_complexity with offset and page_size (1–100 records per response). Follow next_offset until null; refresh after edits. Convenience tools also return pages. Pagination does not limit the scan; it avoids overflowing the model context. Other tools may still produce large outputs.

## Scope and limitations
Version 0.1: Python-first static analyzer; TypeScript and other languages use external checks configured as argv arrays. Big-O and cognitive values are estimates, not proofs or Sonar-compatible scores. Placeholder detection is heuristic. External analyzers, mutation testing, benchmarks, security and NFR checks run only when explicitly configured and installed. Requirement verification proves only the reviewed acceptance checks, not arbitrary natural-language correctness. A human must review tests, coverage and plan changes. No real agent session has been integration-tested yet. No automatic commits, rollback, network access or unattended code execution. Running --execute executes trusted project code with your permissions. Use isolated disposable CI workers for untrusted PRs. See docs/SECURITY.md and docs/WORKFLOW.md.

The toolkit never treats an agent completion message as verification. Protect the plan, tests, policy and CI workflow from unauthorized changes; require the independent CI check in branch protection.
