---
name: architecture
description: Architecture of synology-photos-video-enhancer (hexagonal Python app that transcodes Synology Photos videos, with an embedded FastAPI dashboard) and the checks to run before implementing a feature or fix. Use at the start of any feature or fix, before writing code.
---

# Architecture

`src/README.md` describes every module and the data flow; this skill holds the rules and the
checklist. Read both before changing structure.

## The system

```
Synology Photos library (/media)                       SQLite (/data/transcodings.db)
  <album>/video.mp4                                           ▲
  <album>/@eaDir/video.mp4/SYNOINDEX_MEDIA_INFO               │
  <album>/@eaDir/video.mp4/SYNOPHOTO_FILM_H.mp4  ◄── output   │
        │                                                     │
        ▼                                                     │
  scheduler loop (main thread) ── ProcessVideosUseCase ───────┤
                                     └─ FFmpeg (jellyfin-ffmpeg 8: QSV / VAAPI / software)
  dashboard thread (uvicorn, :9200) ── FastAPI + Jinja ───────┘
```

- **One container, one process, two threads.** `main.py` is the composition root: it builds every
  adapter, starts the dashboard in a thread (`infrastructure/web/server.py`), then runs the
  `schedule` loop. Both threads share the SQLite database; keep writes short and transactional.
- **One instance per library.** Nothing coordinates two containers on the same media; don't design
  for it without raising it.
- **Output is Synology's own preview file** (`SYNOPHOTO_FILM_H.mp4`) so Synology Photos plays the
  enhanced version. The original video is never modified.
- **Multi-arch image** (amd64, arm64). Hardware paths differ per arch; software is the fallback.

## Layers (`src/`)

| Layer | Holds | May import |
|---|---|---|
| `domain/` | models (Pydantic), ports (ABCs), constants, pure parsers (`parsers/synoindex_media_info.py`) | the standard library and Pydantic only |
| `application/` | use cases: process videos, re-transcode, settings, dashboard stats | `domain` |
| `infrastructure/` | adapters: `db/` (SQLAlchemy), `transcoder/` (FFmpeg command builders), `metadata/` (SYNOINDEX + ffprobe, chained), `filesystem/`, `hardware/`, `config/`, `web/` (FastAPI app, auth, headers, i18n, templates) | `domain`, third-party libraries |
| `controllers/` | entry points: the main controller and the dashboard routers | `application`, `domain`, `infrastructure.web` |
| `main.py` | composition root: the only place that wires concrete adapters into use cases | everything |

`src/scripts/` holds one-off maintenance tools (e.g. `repair_transcoding_metadata.py`); they reuse
the adapters, never duplicate them.

## Before implementing — checklist

- [ ] I know which layer the code belongs to; the import direction above holds (`grep` the new
      imports).
- [ ] New I/O goes behind a port in `domain/ports/` with an adapter in `infrastructure/`; use cases
      receive it by injection from `main.py`.
- [ ] I searched for an existing helper (`domain/constants/`, `infrastructure/utils.py`, the
      metadata readers, the transcoder factory).
- [ ] Metadata: `SYNOINDEX_MEDIA_INFO` is length-prefixed — parse it with the domain parser, never by
      splitting on whitespace (paths have spaces). ffprobe is the fallback reader.
- [ ] Transcoding: a change to a command shape is covered for software, QSV and VAAPI builders;
      the hardware ones are marked for a NAS check (`NEEDS USER`).
- [ ] Database: there are no migrations — `create_tables` only runs on an empty database. A schema
      change must say how existing installations get it (and `docs/upgrading.md`), keep their rows
      readable, and be documented in `docs/sqlite-schema.md`.
- [ ] Dashboard: routes depend on `html_require_session` / `require_session`; every new string exists
      in `en`, `es` and `gl` (`infrastructure/web/i18n/`).
- [ ] Configuration: new environment variables go through `infrastructure/config/config.py`,
      `env.example` and `docs/configuration.md`; settings editable in the dashboard go through the
      settings repository instead.
- [ ] No abstraction without a second real use (YAGNI); functions over 30 lines get split.

## Red flags — stop and discuss

A third-party import in `domain/` or `application/`; a use case constructing its own adapters; a
second database or a cache; touching the original video files; a background thread outside
`main.py`; disabling a security header or the session check to make something work.

Document significant decisions in the plan or task file.
