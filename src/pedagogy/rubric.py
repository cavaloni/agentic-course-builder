from src.schemas.state import CourseSpec, PedagogyArchetype


def select_pedagogy(spec: CourseSpec) -> PedagogyArchetype:
    if spec.pedagogy_preference:
        return spec.pedagogy_preference
    if spec.domain_type.value == "skill":
        return PedagogyArchetype.TOOLCHAIN_FIRST
    if spec.domain_type.value == "judgment":
        return PedagogyArchetype.CASE_STUDY_FIRST
    return PedagogyArchetype.CONCEPT_FIRST
