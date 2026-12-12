import os
import sys

sys.path.append(
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..')
    )
)

from agents.etl_analyst import etl_analyst
from agents.sql_analyst import sql_analyst

from utils.llm_pick import pick_llm

from models.schema import RouterSchema, DataAgentSchema

from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END


# ---------------------------- LLM ---------------------------- #

llm = pick_llm("high")

llm_router = llm.with_structured_output(RouterSchema)


# ---------------------------- DATA AGENT GRAPH ---------------------------- #

def router_node(state: DataAgentSchema):

    message = state.messages[-1].content

    route_response = llm_router.invoke(message)

    state.route_response = route_response.answer

    return state


def etl_node(state: DataAgentSchema):

    message = state.messages[-1].content

    response = etl_analyst.invoke({
        "messages": [
            HumanMessage(content=message)
        ]
    })

    state.messages = state.messages + [response]

    return state


def sql_node(state: DataAgentSchema):

    message = state.messages[-1].content

    input_schema = {
        "messages": [],
        "user_question": message,
        "curated_ques": "",
        "prompt_query_context": "",
        "generated_sql_query": "",
        "is_safe": "No",
        "comments": "",
        "sql_query_execution_result": "",
        "final_answer": ""
    }

    response = sql_analyst.invoke(input_schema)

    state.messages = state.messages + [response]

    return state


# ---------------------------- GRAPH ---------------------------- #

data_agent_graph = StateGraph(DataAgentSchema)

data_agent_graph.add_node("router_node", router_node)
data_agent_graph.add_node("etl_node", etl_node)
data_agent_graph.add_node("sql_node", sql_node)

data_agent_graph.add_edge(START, "router_node")


def route_edge(state: DataAgentSchema):

    if state.route_response == "sql":
        return "sql_node"

    elif state.route_response == "etl":
        return "etl_node"

    else:
        raise ValueError(
            f"Invalid route response: {state.route_response}"
        )


data_agent_graph.add_conditional_edges(
    "router_node",
    route_edge,
    {
        "sql_node": "sql_node",
        "etl_node": "etl_node"
    }
)

data_agent = data_agent_graph.compile()


# ---------------------------- VISUALIZE GRAPH ---------------------------- #

if __name__ == "__main__":
    try:
        from IPython.display import Image

        img = Image(data_agent.get_graph().draw_mermaid_png())
        with open("data_agent_graph.png", "wb") as f:
            f.write(img.data)
    except Exception:
        pass

