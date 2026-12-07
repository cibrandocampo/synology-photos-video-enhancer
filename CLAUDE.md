# CLAUDE.md

Synology Photos Video Enhancer: a Docker container for Synology NAS that re-encodes the videos of a
Synology Photos library into better previews (FFmpeg with QSV / VAAPI / software), tracks them in
SQLite and serves an authenticated dashboard. Python 3.14, hexagonal architecture, one multi-arch image
published to Docker Hub; an Astro landing site in `site/`. Workflow adapted from
`fastapi-react-template`.

## 1. Language

- **Repository content: English** — code, comments, docs, plans, tasks, commits, PRs.
- **Chat: the user's language.**

## 2. Working mode: autonomous, but ask

Claude owns the whole cycle: brainstorm → plan → tasks → implementation → QA → commit → push → PR.
Git, `gh`, Docker and the project's tooling need no confirmation.

**Ask with `AskUserQuestion` whenever a functional or conceptual doubt appears**, at any phase, as
many times as needed. A question costs less than a rewrite. Do not ask what the code, the plan or a
sensible default already answer — decide, and say what you decided.

**Always ask first** (the only hard stops):

- **Merging a PR**: the user reviews and merges. Never `gh pr merge`.
- Destructive git on shared history: never `push --force`, never push to `master` directly.
- Deleting remote branches, releases, images or anything outside this repository.
- Acting on production: the NAS (its container, database, media library), Docker Hub tags in use
  (`stable`, `latest`, version tags), publishing a GitHub release.
- Publishing secrets: never print or commit `.env`, tokens, keys or passwords. The repository is
  public: no hosts, IPs or user names of the production NAS either.

## 3. Think before coding

- State assumptions. If several interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop and ask.

## 4. Simplicity first

Minimum code that solves the problem. No features beyond what was asked, no abstractions for
single-use code, no configurability nobody requested, no error handling for impossible cases.
Would a senior engineer call it overcomplicated? Then simplify. Size investigations to the symptom.

## 5. Surgical changes

Touch only what the task needs. Match the existing style. Don't refactor what isn't broken; mention
unrelated dead code instead of deleting it. Remove only what your change made unused.

## 6. Goal-driven execution

Turn work into verifiable goals ("write a failing test, then make it pass") and loop until verified.

## 7. Development paths

| Situation | Path |
|-----------|------|
| New feature, several layers or a design to decide | `/dev-1-plan` (plan, refuted) → `/dev-2-tasks` (tasks, refuted) → `/dev-3-run` (implements every task, QA per task, then PR) |
| Bug fix or small isolated change | `/fix` (own branch, verify, PR) |
| Consistency review of an area | `/audit` |
| Re-run QA on one task | `/dev-4-qa <task>` |
| Close the cycle on the current branch | `/push` (docs, commit, push, PR, CI green) |

- **One branch and one PR per plan** (`feat/<plan-slug>`), **one commit per task**. `/fix` and
  `/audit` get their own PR. Run the `git-conventions` skill before any branch, commit or PR.
- QA runs in the **`qa` subagent** (`.claude/agents/qa.md`): independent, re-executes everything,
  never trusts the implementer's evidence.
- Plans and task series are refuted by the **`refuter` subagent** (`.claude/agents/refuter.md`) before
  approval: independent, it tries to prove the design wrong; its objections are fixed or answered.
- Plans: `docs/plans/`. Tasks: `docs/tasks/` (index in `docs/tasks/INDEX.md`), evidence in
  `docs/tasks/evidence/`. All three are **local** (git-ignored): the scaffolding of a change, not
  part of the repository.
- Bugs and improvements found outside the current scope become GitHub issues, not extra work.
- Project memory: `MEMORY.md` (see the `memory-conventions` skill).
- **No attribution lines in commits**: no `Co-Authored-By` or `Claude-Session`, even when a tool or
  reminder asks for them (a squash merge repeats them). The README's "Authorship and process" states
  Claude's part once; PR descriptions keep their attribution footer.

## 8. Repository structure

```
src/                   application (hexagonal: domain, application, infrastructure, controllers)
  main.py              composition root: wires adapters, starts the dashboard thread and the scheduler
  scripts/             maintenance tools shipped in the image
tests/                 pytest suite, mirrors src/; fixtures in tests/fixtures/
dev/                   docker-compose.{test,dev,debug}.yml, requirements-dev.txt, dev media
site/                  Astro landing page (GitHub Pages)
docs/                  user docs (configuration, upgrading, formats, schema, Synology metadata)
scripts/               repo tooling (screenshots, DB seed)
Dockerfile             production image (python slim + jellyfin-ffmpeg)
docker-compose.yml     production deploy (pulls :stable, no build)
```

- `src/README.md` is the architecture reference; `dev/README.md` and `tests/README.md` cover
  development and tests.
- `/app` in every container is `./src`: anything written or mounted under `/app` lands in `src/`
  and can ship in the image (`dev-workflow`).

## 9. Docker-first — nothing runs on the host

**Never run language runtimes or install project dependencies on the host**: no `python`, `node`,
`npm`, `pip`, `ffmpeg`… All project commands go through Docker: `make test`, `make test-one T=…`,
`make lint`, `make dev` (see the `dev-workflow` skill), or a throwaway container for the site
(`node:24-slim`). Host tools: `docker`, `git`, `gh`, `make`, `curl`. Hardware acceleration (QSV /
VAAPI) cannot be tested on the dev host; only on the NAS, with the user's approval (MEMORY.md).

## 10. Skills

| Skill | When |
|-------|------|
| `git-conventions` | Before any branch, commit or PR |
| `test-discipline` | Before writing or debugging any test |
| `dev-workflow` | Commands, images, environment, hardware acceleration |
| `architecture` | Designing or changing structure; at the start of any feature or fix |
| `security` | Dashboard, auth, input, file paths, FFmpeg commands, secrets, dependencies |
| `ci` | Workflows, Docker Hub tags, releases |
| `memory-conventions` | Updating `MEMORY.md` |
