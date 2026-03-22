#!/usr/bin/env python3
"""
mp3_to_m4b.py - Convert a folder of MP3s to a single M4B with chapter markers.

Usage:
    python3 mp3_to_m4b.py "/path/to/mp3/folder"
    python3 mp3_to_m4b.py "/path/to/mp3/folder" --title "Book Title" --artist "Author Name"
"""

from __future__ import annotations

import subprocess
import os
import sys
import argparse
import tempfile
import shutil
import json


def prompt(label: str, default: str) -> str:
    value = input(f"{label} [{default}]: ").strip()
    return value if value else default


def find_existing_m4b(folder: str) -> str | None:
    """Return path of first .m4b found in folder, or None."""
    for f in os.listdir(folder):
        if f.lower().endswith('.m4b'):
            return os.path.join(folder, f)
    return None


def read_metadata_json(folder: str) -> tuple[str | None, str | None]:
    """
    Read title and artist from AudioBookShelf metadata.json.

    Checks {folder}/metadata.json first, then one level up.
    Returns (title, artist) — either may be None if missing/invalid.
    """
    folder = os.path.normpath(folder)

    def _parse(path: str) -> tuple[str | None, str | None]:
        try:
            with open(path) as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            return None, None

        raw_title = data.get('title')
        stripped_title = raw_title.strip() if isinstance(raw_title, str) else ''
        title = stripped_title or None

        authors = data.get('authors')
        artist = None
        if isinstance(authors, list) and authors:
            first = authors[0]
            stripped = first.strip() if isinstance(first, str) else ''
            artist = stripped if stripped else None

        return title, artist

    candidate = os.path.join(folder, 'metadata.json')
    if os.path.isfile(candidate):
        return _parse(candidate)

    parent_candidate = os.path.join(os.path.dirname(folder), 'metadata.json')
    if os.path.isfile(parent_candidate):
        return _parse(parent_candidate)

    return None, None


def prompt_delete_mp3s(files: list[str]) -> None:
    """Prompt user to delete source MP3 files. Default answer is No."""
    answer = input("Delete source MP3 files? [y/N]: ").strip().lower()
    if answer == 'y':
        for f in files:
            os.remove(f)
        print(f"  Deleted {len(files)} MP3 file(s).")


def get_duration_ms(filepath: str) -> int:
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=noprint_wrappers=1:nokey=1', filepath],
        capture_output=True, text=True
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(f"Could not read duration for: {filepath}")
    return int(float(result.stdout.strip()) * 1000)


def generate_filelist(files: list[str], tmp_dir: str) -> str:
    filelist_path = os.path.join(tmp_dir, 'filelist.txt')
    with open(filelist_path, 'w') as f:
        for filepath in files:
            escaped = filepath.replace("'", "'\\''")
            f.write(f"file '{escaped}'\n")
    return filelist_path


def generate_chapters(files: list[str], tmp_dir: str, title: str, artist: str) -> str:
    chapters_path = os.path.join(tmp_dir, 'chapters.txt')
    chapters = []
    start_ms = 0

    print(f"\nCalculating chapter durations for {len(files)} files...")
    for filepath in files:
        filename = os.path.basename(filepath)
        duration_ms = get_duration_ms(filepath)
        chapters.append((filename, start_ms, start_ms + duration_ms))
        start_ms += duration_ms
        print(f"  {filename}: {duration_ms/1000:.1f}s")

    with open(chapters_path, 'w') as f:
        f.write(';FFMETADATA1\n')
        f.write(f'title={title}\n')
        f.write(f'artist={artist}\n\n')
        for name, start, end in chapters:
            chapter_title = name.replace('.mp3', '').replace('.MP3', '')
            f.write('[CHAPTER]\n')
            f.write('TIMEBASE=1/1000\n')
            f.write(f'START={start}\n')
            f.write(f'END={end}\n')
            f.write(f'title={chapter_title}\n\n')

    total_min = start_ms / 1000 / 60
    print(f"\nTotal duration: {total_min:.1f} minutes ({len(chapters)} chapters)")
    return chapters_path


