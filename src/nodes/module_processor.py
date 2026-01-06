from src.graph.module_subgraph import build_module_subgraph
from src.schemas.state import CourseBuilderState, ModuleContent, ModuleProcessorState


async def module_processor_node(state: CourseBuilderState) -> dict:
    if not state.pending_modules or state.syllabus_plan is None:
        return {}

    module_id = state.pending_modules[0]
    module_plan = next(
        (module for module in state.syllabus_plan.modules if module.id == module_id),
        None,
    )
    if module_plan is None:
        return {"module_errors": {module_id: "Module plan not found"}}

    subgraph = build_module_subgraph()
    sub_state = ModuleProcessorState(module_plan=module_plan)
    result = await subgraph.ainvoke(sub_state.dict())

    module_content = ModuleContent(
        module_plan=module_plan,
        resources=result.get("curated_resources", []),
        lessons=result.get("lessons", []),
        exercises=result.get("exercises", []),
    )

    completed = dict(state.completed_modules)
    completed[module_id] = module_content
    pending = list(state.pending_modules)
    pending.pop(0)

    return {
        "completed_modules": completed,
        "pending_modules": pending,
        "current_module_id": module_id,
    }
