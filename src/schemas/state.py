from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal, Optional
import uuid

from pydantic import BaseModel, Field, HttpUrl


class AudienceLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class PedagogyArchetype(str, Enum):
    PSYCH_FIRST = "psych_first"
    CONCEPT_FIRST = "concept_first"
    PROJECT_FIRST = "project_first"
    TOOLCHAIN_FIRST = "toolchain_first"
    EXAM_FIRST = "exam_first"
    CASE_STUDY_FIRST = "case_study_first"


class DomainType(str, Enum):
    SKILL = "skill"
    KNOWLEDGE = "knowledge"
    JUDGMENT = "judgment"
    CREATIVE = "creative"


class ResourceType(str, Enum):
    ARTICLE = "article"
    VIDEO = "video"
    DOCUMENTATION = "documentation"
    TUTORIAL = "tutorial"
    BOOK = "book"
    TOOL = "tool"
    PAPER = "paper"


class ExerciseType(str, Enum):
    QUIZ = "quiz"
    CODING = "coding"
    PROJECT = "project"
    REFLECTION = "reflection"
    DISCUSSION = "discussion"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"
    SKIPPED = "skipped"


class CourseConstraints(BaseModel):
    """User-specified constraints for course generation."""

    total_duration_weeks: int = Field(ge=1, le=52)
    hours_per_week: float = Field(ge=1, le=40)
    format: Literal["self_paced", "cohort", "hybrid"] = "self_paced"
    requires_projects: bool = True
    requires_assessments: bool = True
    max_modules: int = Field(default=12, ge=1, le=50)


class CourseRequest(BaseModel):
    """Raw user input for course creation."""

    topic: str = Field(min_length=3, max_length=500)
    target_audience: AudienceLevel
    goals: list[str] = Field(min_length=1, max_length=10)
    constraints: CourseConstraints
    tone_preference: Optional[str] = None
    pedagogy_preference: Optional[PedagogyArchetype] = None
    additional_context: Optional[str] = None


class CourseSpec(BaseModel):
    """Normalized course specification after ingestion."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)

    topic: str
    target_audience: AudienceLevel
    goals: list[str]
    constraints: CourseConstraints
    tone_preference: str
    pedagogy_preference: Optional[PedagogyArchetype]

    domain_type: DomainType
    prerequisite_depth: Literal["none", "light", "moderate", "heavy"]
    estimated_complexity: float = Field(ge=0, le=1)

    version: str = "1.0.0"


class PedagogyRubricScores(BaseModel):
    """Scores used to determine pedagogy selection."""

    domain_type_fit: dict[PedagogyArchetype, float]
    safety_criticality: float = Field(ge=0, le=1)
    learner_motivation: Literal["job_pressure", "curiosity", "credential", "mixed"]
    prerequisite_depth: float = Field(ge=0, le=1)
    time_pressure: float = Field(ge=0, le=1)
    assessment_type: Literal["portfolio", "test", "both", "none"]


class PedagogyPlan(BaseModel):
    """Output of pedagogy router - governs all downstream generation."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    course_spec_id: str

    primary_archetype: PedagogyArchetype
    secondary_archetype: Optional[PedagogyArchetype] = None
    archetype_blend_ratio: float = Field(default=1.0, ge=0, le=1)

    rubric_scores: PedagogyRubricScores
    selection_rationale: str

    lesson_structure_template: str
    exercise_sequencing_rules: list[str]
    concept_introduction_pattern: str
    motivation_hooks_required: bool
    theory_practice_ratio: float = Field(ge=0, le=1)

    max_concepts_per_lesson: int = Field(default=3, ge=1, le=10)
    required_practice_per_concept: int = Field(default=2, ge=1, le=5)


class LearningObjective(BaseModel):
    """A specific, measurable learning objective."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    bloom_level: Literal[
        "remember",
        "understand",
        "apply",
        "analyze",
        "evaluate",
        "create",
    ]
    is_primary: bool = True
    assessment_method: str


class ConceptAnchor(BaseModel):
    """A key concept that must be covered."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    prerequisites: list[str] = Field(default_factory=list)
    difficulty: float = Field(ge=0, le=1)


class ModulePlan(BaseModel):
    """Plan for a single module within the course."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sequence_number: int
    title: str
    description: str
    estimated_hours: float

    learning_objectives: list[LearningObjective]
    concept_anchors: list[ConceptAnchor]
    practice_anchors: list[str]

    deliverables: list[str]
    prerequisite_module_ids: list[str] = Field(default_factory=list)

    status: Literal["pending", "in_progress", "complete", "error"] = "pending"
    retry_count: int = 0


class SyllabusPlan(BaseModel):
    """Complete syllabus structure for the course."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    course_spec_id: str
    pedagogy_plan_id: str

    title: str
    subtitle: str
    description: str

    modules: list[ModulePlan]

    recurring_themes: list[str]
    capstone_project: Optional[str]
    assessment_strategy: str

    total_hours: float
    total_weeks: int


