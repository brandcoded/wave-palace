import pytest

from app.services.calendar_sources import normalize_calendar_sources
from app.services.channel_service import PUBLIC_EXCLUDE

A = "grp_01234567-89ab-cdef-0123-456789abcdef"
B = "grp_11111111-2222-3333-4444-555555555555"


def test_links_are_reduced_to_ids_in_order_without_duplicates():
    result = normalize_calendar_sources(
        [
            {"group_id": f"https://vrchat.com/home/group/{B}", "label": " BYOB ", "sponsored": True},
            {"group_id": A},
            {"group_id": B},
            {"group_id": "  "},
        ]
    )
    assert [r["group_id"] for r in result] == [B, A]
    assert result[0] == {"group_id": B, "label": "BYOB", "sponsored": True}


def test_junk_is_rejected():
    with pytest.raises(ValueError):
        normalize_calendar_sources([{"group_id": "my group"}])


def test_calendars_are_not_public():
    assert "calendarSources" in PUBLIC_EXCLUDE
