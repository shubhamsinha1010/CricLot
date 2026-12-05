import pytest
from pydantic import ValidationError

from app.core.exceptions import ValidationAppError
from app.schemas.rooms import CreateCustomRoomRequest, JoinRoomRequest
from app.services.player_import import parse_player_upload


def test_windows_csv_keeps_accented_names():
    players, _ = parse_player_upload(
        filename="a.csv", data="name\nJosé Peña\n".encode("cp1252")
    )
    assert players[0].name == "José Peña"


def test_broken_xlsx_is_a_validation_error():
    with pytest.raises(ValidationAppError):
        parse_player_upload(filename="a.xlsx", data=b"not a zip")


def test_names_are_trimmed_before_length_check():
    with pytest.raises(ValidationError):
        JoinRoomRequest(room_code="ABC123", team_name="    ")
    with pytest.raises(ValidationError):
        CreateCustomRoomRequest(name=" A", players=[{"name": "Ab"}])
