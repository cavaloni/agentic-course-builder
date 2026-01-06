import asyncio
from pprint import pprint

from src.graph.course_builder_graph import build_course_graph
from src.schemas.state import CourseConstraints, CourseRequest, AudienceLevel


async def main() -> None:
    graph = build_course_graph()

    request = CourseRequest(
        topic="Python programming for beginners",
        target_audience=AudienceLevel.BEGINNER,
        goals=["Write Python scripts", "Use basic data structures"],
        constraints=CourseConstraints(total_duration_weeks=8, hours_per_week=5),
        tone_preference="friendly and practical",
    )

    result = await graph.ainvoke({"course_request": request})
    pprint(result.get("final_course"))


if __name__ == "__main__":
    asyncio.run(main())
