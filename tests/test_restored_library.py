"""Reading and checking a backup on the learner's computer, which may run Windows."""

import io
import os
import shutil
import tarfile

import pytest

from phrase_gym.deploy import cloud_backup, server_restore
from phrase_gym.deploy.restored_library import fetch_library
from phrase_gym.deploy.server_restore import open_backup
from phrase_gym.deploy.server_unit import DATABASE_NAME
from phrase_gym.deploy.service import ServiceError
from tests.cloud_disk import SOURCE, CloudDisk
from tests.restoring import content, execute, restore, wait_for_deletion


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    programs = tmp_path / "programs"
    monkeypatch.setenv("PATH", f"{programs}{os.pathsep}{os.environ['PATH']}")
    return CloudDisk(tmp_path, programs)


@pytest.fixture
def backed_up(cloud, laptop_library, tmp_path):
    cloud.back_up(tmp_path, "2027-01-02T0224")
    return cloud


@pytest.fixture(autouse=True)
def no_server(monkeypatch):
    def contacted(destination):
        raise AssertionError("the server was contacted")

    monkeypatch.setattr(server_restore, "RemoteHost", contacted)


def fetch(tmp_path, source, date=None):
    backup = open_backup(str(source))
    workspace = tmp_path / f"workspace-{len(list(tmp_path.glob('workspace-*')))}"
    workspace.mkdir()
    return fetch_library(backup, backup.choose(date), workspace, None)


def files(folder):
    return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}


def test_only_the_chosen_snapshot_and_its_audio_are_downloaded(backed_up, tmp_path):
    backed_up.back_up(tmp_path, "2027-01-01T0220")
    unused = backed_up.folder() / "recordings/deleted/take"
    unused.parent.mkdir()
    unused.write_bytes(b"deleted long ago")
    library = fetch(tmp_path, SOURCE)
    assert content(library) == content(tmp_path)
    assert files(library) == {DATABASE_NAME, *content(tmp_path)[1]}
    copied = [words for words in backed_up.commands() if words[0] == "copyto"][-1]
    assert copied[1].endswith("phrase-gym-2027-01-02T0224Z.sqlite3.zst")


def test_several_backups_of_one_day_are_told_apart():
    names = [
        f"phrase-gym-{stamp}Z.sqlite3.zst"
        for stamp in ("2027-01-01T0220", "2027-01-02T0224", "2027-01-02T1530", "2027-01-02T0900")
    ]
    found = cloud_backup.dated_snapshots([*names, "uploading.partial", "notes.txt"])
    assert found == {
        "2027-01-02": names[2],
        "2027-01-02T0900": names[3],
        "2027-01-02T0224": names[1],
        "2027-01-01": names[0],
    }


def test_a_damaged_backup_names_the_next_one_of_the_same_day(backed_up, tmp_path):
    (first,) = backed_up.snapshots()
    for stamp in ("2027-01-02T1530", "2027-01-01T0220"):
        shutil.copy(first, first.with_name(f"phrase-gym-{stamp}Z.sqlite3.zst"))
    oldest, _, newest = backed_up.snapshots()
    newest.write_bytes(b"damaged")
    with pytest.raises(ServiceError, match="--date 2027-01-02T0224"):
        fetch(tmp_path, SOURCE)
    assert content(fetch(tmp_path, SOURCE, "2027-01-02T0224")) == content(tmp_path)
    with pytest.raises(ServiceError, match="of 2027-01-02 cannot be restored"):
        fetch(tmp_path, SOURCE, "2027-01-02T1530")
    oldest.write_bytes(b"damaged")
    with pytest.raises(ServiceError, match="There is no earlier one"):
        fetch(tmp_path, SOURCE, "2027-01-01")


def test_changed_recordings_and_strange_paths_count_as_damage(backed_up, tmp_path):
    (take,) = (backed_up.folder() / "recordings").glob("*/*")
    take.write_bytes(b"cut")
    with pytest.raises(ServiceError, match=r"1 audio files are missing or damaged.*no earlier"):
        fetch(tmp_path, SOURCE)
    with pytest.raises(ServiceError, match="unexpected audio path"):
        fetch(tmp_path, packed(tmp_path, {}, path="/elsewhere/../etc/passwd"))


def packed(tmp_path, extra, path=None, name="library_2027-01-03.tar.gz"):
    """An archive of the current library with its audio path and further entries set."""
    library = fetch(tmp_path, SOURCE) if path is None else tmp_path / "strange"
    if path is not None:
        library.mkdir()
        (library / DATABASE_NAME).write_bytes((tmp_path / DATABASE_NAME).read_bytes())
        for journal in tmp_path.glob(f"{DATABASE_NAME}-*"):
            (library / journal.name).write_bytes(journal.read_bytes())
        execute(library, "UPDATE sentences SET reference_path=?", path)
    # 2027-01-02 in UTC, a day before the archive was packed.
    os.utime(library / DATABASE_NAME, (1798857600, 1798857600))
    archive = tmp_path / name
    with tarfile.open(archive, "w:gz") as output:
        for entry in (DATABASE_NAME, "references", "recordings"):
            if (library / entry).exists():
                output.add(library / entry, entry)
        for entry, value in extra.items():
            info = tarfile.TarInfo(entry)
            if isinstance(value, bytes):
                info.size = len(value)
                output.addfile(info, io.BytesIO(value))
            else:
                info.type, info.linkname = tarfile.SYMTYPE, str(value)
                output.addfile(info)
    return archive


