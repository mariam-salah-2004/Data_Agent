from langchain_core.messages import HumanMessage

from agents.data_agent import data_agent

LINE = "=" * 70


def extract_answer(result: dict) -> str:
    """Pull the readable final answer out of the agent state (SQL or ETL path)."""
    last = result["messages"][-1]

    if isinstance(last, dict):                      # sub-agent state
        if last.get("final_answer"):                # SQL path
            return last["final_answer"]

        # ETL path: last non-empty AI reply, else the last tool result
        msgs = last.get("messages", [])
        for m in reversed(msgs):
            if m.type == "ai" and str(m.content).strip():
                return m.content
        for m in reversed(msgs):
            if m.type == "tool":
                return m.content
        return "(no answer returned)"

    return getattr(last, "content", str(last))


def main():
    print(f"\n{LINE}\n  Data Agent  |  to finish write exit \n{LINE}")

    while True:
        try:
            question = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if question.lower() in ("exit", "quit", "q"):
            break
        if not question:
            continue

        try:
            result = data_agent.invoke({
                "messages": [HumanMessage(content=question)],
                "route_response": "",
            })
            print(f"\n[Route: {result['route_response'].upper()}]")
            sub = result["messages"][-1]
            if isinstance(sub, dict):
                for m in sub.get("messages", []):
                    if m.type == "tool":
                        print(f"[Tool result] {m.content}")
            print(f"Agent > {extract_answer(result)}")
        except Exception as e:
            print(f"Error > {e}")

        print("-" * 70)

    print("Bye!")


if __name__ == "__main__":
    main()


