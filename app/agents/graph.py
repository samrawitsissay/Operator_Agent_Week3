
from langgraph.graph import StateGraph, START, END

from app.agents.state import OperatorState
from app.agents.lead_operator import lead_operator_agent
from app.agents.research_agent import research_agent
from app.agents.qualification_agent import qualification_agent
from app.agents.outreach_agent import outreach_agent
from app.agents.conversation_agent import conversation_agent
from app.agents.pilot_delivery_agent import pilot_delivery_agent


def route_to_agent(state: OperatorState):
    next_step = state.get("next_step", "stop")

    allowed_routes = {
        "qualification-agent",
        "outreach-agent",
        "stop",
    }

    if next_step not in allowed_routes:
        return "stop"

    return next_step


def build_operator_graph():
    graph = StateGraph(OperatorState)

    graph.add_node("lead_operator", lead_operator_agent)
    graph.add_node("research-agent", research_agent)
    graph.add_node("qualification-agent", qualification_agent)
    graph.add_node("outreach-agent", outreach_agent)
    graph.add_node("conversation-agent", conversation_agent)
    graph.add_node("pilot-delivery-agent", pilot_delivery_agent)

    graph.add_edge(START, "lead_operator")

    graph.add_conditional_edges(
        "lead_operator",
        lambda state: state.get("next_step", "stop"),
        {
            "research-agent": "research-agent",
            "outreach-agent": "outreach-agent",
            "conversation-agent": "conversation-agent",
            "pilot-delivery-agent": "pilot-delivery-agent",
            "stop": END,
        },
    )

    graph.add_conditional_edges(
        "research-agent",
        route_to_agent,
        {
            "qualification-agent": "qualification-agent",
            "outreach-agent": "outreach-agent",
            "stop": END,
        },
    )

    graph.add_conditional_edges(
        "qualification-agent",
        route_to_agent,
        {
            "qualification-agent": "qualification-agent",
            "outreach-agent": "outreach-agent",
            "stop": END,
        },
    )

    graph.add_edge("outreach-agent", END)
    graph.add_edge("conversation-agent", END)
    graph.add_edge("pilot-delivery-agent", END)

    return graph.compile()


operator_graph = build_operator_graph()
