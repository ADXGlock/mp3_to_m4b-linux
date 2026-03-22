import os
import shutil
import tempfile
import pytest


@pytest.fixture
def tmp_book_dir():
    """Temp dir with 3 empty fake .mp3 files."""
    d = tempfile.mkdtemp()
    for i in range(1, 4):
        open(os.path.join(d, f'chapter_{i:02d}.mp3'), 'w').close()
    yield d
    shutil.rmtree(d)


@pytest.fixture
def tmp_book_dir_with_m4b(tmp_book_dir):
    """Temp dir with .mp3 files AND a pre-existing .m4b file."""
    open(os.path.join(tmp_book_dir, 'Existing Book.m4b'), 'w').close()
    yield tmp_book_dir


@pytest.fixture
def tmp_audiobooks_root():
    """
    Temp directory mimicking the audiobook library structure:

      root/
        Dean Koontz/
          Watchers/               <- Type A (direct MP3s)
            track_01.mp3
            track_02.mp3
          Velocity/               <- Type B (CD subdirs)
            cd1/track_01.mp3
            cd2/track_01.mp3
            CD3/track_01.mp3
        Matthew Reilly/
          Temple/                 <- already converted (has .m4b) -> skip
            track_01.mp3
            Matthew Reilly - Temple.m4b
          Jack West Jr Series/    <- passthrough (no direct MP3s, no CDs)
            1 - Seven Deadly Wonders/
              track_01.mp3       <- Type A
    """
    root = tempfile.mkdtemp()

    # Type A
    book_a = os.path.join(root, 'Dean Koontz', 'Watchers')
    os.makedirs(book_a)
    for i in range(1, 3):
        open(os.path.join(book_a, f'track_{i:02d}.mp3'), 'w').close()

    # Type B
    book_b = os.path.join(root, 'Dean Koontz', 'Velocity')
    for cd in ['cd1', 'cd2', 'CD3']:
        cd_path = os.path.join(book_b, cd)
        os.makedirs(cd_path)
        open(os.path.join(cd_path, 'track_01.mp3'), 'w').close()

    # Already converted -> skip
    book_skip = os.path.join(root, 'Matthew Reilly', 'Temple')
    os.makedirs(book_skip)
    open(os.path.join(book_skip, 'track_01.mp3'), 'w').close()
    open(os.path.join(book_skip, 'Matthew Reilly - Temple.m4b'), 'w').close()

    # Passthrough dir -> Type A leaf
    book_series = os.path.join(root, 'Matthew Reilly', 'Jack West Jr Series',
                               '1 - Seven Deadly Wonders')
    os.makedirs(book_series)
    open(os.path.join(book_series, 'track_01.mp3'), 'w').close()

    yield root
    shutil.rmtree(root)
