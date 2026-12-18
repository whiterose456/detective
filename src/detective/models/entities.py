"""Models for people, locations, organizations, and objects in a case."""

from enum import StrEnum

from pydantic import BaseModel, Field


class EntityType(StrEnum):
    """Categories of entities tracked during an investigation."""

    PERSON = "person"
    LOCATION = "location"
    ORGANIZATION = "organization"
    OBJECT = "object"
    OTHER = "other"


class Entity(BaseModel):
    """Represents a canonical person, location, organization, or object."""

    entity_id: str = Field(..., min_length=1, description="Unique entity identifier.")
    case_id: str = Field(..., min_length=1, description="Identifier of the parent case.")
    entity_type: EntityType = Field(..., description="Category of the entity.")
    canonical_name: str = Field(..., min_length=1, description="Primary name used for the entity.")
    aliases: list[str] = Field(
        default_factory=list,
        description="Alternative names, nicknames, or identifiers.",
    )
    description: str | None = Field(
        default=None,
        description="Optional contextual description of the entity.",
    )
