from langgraph.graph import StateGraph

from src.schemas.state import ModuleProcessorState
from src.nodes.resource_finder import resource_finder_node
from src.nodes.curator import curator_node
from src.nodes.lesson_writer import lesson_writer_node
from src.nodes.exercise_designer import exercise_designer_node
from src.nodes.module_assembler import module_assembler_node
from src.nodes.module_checks import check_resources_sufficient


def build_module_subgraph():
    graph = StateGraph(ModuleProcessorState)

    graph.add_node("resource_finder", resource_finder_node)
    graph.add_node("curator", curator_node)
    graph.add_node("lesson_writer", lesson_writer_node)
    graph.add_node("exercise_designer", exercise_designer_node)
    graph.add_node("module_assembler", module_assembler_node)

    graph.add_edge("resource_finder", "curator")
    graph.add_conditional_edges(
        "curator",
        check_resources_sufficient,
        {
            "sufficient": "lesson_writer",
            "insufficient": "resource_finder",
            "max_retries": "lesson_writer",
        },
    )
    graph.add_edge("lesson_writer", "exercise_designer")
    graph.add_edge("exercise_designer", "module_assembler")

    graph.set_entry_point("resource_finder")
    graph.set_finish_point("module_assembler")

    return graph.compile()
