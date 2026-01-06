from src.schemas.state import ModuleProcessorState


def module_assembler_node(state: ModuleProcessorState) -> dict:
    return {
        "resources": state.resources,
        "curated_resources": state.curated_resources,
        "lessons": state.lessons,
        "exercises": state.exercises,
    }
