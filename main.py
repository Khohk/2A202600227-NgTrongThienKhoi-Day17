import os
import sys

# Fix Unicode trên Windows terminal (cp1252 không encode được tiếng Việt)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

import os
os.environ["ANONYMIZED_TELEMETRY"] = "False"

from langchain.schema import HumanMessage
from agent.graph import build_graph, MemoryState


def chat():
    print("=== Multi-Memory Agent ===")
    print("Nhập 'quit' để thoát, 'clear' để reset session.\n")

    graph, short_term, long_term, *_ = build_graph(user_id="user_01")

    while True:
        user_input = input("You: ").strip()
        if not user_input:
            continue
        if user_input.lower() == "quit":
            break
        if user_input.lower() == "clear":
            short_term.clear()
            print("[Session cleared]\n")
            continue

        short_term.add("human", user_input)
        state: MemoryState = {
            "messages": short_term.get_history(),
            "user_profile": {},
            "episodes": [],
            "semantic_hits": [],
            "memory_budget": 3000,
            "last_response": "",
        }

        result = graph.invoke(state)
        print(f"Agent: {result['last_response']}\n")


def run_benchmark():
    print("=== Running Benchmark (10 scenarios) ===\n")
    from benchmark.runner import BenchmarkRunner
    from benchmark.report import generate_report

    runner = BenchmarkRunner()
    results = runner.run()
    generate_report(results, output_path="BENCHMARK.md")
    print("\nDone! Xem BENCHMARK.md để xem kết quả.")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "benchmark":
        run_benchmark()
    else:
        chat()
