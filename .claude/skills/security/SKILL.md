---
name: security
description: Security model of synology-photos-video-enhancer (dashboard login and session, headers, secrets, media and command handling, image) and the checklist to run before committing. Use before any commit that touches the dashboard, authentication, user input, file paths, FFmpeg command building, dependencies or deployment.
---

# Security

The repository is **public**. Never commit hosts, IPs, user names, paths of the production NAS or
details of an open weakness; open findings live outside the repo until they are fixed.

## The model — keep it intact

| Area | What is in place | Where |
|---|---|---|
| Login | One user (`WEB_USER` / `WEB_PASSWORD`), compared with `secrets.compare_digest` on both fields | `infrastructure/web/auth.py` |
| Session | Starlette `SessionMiddleware`, signed cookie with `WEB_SECRET_KEY`, `SameSite=Lax`, `Secure` when `WEB_COOKIE_SECURE=true` (behind HTTPS) | `infrastructure/web/app.py` |
| Secrets | The app refuses to start when `WEB_PASSWORD` or `WEB_SECRET_KEY` is missing or empty; `.env` is git-ignored | `infrastructure/config/config.py` |
| Access | HTML routes depend on `html_require_session` (redirect to `/login`), JSON routes on `require_session` (401); `/login` and `/healthz` are public by design | `controllers/dashboard/` |
| Headers | `nosniff` on every response; on HTML, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, CSP `default-src 'self'; script-src 'self'` (no inline scripts) | `infrastructure/web/security_headers.py` |
| FFmpeg | Commands are argument lists (`subprocess` without a shell); codec, bitrate and resolution come from domain enums, never free text | `infrastructure/transcoder/` |
| Media | The app reads the library and writes only Synology's preview file in `@eaDir`; originals are never modified | `infrastructure/filesystem/`, use cases |
| Transport | HTTP on :9200; HTTPS and HSTS are the reverse proxy's job (Synology DSM) | — |

## Checklist for every change

### Secrets
- [ ] No secret in code, tests, fixtures, commits, logs or task evidence. Test values are obviously fake.
- [ ] New secrets come from the environment, documented in `env.example` (placeholder) and
      `docs/configuration.md`, and are checked at startup.

### Input
- [ ] Every form field and query parameter has a type and a range or an enum (Pydantic, `Form`, `Query`).
- [ ] No raw SQL built from input; SQLAlchemy expressions or bound parameters only.
- [ ] No input reaches a shell, an FFmpeg argument that is not an enum value, or a filesystem path
      outside the media root.
- [ ] Data read from the library (`SYNOINDEX_MEDIA_INFO`, file names, ffprobe output) is untrusted:
      parsed defensively, never interpolated into a command string.

### Access
- [ ] Every new dashboard route has a session dependency; tests for the unauthenticated case.
- [ ] New state-changing routes are POST, so the `SameSite=Lax` cookie is not sent on cross-site requests.

### Data exposure
- [ ] Templates autoescape (Jinja default); `|safe` only on our own i18n strings, never on data from
      the library, the DB or the request.
- [ ] Logs carry paths and ids, never the password, the secret key or session contents.

### Dependencies and deployment
- [ ] New dependencies are necessary, maintained and pinned with `~=` in `requirements.txt`.
- [ ] Headers, CSP and the session settings unchanged unless the change is the point — then justified.

## How to apply

Read `git diff` line by line against the checklist. If something is uncertain, ask before committing.
Accepted risks are written next to the code and in the task file.
