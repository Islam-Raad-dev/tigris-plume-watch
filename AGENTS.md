# AGENTS.md: Tigris Plume Watch

Software-only monitoring of pollution plumes at the Diyala-Tigris confluence for water and environment specialists (v1 website ships without alerts and displays the unchanged farmer-directed Arabic advisory text under `"الإرشاد الموجه للمربي"`; a dedicated farmer app comes later per `ADR-015`/`ADR-016`). Current phase: **frontend** (Gate G3 approved per `ADR-021`; monorepo layout per `ADR-023`: `backend/`, future `web/`, `docs/`, `design/`).

Owner: Islam, solo student developer. Talk to him in simple Iraqi/standard Arabic. Code, commits and docs in English (exception: one plain Arabic presentation sentence per decision in `docs/journal.md`).

## 1. Start of every session
1. Read `progress.md`, section "Resume here".
2. Run `git status` and `git log --oneline -5`. If they disagree with `progress.md`, trust the repo, fix the file, say so.
3. Read only the current task in `docs/FRONTEND_TASKS.md` (or `docs/tasks.md` for backend) and the PRD sections it names (`docs/FRONTEND_PRD.md` / `docs/PRD.md`).
4. State in 2-3 lines: current task, next step, anything needed from the owner. Then work.

If `progress.md` does not exist, create it from section 8 and start at T0.1.

## 2. Checkpoints (sessions can die at any moment)
- **Before** a task: set it `IN PROGRESS` in `progress.md` with the first step.
- **After each meaningful step** (a passing test, a finished file, a long download): update "Resume here". Do not wait for the task to finish.
- **After** a task: run checks, fill the `progress.md` log entry, update `docs/journal.md`, commit (section 9), push `develop`.
- Never leave uncommitted work when waiting for the owner; use a `wip:` commit on `develop` (not while a PR is open).
- Long jobs must be resumable: skip finished items, save results in batches.

## 3. Definition of done
Acceptance in `docs/FRONTEND_TASKS.md` / `docs/tasks.md` met, tests added and passing, lint clean, no secrets or large data committed, `progress.md` and `docs/journal.md` updated, commit made. Show the command and its real output. If something fails or was not run, say exactly that.

## 4. Hard rules
- Never invent data, results, sources or links. Never report a target as a result.
- Never create labels; only the owner labels.
- No future data in any feature, baseline or replay. No tuning on the test split.
- Never weaken a test, threshold or acceptance line to make it pass. Ask.
- Never claim fish-death prediction, toxicity, oxygen levels, or replacement of lab tests.
- Copy no code from unlicensed or non-commercial repositories. Record every dependency licence.
- Ask before: adding paid or account-based services, deleting data, force-push, publishing anything, sending messages to real users, changing PRD scope.

## 5. Saving tokens
- Search first (`rg`), then read only the needed lines. Do not reread unchanged files.
- Never print whole CSVs, rasters, notebooks or logs; print counts and `head`. Write long output to a file.
- Do not paste file contents back to the owner; say what changed.
- Use scripts for bulk work instead of reading items one by one.
- One task at a time. Start a new conversation after each milestone; `progress.md` carries the context.

## 6. Skills, MCP servers, subagents
- At the start of a milestone, list the skills and MCP servers actually available. Use one only if it helps the current task. Do not assume a name exists.
- Useful if connected: a library documentation server (for rasterio, FastAPI, scikit-learn APIs), a GitHub server (else `git` and `gh`), a browser or web search (only for docs and free-tier limits).
- Missing and clearly worth it: tell the owner why; do not install on your own. Workspace MCP config belongs in `.agents/mcp_config.json`, without secrets in git.
- A repeated procedure (run evaluation, daily run) may become a short skill in `.agents/skills/<name>/SKILL.md`.
- Subagents only for independent research or review. Before G1 and G3, have a fresh reviewer look for leakage and unsupported claims.

## 7. Engineering conventions
- Python 3.11+, `backend/src/` layout, type hints, small pure functions, `logging` not `print`.
- All constants (BBOX, thresholds) in one config module, with their origin in a comment.
- Network code: timeouts, retries, cache. Tests never hit the network; use small fixtures.
- Times stored in UTC; shown in Asia/Baghdad.
- Non-obvious choices go in `docs/decisions.md`: date, decision, reason, rejected option.
- Task journal in `docs/journal.md`: used by the owner to prepare the project presentation. Update with every task (append chronologically; never delete or rewrite old entries), recording (1) what was done, (2) problems/errors and how they were solved, (3) anomalies or unusual findings, and (4) every decision with all of the following fields: **date**, **what was decided and by whom**, **why**, **alternatives**, **key numbers**, **problems**, **mistakes**, **anomalies and limitations**, plus **one plain Arabic sentence** the owner can say to a non-specialist. Record only verified facts from repo records or actual execution; never invent reasons or entries (write `not recorded` / `None recorded.` if missing).
- Commands (keep current): `pip install -e "./backend[dev]"`, `ruff check --config backend/pyproject.toml backend`, `pytest -c backend/pyproject.toml backend/tests` (or from `backend/`: `pip install -e ".[dev]"`, `ruff check .`, `pytest -q`).

## 8. `progress.md` template
```markdown
# Progress
## Resume here
- Task: T_._  | Status: IN PROGRESS / BLOCKED / READY
- Last done step:
- Next exact step (with command):
- Uncommitted or running:
- Waiting on owner:

## Board
| Task | Status | Date | Commit | PR |

## Log (newest first, max 6 lines per task)
### T_._ title (date)
- Done:
- Files:
- Verified by: command -> result
- Problems / open:

## Gates
| Gate | Decision | Date |
```
When the log passes about 200 lines, move old entries to `docs/progress-archive.md`.

## 9. Git workflow (mandatory)
Branches: `develop` = all your work. `main` = reviewed, always green, default branch. `release` = what is deployed. Never commit or push directly to `main` or `release`.

- **One commit per task** at least, Conventional Commits with the task ID: `feat(ingest): add idempotent scene download (T1.2)`. Types: feat, fix, test, docs, chore, ci, refactor.
- **One PR per group** in the `PR` column of `docs/tasks.md` or per phase in `docs/FRONTEND_TASKS.md`: `develop` -> `main`.
- Before opening: checks pass, `git status` clean, diff reviewed for secrets, data and private files. Stage files by name; never `git add .`.
- Open with `gh pr create --base main --head develop`. Body: what and why, tasks, how verified (commands and results), limitations, what the owner should check.
- Then **stop**. Write `WAITING FOR MERGE: PR #n` in `progress.md` before opening the PR, so it is included. Do not push to `develop` while the PR is open, except fixes the owner asks for.
- **Only the owner merges.** Never merge, approve, close, force-push or delete a branch.
- After the merge: `git switch develop && git fetch origin && git merge --ff-only origin/main`. If that fails, merge `origin/main` normally and report conflicts. Never rebase `develop`.
- `release`: only at deploy points (T3.3, G3, final): open a PR `main` -> `release`; the owner merges.
- Scheduled GitHub workflows run from the default branch (`main`), so test them by manual dispatch.
