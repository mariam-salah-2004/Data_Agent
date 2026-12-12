
import os
import sys

sys.path.append(
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..')
    )
)

from dotenv import load_dotenv
from groq import BadRequestError
from utils.llm_pick import pick_llm
from utils.etl_tools import ETLTools
from models.schema import ETLAgentSchema

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage
)

from langgraph.graph import StateGraph, START, END
from langchain.tools import tool


load_dotenv()


# ------------------------------------ AGENT TOOLS ------------------------------------ #


@tool
def extract_load_tool(url: str, output_folder: str, format: str) -> str:
    """
    Extract data from an API endpoint and save it to the desired location.

    Args:
        url: API endpoint.
        output_folder: Destination folder.
        format: Output format (csv, json, parquet).

    Returns:
        Success or failure message.
    """

    etl_tools = ETLTools()

    return etl_tools.extract_load(
        url,
        output_folder,
        format
    )


@tool
def transform_load_tool(
    input_file_path: str,
    output_folder: str,
    output_format: str,
    user_question: str
) -> str:
    """
    Transform data using Pandas and save it to the desired location.

    Args:
        input_file_path: Input file path.
        output_folder: Destination folder.
        output_format: Output format.
        user_question: Requested transformation.

    Returns:
        Execution result.
    """

    etl_tools = ETLTools()

    top_3_rows = etl_tools.transform_load_context(
        input_file_path
    )

    pick_llm("high")

    prompt = f"""
You are a Python Data Analyst who uses Pandas to analyze data.

Generate only executable Pandas Python code to perform
the requested ETL operations.

Requirements:
- Read the input file using Pandas.
- Create a DataFrame.
- Apply the transformations requested by the user.
- Save the transformed data to the specified output folder.
- Use the requested output format.
- Do not include explanations or Markdown code fences.

Input file: {input_file_path}

Output folder: {output_folder}

Output format: {output_format}

User question: {user_question}

Data context:
{top_3_rows}
"""

    response = llm.invoke(prompt).content

    # Clean generated Python code
    pandas_code = response.strip()

    if pandas_code.startswith("```"):
        pandas_code = pandas_code.split("\n", 1)[1]
        pandas_code = pandas_code.rsplit("```", 1)[0]

    if pandas_code.startswith("python"):
        pandas_code = pandas_code[len("python"):].strip()

    # Execute Pandas code
    results = etl_tools.execute_code(pandas_code)

    return f"""
Data transformation completed.

Output folder: {output_folder}
Output format: {output_format}

Pandas Code Executed:
{pandas_code}

Execution Result:
{results}
"""


# ------------------------------------ TOOLKIT ------------------------------------ #


tools = [
    extract_load_tool,
    transform_load_tool
]

llm = pick_llm("high")

llm_bind = llm.bind_tools(tools)


# ------------------------------------ AGENT GRAPH ------------------------------------ #


SYSTEM_PROMPT = """You are an ETL Data Agent.

You have tools that can:
1. Extract data from APIs and save it (extract_load_tool).
2. Transform existing data using Pandas (transform_load_tool).

Always respond by calling a tool; never write code or tutorials yourself.
Pick the right tool for the user's request. If both are needed, call them in order.
Once the tool results show the work is done, STOP calling tools and reply with a
short, clear confirmation (what was saved and where)."""


def llm_node(state: ETLAgentSchema):

    # Send real message objects (not a giant str() of them) so the model
    # understands tool results and stops, and the request stays small.
    base = [SystemMessage(content=SYSTEM_PROMPT)] + state.messages
    msgs = base

    # gpt-oss sometimes answers with a long text/script instead of a tool call and
    # Groq rejects it (400 tool_use_failed). Retry with a nudge instead of crashing.
    for attempt in range(3):
        try:
            response = llm_bind.invoke(msgs)
            break
        except BadRequestError as e:
            if "tool_use_failed" not in str(e) or attempt == 2:
                raise
            msgs = base + [HumanMessage(
                content="Call the appropriate tool now. Do not write code or explanations."
            )]

    # Return ONLY the new message: `messages` has an `add` reducer, so returning
    # the whole list again would duplicate the history on every step.
    return {"messages": [response]}


def tool_node(state: ETLAgentSchema):
    """
    Execute the tools requested by the LLM.
    """

    tools_results = []

    tools_by_name = {
        t.name: t for t in tools
    }

    tool_calls = state.messages[-1].tool_calls

    for tool_call in tool_calls:

        selected_tool = tools_by_name[tool_call["name"]]

        observation = selected_tool.invoke(
            tool_call["args"]
        )

        tools_results.append(
            ToolMessage(
                content=str(observation),
                tool_call_id=tool_call["id"]
            )
        )

    return {"messages": tools_results}


# ------------------------------------ GRAPH ------------------------------------ #


etl_analyst_graph = StateGraph(ETLAgentSchema)

etl_analyst_graph.add_node(
    "llm_node",
    llm_node
)

etl_analyst_graph.add_node(
    "tool_node",
    tool_node
)

etl_analyst_graph.add_edge(
    START,
    "llm_node"
)


def is_tool_call(state: ETLAgentSchema):

    tool_calls = state.messages[-1].tool_calls

    tool_rounds = sum(isinstance(m, ToolMessage) for m in state.messages)

    if tool_calls and tool_rounds < 4:
        return "tool_node"

    return "end"


etl_analyst_graph.add_conditional_edges(
    "llm_node",
    is_tool_call,
    {
        "tool_node": "tool_node",
        "end": END
    }
)

etl_analyst_graph.add_edge(
    "tool_node",
    "llm_node"
)


etl_analyst = etl_analyst_graph.compile()