def convert(filelist: str, chapters: str, output_path: str, bitrate: str, samplerate: int) -> None:
    print(f"\nConverting to: {output_path}")
    cmd = [
        'ffmpeg', '-y',
        '-f', 'concat', '-safe', '0', '-i', filelist,
        '-i', chapters,
        '-map_metadata', '1',
        '-c:a', 'aac',
        '-b:a', bitrate,
        '-ar', str(samplerate),
        output_path
    ]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise RuntimeError("ffmpeg conversion failed.")
    print(f"\n[SUCCESS] Created: {output_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='Convert MP3 audiobook chapters to M4B with chapter markers.')
    parser.add_argument('folder', nargs='?', default=None,
                        help='Path to folder containing MP3 files (default: current directory)')
    parser.add_argument('--title', help='Audiobook title (skips prompt if provided)')
    parser.add_argument('--artist', help='Author name (skips prompt if provided)')
    parser.add_argument('--output', help='Override output file path entirely')
    parser.add_argument('--bitrate', default='64k', help='Audio bitrate (default: 64k)')
    parser.add_argument('--samplerate', default=22050, type=int,
                        help='Sample rate (default: 22050)')
    parser.add_argument('--force', action='store_true',
                        help='Convert even if an M4B already exists in the folder')
    parser.add_argument('--yes', action='store_true',
                        help='Skip confirmation prompt (does not trigger MP3 deletion)')
    return parser


def main():
    args = build_parser().parse_args()

    # Resolve folder path — default to current directory if not provided
    folder = os.path.abspath(args.folder if args.folder else os.getcwd())
    if not os.path.isdir(folder):
        print(f"[ERROR] Folder not found: {folder}")
        sys.exit(1)

    # Check if M4B already exists
    if not args.force:
        existing = find_existing_m4b(folder)
        if existing:
            print(f"[SKIP] M4B already exists: {os.path.basename(existing)}")
            print("Aborting. Use --force to overwrite.")
            sys.exit(0)

    # Auto-guess defaults from folder structure
    folder_name = os.path.basename(folder)
    parent_name = os.path.basename(os.path.dirname(folder))

    # Prompt user — skip prompt if flag was passed
    print("\n--- Audiobook Info ---")
    meta_title, meta_artist = read_metadata_json(folder)

    title  = args.title  or prompt("Title",  meta_title  or folder_name)
    artist = args.artist or prompt("Artist", meta_artist or parent_name)

    # Find and sort MP3s
    files = sorted([
        os.path.join(folder, f)
        for f in os.listdir(folder)
        if f.lower().endswith('.mp3')
    ])
    if not files:
        print(f"[ERROR] No MP3 files found in: {folder}")
        sys.exit(1)

    # Build output filename as "Artist - Title.m4b" inside source folder
    safe_artist = artist.replace('/', '-')
    safe_title  = title.replace('/', '-')
    default_output = os.path.join(folder, f"{safe_artist} - {safe_title}.m4b")
    output_path = args.output or default_output

    print(f"\n--- Summary ---")
    print(f"Title:    {title}")
    print(f"Artist:   {artist}")
    print(f"Files:    {len(files)} MP3s")
    print(f"Output:   {output_path}")
    print()

    if not args.yes:
        confirm = input("Proceed? [Y/n]: ").strip().lower()
        if confirm == 'n':
            print("Aborted.")
            sys.exit(0)

    # Work in a temp directory to keep things clean
    tmp_dir = tempfile.mkdtemp()
    try:
        filelist = generate_filelist(files, tmp_dir)
        chapters = generate_chapters(files, tmp_dir, title, artist)
        convert(filelist, chapters, output_path, args.bitrate, args.samplerate)
        if not args.yes:
            prompt_delete_mp3s(files)
    except RuntimeError as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)
    finally:
        shutil.rmtree(tmp_dir)


if __name__ == '__main__':
    main()

