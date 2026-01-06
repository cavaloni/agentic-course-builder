from src.schemas.state import CourseBuilderState


def module_fanout_node(state: CourseBuilderState) -> dict:
    syllabus = state.syllabus_plan
    if syllabus is None:
        return {"error_message": "Syllabus plan missing"}

    pending = [module.id for module in syllabus.modules]
    return {"pending_modules": pending}
