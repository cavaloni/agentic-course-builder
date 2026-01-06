"""Exercise designer node - uses LLM to generate practice exercises."""

import json
from src.schemas.state import (
    Exercise,
    ExerciseRubric,
    ExerciseType,
    ModuleProcessorState,
)
from src.tools.interfaces import LLMRequest
from src.tools.mocks import get_llm_tool


EXERCISE_DESIGNER_SYSTEM_PROMPT = """You are an expert educational designer specializing in creating effective practice exercises and assessments.

Your task is to design practice exercises that help learners master the module's concepts and skills.

Exercise Design Principles:
1. Exercises should directly practice the concepts being taught
2. Start with simpler exercises, progress to more complex
3. Provide clear instructions and success criteria
4. Include scaffolding (hints, starter code, examples) as needed
5. Design authentic, real-world applicable tasks
6. Balance challenge with achievability
7. Include opportunities for reflection and self-assessment

Exercise Types:
- quiz: Multiple choice, short answer, true/false questions
- coding: Programming exercises with code editor
- project: Multi-step projects requiring synthesis
- reflection: Open-ended prompts for deeper thinking
- discussion: Collaborative exercises for peer learning

Rubric Design:
- Clear criteria for assessment
- Specific performance indicators
- Achievable passing threshold (typically 0.6-0.8)
- Include exemplar for reference when helpful

Respond with a JSON object matching this schema:
{
    "exercises": [
        {
            "title": "Exercise title",
            "exercise_type": "quiz|coding|project|reflection|discussion",
            "difficulty": 0.0-1.0,
            "estimated_minutes": 30,
            "instructions_markdown": "Clear step-by-step instructions",
            "starter_code": "Optional starter code/template (if applicable)",
            "hints": ["hint1", "hint2"],
            "rubric": {
                "criteria": [
                    {"criterion_name": "description of what success looks like"}
                ],
                "passing_threshold": 0.7,
                "exemplar_solution": "Optional: example of excellent work"
            },
            "concepts_practiced": ["concept_id1", "concept_id2"]
        }
    ]
}
"""


def _build_exercise_request(state: ModuleProcessorState) -> LLMRequest:
    """Build LLM request for exercise generation."""
    module = state.module_plan

    # Format learning objectives
    objectives_text = "\n".join(
        f"- {obj.description}"
        for obj in module.learning_objectives
    )

    # Format concepts
    concepts_text = "\n".join(
        f"- {c.name}: {c.description}"
        for c in module.concept_anchors
    )

    user_prompt = f"""Design practice exercises for this module:

MODULE: {module.title}
Description: {module.description}
Estimated Hours: {module.estimated_hours}

LEARNING OBJECTIVES:
{objectives_text}

CORE CONCEPTS TO PRACTICE:
{concepts_text}

PRACTICE ANCHORS:
{chr(10).join(f'- {a}' for a in module.practice_anchors)}

DELIVERABLES:
{chr(10).join(f'- {d}' for d in module.deliverables)}

Create 1-3 exercises that:
1. Provide hands-on practice with the core concepts
2. Range from foundational to advanced
3. Include clear success criteria
4. Fit within the module's time estimate
5. Build toward the module deliverables"""

    return LLMRequest(
        system_prompt=EXERCISE_DESIGNER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.5,  # Moderate temperature for creativity
        max_tokens=3072,
        response_format={"type": "json_object"},
    )


async def exercise_designer_node(state: ModuleProcessorState) -> dict:
    """Use LLM to generate practice exercises for the module."""
    try:
        # Get LLM tool
        llm = get_llm_tool()

        # Build and make request
        request = _build_exercise_request(state)
        response = await llm.complete(request)

        # Parse response
        try:
            data = json.loads(response.content)
        except json.JSONDecodeError as e:
            # Return error but don't fail completely
            print(f"Failed to parse exercise response: {e}")
            return {"exercises": []}

        # Build exercises
        exercises = []
        for exercise_data in data.get("exercises", []):
            # Build rubric
            rubric_data = exercise_data.get("rubric", {})
            rubric = ExerciseRubric(
                criteria=[
                    {"name": k, "description": v}
                    for k, v in rubric_data.get("criteria", {}).items()
                ] if isinstance(rubric_data.get("criteria"), dict) else
                [{"description": str(c)} for c in rubric_data.get("criteria", [])],
                passing_threshold=rubric_data.get("passing_threshold", 0.7),
                exemplar_solution=rubric_data.get("exemplar_solution"),
            )

            # Map exercise type
            try:
                exercise_type = ExerciseType(exercise_data["exercise_type"])
            except (KeyError, ValueError):
                exercise_type = ExerciseType.PROJECT

            # Build exercise
            exercise = Exercise(
                module_id=state.module_plan.id,
                title=exercise_data["title"],
                exercise_type=exercise_type,
                difficulty=exercise_data.get("difficulty", 0.5),
                instructions_markdown=exercise_data["instructions_markdown"],
                starter_code=exercise_data.get("starter_code"),
                hints=exercise_data.get("hints", []),
                rubric=rubric,
                estimated_minutes=exercise_data.get("estimated_minutes", 45),
                concepts_practiced=exercise_data.get("concepts_practiced", []),
            )
            exercises.append(exercise)

        return {"exercises": exercises}

    except Exception as e:
        # Return error but don't fail completely
        print(f"Exercise generation failed: {e}")
        return {"exercises": []}
