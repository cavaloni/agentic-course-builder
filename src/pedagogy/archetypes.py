from dataclasses import dataclass

from src.schemas.state import PedagogyArchetype


@dataclass(frozen=True)
class ArchetypeDefinition:
    archetype: PedagogyArchetype
    description: str
    lesson_flow: str


ARCHETYPES = [
    ArchetypeDefinition(
        archetype=PedagogyArchetype.PSYCH_FIRST,
        description="Motivation and mental models before tactics.",
        lesson_flow="why -> concepts -> practice",
    ),
    ArchetypeDefinition(
        archetype=PedagogyArchetype.CONCEPT_FIRST,
        description="Theory then application.",
        lesson_flow="concepts -> examples -> practice",
    ),
    ArchetypeDefinition(
        archetype=PedagogyArchetype.PROJECT_FIRST,
        description="Build early and backfill concepts.",
        lesson_flow="project -> concepts -> improvements",
    ),
]
