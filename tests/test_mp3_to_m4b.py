import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from unittest.mock import patch
from mp3_to_m4b import find_existing_m4b, prompt_delete_mp3s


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
