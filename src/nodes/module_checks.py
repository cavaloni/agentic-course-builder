from typing import Literal

from src.schemas.state import ModuleProcessorState


def check_resources_sufficient(
    state: ModuleProcessorState,
) -> Literal["sufficient", "insufficient", "max_retries"]:
    if len(state.curated_resources) >= 3:
        return "sufficient"
    if len(state.resources) >= 5:
        return "max_retries"
    return "insufficient"
