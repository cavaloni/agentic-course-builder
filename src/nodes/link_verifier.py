from datetime import datetime

from src.schemas.state import CourseBuilderState, LinkVerificationReport, LinkVerificationResult
from src.tools.mocks import get_fetch_tool


async def link_verifier_node(state: CourseBuilderState) -> dict:
    course = state.final_course or {}
    modules = course.get("modules", [])

    fetch = get_fetch_tool()
    results = []
    for module in modules:
        for resource in module.get("resources", []):
            url = str(resource.url)
            metadata = await fetch.fetch_metadata(url)
            results.append(
                LinkVerificationResult(
                    resource_id=resource.id,
                    url=url,
                    is_valid=metadata.status_code == 200,
                    http_status=metadata.status_code,
                    error_message=metadata.error_message,
                    response_time_ms=50,
                    verified_at=datetime.utcnow(),
                )
            )

    total = len(results)
    valid = sum(1 for r in results if r.is_valid)
    dead = sum(1 for r in results if not r.is_valid)

    report = LinkVerificationReport(
        results=results,
        total_links=total,
        valid_links=valid,
        dead_link_count=dead,
        error_links=dead,
    )

    return {"link_verification_report": report}
