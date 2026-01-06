from src.schemas.state import CourseBuilderState


def error_handler_node(state: CourseBuilderState) -> dict:
    message = state.error_message or "Unhandled error in course builder graph"
    return {"error_message": message}
