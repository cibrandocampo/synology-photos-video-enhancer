---
name: ci
description: GitHub Actions of synology-photos-video-enhancer — what ci.yml, build-push.yml, update-dependencies.yml and site-deploy.yml do, which Docker Hub tags each publishes, and how to change them. Use when touching .github/ or diagnosing a red CI run.
---

# CI — GitHub Actions

## Principle

CI runs the same Docker commands as a laptop: no `setup-python`, no host `pip`. The test job builds
the production `Dockerfile` through `dev/docker-compose.test.yml` and runs pytest inside it, exactly
like `make test`. If a CI step and a `make` target do the same thing, they must stay in sync.

## Workflows

| Workflow | Trigger | Does | Local equivalent |
|---|---|---|---|
| `ci.yml` | push and PR to `master` / `develop` | builds the test image, runs the suite with coverage, uploads to Codecov | `make test` |
| `build-push.yml` | push to `master` / `develop`, published release | tests, then buildx multi-arch (amd64, arm64) with `APP_VERSION=$(git describe --tags --always --abbrev=5)`, pushes to Docker Hub, updates the Docker Hub description from `README.md` | `docker buildx build --platform linux/amd64,linux/arm64 .` |
| `update-dependencies.yml` | Mondays 02:00, manual | rebuilds the latest tag's code without cache to refresh base image and packages, with `APP_VERSION` set to that tag; pushes `stable` and the version tag | — |
| `site-deploy.yml` | push to `master`, manual | builds `site/` (Node 24, `npm ci`, Astro) and deploys it to GitHub Pages | the site command in the `dev-workflow` skill |

`dependabot.yml` opens one weekly PR for the whole repository (Python, site npm and actions), assigned to
the maintainer. Python and FFmpeg versions are not tracked there: the file says why.

There is **no lint step in CI**: `make lint` is the local gate and the `qa` agent runs it.

## Docker Hub tags

| Event | Tags |
|---|---|
| push to `master` | `latest` |
| push to `develop` | `develop` |
| release `vX.Y.Z` published | `stable`, `vX.Y.Z` |
| weekly rebuild | `stable`, latest tag |

Production deploys `:stable` (`docker-compose.yml`: `${APP_DOCKER_VERSION:-stable}`). Only a published
release (or the weekly rebuild) produces it with the right `APP_VERSION`; a hand-built and pushed
`:stable` shows `dev` in the dashboard footer. Merging a PR does not reach production. Publishing a
release and pulling it on the NAS are the user's calls.

## Changing workflows

- Validate with actionlint (Docker): `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest`.
- Pin actions to their current major (`actions/checkout@v7`, `docker/build-push-action@v7`, …) and
  update all workflows together.
- Keep the `PY_IMAGE` build-arg in `update-dependencies.yml` equal to the `Dockerfile` default.
- Secrets never in `if:` at job level — map them to `env` and test that.
- A red run: `gh run view <id> --log-failed`; reproduce with the matching `make` target before
  changing anything.
