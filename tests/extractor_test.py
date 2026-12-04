from __future__ import annotations

import json
import pathlib
import shutil
from typing import TYPE_CHECKING
from unittest import mock

import pytest

import google_keep_extractor

if TYPE_CHECKING:
    from collections.abc import Iterator

TESTING_DIR = pathlib.Path('testing')
EXPECTED_EXPORT_DIR = TESTING_DIR / 'expected' / 'export'
EXPECTED_FILES = sorted(
    path.relative_to(EXPECTED_EXPORT_DIR)
    for path in EXPECTED_EXPORT_DIR.rglob('*')
    if path.is_file()
)


@pytest.fixture
def import_path(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / 'Takeout' / 'Keep'
    path.mkdir(parents=True)
    return path


@pytest.fixture
def export_path(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / 'export'


# Every test in this module runs the extractor on tmp dirs.
@pytest.fixture(autouse=True)
def patched_paths(
    import_path: pathlib.Path, export_path: pathlib.Path
) -> Iterator[None]:
    """Point extractor input and output paths at tmp dirs."""
    with (
        mock.patch.object(google_keep_extractor, 'IMPORT_PATH', import_path),
        mock.patch.object(google_keep_extractor, 'EXPORT_PATH', export_path),
    ):
        yield


@pytest.fixture
def export_dir(
    import_path: pathlib.Path, export_path: pathlib.Path
) -> pathlib.Path:
    """Copy test input to tmp input dir and return the tmp export dir."""
    input_dir = TESTING_DIR / 'input' / 'Takeout' / 'Keep'
    shutil.copytree(input_dir, import_path, dirs_exist_ok=True)
    return export_path


@pytest.fixture
def generated_dir(export_dir: pathlib.Path) -> pathlib.Path:
    """Run the extractor on test input and return the export dir."""
    google_keep_extractor.main()
    return export_dir


def test_generated_file_set(generated_dir: pathlib.Path) -> None:
    assert EXPECTED_FILES, f'no expected files in {EXPECTED_EXPORT_DIR}'

    generated_rel = sorted(
        path.relative_to(generated_dir)
        for path in generated_dir.rglob('*')
        if path.is_file()
    )

    assert generated_rel == EXPECTED_FILES


@pytest.mark.parametrize('relative_path', EXPECTED_FILES, ids=str)
def test_generated_file_content(
    generated_dir: pathlib.Path, relative_path: pathlib.Path
) -> None:
    expected_file = EXPECTED_EXPORT_DIR / relative_path
    generated_file = generated_dir / relative_path

    if expected_file.suffix == '.md':
        assert generated_file.read_text(
            encoding='utf-8'
        ) == expected_file.read_text(encoding='utf-8')
    else:
        assert generated_file.read_bytes() == expected_file.read_bytes()


def test_empty_input_dir(
    export_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = google_keep_extractor.main()

    assert result == 0
    assert list(export_path.iterdir()) == []
    assert 'Export successful!' in capsys.readouterr().out


def test_note_without_text_or_list_prints_message(
    import_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    note = {
        'title': 'Empty note',
        'createdTimestampUsec': 1780152657754481,
        'isTrashed': False,
        'isArchived': False,
        'isPinned': False,
    }
    (import_path / 'note.json').write_text(json.dumps(note), encoding='utf-8')

    google_keep_extractor.main()

    assert (
        "Note `Empty note` doesn't have `textContent` or `listContent`. "
        'No text will be extracted.'
    ) in capsys.readouterr().out
