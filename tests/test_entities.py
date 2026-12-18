"""Tests for Entity and EntityType models."""

import pytest
from pydantic import ValidationError

from detective.models import Entity, EntityType


def test_create_valid_entity() -> None:
    entity = Entity(
        entity_id="ent-daniel",
        case_id="case-missing-laptop",
        entity_type=EntityType.PERSON,
        canonical_name="Daniel Reyes",
        aliases=["Dan", "D. Reyes"],
        description="Senior engineer with badge access to Floor 3.",
    )
    assert entity.entity_id == "ent-daniel"
    assert entity.entity_type == EntityType.PERSON
    assert "Dan" in entity.aliases


def test_entity_invalid_type_and_empty_name() -> None:
    with pytest.raises(ValidationError):
        Entity(
            entity_id="ent-1",
            case_id="case-1",
            entity_type="alien",  # type: ignore[arg-type]
            canonical_name="Unknown",
        )

    with pytest.raises(ValidationError):
        Entity(
            entity_id="ent-1",
            case_id="case-1",
            entity_type=EntityType.LOCATION,
            canonical_name="",
        )
