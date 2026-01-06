from src.nodes.pedagogy_router import pedagogy_router_node
from src.schemas.state import (
    CourseBuilderState,
    CourseConstraints,
    CourseRequest,
    AudienceLevel,
    DomainType,
    CourseSpec,
    PedagogyArchetype,
)


def test_pedagogy_router_selects_toolchain_for_skill():
    request = CourseRequest(
        topic="Python basics",
        target_audience=AudienceLevel.BEGINNER,
        goals=["Write scripts"],
        constraints=CourseConstraints(total_duration_weeks=4, hours_per_week=5),
    )
    spec = CourseSpec(
        topic=request.topic,
        target_audience=request.target_audience,
        goals=request.goals,
        constraints=request.constraints,
        tone_preference="clear",
        pedagogy_preference=None,
        domain_type=DomainType.SKILL,
        prerequisite_depth="light",
        estimated_complexity=0.3,
    )
    state = CourseBuilderState(course_request=request, course_spec=spec)
    result = pedagogy_router_node(state)
    assert result["pedagogy_plan"].primary_archetype == PedagogyArchetype.TOOLCHAIN_FIRST
