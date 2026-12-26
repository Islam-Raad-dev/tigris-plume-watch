# Tasks: backend, data, AI

Day 1 = 2026-12-27. Status lives in `progress.md`, not here. Do tasks in order unless dependencies allow otherwise. `OWNER` = needs the human. References like P6 point to `PRD.md` sections. The `PR` column groups tasks into one pull request (AGENTS.md section 9).

## M0 Setup (day 1)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T0.1 | Read existing workspace (`feasibility/`, CSV, reports); list what is reusable | - | Short inventory in `progress.md` | PR1 |
| T0.2 | Repo layout (P9), extend `.gitignore`, `pyproject.toml` with pinned versions, ruff, pytest, `.env.example`, README commands | T0.1 | `ruff check` and `pytest` pass | PR1 |
| T0.3 | CI for lint and tests on pushes to `develop` and PRs to `main` (repo and branches already exist) | T0.2 | Green run | PR1 |
| T0.4 | Create `progress.md` and `docs/decisions.md` | T0.2 | Follow AGENTS.md template | PR1 |

## M1 Data (days 1-2)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T1.1 | Database schema and first migration (P8) | T0.2 | Migrates from empty | PR2 |
| T1.2 | Sentinel-2 catalog search and windowed download, idempotent, cached (D1) | T1.1 | F1 | PR2 |
| T1.3 | Rain history and recent rain (D2, D3) | T1.1 | Gaps reported | PR2 |
| T1.4 | **Reproduce baseline** by porting the feasibility script into tested modules | T1.2 | 890 valid and 80 alerts, or every difference explained | PR3 |
| T1.5 | Label pack: image chips plus a `labels.csv` template, sample per P5, shuffled, without model scores | T1.4 | `OWNER` can label offline | PR3 |
| T1.6 | Import labels (currently provisional AI consensus `labels_ai.csv` per ADR-005, recorded as AI source; not owner manual labels yet) and report class counts, relabel agreement, and `wide` date spread | T1.5 | Count and date spread of `wide` events known | PR4 |

## M2 Detection (days 3-7)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T2.1 | Evaluation harness (P10) with B0 and B1, before any model | T1.4, T1.3 | One command writes `reports/eval.md` | PR4 |
| T2.2 | Water polygon and SCL screening | T1.4 | Effect on valid scenes reported | PR5 |
| T2.3 | Glint correction experiment, timebox 1 day. Keep only if false alarms drop and 5 April stays | T2.1 | Decision logged | PR5 |
| T2.4 | Plume width (F4) | T2.2 | Unit tests; 2018 summer vs April 2026 shown | PR5 |
| T2.5 | Features table (F3) and model M1, then M2 | T2.4, T1.6 | No time leakage, checked by test | PR6 |
| T2.6 | **Gate G1** (`OWNER`): results table, failure examples, recommendation | T2.5 | Decision logged | PR6 |

OmniCloudMask (MIT): try only if T2.2 leaves visible cloud errors, half a day.

## M3 Rules, API, deploy skeleton (day 8)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T3.1 | Rain flag, states, Arabic templates (F6-F9). **Gate G2** (`OWNER`): should rain gate image alerts? Show both results | T2.6 | Table-driven tests; M3 evaluated | PR7 |
| T3.2 | API (P7) and April replay (F10) | T3.1 | Contract tests; OpenAPI exported | PR7 |
| T3.3 | Choose free hosting and persistence (verify limits), Dockerfile, deploy skeleton (`OWNER` approves) | T3.2 | Public `/health` responds | PR8 |

## M4 Automation and Telegram (day 9)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T4.1 | Daily job with run log and failure notice (F12) | T3.3 | Manual run passes | PR8 |
| T4.2 | Telegram bot with operator approval (F11) (`OWNER` creates token) | T3.1 | Test alert end to end | PR8 |

## M5 Backend verification (day 10, gate to frontend)
| ID | Task | Depends | Done when | PR |
|---|---|---|---|---|
| T5.1 | Failure tests: source down, empty result, full cloud, duplicate run, old image | M4 | None yields a false `NORMAL` | PR9 |
| T5.2 | Clean-clone reproduction of data sample, evaluation and API | T5.1 | README steps work | PR9 |
| T5.3 | Final evaluation report and limitations, in simple Arabic for `OWNER` | T5.2 | Numbers match script output | PR9 |
| T5.4 | Three consecutive unattended daily runs | T4.1 | F12 | PR9 |
| T5.5 | **Gate G3** (`OWNER`): approve start of frontend | T5.1-T5.3 | Approval logged | PR9 |

## Later (not in these tasks)
Days 11-15 UI and PWA, 16 end-to-end testing, 17 final deploy, 18-20 presentation, demo video, buffer. Write a separate frontend PRD after G3.