def test_an_archive_writes_only_the_expected_files(backed_up, tmp_path):
    used = next(iter(content(tmp_path)[1]))
    extra = {
        "../escaped": b"x",
        "/escaped": b"x",
        "references/../../escaped": b"x",
        "references/unused.wav": b"x",
        "recordings/link": tmp_path,
        used: tmp_path / "elsewhere",
    }
    archive = packed(tmp_path, extra)
    assert open_backup(str(archive)).dates == ["2027-01-02"]
    library = fetch(tmp_path, archive)
    assert files(library) == {DATABASE_NAME, *content(tmp_path)[1]}
    assert content(library) == content(tmp_path)
    assert not list(tmp_path.rglob("escaped"))
    with pytest.raises(ServiceError, match="holds only the backup of 2027-01-02"):
        fetch(tmp_path, archive, "2027-01-01")


def test_a_damaged_archive_names_the_one_before(backed_up, tmp_path):
    good = packed(tmp_path, {})
    whole = good.read_bytes()
    for size in (len(whole) // 2, 40):
        cut = tmp_path / "library_2027-01-05.tar.gz"
        cut.write_bytes(whole[:size])
        (tmp_path / "other_2027-01-04.tar.gz").write_bytes(b"")
        with pytest.raises(ServiceError, match=r"Nothing on the server.*library_2027-01-03.tar.gz"):
            fetch(tmp_path, cut)
    good.write_bytes(b"not an archive")
    with pytest.raises(ServiceError, match="There is no earlier one"):
        fetch(tmp_path, good)


def test_waiting_deletions_never_remove_audio_in_use(backed_up, tmp_path):
    used = next((tmp_path / "references").iterdir())
    original = content(tmp_path)
    for path in (used, tmp_path / "references/gone.wav"):
        wait_for_deletion(tmp_path, path)
    backed_up.back_up(tmp_path, "2027-01-03T0220")
    assert content(fetch(tmp_path, SOURCE)) == original


@pytest.mark.parametrize(
    ("schema", "message"), [("999", "made by a newer"), ("15", "made by an earlier")]
)
def test_another_data_format_is_not_mistaken_for_damage(backed_up, tmp_path, schema, message):
    execute(tmp_path, "UPDATE meta SET value=? WHERE key='schema_version'", schema)
    backed_up.back_up(tmp_path, "2027-01-03T0220")
    with pytest.raises(ServiceError, match=message) as error:
        fetch(tmp_path, SOURCE)
    assert "--date" not in str(error.value)
    assert not [words for words in backed_up.commands()[-2:] if words[0] == "copy"]


def test_an_unknown_date_lists_the_available_ones(backed_up, tmp_path):
    with pytest.raises(ServiceError, match="no backup of 2026-05-05. Available dates: 2027-01-02"):
        restore(8020, tmp_path, source=SOURCE, date="2026-05-05")


def test_a_source_that_cannot_be_read_stops_before_the_server(monkeypatch, cloud, tmp_path):
    (cloud.root / "Empty").mkdir()
    for source, message in (
        (None, "does not know where the backup is"),
        ("yandex:Empty", "has no backups"),
        ("yandex:Missing", "could not read the cloud disk"),
        (str(tmp_path / "missing.tar.gz"), "neither an archive file nor an rclone folder"),
    ):
        with pytest.raises(ServiceError, match=message):
            restore(8020, tmp_path, source=source)
    monkeypatch.setenv("RCLONE_IS_NOT_CONFIGURED", "1")
    with pytest.raises(ServiceError, match="could not read the cloud disk"):
        restore(8020, tmp_path, source=SOURCE)


@pytest.mark.parametrize("tool", ["rclone", "zstd"])
def test_a_missing_program_is_named_before_the_server_is_contacted(
    monkeypatch, backed_up, tmp_path, tool
):
    found = cloud_backup.shutil.which
    monkeypatch.setattr(
        cloud_backup.shutil, "which", lambda name: None if name == tool else found(name)
    )
    with pytest.raises(ServiceError, match=f"needs {tool} on this computer"):
        restore(8020, tmp_path, source=SOURCE)


def test_a_source_install_must_name_the_version(backed_up, tmp_path):
    with pytest.raises(ServiceError, match="installed from source.*--ref"):
        restore(8020, tmp_path, source=SOURCE)
