from src.schemas.state import ModuleProcessorState, VerificationStatus
from src.tools.mocks import get_fetch_tool


async def curator_node(state: ModuleProcessorState) -> dict:
    fetch = get_fetch_tool()
    curated = []
    for resource in state.resources:
        metadata = await fetch.fetch_metadata(str(resource.url))
        resource.http_status = metadata.status_code
        resource.verification_status = (
            VerificationStatus.VERIFIED if metadata.status_code == 200 else VerificationStatus.FAILED
        )
        if resource.verification_status == VerificationStatus.VERIFIED:
            curated.append(resource)

    return {"curated_resources": curated}
