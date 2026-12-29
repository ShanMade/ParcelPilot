"""Tests for the four parcel tools, validation, and the tool dispatcher."""

from data.parcels import PARCELS, STATUSES
from tools.parcel_tools import (
    execute_tool,
    get_delivery_estimate,
    get_parcel_history,
    get_parcel_status,
    search_parcels,
)
from utils.validation import normalize_tracking_number, scrub_secrets, validate_tracking_number


def test_dataset_has_eight_parcels_covering_all_statuses():
    assert len(PARCELS) >= 8
    assert {p["status"] for p in PARCELS} == set(STATUSES)
    for parcel in PARCELS:
        for field in (
            "tracking_number", "recipient_name", "origin", "destination",
            "status", "current_location", "estimated_delivery_date",
            "last_updated", "history",
        ):
            assert parcel[field], f"{parcel['tracking_number']} missing {field}"
        assert parcel["status"] in STATUSES
        assert parcel["history"]


def test_get_parcel_status_valid():
    result = get_parcel_status("PP-2026-0002")
    assert result["ok"] is True
    assert result["status"] == "In transit"
    assert result["current_location"]


def test_get_parcel_status_accepts_unhyphenated_and_lowercase():
    assert get_parcel_status("pp20260002")["ok"] is True
    assert get_parcel_status("PP 2026 0002")["ok"] is True


def test_unknown_tracking_number_is_graceful():
    result = get_parcel_status("PP-2026-9999")
    assert result["ok"] is False
    assert result["error"] == "parcel_not_found"
    # The message must be honest about fictional data.
    assert "fictional" in result["message"]


def test_invalid_tracking_numbers():
    for bad in ("", "   ", "hello", "PP-2026", "XX-2026-0001", None, 12345):
        result = get_parcel_status(bad)  # type: ignore[arg-type]
        assert result["ok"] is False, bad


def test_get_delivery_estimate():
    result = get_delivery_estimate("PP-2026-0004")
    assert result["ok"] is True
    assert result["estimated_delivery_date"] == "2026-12-29"
    assert get_delivery_estimate("PP-2026-9999")["ok"] is False


def test_get_parcel_history():
    result = get_parcel_history("PP-2026-0001")
    assert result["ok"] is True
    assert result["status"] == "Delivered"
    assert result["history"][-1]["event"].startswith("Delivered")
    assert get_parcel_history("not-a-number")["ok"] is False


def test_search_parcels_by_name_city_status_and_number():
    assert search_parcels("Ayesha")["count"] == 1
    assert search_parcels("karachi")["count"] >= 2
    delayed = search_parcels("Delayed")
    assert delayed["count"] == 1
    assert delayed["results"][0]["tracking_number"] == "PP-2026-0003"
    assert search_parcels("PP20260005")["results"][0]["tracking_number"] == "PP-2026-0005"
    assert search_parcels("no-such-thing")["count"] == 0
    assert search_parcels("")["ok"] is False


def test_normalize_and_validate():
    assert normalize_tracking_number("pp-2026-0001") == "PP-2026-0001"
    assert normalize_tracking_number("PP20260001") == "PP-2026-0001"
    assert normalize_tracking_number("UPS123") is None
    assert validate_tracking_number("PP-2026-0001")["ok"] is True
    assert validate_tracking_number("")["error"] == "missing_tracking_number"
    assert validate_tracking_number("nope")["error"] == "invalid_tracking_number"


def test_execute_tool_allow_list_and_validation():
    ok = execute_tool("get_parcel_status", {"tracking_number": "PP-2026-0008"})
    assert ok["ok"] is True and ok["status"] == "Order received"

    unknown = execute_tool("delete_everything", {})
    assert unknown["ok"] is False and unknown["error"] == "unknown_tool"

    bad_args = execute_tool("get_parcel_status", "PP-2026-0001")  # type: ignore[arg-type]
    assert bad_args["ok"] is False and bad_args["error"] == "invalid_arguments"

    missing = execute_tool("get_delivery_estimate", {})
    assert missing["ok"] is False and missing["error"] == "missing_tracking_number"

    none_args = execute_tool("search_parcels", None)
    assert none_args["ok"] is False


def test_scrub_secrets_never_leaks_keys():
    fake_key = "gsk_" + "x" * 30
    message = f"failed with key {fake_key} and AIza{'y' * 30}"
    cleaned = scrub_secrets(message)
    assert fake_key not in cleaned
    assert "AIza" not in cleaned
