# Quality evidence

The evidence for the Unit 8 rubric: CI/CD, tests and coverage, performance benchmarks, code review, a live trial of the
search, and a trial with a real AI from an empty install to tailored applications. Every number here comes from a real
run. The tests, benchmarks and the AI trial ran on 2026-12-07 on the 1.0.0 code.

## 1. CI/CD

GitHub Actions runs three workflows, in [`.github/workflows/`](../.github/workflows/). Every run is public on the
[Actions page](https://github.com/mattsaund/JobPortal/actions).

| Workflow | When it runs | What it does | Systems |
|---|---|---|---|
| **CI** (`ci.yml`) | every push and pull request, unless it only changes Markdown or `documentation/` | runs the linter (ruff), every test with coverage and the benchmarks, `jobportal --doctor` and a server smoke test. On Linux it also checks every dashboard script with `node --check`. Launcher jobs run `run.sh` or `run.ps1` from a clean checkout | Ubuntu with Python 3.11, 3.13 and 3.14. macOS and Windows with Python 3.13. Launchers on all three with Python 3.12 |
| **Writing rules** (`writing.yml`) | every push and pull request | runs `tests/test_writing.py` (no em dashes, no middle dots, American spelling), so changes that only touch docs get checked too | Ubuntu with Python 3.13 |
| **Release** (`release.yml`) | a pushed version tag, or by hand as a dry run | builds the app for each system with PyInstaller, then starts each one, checks that it answers and prints a real PDF. It also runs the Windows installer and starts the installed app. For a tag, it publishes the files on the [Releases page](https://github.com/mattsaund/JobPortal/releases) | Windows, macOS (Apple Silicon), macOS (Intel) and Ubuntu 22.04 |

CI fails when the lint, a test, a benchmark limit or the 75% coverage floor fails. Each run's summary page shows the coverage
table and the benchmark timings.

Code signing is wired into the Release workflow and turns on once certificates are added as repository secrets. It hasn't
run with a real certificate yet, so the release apps are still unsigned.

### Real runs

These are the runs on the 1.0.0 code from 2026-12-07.

| Workflow | Run | What it ran on | Result |
|---|---|---|---|
| CI | [47941918150](https://github.com/mattsaund/JobPortal/actions/runs/47941918150) | `update1.0.0`, 8 jobs (5 test, 3 launcher) | success |
| Writing rules | [47941918314](https://github.com/mattsaund/JobPortal/actions/runs/47941918314) | `update1.0.0`, 1 job | success |
| Release (dry run) | [47941923695](https://github.com/mattsaund/JobPortal/actions/runs/47941923695) | 4 builds, each started and smoke tested, nothing published | success |
| Release | [47944398274](https://github.com/mattsaund/JobPortal/actions/runs/47944398274) | tag `v1.0.0`, 4 builds and the publish on the [Releases page](https://github.com/mattsaund/JobPortal/releases/tag/v1.0.0). The Apple Silicon build got no GitHub runner on the first attempt and passed when run again | success |

Through December 7, including the 1.0.0 pull request and its merge, CI ran 83 times and 67 runs passed. All 15 failures
were on branches, where they did their job and kept broken changes off `main`. On `main`, 19 of 20 runs passed, and the
other was canceled on October 29. A few runs were started again after GitHub's macOS runners stayed queued or GitHub had an outage, and the
second try passed each time.

A green CI run, with every test and launcher job passing on all three systems:

![A green CI run on GitHub Actions](evidence/ci-run.png)

A green Release dry run, with the four app builds. The publish step only runs for a version tag:

![A green Release run on GitHub Actions](evidence/release-run.png)

## 2. Tests and coverage

From `python -m pytest --cov --cov-report=term` on Linux with Python 3.14.10:

- **544 tests, all passing.**
- **85% coverage** of the `jobportal` package (9,129 statements, 1,346 missed, 85.26% before rounding). CI fails
  below the 75% floor in `pyproject.toml`.

The tests never reach a real AI service or a real job site. AI answers come from a fake, a mock service or a stand-in
for Claude Code, and collectors read canned replies. Every test starts from an empty data folder and uses fictional
people. Section 6 is the trial with a real AI.

Coverage measures the Python code. The dashboard's JavaScript has no unit tests, and CI checks its syntax with
`node --check`. Before 1.0.0 the pages we changed were also driven in a real browser with the console open, and the AI
trial in section 6 drove the whole dashboard.

| Package | Statements | Missed | Coverage |
|---|---|---|---|
| `core` | 974 | 103 | 89% |
| `ai` | 1,292 | 117 | 91% |
| `candidate` | 1,083 | 82 | 92% |
| `documents` | 884 | 81 | 91% |
| `search` | 3,056 | 508 | 83% |
| `insights` | 535 | 28 | 95% |
| `web` | 890 | 191 | 79% |
| `app` | 411 | 233 | 43% |
| **Total** | **9,129** | **1,346** | **85%** |

The lowest files are the ones tied to a real window, a real network or a real AI: `app/doctor.py` (0%, CI runs it as a
command instead), `search/collectors/hunt.py` (38%), `app/desktop.py` (49%), `core/osutil.py` (53%, each system
runs only its own branches) and `search/collectors/feeds.py` (58%).

<details>
<summary>Coverage of every file</summary>

| File | Statements | Missed | Coverage |
|---|---|---|---|
| `__init__.py` | 1 | 0 | 100% |
| `__main__.py` | 3 | 3 | 0% |
| `ai/__init__.py` | 0 | 0 | 100% |
| `ai/client.py` | 740 | 72 | 90% |
| `ai/prompts.py` | 43 | 0 | 100% |
| `ai/provider_list.py` | 9 | 1 | 89% |
| `ai/providers.py` | 233 | 13 | 94% |
| `ai/signin.py` | 202 | 24 | 88% |
| `ai/webfetch.py` | 65 | 7 | 89% |
| `app/__init__.py` | 0 | 0 | 100% |
| `app/cli.py` | 112 | 45 | 60% |
| `app/desktop.py` | 227 | 116 | 49% |
| `app/doctor.py` | 72 | 72 | 0% |
| `candidate/__init__.py` | 0 | 0 | 100% |
| `candidate/builder.py` | 70 | 2 | 97% |
| `candidate/documents.py` | 357 | 23 | 94% |
| `candidate/library.py` | 54 | 7 | 87% |
| `candidate/onboarding.py` | 244 | 4 | 98% |
| `candidate/profile.py` | 358 | 46 | 87% |
| `core/__init__.py` | 0 | 0 | 100% |
| `core/background.py` | 19 | 0 | 100% |
| `core/bus.py` | 37 | 2 | 95% |
| `core/config.py` | 26 | 0 | 100% |
| `core/db.py` | 104 | 1 | 99% |
| `core/genres.py` | 47 | 1 | 98% |
| `core/levels.py` | 67 | 0 | 100% |
| `core/osutil.py` | 183 | 86 | 53% |
| `core/settings.py` | 137 | 4 | 97% |
| `core/textutil.py` | 354 | 9 | 97% |
| `documents/__init__.py` | 0 | 0 | 100% |
| `documents/exports.py` | 159 | 12 | 92% |
| `documents/extract.py` | 211 | 25 | 88% |
| `documents/render.py` | 386 | 24 | 94% |
| `documents/resumecheck.py` | 104 | 14 | 87% |
| `documents/revise.py` | 24 | 6 | 75% |
| `insights/__init__.py` | 0 | 0 | 100% |
| `insights/analysis.py` | 474 | 28 | 94% |
| `insights/moves.py` | 61 | 0 | 100% |
| `search/__init__.py` | 0 | 0 | 100% |
| `search/collectors/__init__.py` | 2 | 0 | 100% |
| `search/collectors/ats.py` | 446 | 62 | 86% |
| `search/collectors/base.py` | 101 | 6 | 94% |
| `search/collectors/catalog.py` | 445 | 36 | 92% |
| `search/collectors/details.py` | 84 | 28 | 67% |
| `search/collectors/feeds.py` | 446 | 187 | 58% |
| `search/collectors/github_lists.py` | 30 | 5 | 83% |
| `search/collectors/hunt.py` | 60 | 37 | 38% |
| `search/collectors/linkedin.py` | 95 | 12 | 87% |
| `search/collectors/readers.py` | 180 | 19 | 89% |
| `search/countries.py` | 69 | 1 | 99% |
| `search/packages.py` | 250 | 25 | 90% |
| `search/pipeline.py` | 537 | 60 | 89% |
| `search/plan.py` | 65 | 0 | 100% |
| `search/posts.py` | 37 | 0 | 100% |
| `search/schedule.py` | 157 | 9 | 94% |
| `search/sources.py` | 52 | 21 | 60% |
| `web/__init__.py` | 0 | 0 | 100% |
| `web/common.py` | 20 | 4 | 80% |
| `web/routes/__init__.py` | 2 | 0 | 100% |
| `web/routes/ai.py` | 105 | 7 | 93% |
| `web/routes/candidate.py` | 165 | 35 | 79% |
| `web/routes/documents.py` | 60 | 20 | 67% |
| `web/routes/insights.py` | 69 | 3 | 96% |
| `web/routes/leads.py` | 206 | 66 | 68% |
| `web/routes/library.py` | 82 | 31 | 62% |
| `web/routes/search.py` | 45 | 8 | 82% |
| `web/routes/settings.py` | 34 | 3 | 91% |
| `web/routes/system.py` | 51 | 13 | 75% |
| `web/server.py` | 51 | 1 | 98% |

</details>

<details>
<summary>Tests in each file</summary>

| File | Tests |
|---|---|
| `test_agnostic.py` | 66 |
| `test_ai.py` | 30 |
| `test_analysis.py` | 13 |
| `test_api.py` | 34 |
| `test_builder.py` | 5 |
| `test_catalog.py` | 139 |
| `test_claude_code.py` | 13 |
| `test_core.py` | 30 |
| `test_extract.py` | 11 |
| `test_levels.py` | 10 |
| `test_moves.py` | 5 |
| `test_onboarding.py` | 16 |
| `test_performance.py` | 6 |
| `test_platform.py` | 13 |
| `test_profile.py` | 18 |
| `test_providers.py` | 31 |
| `test_reach.py` | 7 |
| `test_render.py` | 14 |
| `test_schedule.py` | 18 |
| `test_search.py` | 63 |
| `test_writing.py` | 2 |

</details>

## 3. Performance benchmarks

`tests/test_performance.py` times six heavy, everyday jobs on fictional data, at the size a heavy user reaches. A benchmark
fails the build when it takes longer than its limit, so CI catches a real slowdown. These timings are the median of three
runs with `JOBPORTAL_BENCHMARK_REPORT` set, on Linux with Python 3.14.10:

| Benchmark | Time | Limit |
|---|---|---|
| rule filters, 5,000 postings | 62 ms | 5 s |
| location matching, 20,000 places | 63 ms | 2 s |
| keyword extraction, 300 postings | 776 ms | 3 s |
| Leads page, 2,000 saved leads | 26 ms | 2 s |
| Tracker board, 2,000 saved leads | 50 ms | 2 s |
| Analysis numbers, 2,000 leads and 3,000 waiting postings | 34 ms | 5 s |

These time JobPortal's own work. The AI's time is in section 6.

## 4. Code review

Our process is that work happens on a branch and reaches `main` through a
[pull request](https://github.com/mattsaund/JobPortal/pulls). [CONTRIBUTING.md](../CONTRIBUTING.md) has the rules: CI must be
green, and one teammate reviews with GitHub's Review changes button before merging.

Pull requests open with [a template](../.github/pull_request_template.md) in three parts:

- **How I tested it:** ruff and pytest pass, the change was tried in the app, and it works on Windows, macOS and Linux.
- **Checklist, for the author:** no personal data, prompts still forbid inventing anything, the profile still learns only
  from the user's own material, plain writing, and anything an AI assistant wrote was read, run and tested.
- **Review checklist, for the reviewer:** code quality and readability, security, performance, integration, documentation
  and tests.

GitHub shows 19 merged pull requests from five people on the team. None of them has a formal GitHub review. Branch
protection isn't on either, so the review step is a team rule that GitHub doesn't enforce, and CI is the check every pull
request did pass. The reviews we did happened outside the Review changes button, and each one changed the code:

- **Unit 5 peer reviews.** Each person reviewed one teammate's module. Matthew's formal review of the model discovery fix
  (#4) is in his Unit 5 report, and its open findings went back to the module's author.
- **A review of the AI module** by Joshua Pitter found a token file that other users could read and no cap on the pages
  the AI reads in one turn. Both are fixed in #13.
- **A note on #14** by Earth Patel recommended moving web fetching and usage recording out of `ai/client.py`. Web
  fetching moved to `ai/webfetch.py` in 1.0.0.

Who did what is in [CONTRIBUTIONS.md](CONTRIBUTIONS.md). Requiring a review on every pull request is on the README's To do
list.

## 5. Live trial

On 2026-11-23 we ran six fictional people in very different lines of work through the real public job sources and the real
rule filters. **The trial ran without an AI.** Nothing was scored or tailored by a model, and no real person's data was used.
It read the catalog of job sites and public job services, the remote boards and Mastodon.

| Looking for | Schooling | Jobs found | Kept by filters | Sources |
|---|---|---|---|---|
| Registered Nurse | Bachelor's | 186 | 56 | 14 |
| Welder, Pipefitter | Trade certificate | 109 | 25 | 7 |
| Elementary, Substitute Teacher | Bachelor's | 1,299 | 598 | 25 |
| Line Cook, Kitchen Manager | High school | 289 | 100 | not recorded |
| Warehouse, Forklift, Truck Driver | Some high school | 245 | 52 | 13 |
| Farm Worker, Vet Tech | No formal schooling | 1,404 | 134 | 19 |

Jobs found counts each job once. Kept by filters is how many passed the rule filters for that person's work, level and
place. Sources is how many different sources the kept jobs came from.

The trial shows that the search and the filters reach real postings for very different people, with or without a degree.
It doesn't show how well an AI scores them or how good the tailored documents are, and it wasn't a test with real users.

## 6. Trial with a real AI

On 2026-12-07 we ran the whole flow on the 1.0.0 code with a real AI: Claude Sonnet 5.5 through Claude Code 2.1, on
our own Claude plan (the `JOBPORTAL_CLAUDE_CODE=1` testing switch). It started from an empty data folder with the fictional
resume in `tests/fixtures/sample_resume.md`, and every step went through the real dashboard. The search ran in Job boards
mode on the real public sources, with two settings turned down to keep it small: at most 40 jobs scored and 2 applications
tailored. Web research for the packages was off, so no real person's contact details were looked up.

| Step | AI requests | AI time | Tokens |
|---|---|---|---|
| Connect Claude Code (a small check request) | 1 | 1.8 s | 1,135 |
| Read the resume and pre-fill the questions | 2 | 6.6 s | 5,272 |
| Build the profile | 1 | 21.1 s | 8,772 |
| Search: collect, filter, score 40 jobs, tailor 2 | 7 | 2 min 13 s for the whole run | 104,524 |
| Revise the resume ("Shorten the summary to two sentences") | 1 | 5.5 s | 8,882 |
| Background work: a profile update, the Analysis page twice, and re-scoring after the update | 5 | | 91,665 |
| **Total** | **17, all succeeded** | | **220,250** |

The search found 11,747 postings. The rule filters and the duplicate check left 583, so **95% never reached the AI**: 7,035
were outside Ohio and remote, 2,923 didn't match the target roles, 557 didn't match the levels, 396 were too senior, 180
were too old and 73 were duplicates. The AI scored 40 in three requests and 7 reached the fit score of 60. 540 candidates now wait
in the backlog for the next run. Each of the 2 packages took 80 to 90 seconds, plus 6 seconds for the AI's
recruiter-style review of the resume.

![The real AI search in Settings, History](evidence/ai-trial-run.png)

The top job's fit explanation and the questions the AI asked about it:

![A tailored lead from the real AI trial](evidence/ai-trial-lead.png)

What the trial found:

- **The whole flow works with a real AI**, from an empty install to ranked jobs and two tailored applications. From
  connecting the AI to two finished applications took about three minutes.
- **A bug.** History showed 20 jobs waiting for the next run when 540 were. Candidates saved after the triage cap replaced
  the count instead of adding to it. It's fixed in 1.0.0, with a test.
- **Scores move.** The quick triage score reads the first 1,500 characters of a posting, and the package step fetches
  and reads the full posting. For the two tailored jobs, triage said 90 and 80, and the package step said 55 and 68. Then
  the profile was updated with the optional answers, JobPortal re-scored the waiting leads against it, and four jobs
  moved above the cutoff of 60 (48 to 70, 58 to 72, 40 to 60 and 55 to 62). The scores are good for sorting, but we
  haven't measured how stable or accurate they are, and that's on the README's To do list.

This was one run for one fictional person. It shows that the AI integration works end to end. It doesn't show how good the
rankings are for real people, and it wasn't a test with real users. That trial is still on the
[To do list](../README.md#to-do), and its steps are in [USER_TESTING.md](USER_TESTING.md).
