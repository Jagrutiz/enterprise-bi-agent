import sys
import time

from bi_agent.agent.graph import run_agent

question = " ".join(sys.argv[1:]) or "Which city has the most customers?"

start = time.time()
final = run_agent(question)
elapsed = time.time() - start

print("Question :", question)
print("SQL      :", final.get("sql"))
print("Status   :", final.get("status"))
print("Retries  :", final.get("retries"))
if final.get("error"):
    print("Error    :", final["error"])
print("Rows     :", final.get("rows"))
print("Summary  :", final.get("summary"))
print(f"Latency  : {elapsed:.1f}s")