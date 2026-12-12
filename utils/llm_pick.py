
import os
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

def pick_llm(level: str = "low"):

    models = {
        "low": "openai/gpt-oss-20b",
        "medium": "openai/gpt-oss-20b",
        "high": "openai/gpt-oss-120b"
    }

    level = level.lower()

    if level not in models:
        raise ValueError(f"Unsupported level: {level}")

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY not found in .env")

    return ChatGroq(
        model=models[level],
        temperature=0,
        api_key=api_key
    )


if __name__ == "__main__":

    llm_obj = pick_llm("low")

    response = llm_obj.invoke(
        "What is the capital of France?"
    )

    print(response.content)
