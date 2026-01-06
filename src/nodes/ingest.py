from src.schemas.state import CourseBuilderState, CourseSpec, DomainType


def _infer_domain_type(topic: str) -> DomainType:
    topic_lower = topic.lower()
    if any(keyword in topic_lower for keyword in ["leadership", "decision", "strategy"]):
        return DomainType.JUDGMENT
    if any(keyword in topic_lower for keyword in ["design", "writing", "creative"]):
        return DomainType.CREATIVE
    if any(keyword in topic_lower for keyword in ["history", "theory", "ethics"]):
        return DomainType.KNOWLEDGE
    return DomainType.SKILL


def ingest_node(state: CourseBuilderState) -> dict:
    request = state.course_request
    spec = CourseSpec(
        topic=request.topic,
        target_audience=request.target_audience,
        goals=request.goals,
        constraints=request.constraints,
        tone_preference=request.tone_preference or "clear and practical",
        pedagogy_preference=request.pedagogy_preference,
        domain_type=_infer_domain_type(request.topic),
        prerequisite_depth="light",
        estimated_complexity=0.4,
    )
    return {"course_spec": spec}
