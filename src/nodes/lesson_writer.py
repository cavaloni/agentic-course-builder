"""Lesson writer node - uses LLM to generate lesson content."""

import json
from src.schemas.state import LessonPage, LessonSection, ModuleProcessorState
from src.tools.interfaces import LLMRequest
from src.tools.mocks import get_llm_tool


LESSON_WRITER_SYSTEM_PROMPT = """You are an expert educational content writer specializing in creating engaging, clear, and effective lesson materials.

Your task is to write lesson content following the specified pedagogical approach and module plan.

Writing Principles:
1. Clear, conversational tone appropriate for the target audience
2. Use concrete examples before abstract concepts
3. Include practice opportunities throughout
4. Build on prerequisites gradually
5. Use formatting (headings, lists, emphasis) for readability
6. Include checkpoints for self-assessment
7. Reference external resources when provided

Section Types:
- introduction: Hook learners, state objectives, preview content
- concept: Explain core ideas with examples
- example: Work through concrete examples step-by-step
- practice: Guided exercises learners can do
- summary: Recap key points, connect to next topics
- resources: Curated list of additional materials

Markdown Format:
- Use ## for section headings
- Use **bold** for key terms
- Use - for bullet points
- Use `code` or ``` for code examples
- Use > for callouts/notes

Respond with a JSON object matching this schema:
{
    "lessons": [
        {
            "sequence_number": 1,
            "title": "Lesson title",
            "slug": "lesson-slug",
            "estimated_minutes": 45,
            "sections": [
                {
                    "heading": "Section heading",
                    "content_markdown": "Full markdown content",
                    "section_type": "introduction|concept|example|practice|summary|resources",
                    "estimated_minutes": 10,
                    "resources": ["resource_id1", "resource_id2"]
                }
            ],
            "learning_objectives_covered": ["objective_id1"],
            "concepts_introduced": ["concept_id1"]
        }
    ]
}
"""


def _build_lesson_request(state: ModuleProcessorState, num_lessons: int = 2) -> LLMRequest:
    """Build LLM request for lesson generation."""
    module = state.module_plan

    # Format learning objectives
    objectives_text = "\n".join(
        f"- {obj.description} (Bloom: {obj.bloom_level})"
        for obj in module.learning_objectives
    )

    # Format concepts
    concepts_text = "\n".join(
        f"- {c.name}: {c.description} (Difficulty: {c.difficulty})"
        for c in module.concept_anchors
    )

    # Format resources if available
    resources_text = ""
    if state.curated_resources:
        resources_text = "\n\nAVAILABLE RESOURCES:\n" + "\n".join(
            f"- [{r.title}]({r.url}): {r.curator_notes}"
            for r in state.curated_resources[:5]  # Limit to top 5
        )

    user_prompt = f"""Write {num_lessons} lessons for this module:

MODULE: {module.title}
Description: {module.description}
Estimated Hours: {module.estimated_hours}

LEARNING OBJECTIVES:
{objectives_text}

CORE CONCEPTS:
{concepts_text}

PRACTICE ANCHORS:
{chr(10).join(f'- {a}' for a in module.practice_anchors)}

DELIVERABLES:
{chr(10).join(f'- {d}' for d in module.deliverables)}{resources_text}

Create {num_lessons} lessons that:
1. Progressively build understanding
2. Balance explanation and practice
3. Reference available resources where relevant
4. Are appropriate for {module.estimated_hours:.1f} total hours
5. Cover the learning objectives and concepts listed"""

    return LLMRequest(
        system_prompt=LESSON_WRITER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.6,  # Moderate temperature for engaging content
        max_tokens=4096,
        response_format={"type": "json_object"},
    )


async def lesson_writer_node(state: ModuleProcessorState) -> dict:
    """Use LLM to generate lesson content for the module."""
    try:
        # Get LLM tool
        llm = get_llm_tool()

        # Calculate number of lessons based on module duration
        # Rough estimate: 1 lesson per 2-3 hours of content
        num_lessons = max(1, min(5, int(state.module_plan.estimated_hours / 2.5)))

        # Build and make request
        request = _build_lesson_request(state, num_lessons)
        response = await llm.complete(request)

        # Parse response
        try:
            data = json.loads(response.content)
        except json.JSONDecodeError as e:
            # Return error but don't fail completely
            print(f"Failed to parse lesson response: {e}")
            return {"lessons": []}

        # Build lessons
        lessons = []
        for lesson_data in data.get("lessons", []):
            # Build sections
            sections = []
            for section_data in lesson_data.get("sections", []):
                section = LessonSection(
                    heading=section_data["heading"],
                    content_markdown=section_data["content_markdown"],
                    section_type=section_data.get("section_type", "concept"),
                    estimated_minutes=section_data.get("estimated_minutes", 10),
                    resources=section_data.get("resources", []),
                )
                sections.append(section)

            # Build lesson
            lesson = LessonPage(
                module_id=state.module_plan.id,
                sequence_number=lesson_data["sequence_number"],
                title=lesson_data["title"],
                slug=lesson_data.get("slug", f"lesson-{lesson_data['sequence_number']}"),
                sections=sections,
                learning_objectives_covered=lesson_data.get("learning_objectives_covered", []),
                concepts_introduced=lesson_data.get("concepts_introduced", []),
                estimated_minutes=lesson_data.get("estimated_minutes", 45),
            )
            lessons.append(lesson)

        return {"lessons": lessons}

    except Exception as e:
        # Return error but don't fail completely
        print(f"Lesson generation failed: {e}")
        return {"lessons": []}
