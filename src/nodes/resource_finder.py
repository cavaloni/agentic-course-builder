from urllib.parse import urlparse

from src.schemas.state import AudienceLevel, ModuleProcessorState, Resource, ResourceType
from src.tools.mocks import get_search_tool


async def resource_finder_node(state: ModuleProcessorState) -> dict:
    tool = get_search_tool()
    query = f"{state.module_plan.title} {state.module_plan.description}"
    results = await tool.search(query, num_results=5)

    resources = []
    for result in results:
        resources.append(
            Resource(
                url=result.url,
                title=result.title,
                source_domain=urlparse(result.url).netloc,
                resource_type=ResourceType.ARTICLE,
                relevance_score=0.5,
                quality_score=0.5,
                difficulty_level=AudienceLevel.BEGINNER,
                curator_notes="Mock resource",
                citation_context="Use as supplemental reading",
            )
        )

    return {"resources": resources}