class Resource(BaseModel):
    """An external resource with verification status."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    url: HttpUrl
    title: str
    source_domain: str
    resource_type: ResourceType

    relevance_score: float = Field(ge=0, le=1)
    quality_score: float = Field(ge=0, le=1)
    difficulty_level: AudienceLevel
    curator_notes: str

    verification_status: VerificationStatus = VerificationStatus.PENDING
    last_verified_at: Optional[datetime] = None
    http_status: Optional[int] = None

    associated_concept_ids: list[str] = Field(default_factory=list)
    citation_context: str


class LessonSection(BaseModel):
    """A section within a lesson page."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    heading: str
    content_markdown: str
    section_type: Literal[
        "introduction",
        "concept",
        "example",
        "practice",
        "summary",
        "resources",
    ]
    estimated_minutes: int
    resources: list[str] = Field(default_factory=list)


class LessonPage(BaseModel):
    """A complete lesson page."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    module_id: str
    sequence_number: int

    title: str
    slug: str

    sections: list[LessonSection]

    learning_objectives_covered: list[str]
    concepts_introduced: list[str]
    estimated_minutes: int

    previous_lesson_id: Optional[str] = None
    next_lesson_id: Optional[str] = None


class ExerciseRubric(BaseModel):
    """Grading rubric for an exercise."""

    criteria: list[dict[str, str]]
    passing_threshold: float = Field(ge=0, le=1)
    exemplar_solution: Optional[str] = None


class Exercise(BaseModel):
    """A practice exercise or project."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    module_id: str
    lesson_id: Optional[str] = None

    title: str
    exercise_type: ExerciseType
    difficulty: float = Field(ge=0, le=1)

    instructions_markdown: str
    starter_code: Optional[str] = None
    hints: list[str] = Field(default_factory=list)

    rubric: ExerciseRubric
    estimated_minutes: int

    concepts_practiced: list[str]


class LinkVerificationResult(BaseModel):
    """Result of verifying a single link."""

    resource_id: str
    url: HttpUrl
    is_valid: bool
    http_status: Optional[int]
    error_message: Optional[str]
    response_time_ms: Optional[int]
    verified_at: datetime = Field(default_factory=datetime.utcnow)


class LinkVerificationReport(BaseModel):
    """Aggregate report of all link verifications."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    results: list[LinkVerificationResult]

    total_links: int
    valid_links: int
    dead_link_count: int
    error_links: int

    @property
    def is_acceptable(self) -> bool:
        return self.dead_link_count == 0


class CurriculumIssue(BaseModel):
    """A specific issue found during curriculum verification."""

    severity: Literal["error", "warning", "info"]
    category: Literal[
        "coverage_gap",
        "difficulty_mismatch",
        "prerequisite_violation",
        "redundancy",
        "pedagogy_mismatch",
        "citation_missing",
    ]
    description: str
    affected_entities: list[str]
    suggested_fix: str


class CurriculumVerificationReport(BaseModel):
    """Report from curriculum verification."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    issues: list[CurriculumIssue]

    goals_coverage: dict[str, float]
    concepts_coverage: dict[str, bool]

    coherence_score: float = Field(ge=0, le=1)
    difficulty_progression_score: float = Field(ge=0, le=1)
    pedagogy_alignment_score: float = Field(ge=0, le=1)

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    @property
    def is_recoverable(self) -> bool:
        error_count = sum(1 for issue in self.issues if issue.severity == "error")
        return error_count <= 3


class ModuleContent(BaseModel):
    """Complete content for a processed module."""

    module_plan: ModulePlan
    resources: list[Resource]
    lessons: list[LessonPage]
    exercises: list[Exercise]


class ModuleProcessorState(BaseModel):
    """State object for the module subgraph."""

    module_plan: ModulePlan
    resources: list[Resource] = Field(default_factory=list)
    lessons: list[LessonPage] = Field(default_factory=list)
    exercises: list[Exercise] = Field(default_factory=list)
    curated_resources: list[Resource] = Field(default_factory=list)


class CourseBuilderState(BaseModel):
    """Main state object for the LangGraph course builder."""

    course_request: CourseRequest

    course_spec: Optional[CourseSpec] = None
    pedagogy_plan: Optional[PedagogyPlan] = None
    syllabus_plan: Optional[SyllabusPlan] = None

    pending_modules: list[str] = Field(default_factory=list)
    current_module_id: Optional[str] = None
    completed_modules: dict[str, ModuleContent] = Field(default_factory=dict)
    module_errors: dict[str, str] = Field(default_factory=dict)

    link_verification_report: Optional[LinkVerificationReport] = None
    curriculum_verification_report: Optional[CurriculumVerificationReport] = None

    retry_counts: dict[str, int] = Field(default_factory=dict)
    max_retries_per_node: int = 3
    max_module_errors: int = 2
    max_dead_links_before_retry: int = 5

    node_timings: dict[str, float] = Field(default_factory=dict)
    tool_call_counts: dict[str, int] = Field(default_factory=dict)
    total_llm_tokens: int = 0

    final_course: Optional[dict] = None
    error_message: Optional[str] = None

    class Config:
        arbitrary_types_allowed = True
