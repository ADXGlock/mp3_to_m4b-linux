import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from unittest.mock import patch
from mp3_to_m4b import find_existing_m4b, prompt_delete_mp3s, read_metadata_json


def test_find_existing_m4b_returns_none_when_absent(tmp_book_dir):
    assert find_existing_m4b(tmp_book_dir) is None


def test_find_existing_m4b_returns_path_when_present(tmp_book_dir_with_m4b):
    result = find_existing_m4b(tmp_book_dir_with_m4b)
    assert result is not None
    assert result.endswith('.m4b')


def test_find_existing_m4b_case_insensitive(tmp_book_dir):
    open(os.path.join(tmp_book_dir, 'Something.M4B'), 'w').close()
    assert find_existing_m4b(tmp_book_dir) is not None


def test_prompt_delete_mp3s_deletes_on_yes(tmp_book_dir):
    files = [os.path.join(tmp_book_dir, f)
             for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    with patch('builtins.input', return_value='y'):
        prompt_delete_mp3s(files)
    remaining = [f for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    assert remaining == []


def test_prompt_delete_mp3s_keeps_files_on_no(tmp_book_dir):
    files = [os.path.join(tmp_book_dir, f)
             for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    original_count = len(files)
    with patch('builtins.input', return_value='n'):
        prompt_delete_mp3s(files)
    remaining = [f for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    assert len(remaining) == original_count


def test_prompt_delete_mp3s_keeps_files_on_enter(tmp_book_dir):
    """Empty input (just Enter) defaults to N — no deletion."""
    files = [os.path.join(tmp_book_dir, f)
             for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    original_count = len(files)
    with patch('builtins.input', return_value=''):
        prompt_delete_mp3s(files)
    remaining = [f for f in os.listdir(tmp_book_dir) if f.endswith('.mp3')]
    assert len(remaining) == original_count


import argparse
from mp3_to_m4b import build_parser


def test_yes_flag_is_false_by_default():
    parser = build_parser()
    args = parser.parse_args(['/some/folder'])
    assert args.yes is False


def test_yes_flag_sets_true():
    parser = build_parser()
    args = parser.parse_args(['/some/folder', '--yes'])
    assert args.yes is True


def test_force_flag_is_false_by_default():
    parser = build_parser()
    args = parser.parse_args(['/some/folder'])
    assert args.force is False


def _write_metadata(folder, data):
    with open(os.path.join(folder, 'metadata.json'), 'w') as f:
        json.dump(data, f)


def test_read_metadata_json_returns_title_and_artist(tmp_path):
    _write_metadata(str(tmp_path), {"title": "The Last Refuge", "authors": ["Ben Coes"]})
    title, artist = read_metadata_json(str(tmp_path))
    assert title == "The Last Refuge"
    assert artist == "Ben Coes"


def test_read_metadata_json_returns_none_none_when_absent(tmp_path):
    title, artist = read_metadata_json(str(tmp_path))
    assert title is None
    assert artist is None


def test_read_metadata_json_falls_back_to_parent(tmp_path):
    child = tmp_path / "CD 1"
    child.mkdir()
    _write_metadata(str(tmp_path), {"title": "Night Watch", "authors": ["Terry Pratchett"]})
    title, artist = read_metadata_json(str(child))
    assert title == "Night Watch"
    assert artist == "Terry Pratchett"


def test_read_metadata_json_returns_first_author_only(tmp_path):
    _write_metadata(str(tmp_path), {"title": "Book", "authors": ["Author A", "Author B"]})
    _, artist = read_metadata_json(str(tmp_path))
    assert artist == "Author A"


def test_read_metadata_json_returns_none_artist_when_authors_empty(tmp_path):
    _write_metadata(str(tmp_path), {"title": "Book", "authors": []})
    title, artist = read_metadata_json(str(tmp_path))
    assert title == "Book"
    assert artist is None


def test_read_metadata_json_returns_none_artist_when_authors_not_a_list(tmp_path):
    _write_metadata(str(tmp_path), {"title": "Book", "authors": "Ben Coes"})
    title, artist = read_metadata_json(str(tmp_path))
    assert title == "Book"
    assert artist is None


def test_read_metadata_json_strips_whitespace(tmp_path):
    _write_metadata(str(tmp_path), {"title": "  Book  ", "authors": ["  Ben Coes  "]})
    title, artist = read_metadata_json(str(tmp_path))
    assert title == "Book"
    assert artist == "Ben Coes"


def test_read_metadata_json_returns_none_for_whitespace_only_title(tmp_path):
    _write_metadata(str(tmp_path), {"title": "   ", "authors": ["Ben Coes"]})
    title, artist = read_metadata_json(str(tmp_path))
    assert title is None
    assert artist == "Ben Coes"


def test_read_metadata_json_returns_none_for_malformed_json(tmp_path):
    with open(os.path.join(str(tmp_path), 'metadata.json'), 'w') as f:
        f.write("not valid json {{{")
    title, artist = read_metadata_json(str(tmp_path))
    assert title is None
    assert artist is None


def test_read_metadata_json_returns_partial_when_title_missing(tmp_path):
    _write_metadata(str(tmp_path), {"authors": ["Ben Coes"]})
    title, artist = read_metadata_json(str(tmp_path))
    assert title is None
    assert artist == "Ben Coes"


def test_read_metadata_json_folder_wins_over_parent(tmp_path):
    child = tmp_path / "CD 1"
    child.mkdir()
    _write_metadata(str(tmp_path), {"title": "Parent Title", "authors": ["Parent Author"]})
    _write_metadata(str(child), {"title": "Child Title", "authors": ["Child Author"]})
    title, artist = read_metadata_json(str(child))
    assert title == "Child Title"
    assert artist == "Child Author"
