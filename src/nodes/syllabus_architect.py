"""Syllabus architect node - uses LLM to generate course structure."""

import json
from src.schemas.state import (
    ConceptAnchor,
    CourseBuilderState,
    LearningObjective,
    ModulePlan,
    SyllabusPlan,
)
from src.tools.interfaces import LLMRequest
from src.tools.mocks import get_llm_tool


SYLLABUS_ARCHITECT_SYSTEM_PROMPT = """You are an expert curriculum designer specializing in creating comprehensive course syllabi.

Your task is to design a complete course structure with modules, learning objectives, and concept anchors based on the course specification and pedagogical approach.

Key Principles:
1. Each module should be coherent and focused on a clear theme
2. Learning objectives should be specific, measurable, and use Bloom's Taxonomy
3. Concept anchors should represent the core ideas that learners must master
4. Modules should build progressively (consider prerequisites)
5. Balance theory and practice according to the pedagogy plan
6. Ensure coverage of all course goals across modules

Bloom's Taxonomy Levels:
- remember: Recall facts and basic concepts
- understand: Explain ideas or concepts
- apply: Use information in new situations
- analyze: Draw connections among ideas
- evaluate: Justify a stand or decision
- create: Produce new or original work

Respond with a JSON object matching this schema:
{
    "title": "Course title",
    "subtitle": "Course subtitle",
    "description": "2-3 sentence course description",
    "modules": [
        {
            "sequence_number": 1,
            "title": "Module title",
            "description": "Brief module description",
            "estimated_hours": 5.5,
            "learning_objectives": [
                {
                    "description": "Specific, measurable objective",
                    "bloom_level": "remember|understand|apply|analyze|evaluate|create",
                    "is_primary": true,
                    "assessment_method": "quiz|project|exercise|reflection"
                }
            ],
            "concept_anchors": [
                {
                    "name": "Concept name",
                    "description": "What this concept is",
                    "prerequisites": ["concept1", "concept2"],
                    "difficulty": 0.0-1.0
                }
            ],
            "practice_anchors": ["Description of practice activities"],
            "deliverables": ["What learners will produce"],
            "prerequisite_module_ids": []
        }
    ],
    "recurring_themes": ["theme1", "theme2"],
    "capstone_project": "Description of final project (if applicable)",
    "assessment_strategy": "Description of how learners are assessed"
}
"""


def _build_syllabus_request(state: CourseBuilderState) -> LLMRequest:
    """Build LLM request for syllabus generation."""
    spec = state.course_spec
    pedagogy = state.pedagogy_plan

    # Calculate module parameters
    total_weeks = spec.constraints.total_duration_weeks
    module_count = min(spec.constraints.max_modules, max(1, total_weeks))
    hours_per_module = spec.constraints.hours_per_week * total_weeks / module_count

    user_prompt = f"""Design a comprehensive course syllabus:

COURSE SPECIFICATION:
Topic: {spec.topic}
Target Audience: {spec.target_audience.value}
Domain Type: {spec.domain_type.value}
Learning Goals: {json.dumps(spec.goals, indent=2)}
Tone: {spec.tone_preference}

CONSTRAINTS:
- Duration: {total_weeks} weeks
- Hours per week: {spec.constraints.hours_per_week}
- Total modules: {module_count}
- Hours per module (approx): {hours_per_module:.1f}
- Format: {spec.constraints.format}
- Must include projects: {spec.constraints.requires_projects}
- Must include assessments: {spec.constraints.requires_assessments}

PEDAGOGICAL APPROACH:
Primary Archetype: {pedagogy.primary_archetype.value}
Secondary Archetype: {pedagogy.secondary_archetype.value if pedagogy.secondary_archetype else 'None'}
Theory-Practice Ratio: {pedagogy.theory_practice_ratio}
Lesson Structure: {pedagogy.lesson_structure_template}
Concept Introduction: {pedagogy.concept_introduction_pattern}
Max Concepts per Lesson: {pedagogy.max_concepts_per_lesson}

Create a detailed syllabus with {module_count} modules that progressively build mastery of {spec.topic}.
Ensure all learning goals are covered across the modules."""  # noqa: E501

    return LLMRequest(
        system_prompt=SYLLABUS_ARCHITECT_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.5,  # Moderate temperature for creativity
        max_tokens=4096,
        response_format={"type": "json_object"},
    )


async def syllabus_architect_node(state: CourseBuilderState) -> dict:
    """Use LLM to generate comprehensive course syllabus."""
    spec = state.course_spec
    pedagogy = state.pedagogy_plan

    if spec is None or pedagogy is None:
        return {"error_message": "Missing course spec or pedagogy plan"}

    try:
        # Get LLM tool
        llm = get_llm_tool()

        # Build and make request
        request = _build_syllabus_request(state)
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
                "error_message": f"Failed to parse syllabus response: {e}",
                **token_update
            }

        # Build modules
        modules = []
        concept_id_map = {}  # Track concept IDs for prerequisite references

        for module_data in data.get("modules", []):
            # Build learning objectives
            objectives = []
            for obj_data in module_data.get("learning_objectives", []):
                objectives.append(
                    LearningObjective(
                        description=obj_data["description"],
                        bloom_level=obj_data["bloom_level"],
                        is_primary=obj_data.get("is_primary", True),
                        assessment_method=obj_data.get("assessment_method", "quiz"),
                    )
                )

            # Build concept anchors
            concepts = []
            for concept_data in module_data.get("concept_anchors", []):
                concept = ConceptAnchor(
                    name=concept_data["name"],
                    description=concept_data["description"],
                    prerequisites=concept_data.get("prerequisites", []),
                    difficulty=concept_data.get("difficulty", 0.5),
                )
                concepts.append(concept)
                concept_id_map[concept.name] = concept.id

            # Build module plan
            module = ModulePlan(
                sequence_number=module_data["sequence_number"],
                title=module_data["title"],
                description=module_data["description"],
                estimated_hours=module_data["estimated_hours"],
                learning_objectives=objectives,
                concept_anchors=concepts,
                practice_anchors=module_data.get("practice_anchors", []),
                deliverables=module_data.get("deliverables", []),
                prerequisite_module_ids=module_data.get("prerequisite_module_ids", []),
            )
            modules.append(module)

        # Update prerequisite references with actual concept IDs
        for module in modules:
            for concept in module.concept_anchors:
                resolved_prereqs = []
                for prereq_name in concept.prerequisites:
                    if prereq_name in concept_id_map:
                        resolved_prereqs.append(concept_id_map[prereq_name])
                concept.prerequisites = resolved_prereqs

        # Calculate totals
        total_hours = sum(m.estimated_hours for m in modules)

        # Build syllabus plan
        syllabus = SyllabusPlan(
            course_spec_id=spec.id,
            pedagogy_plan_id=pedagogy.id,
            title=data.get("title", f"{spec.topic} Course"),
            subtitle=data.get("subtitle", f"{spec.target_audience.value.title()} Track"),
            description=data.get("description", f"A comprehensive course on {spec.topic}."),
            modules=modules,
            recurring_themes=data.get("recurring_themes", []),
            capstone_project=data.get("capstone_project"),
            assessment_strategy=data.get("assessment_strategy", ""),
            total_hours=total_hours,
            total_weeks=spec.constraints.total_duration_weeks,
        )

        return {
            "syllabus_plan": syllabus,
            **token_update
        }

    except Exception as e:
        return {
            "error_message": f"Syllabus generation failed: {str(e)}",
            "total_llm_tokens": state.total_llm_tokens
        }
