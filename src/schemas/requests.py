from pydantic import BaseModel
from src.schemas.state import CourseRequest


class BuildCourseRequest(BaseModel):
    course_request: CourseRequest
