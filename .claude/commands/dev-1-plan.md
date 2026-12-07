---
description: Brainstorm and plan a new feature — design, scope and decisions agreed with the user
argument-hint: <brief description of the feature>
---

# Plan feature: $ARGUMENTS

**Goal**: a plan document the user has approved, with no open decisions.
**Behaviour**: think with the user, then write the plan. No code and no tasks yet.

---

## Phase 1 — Context

1. Read `CLAUDE.md`, `MEMORY.md`, `README.md`, existing `docs/plans/` and `docs/tasks/INDEX.md`.
2. Read the docs (`docs/`, `src/README.md`, skills) of every area the feature touches.
3. Explore the affected code (directly, or with `Explore` agents for broad sweeps). Read the real
   code before proposing changes to it.
4. If the feature depends on an external system (FFmpeg, Synology's on-disk metadata, a library),
   check its current documentation instead of relying on memory.

## Phase 2 — Brainstorm

Share with the user, briefly:

- What you understood the problem to be, and what you found in the code that matters.
- 2–3 viable approaches with their trade-offs, and **your recommendation**.
- The questions only the user can answer.

Then ask with `AskUserQuestion` (several rounds if needed): goals, constraints, preferences, how
it will be deployed and used, what is out of scope. Recommended option first.

**Never assume a functional or conceptual point. Do not write the plan while one is open.**

## Phase 3 — Write the plan

`docs/plans/<feature-slug>.md`:

```markdown
# Feature name

## Context
What problem it solves and why now.

## Decisions confirmed with the user
| Topic | Decision | Why |
|-------|----------|-----|

## Design
Components, data flow, interfaces (ports, adapters, dashboard routes, storage), how it is deployed.
A small ASCII diagram if it helps. Concepts, not code.

## Scope
### Included
### Not included

## Affected areas
| Area | Impact |
|------|--------|
| domain/ (models, ports) | ... |
| application/ (use cases) | ... |
| infrastructure/ (adapters, web) | ... |
| database (SQLite schema, existing rows) | ... |
| site/, docs/ | ... |
| Docker / CI | ... |

## Implementation order
High-level steps. Foundations (ports, schema, tooling) first.

## Testing strategy
What is unit-tested, what is checked against real media in the test image, what needs a manual
check by the user (hardware acceleration on the NAS, the production library).

## Risks

## Refutation
The `refuter`'s objections (Phase 4) and how each was resolved, or why it stands.
```

The plan must be self-contained: someone without this conversation must understand it.

## Phase 4 — Refute

Launch the `refuter` subagent (`.claude/agents/refuter.md`) on the plan file. It tries to prove the
design wrong: assumptions against the real code and external systems, failure modes, edge cases,
simpler alternatives. For each objection: fix the plan, or answer it in `## Refutation` with the
reason it stands. Questions it raises that only the user can answer go to the user
(`AskUserQuestion`). Run it again after substantial changes, until it `HOLDS` or every remaining
objection is answered.

## Phase 5 — Approve

Present the plan (summary + path) with the refutation summary (what changed because of it). Iterate
until the user approves. Then create the feature branch from an up-to-date `master`
(`git-conventions`). Plans are local (`docs/plans/` is git-ignored): nothing to commit yet.

Continue straight to `/dev-2-tasks docs/plans/<feature-slug>.md` unless the user wants to stop.
