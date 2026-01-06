"""Course editor node - assembles final course and makes LLM-driven improvements."""

from typing import Optional
from src.schemas.state import CourseBuilderState, CurriculumVerificationReport
from src.tools.interfaces import LLMRequest
from src.tools.mocks import get_llm_tool


COURSE_EDITOR_SYSTEM_PROMPT = """You are an expert course editor and quality assurance specialist.

Your task is to review a course and suggest improvements to address curriculum verification issues.

Review Principles:
1. Maintain pedagogical coherence
2. Preserve the author's voice and approach
3. Focus on addressing identified issues
4. Suggest specific, actionable improvements
5. Consider learner experience and engagement

When issues are found, suggest targeted improvements that:
- Fill coverage gaps without redundancy
- Adjust difficulty progression smoothly
- Strengthen prerequisite relationships
- Enhance pedagogical alignment
- Add missing citations or context

Respond with a brief summary of changes made, not the full course content.
"""


async def course_editor_node(state: CourseBuilderState) -> dict:
    """
    Assemble the final course and optionally improve it based on verification feedback.

    If curriculum verification found issues, use LLM to suggest improvements.
    Otherwise, simply assemble the course from completed modules.
    """
    syllabus = state.syllabus_plan
    if syllabus is None:
        return {"error_message": "Syllabus plan missing"}

    try:
        # Assemble course from completed modules
        modules = []
        for module in syllabus.modules:
            content = state.completed_modules.get(module.id)
            if content is None:
                continue
            modules.append(
                {
                    "module": module,
                    "lessons": content.lessons,
                    "exercises": content.exercises,
                    "resources": content.resources,
                }
            )

        # Build course structure
        course = {
            "course_spec": state.course_spec,
            "pedagogy_plan": state.pedagogy_plan,
            "syllabus": syllabus,
            "modules": modules,
            "metadata": {
                "total_modules": len(modules),
                "total_lessons": sum(len(m["lessons"]) for m in modules),
                "total_exercises": sum(len(m["exercises"]) for m in modules),
            }
        }

        # If curriculum verification found issues, use LLM to improve
        verification_report = state.curriculum_verification_report
        if verification_report and not verification_report.is_valid and verification_report.is_recoverable:
            course = await _improve_course_with_llm(state, course, verification_report)

        return {"final_course": course}

    except Exception as e:
        return {
            "error_message": f"Course editing failed: {str(e)}",
            "final_course": None
        }


async def _improve_course_with_llm(
    state: CourseBuilderState,
    course: dict,
    verification_report: CurriculumVerificationReport
) -> dict:
    """Use LLM to improve course based on verification feedback."""
    try:
        llm = get_llm_tool()

        # Format issues for LLM
        issues_by_severity = {}
        for issue in verification_report.issues:
            severity = issue.severity
            if severity not in issues_by_severity:
                issues_by_severity[severity] = []
            issues_by_severity[severity].append(issue)

        # Build prompt
        issues_text = "\n\n".join(
            f"{severity.upper()} ISSUES:\n" + "\n".join(
                f"- {issue.category}: {issue.description}\n  Affected: {issue.affected_entities}\n  Fix: {issue.suggested_fix}"
                for issue in issues
            )
            for severity, issues in sorted(issues_by_severity.items(), reverse=True)
        )

        user_prompt = f"""Review and suggest improvements for this course:

COURSE: {course['syllabus'].title}
TOTAL MODULES: {course['metadata']['total_modules']}
TOTAL LESSONS: {course['metadata']['total_lessons']}
TOTAL EXERCISES: {course['metadata']['total_exercises']}

CURRICULUM VERIFICATION ISSUES:
{issues_text}

COVERAGE SCORES:
- Goals Coverage: {verification_report.goals_coverage}
- Coherence: {verification_report.coherence_score:.2f}
- Difficulty Progression: {verification_report.difficulty_progression_score:.2f}
- Pedagogy Alignment: {verification_report.pedagogy_alignment_score:.2f}

Suggest specific improvements to address these issues while maintaining course quality.
Focus on the most critical issues first.
Provide your response as a brief summary of recommended changes."""

        request = LLMRequest(
            system_prompt=COURSE_EDITOR_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.4,  # Lower temperature for focused improvements
            max_tokens=1024,
        )

        response = await llm.complete(request)

        # Add improvement suggestions to course metadata
        course["metadata"]["improvement_suggestions"] = response.content
        course["metadata"]["verification_issues_addressed"] = len(verification_report.issues)

        return course

    except Exception as e:
        print(f"LLM course improvement failed: {e}")
        # Return original course if improvement fails
        return course
