from langgraph.graph import END, StateGraph

from app.graph.nodes import (
    fuse_results,
    parse_email_node,
    run_text_engine,
    run_vision_engine,
)
from app.graph.state import AnalysisState

workflow = StateGraph(AnalysisState)

workflow.add_node("parse_email", parse_email_node)
workflow.add_node("run_text", run_text_engine)
workflow.add_node("run_vision", run_vision_engine)
workflow.add_node("fuse", fuse_results)

workflow.set_entry_point("parse_email")
workflow.add_edge("parse_email", "run_text")
workflow.add_edge("parse_email", "run_vision")
workflow.add_edge("run_text", "fuse")
workflow.add_edge("run_vision", "fuse")
workflow.add_edge("fuse", END)

graph = workflow.compile()

