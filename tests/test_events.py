"""Tests for TimelineEvent and VerificationStatus models."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from detective.models import TimelineEvent, VerificationStatus


def test_create_timeline_event_defaults_to_unverified() -> None:
    ts = datetime(2026, 12, 18, 21, 0, 0, tzinfo=UTC)
    event = TimelineEvent(
        event_id="evt-001",
        case_id="case-missing-laptop",
        description="Daniel reportedly entered the office building.",
        related_entity_ids=["ent-daniel", "ent-building"],
        timestamp=ts,
        supporting_claim_ids=["claim-001", "claim-003"],
        confidence=0.65,
    )
    assert event.verification_status == VerificationStatus.UNVERIFIED
    assert len(event.supporting_claim_ids) == 2


def test_timeline_event_rejects_naive_datetime_and_bad_range() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        TimelineEvent(
            event_id="evt-002",
            case_id="case-001",
            description="Door unlocked.",
            timestamp=datetime(2026, 12, 18, 21, 5, 0),
        )

    t1 = datetime(2026, 12, 18, 21, 0, 0, tzinfo=UTC)
    with pytest.raises(ValidationError, match="time_range_end"):
        TimelineEvent(
            event_id="evt-003",
            case_id="case-001",
            description="Window of entry.",
            timestamp=t1,
            time_range_end=t1 - timedelta(minutes=5),
        )
