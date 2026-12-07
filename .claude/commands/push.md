---
description: Close the cycle — docs updated, commit, push, PR created or updated, CI green
argument-hint: <change description or plan slug (optional)>
---

# Push: $ARGUMENTS

**Goal**: the branch's work is documented, committed, pushed, in a PR, with CI green. The user merges.

## 1 — State

`git fetch`, `git status`, `git diff --stat`, `git log origin/master..HEAD --oneline`. Nothing to ship
→ say so and stop. On `master` with changes → create the right branch first (`git-conventions`).

If the branch belongs to a plan, read the plan and INDEX.md: every task must be `Completed` with
QA `Approved`. Otherwise finish them (`/dev-3-run`) or tell the user what is missing.

## 2 — Docs

Update what the change made stale, nothing more:

- `README.md` (features, quick start, codec tables) and the landing `site/` when a user-visible
  feature shipped.
- `docs/configuration.md` and `env.example` (new or changed environment variables);
  `docs/upgrading.md` (anything an existing installation must do); `docs/sqlite-schema.md` (schema).
- `src/README.md`, `dev/README.md`, `tests/README.md` when structure, workflow or test layout changed.
- `docs/screenshots/` when the dashboard they show changed.
- `MEMORY.md` (decisions and gotchas, per `memory-conventions`).
- `CLAUDE.md` and `.claude/` if a convention or workflow changed.
- Plan file: mark it implemented, note deviations from the original design.

## 3 — Verify

Unless every commit was QA-approved and nothing changed since, run through Docker (`dev-workflow`):
`make lint` and `make test` (it rebuilds the image); the site build if `site/` changed; the
production image build if the `Dockerfile` or dependencies changed. Red → fix first. Before
committing, `git status --porcelain src/ | grep '^??'` must list only real deliverables.

## 4 — Commit and push

Remaining changes → commit per `git-conventions` (no co-author or session trailers).
`git push -u origin <branch>`. Hook or push rejected → fix and make a new commit; never `--force`,
never `--amend` a pushed commit.

## 5 — PR

No PR for the branch → `gh pr create --base master` with the body format from `git-conventions`
(`Closes #<n>` for every issue the branch resolves). PR exists → it updates with the push; refresh its
body if the summary changed
(`gh api repos/cibrandocampo/synology-photos-video-enhancer/pulls/<n> --method PATCH -f body=...`).

## 6 — CI

`gh pr checks <n> --watch`. Failure → `gh run view <id> --log-failed`, diagnose, fix locally,
verify, new commit, push, watch again. Don't hand a red PR to the user.

## 7 — Report (in the user's language)

PR link, CI status, what it contains, and what the user must do: review and merge, plus any
manual check (hardware acceleration on the NAS, a release to publish `:stable`).
