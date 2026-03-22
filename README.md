# mp3_to_m4b

Convert MP3 audiobook chapters into a single M4B file with embedded chapter markers. Includes a single-book converter and a bulk converter for processing an entire library.

## Requirements

- Python 3.7+
- `ffmpeg` and `ffprobe` installed and on PATH

```bash
# Debian/Ubuntu
apt install ffmpeg
```

---

## Scripts

### `mp3_to_m4b.py` — Single book

Converts all MP3 files in a folder into one M4B, with chapter markers derived from the individual filenames.

**Usage**

```bash
# Run from inside the book folder
cd "/srv/audiobooks/Author/Book Title"
python3 mp3_to_m4b.py

# Or pass the path explicitly
python3 mp3_to_m4b.py "/srv/audiobooks/Author/Book Title"

# Pass all metadata to skip prompts
python3 mp3_to_m4b.py "/srv/audiobooks/Author/Book Title" \
  --title "Book Title" \
  --artist "Author Name"
```

**Arguments**

| Argument | Default | Description |
|---|---|---|
| `folder` | current directory | Path to folder containing MP3 files |
| `--title` | folder name | Audiobook title (skips prompt if provided) |
| `--artist` | parent folder name | Author name (skips prompt if provided) |
| `--output` | `{folder}/{Artist} - {Title}.m4b` | Override the output file path entirely |
| `--bitrate` | `64k` | AAC audio bitrate |
| `--samplerate` | `22050` | Audio sample rate in Hz |
| `--force` | off | Convert even if an M4B already exists in the folder |
| `--yes` | off | Skip the "Proceed?" confirmation prompt |

**What it does**

1. Scans the folder for `.mp3` files and sorts them alphabetically
2. Reads each file's duration via `ffprobe`
3. Builds an FFmpeg concat filelist and an `FFMETADATA1` chapter file
4. Encodes a single AAC M4B with embedded title, artist, and chapter markers
5. Prompts to delete the source MP3 files (default: No)

**Output naming**

The M4B is written to the same folder as the source MP3s:
```
{folder}/{Artist} - {Title}.m4b
```

Title and artist default to the folder name and parent folder name respectively, and can be corrected at the prompt or via flags.

**Safety**

- If a `.m4b` already exists in the folder, the script aborts with a warning. Use `--force` to override.
- `--yes` skips only the "Proceed?" gate. It does **not** delete MP3s.
- MP3 deletion always requires an explicit `y` at the prompt.

---

### `mp3_to_m4b_bulk.py` — Whole library

Scans the hardcoded audiobook library root, discovers every unconverted book, and converts them one by one with a per-book interactive prompt.

The library root is hardcoded at the top of the file:

```python
AUDIOBOOKS_ROOT = "/srv/75ee9998-7bc6-483d-bab0-171ff2afd719/media/audiobooks"
```

**Usage**

```bash
# Interactive — confirm each book before converting
python3 mp3_to_m4b_bulk.py

# Unattended — convert everything without prompts
python3 mp3_to_m4b_bulk.py --yes
```

**Arguments**

| Argument | Default | Description |
|---|---|---|
| `--yes` | off | Skip all per-book prompts; convert unattended (no MP3 deletion) |
| `--bitrate` | `64k` | AAC audio bitrate |
| `--samplerate` | `22050` | Audio sample rate in Hz |

**Discovery logic**

The script walks the library tree and builds a job list before asking anything:

- **Skipped:** Any folder that already contains a `.m4b` file (and all its subdirectories)
- **Type A — direct:** A folder whose immediate contents include `.mp3` files → converts those files in alphabetical order
- **Type B — CD-merge:** A folder with no direct MP3s but with subdirectories named like `cd1`, `cd2`, `disc 1`, `Disc-3`, etc. → all MP3s across all CD subdirs are merged in disc order into one M4B, output into the parent folder
- **Passthrough:** Intermediate directories (e.g. series folders) with no MP3s and no CD subdirs are traversed silently

Supported CD/disc folder patterns (case-insensitive): `cd1`, `CD 2`, `disc3`, `disc_4`, `Disc-5`, etc.

**Metadata inference**

Artist and title are inferred from the path relative to `AUDIOBOOKS_ROOT`:
- **Artist** = first path component (e.g. `Dean Koontz`, `Star Wars`)
- **Title** = leaf folder name (e.g. `Watchers`, `01 - Darth Plagueis`)

**Per-book interactive prompt**

```
[3/47] Dean Koontz — Velocity
  Type:   CD-merge (64 MP3s)
  Folder: /srv/.../Dean Koontz/Velocity
  Output: Dean Koontz - Velocity.m4b
  Artist: Dean Koontz | Title: Velocity
  [Y] Convert  [n] Skip  [e] Edit  [q] Quit:
```

| Key | Action |
|---|---|
| `Y` or Enter | Convert the book, then prompt to delete MP3s |
| `n` | Skip this book, move to next |
| `e` | Edit the inferred title and/or artist before converting |
| `q` | Stop the bulk run; print a summary of any failures so far |

**Failure handling**

If `ffmpeg` fails on a book during `--yes` mode, the error is printed, that book is skipped, and processing continues. A summary of all failed books is printed at the end of the run.

---

## Library folder structure

The bulk script handles the following structures automatically:

```
audiobooks/
  Author Name/
    Book Title/                 ← Type A (direct MP3s)
      01 - Chapter One.mp3
      02 - Chapter Two.mp3
    Series Name/
      01 - First Book/          ← Type A (direct MP3s)
        track_01.mp3
  Author Name/
    Book With CDs/              ← Type B (CD-merge)
      cd1/
        track_01.mp3
      cd2/
        track_01.mp3
  Star Wars/
    Star Wars Series Name/      ← passthrough
      01 - Book Title/          ← Type A
        track_01.mp3
```

---

## Running tests

```bash
pip install pytest
pytest tests/ -v
```

Tests cover: M4B existence detection, delete prompt behaviour, CLI flag defaults, CD folder pattern matching, metadata inference, and all discovery edge cases (Type A, Type B, skip, passthrough). ffmpeg and ffprobe are not called in tests.

---

## Deploying to the server

```bash
scp mp3_to_m4b.py mp3_to_m4b_bulk.py root@<server-ip>:/usr/local/bin/
```

Both scripts are self-contained. `mp3_to_m4b_bulk.py` imports from `mp3_to_m4b.py`, so both files must be in the same directory (or both on `PATH`/`PYTHONPATH`).
