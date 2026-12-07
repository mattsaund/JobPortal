# Team and contributions

JobPortal was built by Group 3 of CMSC 495 7304 in fall 2026, from the first commit on October 28 to version 1.0.0 on
December 8. The names and roles come from our Unit 3 design specification. What each person contributed comes from the
repository's own records: commits, pull requests and the files they added. Work done outside the repository, like
meetings, course documents and the presentation video, isn't counted here.

## The team

| Name | Role | GitHub | Commits | Pull requests |
|---|---|---|---|---|
| Matthew Saunders | Lead Architect | [mattsaund](https://github.com/mattsaund) | COMMITS_MATT | #7, #8, #10, #12, #15, #16, #17, #18 |
| Joshua Pitter | Lead Architect | [youngblackkid](https://github.com/youngblackkid) | 2 | #13 |
| Rebecca Streight | Interface Designer | [becsmich](https://github.com/becsmich) | 21 | #5, #6 |
| Earth Patel | Interface Designer | [Rudra-Earth](https://github.com/Rudra-Earth) | 10 | #1, #2, #3, #4, #11, #14 |
| Sinedje Takoumbo Landry | Integration Lead | [takoumbolandry65-tech](https://github.com/takoumbolandry65-tech) | 3 | #9 |
| Kaneki Ramos | Integration Lead | | 0 | |
| Renish Shresha | Integration Lead | | 0 | |
| Ronnie Allen | Team member | | 0 | |
| Cesar Pazos | Team member | | 0 | |
| Christopher Sullivan | Team member | | 0 | |

Commits count each person's own commits on `main`, without merge commits. Five people have work in the repository, and 18
pull requests were merged.

## What each person contributed

**Matthew Saunders** (Lead Architect) wrote most of the code and the documentation:

- The architecture: the local FastAPI server, the packages and their boundaries, the SQLite database, and the desktop
  window on Windows, macOS and Linux.
- The AI integration: Sign in with ChatGPT, the 122 providers, the request loop with its wires, results checked against
  each task's schema, the AI hunt missions, and testing on a Claude plan through Claude Code (#17).
- The search: the pipeline with its rule filters, duplicate check, AI scoring and package queue, the 85-source catalog,
  company boards on 36 hiring systems, and searching on a schedule.
- Documents and the dashboard: reading and writing resumes, PDF export, the resume builder, and the dashboard rebuilt on
  the team's design.
- CI/CD and releases: the CI, Writing rules and Release workflows, the coverage floor, the benchmarks and the reviewer
  checklist (#12), and the releases v0.3.0, v0.4.0, v0.5.0 and v1.0.0 (#7, #15, #16, #18).
- The docs: the README, CONTRIBUTING.md, the user manual, the install guide, the API reference, the interface contracts,
  the design rationale, the quality evidence and the UML diagram (#8, #10).
- The Unit 5 formal peer review of Earth Patel's model discovery fix (#4).

**Joshua Pitter** (Lead Architect) reviewed the AI module and fixed two of the findings (#13): the ChatGPT sign-in token
file is now created owner-only, and the number of pages the AI can read in one turn is capped. The review's other points
(an OS keyring for tokens, one HTTP client per task, less module-level state) are on the list for later.

**Rebecca Streight** (Interface Designer) designed the dashboard's look (#5, #6): the charcoal and green palettes, the
light and dark themes with a saved preference and a theme toggle, the first dashboard interface and the JobPortal logo.
The commits from Rebecca's branch that add the name to CONTRIBUTING.md and LICENSE were merged in 1.0.0.

**Earth Patel** (Interface Designer) added a sign-in button to the profile build's error screen (#1), wrote the setup
interface testing notes in [interface-testing-earth.md](interface-testing-earth.md) (#2), fixed model discovery for
services that answer in two different formats (#4), and made JobPortal check every AI result against its task's JSON
Schema, with tests for malformed results (#14). Earth also added the team entries (#3, #11).

**Sinedje Takoumbo Landry** (Integration Lead) wrote the AI integration design,
[AI_INTEGRATION_DESIGN.md](AI_INTEGRATION_DESIGN.md) (#9), and added the team entry in CONTRIBUTING.md.

**Kaneki Ramos** and **Renish Shresha** (Integration Leads), and **Ronnie Allen**, **Cesar Pazos** and **Christopher
Sullivan** (team members) have no commits or pull requests in the repository.

## How the team worked together

- Work happened on branches and reached `main` through pull requests. The template asks the author how they tested the
  change, and it gives the reviewer a checklist for code quality, security, performance, integration, documentation and
  tests. See [QUALITY_EVIDENCE.md](QUALITY_EVIDENCE.md#4-code-review) for the reviews.
- Feedback changed the code. Joshua's review of the AI module led to #13. Earth tested setup on Windows and wrote up the
  findings and ideas (#2). Earth's note on #14 recommended moving web fetching and usage recording out of
  `ai/client.py`. Web fetching moved to `ai/webfetch.py` in 1.0.0, and usage recording is still to do.
- On October 29 the group met over Discord voice chat to go over GitHub and VS Code workflows and to confirm roles.
