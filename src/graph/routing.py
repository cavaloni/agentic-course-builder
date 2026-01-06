from typing import Literal

from src.schemas.state import CourseBuilderState


def route_modules(state: CourseBuilderState) -> Literal["process_modules", "no_modules"]:
    if state.pending_modules:
        return "process_modules"
    return "no_modules"


def check_modules_complete(
    state: CourseBuilderState,
) -> Literal["continue", "complete", "error"]:
    if state.module_errors and len(state.module_errors) > state.max_module_errors:
        return "error"
    if state.pending_modules:
        return "continue"
    return "complete"


def check_links_valid(state: CourseBuilderState) -> Literal["valid", "invalid", "fatal"]:
    report = state.link_verification_report
    if report is None:
        return "invalid"
    if report.dead_link_count == 0:
        return "valid"
    if report.dead_link_count <= state.max_dead_links_before_retry:
        return "invalid"
    return "fatal"


def check_curriculum_valid(
    state: CourseBuilderState,
) -> Literal["valid", "needs_revision", "fatal"]:
    report = state.curriculum_verification_report
    if report is None:
        return "needs_revision"
    if report.is_valid:
        return "valid"
    if report.is_recoverable:
        return "needs_revision"
    return "fatal"
