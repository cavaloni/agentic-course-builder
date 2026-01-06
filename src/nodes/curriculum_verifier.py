from src.schemas.state import CourseBuilderState, CurriculumVerificationReport


def curriculum_verifier_node(state: CourseBuilderState) -> dict:
    goals = state.course_spec.goals if state.course_spec else []
    report = CurriculumVerificationReport(
        issues=[],
        goals_coverage={goal: 1.0 for goal in goals},
        concepts_coverage={},
        coherence_score=0.9,
        difficulty_progression_score=0.8,
        pedagogy_alignment_score=0.9,
    )
    return {"curriculum_verification_report": report}
