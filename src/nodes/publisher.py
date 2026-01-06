from src.schemas.state import CourseBuilderState
from src.tools.mocks import get_renderer


def publisher_node(state: CourseBuilderState) -> dict:
    renderer = get_renderer()
    course = state.final_course or {}
    syllabus = course.get("syllabus")
    manifest = {
        "title": syllabus.title if syllabus else None,
        "modules": [m.get("module").title for m in course.get("modules", [])],
    }
    course["manifest"] = manifest

    outputs = []
    for module in course.get("modules", []):
        for lesson in module.get("lessons", []):
            outputs.append(renderer.render_lesson(lesson, template="default"))

    course["rendered_outputs"] = [output.dict() for output in outputs]
    return {"final_course": course}
