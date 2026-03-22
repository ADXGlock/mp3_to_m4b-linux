import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mp3_to_m4b_bulk import is_cd_folder, infer_metadata, discover_jobs
from mp3_to_m4b import read_metadata_json


# --- is_cd_folder ---

def test_is_cd_folder_matches_cd1():
    assert is_cd_folder('cd1') is True

def test_is_cd_folder_matches_CD2_uppercase():
    assert is_cd_folder('CD2') is True

def test_is_cd_folder_matches_disc3():
    assert is_cd_folder('disc3') is True

def test_is_cd_folder_matches_cd_space_1():
    assert is_cd_folder('cd 1') is True

def test_is_cd_folder_matches_disc_underscore_2():
    assert is_cd_folder('disc_2') is True

def test_is_cd_folder_matches_CD_hyphen_4():
    assert is_cd_folder('CD-4') is True

def test_is_cd_folder_rejects_normal_folder():
    assert is_cd_folder('Chapter One') is False

def test_is_cd_folder_rejects_alt_version():
    assert is_cd_folder('Alt version') is False

def test_is_cd_folder_rejects_radio_drama():
    assert is_cd_folder('34.2-Return Of The Jedi Radio Drama') is False


# --- infer_metadata ---

def test_infer_metadata_author_title(tmp_path):
    folder = str(tmp_path / 'Dean Koontz' / 'Watchers')
    artist, title = infer_metadata(folder, str(tmp_path))
    assert artist == 'Dean Koontz'
    assert title == 'Watchers'

def test_infer_metadata_author_series_title(tmp_path):
    folder = str(tmp_path / 'Matthew Reilly' / 'Jack West Jr Series' /
                 '1 - Seven Deadly Wonders')
    artist, title = infer_metadata(folder, str(tmp_path))
    assert artist == 'Matthew Reilly'
    assert title == '1 - Seven Deadly Wonders'

def test_infer_metadata_star_wars(tmp_path):
    folder = str(tmp_path / 'Star Wars' / 'Star Wars Darth Bane Series' /
                 '1 - Darth Bane Path of Destruction')
    artist, title = infer_metadata(folder, str(tmp_path))
    assert artist == 'Star Wars'
    assert title == '1 - Darth Bane Path of Destruction'


# --- discover_jobs ---

def test_discover_jobs_finds_type_a(tmp_audiobooks_root):
    jobs = discover_jobs(tmp_audiobooks_root)
    type_a = [j for j in jobs if j['type'] == 'A']
    folders = [j['folder'] for j in type_a]
    assert any('Watchers' in f for f in folders)

def test_discover_jobs_finds_type_b(tmp_audiobooks_root):
    jobs = discover_jobs(tmp_audiobooks_root)
    type_b = [j for j in jobs if j['type'] == 'B']
    folders = [j['folder'] for j in type_b]
    assert any('Velocity' in f for f in folders)

def test_discover_jobs_skips_already_converted(tmp_audiobooks_root):
    jobs = discover_jobs(tmp_audiobooks_root)
    folders = [j['folder'] for j in jobs]
    assert not any('Temple' in f for f in folders)

def test_discover_jobs_traverses_passthrough_dirs(tmp_audiobooks_root):
    jobs = discover_jobs(tmp_audiobooks_root)
    folders = [j['folder'] for j in jobs]
    assert any('Seven Deadly Wonders' in f for f in folders)

def test_discover_jobs_type_b_files_ordered_by_disc_then_filename(tmp_audiobooks_root):
    jobs = discover_jobs(tmp_audiobooks_root)
    velocity = next(j for j in jobs if 'Velocity' in j['folder'])
    files = velocity['files']
    # cd1 file should come before cd2 file
    cd1_idx = next(i for i, f in enumerate(files) if 'cd1' in f.lower())
    cd2_idx = next(i for i, f in enumerate(files) if 'cd2' in f.lower())
    assert cd1_idx < cd2_idx


# --- metadata resolution (mirrors main() logic) ---

def test_metadata_json_takes_precedence_over_path_inference(tmp_path):
    """Authors in metadata.json differ from folder name — metadata wins."""
    import json
    folder = str(tmp_path / 'Dean Koontz' / 'Watchers')
    os.makedirs(folder)
    with open(os.path.join(folder, 'metadata.json'), 'w') as f:
        json.dump({"title": "Watchers", "authors": ["Dean R. Koontz"]}, f)

    meta_title, meta_artist = read_metadata_json(folder)
    path_artist, path_title = infer_metadata(folder, str(tmp_path))

    artist = meta_artist or path_artist
    title  = meta_title  or path_title

    assert title == "Watchers"
    assert artist == "Dean R. Koontz"   # metadata value, not path "Dean Koontz"


def test_path_inference_used_when_no_metadata_json(tmp_path):
    folder = str(tmp_path / 'Dean Koontz' / 'Watchers')
    os.makedirs(folder)

    meta_title, meta_artist = read_metadata_json(folder)
    path_artist, path_title = infer_metadata(folder, str(tmp_path))

    artist = meta_artist or path_artist
    title  = meta_title  or path_title

    assert title == "Watchers"
    assert artist == "Dean Koontz"


def test_partial_metadata_falls_back_per_field(tmp_path):
    """If metadata has title but no authors, artist falls back to path."""
    import json
    folder = str(tmp_path / 'Dean Koontz' / 'Watchers')
    os.makedirs(folder)
    with open(os.path.join(folder, 'metadata.json'), 'w') as f:
        json.dump({"title": "Watchers Annotated Edition", "authors": []}, f)

    meta_title, meta_artist = read_metadata_json(folder)
    path_artist, path_title = infer_metadata(folder, str(tmp_path))

    artist = meta_artist or path_artist
    title  = meta_title  or path_title

    assert title == "Watchers Annotated Edition"  # from metadata
    assert artist == "Dean Koontz"                # from path fallback
