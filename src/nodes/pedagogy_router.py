"""Pedagogy router node - uses LLM to select optimal teaching approach."""

import json
from src.schemas.state import (
    CourseBuilderState,
    DomainType,
    PedagogyArchetype,
    PedagogyPlan,
    PedagogyRubricScores,
)
from src.tools.interfaces import LLMRequest
from src.tools.mocks import get_llm_tool


PEDAGOGY_ROUTER_SYSTEM_PROMPT = """You are an expert instructional designer specializing in selecting optimal pedagogical approaches for online courses.

Your task is to analyze a course specification and recommend the best pedagogical archetype(s) to use.

Available Pedagogical Archetypes:
1. psych_first - Motivation and mental models before tactics. Best for: mindset shifts, behavioral change, foundational skills.
2. concept_first - Theory then application. Best for: academic subjects, systematic knowledge domains, hierarchical skills.
3. project_first - Build early and backfill concepts. Best for: practical skills, tools, job-ready skills.
4. toolchain_first - Environment setup and tools first. Best for: development tools, technical platforms, DevOps.
5. exam_first - Assessment-driven learning. Best for: certification prep, test preparation, compliance training.
6. case_study_first - Real-world examples first. Best for: judgment skills, decision-making, soft skills, management.

Domain Types:
- skill: Practical abilities and techniques (coding, writing, analysis)
- knowledge: Facts, theories, concepts (history, science, philosophy)
- judgment: Decision-making and evaluation (management, strategy, ethics)
- creative: Creation and expression (art, design, writing)

Analyze the course specification and select the primary archetype (and optionally secondary) that will best achieve the learning goals.
Consider:
1. Domain type fit
2. Target audience level
3. Learning goals (mix of knowledge, skills, judgment)
4. Time constraints
5. Safety criticality
6. Learner motivation profile
7. Assessment needs

Respond with a JSON object matching this schema:
{
    "primary_archetype": "one of the 6 archetypes above",
    "secondary_archetype": "optional: another archetype for blended approach",
    "archetype_blend_ratio": 0.0-1.0 (1.0 = primary only, 0.7 = 70% primary, 30% secondary)",
    "selection_rationale": "detailed explanation of why this approach fits",
    "domain_type_fit": {
        "psych_first": 0.0-1.0 score,
        "concept_first": 0.0-1.0 score,
        "project_first": 0.0-1.0 score,
        "toolchain_first": 0.0-1.0 score,
        "exam_first": 0.0-1.0 score,
        "case_study_first": 0.0-1.0 score
    },
    "safety_criticality": 0.0-1.0,
    "learner_motivation": "job_pressure | curiosity | credential | mixed",
    "prerequisite_depth": 0.0-1.0,
    "time_pressure": 0.0-1.0,
    "assessment_type": "portfolio | test | both | none",
    "lesson_structure_template": "comma-separated section types",
    "exercise_sequencing_rules": ["list of rules"],
    "concept_introduction_pattern": "scaffolded | spiral | linear",
    "motivation_hooks_required": true/false,
    "theory_practice_ratio": 0.0-1.0 (0 = all practice, 1 = all theory),
    "max_concepts_per_lesson": 1-10,
    "required_practice_per_concept": 1-5
}
"""


def _build_pedagogy_request(state: CourseBuilderState) -> LLMRequest:
    """Build LLM request for pedagogy selection."""
    spec = state.course_spec

    user_prompt = f"""Analyze this course specification and recommend the optimal pedagogical approach:

Course Topic: {spec.topic}
Target Audience: {spec.target_audience.value}
Domain Type: {spec.domain_type.value}
Learning Goals: {json.dumps(spec.goals, indent=2)}
Constraints:
- Total Duration: {spec.constraints.total_duration_weeks} weeks
- Hours per Week: {spec.constraints.hours_per_week}
- Format: {spec.constraints.format}
- Requires Projects: {spec.constraints.requires_projects}
- Requires Assessments: {spec.constraints.requires_assessments}
- Max Modules: {spec.constraints.max_modules}
Tone Preference: {spec.tone_preference or "Not specified"}
User Pedagogy Preference: {spec.pedagogy_preference.value if spec.pedagogy_preference else "None"}
Additional Context: {spec.additional_context or "None"}

Select the best pedagogical archetype(s) and configuration for this course."""

    return LLMRequest(
        system_prompt=PEDAGOGY_ROUTER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.3,  # Lower temperature for more consistent decisions
        max_tokens=2048,
        response_format={"type": "json_object"},
    )


async def pedagogy_router_node(state: CourseBuilderState) -> dict:
    """Use LLM to select optimal pedagogical approach for the course."""
    spec = state.course_spec
    if spec is None:
        return {"error_message": "Course spec missing"}

    try:
        # Get LLM tool
        llm = get_llm_tool()

        # Build and make request
        request = _build_pedagogy_request(state)
        response = await llm.complete(request)

        # Track token usage
        token_update = {
            "total_llm_tokens": state.total_llm_tokens + response.input_tokens + response.output_tokens
        }

        # Parse response
        try:
            data = json.loads(response.content)
        except json.JSONDecodeError as e:
            return {
                "error_message": f"Failed to parse pedagogy selection response: {e}",
                **token_update
            }

        # Extract archetype
        try:
            primary_archetype = PedagogyArchetype(data["primary_archetype"])
        except ValueError:
            return {
                "error_message": f"Invalid primary_archetype: {data.get('primary_archetype')}",
                **token_update
            }

        # Extract secondary archetype if present
        secondary_archetype = None
        if data.get("secondary_archetype"):
            try:
                secondary_archetype = PedagogyArchetype(data["secondary_archetype"])
            except ValueError:
                pass  # Ignore invalid secondary archetype

        # Build rubric scores
        rubric = PedagogyRubricScores(
            domain_type_fit=data.get("domain_type_fit", {}),
            safety_criticality=data.get("safety_criticality", 0.2),
            learner_motivation=data.get("learner_motivation", "mixed"),
            prerequisite_depth=data.get("prerequisite_depth", 0.3),
            time_pressure=data.get("time_pressure", 0.4),
            assessment_type=data.get("assessment_type", "both"),
        )

        # Build pedagogy plan
        plan = PedagogyPlan(
            course_spec_id=spec.id,
            primary_archetype=primary_archetype,
            secondary_archetype=secondary_archetype,
            archetype_blend_ratio=data.get("archetype_blend_ratio", 1.0),
            rubric_scores=rubric,
            selection_rationale=data.get("selection_rationale", ""),
            lesson_structure_template=data.get("lesson_structure_template", "intro,concept,example,practice,summary"),
            exercise_sequencing_rules=data.get("exercise_sequencing_rules", ["practice follows each concept"]),
            concept_introduction_pattern=data.get("concept_introduction_pattern", "scaffolded"),
            motivation_hooks_required=data.get("motivation_hooks_required", True),
            theory_practice_ratio=data.get("theory_practice_ratio", 0.4),
            max_concepts_per_lesson=data.get("max_concepts_per_lesson", 3),
            required_practice_per_concept=data.get("required_practice_per_concept", 2),
        )

        return {
            "pedagogy_plan": plan,
            **token_update
        }

    except Exception as e:
        return {
            "error_message": f"Pedagogy routing failed: {str(e)}",
            "total_llm_tokens": state.total_llm_tokens
        }
