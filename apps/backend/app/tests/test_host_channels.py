import pytest
from pydantic import ValidationError
from fastapi import HTTPException

from app.api.routes.host_channels import HostChannelPatch, _must_edit


class _User:
    def __init__(self, *roles):
        self.roles = list(roles)


@pytest.mark.parametrize("field", ["isPublished", "owner_ids", "playlist", "sponsor", "auto_publish"])
def test_hosts_cannot_send_admin_fields(field):
    with pytest.raises(ValidationError):
        HostChannelPatch.model_validate({field: None})


def test_review_channels_are_locked_for_hosts_only():
    locked = {"auto_publish": False}
    with pytest.raises(HTTPException):
        _must_edit(locked, _User("listener"))
    _must_edit(locked, _User("admin"))
    _must_edit({}, _User("listener"))


def test_stranger_and_anonymous_are_refused():
    from fastapi.testclient import TestClient
    from app.main import app

    assert TestClient(app).get("/api/host/channels/late-night-house").status_code == 401
