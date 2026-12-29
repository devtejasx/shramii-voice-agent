"""Makes the two LangSmith traces and prints a public link for each:  python -m voice_agent.traces

Needs LANGSMITH_API_KEY in .env. The links are public, which is fine here because all customers are made up.
  success: B03 confirms, gives details and asks a question that the FAQ answers.
  failed : the same call, but the model server cannot be reached. strict=True lets the error show instead of sending
           the call to a human, which is what the normal run does.
"""
import os
import sys
import time
import uuid

from langsmith import Client

from .run import run_day


def traced(name: str, strict: bool = False) -> str:
    trace_id = uuid.uuid4()
    try:
        run_day(["B03"], strict=strict, langsmith_extra={"run_id": trace_id, "name": name, "tags": [name]})
        print(f"{name}: run finished")
    except Exception as error:
        print(f"{name}: run stopped with {type(error).__name__}: {error}")
    client = Client()
    client.flush()
    for wait in (2, 5, 10):          # LangSmith needs a moment before a new trace can be shared
        time.sleep(wait)
        try:
            return client.share_run(trace_id)
        except Exception as error:
            problem = error
    return f"could not share ({problem}). Open the project in LangSmith and press Share."


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.getenv("LANGSMITH_API_KEY"):
        sys.exit("Add LANGSMITH_API_KEY to .env first (see .env.example).")
    os.environ["LANGSMITH_TRACING"] = "true"
    print("Successful trace:", traced("success"))
    os.environ["OLLAMA_URL"] = "http://localhost:9"      # nothing listens here, so the model call must fail
    print("Failed trace:    ", traced("failed", strict=True))


if __name__ == "__main__":
    main()
