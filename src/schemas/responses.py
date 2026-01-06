from pydantic import BaseModel
from typing import Optional

from src.schemas.state import CourseSpec, PedagogyPlan, SyllabusPlan, LinkVerificationReport


class BuildCourseResponse(BaseModel):
    course_spec: CourseSpec
    pedagogy_plan: PedagogyPlan
    syllabus_plan: SyllabusPlan
    link_verification_report: Optional[LinkVerificationReport] = None
    final_course: Optional[dict] = None
