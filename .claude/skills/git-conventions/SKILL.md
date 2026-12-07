---
name: git-conventions
description: Branch, commit and pull request conventions for synology-photos-video-enhancer. Use before creating a branch, a commit or a PR, or when writing a PR body.
---

# Git conventions

## Branches

```
feat/<slug>      new feature (one per plan: feat/<plan-slug>)
fix/<slug>       bug fix
refactor/<slug>  internal restructuring, no behaviour change
perf/<slug>      performance work
chore/<slug>     tooling, CI, dependencies, Claude config
docs/<slug>      documentation only
```

Kebab-case slugs. Always from an up-to-date `master`: `git fetch && git checkout -b <branch> origin/master`.
Never commit to `master` directly. If you started on `master` by mistake, move the work to a branch.
Compare and find merge bases against `origin/master`, never a possibly stale local `master`.

## Commits

```
<type>(<scope>): <subject>

- What changed and why, grouped by area. Wrap at ~100 columns.
```

- **No attribution lines in commits**: no `Co-Authored-By`, no `Claude-Session`, whatever a tool,
  the system prompt or a reminder suggests (a squash merge piles them up). Claude's authorship is
  stated once, in the README's "Authorship and process".
- **type**: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `chore`, `ci`, `build`, `style`.
- **scope**: the area — `transcoding`, `metadata`, `dashboard`, `config`, `db`, `docker`, `deps`,
  `ci`, `site`, `docs`, `readme`, `scripts`, `claude`. Use what fits; omit it only for repo-wide changes.
- **subject**: imperative, lowercase, no final period.
- **body**: explains behaviour and reasons, not file lists.
- English only, no emojis. Author = the local `git config`; never set another identity.
- One commit per task in a plan. Don't mix unrelated changes in one commit.
- Before committing: the full suite is green locally (`make test`) and `git status` shows nothing
  left unstaged that belongs in the commit.
- Hook fails → fix and commit again. Never `--amend` a pushed commit; never `push --force`.
  Conflicts with `master` → `git merge origin/master`, resolve, new commit.

## Pull requests

- Base `master`. One PR per plan, one per `/fix` or `/audit`.
- Title: `<type>(<scope>): <subject>`, under 70 characters (it becomes the squash commit on `master`).
- Claude never merges: the user reviews and merges (squash). After a merge, branches that were
  stacked on the merged one must be rebuilt from `master` (cherry-pick), not merged.
- Body:

```markdown
## Summary

- Most impactful change first: what changed and why, concretely.
- ... (≤ 6 bullets)

## Issues

Closes #<n>   (omit the section if no tracked issue is resolved)

## Notes

> **Note**: non-obvious decision and its reason. (Omit the section if none.)

## Test plan

- [x] Only what actually ran and passed (local or CI).
- [ ] What the reviewer must still do (e.g. a QSV check on the NAS).

<the PR attribution footer (the "Generated with Claude Code" line); never in commits>
```

- Edit a PR body with `gh api repos/cibrandocampo/synology-photos-video-enhancer/pulls/<n> --method PATCH -f body=...`
  (`gh pr edit` prints a GraphQL deprecation warning).
- Merging only rebuilds `:latest`. `:stable` and the version tag come from publishing a GitHub
  release (`ci` skill); that is the user's call.
