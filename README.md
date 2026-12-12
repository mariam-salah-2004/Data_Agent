#  Data Agent: Ask Your Database in Plain English

A multi-agent system built with **LangGraph** that takes a question typed in the terminal, decides what kind of task it is, and hands it to the right specialist agent:

-  **SQL Analyst**: answers questions about a PostgreSQL database by generating, safety-checking and executing SQL, then explaining the result in plain language.
-  **ETL Analyst**: extracts data from an API and saves it as CSV / JSON / Parquet, or transforms an existing file with Pandas.

No SQL to write, no scripts to run by hand. Just ask.

```
You > Which city has the most users?

[Route: SQL]
Agent > Cairo has the most users, with ...
```

---

## Table of contents

- [Features](#features)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Sample dataset](#sample-dataset)
- [Getting started](#getting-started)
- [Usage and example questions](#usage-and-example-questions)
- [Design decisions](#design-decisions)
- [Limitations and security notes](#limitations-and-security-notes)


---

## Features

- **Natural-language interface**: one prompt in the terminal for every task.
- **Automatic routing**: an LLM router with structured output classifies each request as `sql` or `etl`.
- **Schema-aware text-to-SQL**: the live database schema and sample data are injected into the prompt, so queries use real table and column names.
- **Built-in safety judge**: a second LLM pass approves read-only queries only and cancels anything that could modify the database.
- **Tool-calling ETL agent**: extracts API data and transforms files with generated Pandas code.
- **Multiple output formats**: CSV, JSON and Parquet.
- **Transparent output**: the terminal shows the chosen route and the raw tool results, not just the final answer.

---

## Architecture

```
                         ┌───────────────────┐
   your question ───────►│      Router       │
                         │ (structured output)│
                         └─────────┬─────────┘
                       "sql"       │       "etl"
                  ┌────────────────┴────────────────┐
                  ▼                                 ▼
          ┌───────────────┐                 ┌───────────────┐
          │  SQL Analyst  │                 │  ETL Analyst  │
          └───────────────┘                 └───────────────┘
```

### SQL Analyst pipeline

```
curate question → build schema context → generate SQL → safety judge ─┬─► execute → final answer
                                                                      └─► cancel (unsafe)
```

1. **Curate**: rewrite the user's question into a clean, unambiguous form.
2. **Build context**: read the schema of the `public` schema, with column types and sample rows, into the prompt.
3. **Generate**: produce a PostgreSQL query (limited to 10 rows unless the user asks for more).
4. **Judge**: a structured-output LLM call returns `Yes` / `No` plus comments. Only `Yes` continues.
5. **Execute**: run the query on PostgreSQL.
6. **Answer**: turn the raw result into a short, user-friendly answer with no SQL or technical details.

### ETL Analyst loop

```
        ┌──────────► LLM (tool-calling) ──── no tool call ───► END
        │                    │
        │               tool call
        │                    ▼
        └────────────── Tool node
                  extract_load_tool / transform_load_tool
```

- `extract_load_tool(url, output_folder, format)`: fetches JSON from an API and saves it as `extracted_data.<format>`.
- `transform_load_tool(input_file_path, output_folder, output_format, user_question)`: reads a preview of the file, asks an LLM to write Pandas code for the requested transformation, and runs it.

The loop ends when the model stops calling tools, with a cap on tool rounds to avoid infinite loops.

---

## Tech stack

| Area | Tools |
|------|-------|
| Orchestration | LangGraph, LangChain |
| LLMs | Groq: `openai/gpt-oss-20b`, `openai/gpt-oss-120b` |
| Database | PostgreSQL (`psycopg2`) |
| Data | Pandas, PyArrow |
| Validation | Pydantic |
| Config | python-dotenv |

---

## Project structure

```
.
├── main.py                  # interactive terminal app
├── feed_db.py               # creates the tables and loads the CSVs into PostgreSQL
├── agents/
│   ├── data_agent.py        # router + top-level graph
│   ├── sql_analyst.py       # text-to-SQL pipeline
│   └── etl_analyst.py       # tool-calling ETL agent
├── models/
│   └── schema.py            # Pydantic state and structured-output schemas
├── utils/
│   ├── llm_pick.py          # chooses the Groq model by level (low / medium / high)
│   ├── database.py          # schema inspection and query execution
│   └── etl_tools.py         # extract / transform helpers
├── data/                    # sample ride-hailing dataset (CSV)
│   └── extract/             # output folder for extracted API data
├── .env.example             # template for your environment variables
└── pyproject.toml
```

---

## Sample dataset

A synthetic ride-hailing dataset with five related tables:

| Table | Description |
|-------|-------------|
| `users` | riders and drivers: name, city, province, user type, signup date |
| `rides` | trips: pickup / dropoff times and coordinates, distance, fare, surge, status, cancellation reason |
| `vehicles` | drivers' cars: make, model, year, color, plate |
| `payments` | payments per ride: amount, method, status, time |
| `ratings` | ratings and comments left after rides |

`feed_db.py` creates all of the tables and loads the CSV files from `data/`.

---

## Getting started

### Prerequisites

- Python **3.14+**
- A running **PostgreSQL** instance
- A free **Groq API key** from [console.groq.com](https://console.groq.com)
- [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>

# 2. Install dependencies
uv sync
# or: pip install -e .
```

### Configuration

Copy the template and fill in your values:

```bash
cp .env.example .env
```

```env
GROQ_API_KEY=your_groq_api_key

host=localhost
port=5432
database=your_database
user=your_user
password=your_password
```

> ⚠️ Never commit your `.env` file. It is already listed in `.gitignore`.

### Load the sample data

```bash
python feed_db.py
```

### Run the agent

```bash
python main.py
```

Type `exit` (or press `Ctrl+C`) to quit.

---

## Usage and example questions

Type any question at the `You >` prompt. The agent prints the route it chose, any tool results, and the final answer.

### SQL questions

```
How many rides do we have in total?
What are the different types of payment methods we have in our database?
What is the average fare of completed rides?
Which city has the most users?
What are the top 5 most common vehicle makes?
What is the average rating given by riders?
How many rides were cancelled and what are the most common cancellation reasons?
What is the total amount of successful payments per payment method?
```

### ETL requests

```
I want to extract the data from the API endpoint 'https://jsonplaceholder.typicode.com/users' and save it to data/extract folder in csv format
```

```
I want to extract the data from the API endpoint 'https://raw.githubusercontent.com/PokeAPI/api-data/master/data/api/v2/pokemon/index.json' and save it to data/extract folder in csv format
```

Extracted files are written to `data/extract/extracted_data.<format>`.

---

## Design decisions

**Structured output for routing and judging.** Both the router and the SQL safety judge return Pydantic models (`Literal["sql", "etl"]` and `Literal["Yes", "No"]`), so the graph branches on validated values instead of parsing free text.

**Right-sized models.** `pick_llm` maps a level to a model: the lighter `gpt-oss-20b` handles curation, SQL generation and summaries, while `gpt-oss-120b` handles routing and tool calling where reliability matters most.

**Graph state with reducers.** The `messages` field uses an `add` reducer, so nodes must return only the *new* messages. Returning the whole list again duplicates the history on every step. This was the root cause of a token-limit error during development, and the fix was to return `{"messages": [new_message]}` from each node.

**Real messages, not stringified history.** The ETL agent passes proper message objects (system, human, AI, tool) to the model instead of a giant `str()` of the history. The model understands tool results and stops when the work is done.

**Resilience around model quirks.** If the model answers with prose instead of a tool call and Groq rejects it (`tool_use_failed`), the node retries with a short nudge. Tool rounds are capped so the loop always ends.

**Resilient HTTP extraction.** The extractor sets a timeout and a `User-Agent`, falls back to `curl` if Python's connection is reset, and accepts both paginated (`{"results": [...]}`) and plain-list JSON responses.



---

## Limitations and security notes

-  The ETL agent runs **LLM-generated Pandas code with `exec`**. Use it only with data and in an environment you trust, ideally a sandbox or container.
-  The SQL safety check is **LLM-based**, so it is a guardrail and not a guarantee. For anything beyond a demo, also connect with a **read-only database user**.
-  Free Groq tiers have **token-per-minute limits**, so long prompts may be rate limited.
-  LLM output can **vary between runs**. If a generated query looks off, rephrase and ask again.
-  `extract_load_tool` currently saves one file per call (`extracted_data.<format>`), so a second extraction to the same folder overwrites the first.

---

<img width="3200" height="1800" alt="etl-analyst-loop" src="https://github.com/user-attachments/assets/3cbac5ee-95d5-46da-a560-cd1d19f914b3" />

<img width="3200" height="1800" alt="sql-analyst-pipeline" src="https://github.com/user-attachments/assets/cbac033c-8828-4b9f-9288-aea09f3caa67" />

<img width="3200" height="1800" alt="orchestration-overview" src="https://github.com/user-attachments/assets/1e6ebb14-eff2-4f43-b066-c0b70d661969" />


