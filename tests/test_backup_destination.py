"""Which cloud folders a server with the default folder name may back up to."""

import sys

import pytest

from phrase_gym.deploy.server_unit import DEFAULT_FOLDER
from phrase_gym.deploy.service import ServiceError
from tests.local_server import OLD_REMOTE, files_below, live, remembered, system_files
from tests.test_server_switch import back_up, deploy

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the scripts run in the server's bash"
)


@pytest.fixture
def deployed(server, laptop_library, tmp_path):
    """A new server with the default folder name and no nightly backup yet."""
    server.be_replaced_by_an_empty_one()
    deploy(server, tmp_path, library=laptop_library[0])
    assert live(server).folder == DEFAULT_FOLDER
    return server


@pytest.mark.parametrize("first", ["yandex:Mine/phrase-gym", "yandex:Mine/phrase-gym/"])
def test_an_established_backup_can_be_set_up_again(deployed, tmp_path, first):
    back_up(tmp_path, first)
    assert deployed.cloud.snapshots("yandex:Mine/phrase-gym")
    for again in (None, "yandex:Mine/phrase-gym", "yandex:Mine/phrase-gym/"):
        back_up(tmp_path, again)
        assert remembered(tmp_path).rstrip("/") == "yandex:Mine/phrase-gym"


@pytest.mark.parametrize("remote", [None, OLD_REMOTE])
def test_a_new_server_never_takes_over_the_folder_of_an_earlier_library(deployed, tmp_path, remote):
    snapshots, system = files_below(deployed.cloud.folder(OLD_REMOTE)), system_files(deployed)
    with pytest.raises(ServiceError, match="already holds backups"):
        back_up(tmp_path, remote)
    assert files_below(deployed.cloud.folder(OLD_REMOTE)) == snapshots
    assert system_files(deployed) == system
