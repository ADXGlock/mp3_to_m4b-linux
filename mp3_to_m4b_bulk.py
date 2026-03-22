#!/usr/bin/env python3
"""
mp3_to_m4b_bulk.py - Batch convert all MP3 audiobook folders to M4B.

Scans the hardcoded audiobook library root, discovers all unconverted books
(including CD-split books), and converts them one by one.

Usage:
    python3 mp3_to_m4b_bulk.py
    python3 mp3_to_m4b_bulk.py --yes
"""

from __future__ import annotations

import os
import re
import sys
import argparse
import tempfile
import shutil

from mp3_to_m4b import (
    get_duration_ms,
    generate_filelist,
    generate_chapters,
    convert,
    find_existing_m4b,
    prompt_delete_mp3s,
    read_metadata_json,
)

AUDIOBOOKS_ROOT = "/srv/75ee9998-7bc6-483d-bab0-171ff2afd719/media/audiobooks"

_CD_PATTERN = re.compile(r'^(cd|disc)[\s_-]?\d+$', re.IGNORECASE)


def is_cd_folder(name: str) -> bool:
    """Return True if the folder name looks like a CD/disc subdirectory."""
    return bool(_CD_PATTERN.match(name))


def _disc_number(name: str) -> int:
    """Extract the numeric disc number from a CD folder name."""
    match = re.search(r'\d+', name)
    return int(match.group()) if match else 0


def infer_metadata(job_folder: str, root: str) -> tuple[str, str]:
    """
    Infer artist and title from path relative to root.
    artist = first path component after root
    title  = leaf folder name
    """
    rel = os.path.relpath(job_folder, root)
    parts = rel.split(os.sep)
    artist = parts[0]
    title = parts[-1]
    return artist, title


def discover_jobs(root: str) -> list[dict]:
    """
    Walk root recursively and return a list of conversion jobs.

    Each job is a dict with keys:
      type   : 'A' (direct MP3s) or 'B' (CD-merge)
      folder : absolute path to the book's parent directory
      files  : sorted list of absolute MP3 paths to convert
    """
    jobs = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()  # deterministic traversal order

        mp3s = sorted([f for f in filenames if f.lower().endswith('.mp3')])
        m4bs = [f for f in filenames if f.lower().endswith('.m4b')]

        # Skip entirely if already converted
        if m4bs:
            dirnames.clear()
            continue

        cd_subdirs = sorted(
            [d for d in dirnames if is_cd_folder(d)],
            key=_disc_number
        )

        if mp3s:
            # Type A: direct MP3 folder
            if cd_subdirs:
                print(f"[WARN] Mixed folder (MP3s + CD subdirs), treating as Type A: {dirpath}")
            jobs.append({
                'type': 'A',
                'folder': dirpath,
                'files': [os.path.join(dirpath, f) for f in mp3s],
            })
            # Remove CD subdirs from traversal to avoid double-counting
            for d in cd_subdirs:
                dirnames.remove(d)
            # Non-CD subdirs still traversed (e.g. Radio Drama subfolders)
            continue

        if cd_subdirs:
            # Type B: CD-merge folder
            all_files = []
            for cd_dir in cd_subdirs:
                cd_path = os.path.join(dirpath, cd_dir)
                cd_mp3s = sorted([
                    os.path.join(cd_path, f)
                    for f in os.listdir(cd_path)
                    if f.lower().endswith('.mp3')
                ])
                all_files.extend(cd_mp3s)

            if all_files:
                jobs.append({
                    'type': 'B',
                    'folder': dirpath,
                    'files': all_files,
                })

            # Remove CD subdirs — already handled
            for d in cd_subdirs:
                dirnames.remove(d)
        # else: passthrough — recurse continues into remaining subdirs

    return jobs


