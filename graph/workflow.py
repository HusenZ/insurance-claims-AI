"""LangGraph workflow assembly."""

from langgraph.graph import END, StateGraph

from graph.nodes.damage_assessor import damage_assessor_node
from graph.nodes.decision import decision_node
from graph.nodes.document_validator import document_validator_node
from graph.nodes.fraud_detector import fraud_detector_node
from graph.nodes.intake import intake_node
from graph.nodes.policy_checker import policy_checker_node
from graph.nodes.supervisor import supervisor_node
from graph.state import ClaimState


def build_graph():
    """Build and compile the insurance claim workflow graph."""
    graph = StateGraph(ClaimState)

    graph.add_node("intake", intake_node)
    graph.add_node("document_validator", document_validator_node)
    graph.add_node("fraud_detector", fraud_detector_node)
    graph.add_node("damage_assessor", damage_assessor_node)
    graph.add_node("policy_checker", policy_checker_node)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("final_decision", decision_node)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "document_validator")

    graph.add_conditional_edges(
        "document_validator",
        lambda s: "parallel" if s["docs_valid"] else END,
        {"parallel": "fraud_detector", END: END},
    )

    graph.add_edge("fraud_detector", "damage_assessor")
    graph.add_edge("damage_assessor", "policy_checker")
    graph.add_edge("policy_checker", "supervisor")

    graph.add_conditional_edges(
        "supervisor",
        lambda s: "decision" if not s["needs_human_review"] else "await_human",
        {"decision": "final_decision", "await_human": "final_decision"},
    )

    graph.add_edge("final_decision", END)

    return graph.compile()


app_graph = build_graph()
