from dataclasses import dataclass
from typing import Protocol

from src.schemas.state import LessonPage, Resource, SyllabusPlan


@dataclass
class DetectionResult:
    failure_type: str
    severity: str
    details: dict
    suggested_action: str
    is_recoverable: bool


class FailureDetector(Protocol):
    def detect(self, state) -> list[DetectionResult]:
        ...


class WeakRetrievalDetector:
    def __init__(self, min_relevance: float = 0.3, min_resources: int = 3):
        self.min_relevance = min_relevance
        self.min_resources = min_resources

    def detect(self, resources: list[Resource], query_context: str) -> list[DetectionResult]:
        results = []
        high_relevance = [r for r in resources if r.relevance_score >= self.min_relevance]

        if len(high_relevance) < self.min_resources:
            results.append(
                DetectionResult(
                    failure_type="weak_retrieval",
                    severity="medium",
                    details={
                        "query": query_context,
                        "total_resources": len(resources),
                        "high_relevance_count": len(high_relevance),
                        "threshold": self.min_relevance,
                    },
                    suggested_action="reformulate_query",
                    is_recoverable=True,
                )
            )

        return results


class PrerequisiteViolationDetector:
    def detect(self, syllabus: SyllabusPlan, lessons: list[LessonPage]) -> list[DetectionResult]:
        results = []
        introduced_concepts: set[str] = set()

        for module in sorted(syllabus.modules, key=lambda m: m.sequence_number):
            module_lessons = [l for l in lessons if l.module_id == module.id]
            for lesson in sorted(module_lessons, key=lambda l: l.sequence_number):
                for concept_id in lesson.concepts_introduced:
                    concept = self._get_concept(syllabus, concept_id)
                    if concept:
                        for prereq_id in concept.prerequisites:
                            if prereq_id not in introduced_concepts:
                                results.append(
                                    DetectionResult(
                                        failure_type="prerequisite_violation",
                                        severity="critical",
                                        details={
                                            "concept": concept.name,
                                            "missing_prereq": prereq_id,
                                            "lesson": lesson.title,
                                            "module": module.title,
                                        },
                                        suggested_action="reorder_lessons",
                                        is_recoverable=True,
                                    )
                                )
                        introduced_concepts.add(concept_id)

        return results

    def _get_concept(self, syllabus: SyllabusPlan, concept_id: str):
        for module in syllabus.modules:
            for concept in module.concept_anchors:
                if concept.id == concept_id:
                    return concept
        return None


class HallucinatedURLDetector:
    def __init__(self):
        self.search_returned_urls: set[str] = set()

    def register_search_result(self, url: str):
        self.search_returned_urls.add(url)

    def detect(self, resources: list[Resource]) -> list[DetectionResult]:
        results = []

        for resource in resources:
            if str(resource.url) not in self.search_returned_urls:
                results.append(
                    DetectionResult(
                        failure_type="hallucinated_url",
                        severity="critical",
                        details={"url": str(resource.url), "resource_id": resource.id},
                        suggested_action="remove_resource",
                        is_recoverable=True,
                    )
                )

        return results
