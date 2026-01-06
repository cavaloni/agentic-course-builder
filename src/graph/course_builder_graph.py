from langgraph.graph import END, StateGraph

from src.graph.checkpointer import get_checkpointer
from src.graph.routing import (
    check_curriculum_valid,
    check_links_valid,
    check_modules_complete,
    route_modules,
)
from src.nodes.course_editor import course_editor_node
from src.nodes.curriculum_verifier import curriculum_verifier_node
from src.nodes.error_handler import error_handler_node
from src.nodes.ingest import ingest_node
from src.nodes.link_verifier import link_verifier_node
from src.nodes.module_fanout import module_fanout_node
from src.nodes.module_processor import module_processor_node
from src.nodes.pedagogy_router import pedagogy_router_node
from src.nodes.publisher import publisher_node
from src.nodes.syllabus_architect import syllabus_architect_node
from src.schemas.state import CourseBuilderState


async def build_course_graph():
    graph = StateGraph(CourseBuilderState)

    graph.add_node("ingest", ingest_node)
    graph.add_node("pedagogy_router", pedagogy_router_node)
    graph.add_node("syllabus_architect", syllabus_architect_node)
    graph.add_node("module_fanout", module_fanout_node)
    graph.add_node("module_processor", module_processor_node)
    graph.add_node("course_editor", course_editor_node)
    graph.add_node("link_verifier", link_verifier_node)
    graph.add_node("curriculum_verifier", curriculum_verifier_node)
    graph.add_node("publisher", publisher_node)
    graph.add_node("error_handler", error_handler_node)

    graph.add_edge("ingest", "pedagogy_router")
    graph.add_edge("pedagogy_router", "syllabus_architect")
    graph.add_edge("syllabus_architect", "module_fanout")

    graph.add_conditional_edges(
        "module_fanout",
        route_modules,
        {
            "process_modules": "module_processor",
            "no_modules": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "module_processor",
        check_modules_complete,
        {
            "continue": "module_processor",
            "complete": "course_editor",
            "error": "error_handler",
        },
    )

    graph.add_edge("course_editor", "link_verifier")

    graph.add_conditional_edges(
        "link_verifier",
        check_links_valid,
        {
            "valid": "curriculum_verifier",
            "invalid": "module_processor",
            "fatal": "error_handler",
        },
    )

    graph.add_conditional_edges(
        "curriculum_verifier",
        check_curriculum_valid,
        {
            "valid": "publisher",
            "needs_revision": "course_editor",
            "fatal": "error_handler",
        },
    )

    graph.add_edge("publisher", END)
    graph.add_edge("error_handler", END)

    graph.set_entry_point("ingest")

    return graph.compile(checkpointer=get_checkpointer())