def run_job(job: dict, title: str, artist: str,
            bitrate: str, samplerate: int, yes: bool) -> bool:
    """
    Convert a single job. Returns True on success, False on failure.
    On success (and not --yes), prompts about deleting source MP3s.
    """
    safe_artist = artist.replace('/', '-')
    safe_title = title.replace('/', '-')
    output_path = os.path.join(job['folder'], f"{safe_artist} - {safe_title}.m4b")

    tmp_dir = tempfile.mkdtemp()
    try:
        filelist = generate_filelist(job['files'], tmp_dir)
        chapters = generate_chapters(job['files'], tmp_dir, title, artist)
        convert(filelist, chapters, output_path, bitrate, samplerate)
    except RuntimeError as e:
        print(f"  [FAILED] {e}")
        return False
    finally:
        shutil.rmtree(tmp_dir)

    if not yes:
        prompt_delete_mp3s(job['files'])
    return True


def main():
    parser = argparse.ArgumentParser(
        description='Batch convert MP3 audiobook folders to M4B.')
    parser.add_argument('--yes', action='store_true',
                        help='Skip all prompts; convert unattended (no MP3 deletion)')
    parser.add_argument('--bitrate', default='64k',
                        help='Audio bitrate (default: 64k)')
    parser.add_argument('--samplerate', default=22050, type=int,
                        help='Sample rate (default: 22050)')
    args = parser.parse_args()

    root = AUDIOBOOKS_ROOT
    if not os.path.isdir(root):
        print(f"[ERROR] Audiobooks root not found: {root}")
        sys.exit(1)

    print(f"Scanning: {root}\n")
    jobs = discover_jobs(root)

    if not jobs:
        print("No unconverted audiobooks found.")
        sys.exit(0)

    print(f"Found {len(jobs)} book(s) to convert.\n")

    failed = []

    for idx, job in enumerate(jobs, 1):
        meta_title, meta_artist = read_metadata_json(job['folder'])
        path_artist, path_title = infer_metadata(job['folder'], root)
        artist = meta_artist or path_artist
        title  = meta_title  or path_title
        file_count = len(job['files'])
        job_type = 'CD-merge' if job['type'] == 'B' else 'direct'
        safe_artist = artist.replace('/', '-')
        safe_title = title.replace('/', '-')
        output_name = f"{safe_artist} - {safe_title}.m4b"

        print(f"[{idx}/{len(jobs)}] {artist} — {title}")
        if meta_title or meta_artist:
            meta_src = []
            if meta_title:
                meta_src.append(f"Title: {title}")
            if meta_artist:
                meta_src.append(f"Artist: {artist}")
            print(f"  [meta] {' | '.join(meta_src)}")
        print(f"  Type:   {job_type} ({file_count} MP3s)")
        print(f"  Folder: {job['folder']}")
        print(f"  Output: {output_name}")
        print(f"  Artist: {artist} | Title: {title}")

        if args.yes:
            success = run_job(job, title, artist, args.bitrate, args.samplerate, yes=True)
            if not success:
                failed.append(job['folder'])
            print()
            continue

        while True:
            choice = input("  [Y] Convert  [n] Skip  [e] Edit  [q] Quit: ").strip().lower()
            if choice in ('', 'y'):
                success = run_job(job, title, artist, args.bitrate, args.samplerate, yes=False)
                if not success:
                    failed.append(job['folder'])
                break
            elif choice == 'n':
                print("  Skipped.\n")
                break
            elif choice == 'e':
                new_title = input(f"  Title [{title}]: ").strip()
                new_artist = input(f"  Artist [{artist}]: ").strip()
                title = new_title if new_title else title
                artist = new_artist if new_artist else artist
                output_name = f"{artist.replace('/', '-')} - {title.replace('/', '-')}.m4b"
                print(f"  Updated — Artist: {artist} | Title: {title} | Output: {output_name}")
            elif choice == 'q':
                print("Quitting.")
                if failed:
                    print(f"\nFailed books ({len(failed)}):")
                    for f in failed:
                        print(f"  {f}")
                sys.exit(0)
        print()

    print(f"\nDone. {len(jobs) - len(failed)}/{len(jobs)} book(s) converted successfully.")
    if failed:
        print(f"\nFailed books ({len(failed)}):")
        for f in failed:
            print(f"  {f}")


if __name__ == '__main__':
    main()
