# MEMORY — synology-photos-video-enhancer

Project knowledge not derivable from the code. Conventions live in `CLAUDE.md` and `.claude/skills/`;
how to maintain this file is in the `memory-conventions` skill.

## Architecture decisions

- **Slow-motion passthrough defect is accepted, do not re-open it.** Since v4.3.0 (#44), sources whose
  frame timestamps are not on a regular grid (~1% of a library, mostly phone slow-motion) leave the
  `-fps_mode passthrough` branch with duplicate presentation timestamps: they play, seeking may be
  rough. `-enc_time_base -1` fixes it on libx264 but not on QSV (the NAS path) and perturbs the exact
  NTSC case; detecting it needs a packet read per video. Judged disproportionate (2026-07). Also known
  and not scheduled: some constant-cadence sources are classified variable and skip the frame-rate
  reduction; the fix would read `avg_frame_rate` in `FFprobeMetadataReader._framerate` when it
  disagrees with `r_frame_rate`. **Why it matters**: the original investigation overran badly for a
  cosmetic issue — size the effort to the symptom.
- **`r_frame_rate` is FFmpeg's timing grid, not a declared rate.** A 600 Hz value is correct for
  variable-cadence sources, not a broken header.

## Gotchas

- **`SYNOINDEX_MEDIA_INFO` is a length-prefixed Boost archive.** Every string, the media path
  included, is `<byte_length> <content>`; splitting on whitespace shifted every field after a path
  with spaces (fixed in #41, damaged rows repaired with `src/scripts/repair_transcoding_metadata.py`,
  #42). Any new field read from it goes through the domain parser, never a `split()`.
- **On DSM, any `chmod` discards a file's ACL**, even to the mode it already has, and so does
  `shutil.copystat`. New files inherit the right ACL from `@eaDir` and `chown` keeps it (measured on the
  NAS, 2026-12). v4.4.2 lost the ACL of every preview it replaced; only a NAS check can catch this.
- **Lint gate is `E4,E7,E9,F`, not bare `ruff check`.** There is no ruff config and no CI lint step.
  Current ruff defaults are much wider (~190 pre-existing style findings), and `ruff format --check`
  would rewrite most files: the repo has never been format-clean. `make lint` is the gate; format only
  the files a change touches, and treat repo-wide drift as a separate decision.
- **The root `pytest.ini` does not reach the test container** (only `src/` and selected paths are
  mounted at `/app`), so settings added there have no effect in `make test` or CI.

## Environment

- **Hardware transcoding (QSV / VAAPI) can only be validated on the NAS.** The dev host's Intel device
  fails device creation under both jellyfin-ffmpeg 7 and 8 (driver limit, not a regression), so only
  the software path runs locally. A hardware check means loading a test image onto the production NAS,
  which needs the user's explicit approval each time; run the canary from that image, never by exec'ing
  into the production container, and remove the image afterwards.
- **QSV on jellyfin-ffmpeg 8 is validated** (2026-09, #46): QSV CFR, QSV passthrough, VAAPI and software
  all give exact `30000/1001` output, and `vpp_qsv=framerate=30000/1001` is accepted. The
  `PENDING HARDWARE VERIFICATION (T023)` comment in `ffmpeg_transcoder.py` is therefore stale.
