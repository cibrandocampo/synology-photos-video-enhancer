# Synology Metadata (`SYNOINDEX_MEDIA_INFO`)

When Synology Photos indexes a video it writes a sidecar metadata file next to it, inside the hidden `@eaDir`
directory:

```
<directory>/@eaDir/<filename>/SYNOINDEX_MEDIA_INFO
```

Synology writes one for the original video **and** one for every derived file it generates. The transcoded stream it
produces lives at `<directory>/@eaDir/<filename>/SYNOPHOTO_FILM_H.mp4`, and its own index therefore sits one level
deeper:

```
<directory>/@eaDir/<filename>/@eaDir/SYNOPHOTO_FILM_H.mp4/SYNOINDEX_MEDIA_INFO
```

This application reads these files instead of probing every video with `ffprobe` on every cycle. See
[Why this format is worth reading](#why-this-format-is-worth-reading) for the second, less obvious reason.

## File structure

The file is a [Boost serialization](https://www.boost.org/doc/libs/release/libs/serialization/) **text archive**.
Three lines:

| Line | Content |
|------|---------|
| 1 | Archive header: `22 serialization::archive <version> 0 0 0 0 2 1 1` |
| 2 | The media record — everything this application reads |
| 3 | Trailing archive data (thumbnail geometry and flags) |

Archive versions **17** and **19** have both been observed in production, with identical field positions. The
version must not be assumed or used to select a layout.

## The encoding rule that matters

Fields are separated by single spaces, but the archive is **not** a whitespace-separated record. Strings are
serialised as a length prefix followed by the content:

```
<byte_length> <content>
```

Line 2 contains one such string that varies in width: the absolute path of the media file.

```
0 0 0 0 83 /volume1/photo/PhotoLibrary/2021/08/@eaDir/20210807_212052.mp4/SYNOPHOTO_FILM_H.mp4 0  0 …
          ▲  ▲
          │  └── exactly 83 bytes of path, then a separator space
          └───── declared length of the string that follows
```

Two properties of that length are easy to get wrong and both were verified against production files:

- **It counts bytes, not characters.** A path containing `Cumpleaños` is one byte longer than it is long in
  characters. Slicing by characters overshoots the separator.
- **It is the only reliable delimiter.** Paths legitimately contain spaces, so the field cannot be recovered by
  counting tokens.

Empty strings appear as a length of `0` followed by nothing, which is why line 2 contains runs of double spaces
(`0  0  0`). They must be preserved when copying a record into a test fixture.

## Field positions

Once the path is treated as a single token, the fields this application reads sit at fixed positions, declared in
`src/domain/constants/synology.py`:

| Index | Field | Example |
|-------|-------|---------|
| 4 | Declared byte length of the path | `83` |
| 5 | Media path (one logical field, any number of spaces) | `/volume1/photo/…` |
| 31 | Duration in seconds | `8.000000000e+00` |
| 32 | Audio bitrate | `256044` |
| 33 | Total bitrate | `5607669` |
| 34 | Video bitrate | `5342923` |
| 35 | Framerate numerator | `30000` |
| 36 | Framerate denominator | `1001` |
| 37 | Audio sample rate | `48000` |
| 38 | Audio channels | `2` |
| 39 | Width | `720` |
| 40 | Height | `1280` |
| 41 | File size in bytes | `6097640` |
| 47 | Video codec | `h264` |
| 49 | Container format | `mp4` |
| 53 | Audio codec | `aac_lc` |

The three timestamps occupying indices 22–30 are each written as `19 YYYY-MM-DD HH:MM:SS` — a length-prefixed string
whose content contains one space, so each consumes three tokens. That shape is constant, which is why fixed indices
work for everything except the path.

### The framerate is a rational, not a number

Positions 35 and 36 are a numerator and a denominator, and reading 35 alone is wrong for a large part of a real
library. An NTSC video stores `30000 1001`; taken as a single field it reads as 30000 fps, and taken as a rounded
integer it reads as 30 rather than 29.97. Measured across the production library, **1044 of 2523 indexed videos
(41%) carry a fractional rate**, dominated by `30000/1001` (29.97) and `60000/1001` (59.94).

A denominator of zero or a missing one is rejected rather than defaulted, because a rate is either known exactly or
not known at all.

## What the index cannot tell you

The index stores a single, **nominal** frame rate. A constant 30 fps video and a variable-rate one — a screen
recording, or a phone clip that drops frames while still — both record `30 1`. Nothing in the record distinguishes
them.

That distinction now changes the output: constant sources get a chosen target rate, variable ones are re-encoded at
their own cadence. Only `ffprobe` can supply it, by comparing the nominal rate (`r_frame_rate`) against the measured
mean (`avg_frame_rate`). **This is why source videos are probed first and the index is consulted as the fallback**,
reversing the earlier order.

## Why this format is still worth reading

The index remains the fallback rather than being dropped, for two reasons:

1. **It is already on disk.** No subprocess is needed, and it answers for files `ffprobe` cannot open at all —
   a permissions problem on the host, or a container that has no read access to the media tree.
2. **It stores display geometry, with rotation already applied.** A portrait iPhone clip is recorded as
   `1080 1920`. `ffprobe` reports the *coded* geometry — `width=1920 height=1080` — and carries the orientation
   separately as stream side data (`rotation=-90`). Any consumer of `ffprobe` output must apply that swap itself or
   it will treat the video as landscape.

The probing cost is bounded: metadata is read only for videos not already recorded as `completed`, or as
`not_required` and still without a preview, so it is one subprocess per *new* video, not one per video per cycle.

The index is never used to measure a file this application has just written — its record of that file still
describes the version that was overwritten.

## The failure mode this parser prevents

Until 2026-07, the parser split line 2 on whitespace and indexed the positions above directly. Every space inside the
media path shifted all subsequent fields one position to the right:

| Spaces in path | Index 39 (width) actually read | Index 40 (height) actually read | Stored resolution |
|----------------|-------------------------------|--------------------------------|-------------------|
| 0 | width | height | correct |
| 1 | audio channels | width | `2x1280` |
| 2 | audio sample rate | audio channels | `44100x2` |

A production audit on 2026-07-25 found 42 affected rows out of 1356 completed transcodings. The damage was not
limited to the stored string: the same misaligned fields drove orientation, framerate and channel-count decisions,
producing 13 vertical videos encoded at 404x720 instead of 720x1280, two videos upscaled from 1080p to 2274x1280,
two downmixed from stereo to mono, and 25 fps sources re-encoded at 30 fps.

`SynoIndexMediaInfo` (`src/domain/parsers/synoindex_media_info.py`) slices the path out by its declared byte length
before tokenising, so the positions hold regardless of the path. It also applies a plausibility gate — geometry
within 16–16384 px, framerate within 1–1000 fps — and reports failure rather than returning an impossible record. A
width of `44100` is rejected at the parser and the caller falls back to `ffprobe`.

## Test fixtures

`tests/fixtures/synoindex/` holds anonymised copies of real production records. Names are replaced; the byte layout
that matters is preserved exactly — space count, multibyte characters, declared lengths, field values and archive
version.

| Fixture | Reproduces |
|---------|-----------|
| `no_spaces.txt` | Baseline, unaffected by the defect (v19) |
| `one_space.txt` | The `2x1280` corruption (v19) |
| `two_spaces.txt` | A mono source record, shifted by two positions (v19) |
| `two_spaces_transcoded.txt` | The exact `44100x2` value stored 40 times in production (v19) |
| `accented_path.txt` | Byte-versus-character slicing: 76 bytes, 75 characters (v17) |

`tests/domain/test_synoindex_media_info.py` asserts both directions for each: that a naive whitespace split
reproduces the historical corruption, and that the parser does not.

## Repairing records damaged before the fix

> **Scope and lifetime.** This tooling exists for databases written by version 4.2.2 or earlier, where the
> parsing defect described above was active. It is single-use: once a database has been repaired, and once
> no installation is upgrading from an affected version, the script and the
> `VideoRepository.update_transcoded_metadata` method that exists only to serve it can both be removed.
> Nothing else in the application calls them.

Fixing the parser stops new damage; it does not undo what is already stored. Two distinct problems remain in a
database that was written by the old code, and they cost very different things to repair:

| Problem | What is wrong | Repair |
|---------|---------------|--------|
| The file was encoded with parameters derived from shifted fields | The video itself: wrong orientation, framerate or channel count | Re-encode |
| The row describes a file that was already replaced | Only `transcoded_video_resolution` and `transcoded_video_codec` | Update the row |

`src/scripts/repair_transcoding_metadata.py` measures every `completed` record and tells the two apart. It probes
the produced file, reads the source through the same reader chain the application uses, computes the height the
current settings would produce, and classifies:

| Classification | Meaning | Action under `--apply` |
|----------------|---------|------------------------|
| `OK` | The file matches expectations and the row matches the file | none |
| `NEEDS_REENCODE` | The produced height is not what the settings would produce | reset the row to `pending` |
| `NEEDS_ROW_UPDATE` | The file is right, the stored values are stale | write the measured resolution and codec |
| `MISSING` | The output file no longer exists | none |
| `UNREADABLE` | The file exists but cannot be probed, usually a permission | none |
| `SOURCE_UNKNOWN` | The source metadata cannot be determined | none |

The last three are reported and left alone deliberately. Repairing a record whose inputs cannot be measured would
be the same guessing that caused the incident.

### Prerequisite

**The fixed pipeline must already be deployed.** Resetting a record to `pending` makes the next processing cycle
re-encode it; doing that while the old parser is running reproduces the original damage exactly.

### Procedure

```bash
# 1. Dry run. Writes nothing; review the summary before going further.
docker exec synology-photos-video-enhancer \
  python /app/scripts/repair_transcoding_metadata.py --verbose

# 2. Optionally rehearse on a handful of records first.
docker exec synology-photos-video-enhancer \
  python /app/scripts/repair_transcoding_metadata.py --apply --limit 5

# 3. Apply to everything.
docker exec synology-photos-video-enhancer \
  python /app/scripts/repair_transcoding_metadata.py --apply
```

Dry run is the default: `--apply` is the only thing that opens a write. The summary reports how many records would
be queued for re-encoding, which is the amount of work being handed to the next cycle.

Row updates take effect immediately. Re-encodes do not: the records sit at `pending` until the scheduler runs, and
each one then costs a full transcode. Back up `transcodings.db` before step 3 if the database matters more than the
few seconds it takes.
