from src.nodes.ingest import ingest_node
from src.schemas.state import CourseConstraints, CourseRequest, AudienceLevel, CourseBuilderState


def test_ingest_creates_course_spec():
    request = CourseRequest(
        topic="Python basics",
        target_audience=AudienceLevel.BEGINNER,
        goals=["Write scripts"],
        constraints=CourseConstraints(total_duration_weeks=4, hours_per_week=5),
    )
    state = CourseBuilderState(course_request=request)
    result = ingest_node(state)
    assert result["course_spec"].topic == "Python basics"
