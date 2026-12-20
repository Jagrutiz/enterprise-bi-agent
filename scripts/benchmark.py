import math
import statistics
import time

import httpx

URL = "http://127.0.0.1:8000/api/v1/ask"
ROUNDS = 2
PAUSE_SECONDS = 10

QUESTIONS = [
    "Which city has the most customers?",
    "What is the total revenue by product category?",
    "Who are the top 5 customers by total spending?",
    "How many orders were cancelled or returned?",
    "What is the average order value by customer segment?",
]


def ask(client: httpx.Client, question: str) -> dict:
    response = client.post(URL, json={"question": question})
    response.raise_for_status()
    return response.json()


def main() -> None:
    latencies, total, successes, total_retries = [], 0, 0, 0

    with httpx.Client(timeout=60) as client:
        print("Warm-up call (not counted)...")
        ask(client, QUESTIONS[0])

        for _ in range(ROUNDS):
            for question in QUESTIONS:
                total += 1
                try:
                    body = ask(client, question)
                except httpx.HTTPError as exc:
                    print(f"ERROR    {type(exc).__name__}  {question}")
                    time.sleep(PAUSE_SECONDS)
                    continue
                latencies.append(body["latency_ms"])
                total_retries += body["retries"]
                successes += body["status"] == "success"
                print(
                    f"{body['status']:8} {body['latency_ms']:6} ms  "
                    f"retries={body['retries']}  {question}"
                )
                time.sleep(PAUSE_SECONDS)  # stay polite to the free-tier rate limit

    if not latencies:
        print("No calls completed, so there are no numbers to report.")
        return

    latencies.sort()
    p95_index = max(0, math.ceil(0.95 * len(latencies)) - 1)
    print()
    print(f"Requests        : {total}")
    print(f"Success rate    : {successes / total:.0%}")
    print(f"Avg retries     : {total_retries / len(latencies):.2f} per request")
    print(f"Latency median  : {statistics.median(latencies):.0f} ms")
    print(f"Latency p95     : {latencies[p95_index]} ms")
    print(f"Latency min/max : {latencies[0]} / {latencies[-1]} ms")


if __name__ == "__main__":
    main()