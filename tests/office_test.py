"""The office test: everyday questions for the running Evolve, marked by fixed rules. No model judges a model.

  python3 tests/office_test.py                         test the default model
  python3 tests/office_test.py qwen2.5-coder:14b ...   compare models
Marks are a guide: a rule can miss a good answer or let a weak one through, so read the answers it prints.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

URL = "http://127.0.0.1:8765/api/chat"
QUESTIONS = json.loads((Path(__file__).parent / "office.json").read_text(encoding="utf-8"))


def mark(q, reply):
    """What is wrong with a reply, as a list. Empty means it passed."""
    if not reply.strip():
        return ["no answer"]
    reply = re.sub(r"[\u00a0\u202f\u2009]", " ", reply).replace("\u2011", "-").replace("\u2019", "'")  # typographic spaces, hyphens and apostrophes
    words, lines = len(reply.split()), sum(1 for x in reply.splitlines() if x.strip())
    wrong = [f"missing {p}" for p in q["must"] if not re.search(p, reply)] + [f"should not say {p}" for p in q["never"] if re.search(p, reply)]
    if words < q.get("min_words", 0) or words > q.get("max_words", 10 ** 6):
        wrong.append(f"{words} words")
    if lines < q.get("lines", 0):
        wrong.append(f"{lines} lines")
    return wrong


def ask(model, question):
    body = {"mode": "chat", "model": model, "messages": [
        {"role": "system", "content": f"Today is {datetime.now():%A, %B %d, %Y at %I:%M %p}."}, {"role": "user", "content": question}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=320) as r:
            return json.loads(r.read()).get("reply", "")
    except urllib.error.HTTPError as e:
        return "" if print("   ", e.read().decode()[:200]) else ""


def main(models):
    for model in models:
        good, seconds = Counter(), 0.0
        for q in QUESTIONS:
            start = time.time()
            reply = ask(model, q["ask"])
            seconds += time.time() - start
            wrong = mark(q, reply)
            good[q["kind"]] += not wrong
            if wrong:
                print(f"\n{q['id']}. {q['ask']}\n   {'; '.join(wrong)}\n   > " + reply.replace("\n", "\n     "))
        total = Counter(q["kind"] for q in QUESTIONS)
        print(f"\n{model}: {sum(good.values())} of {len(QUESTIONS)}, {seconds / len(QUESTIONS):.1f} seconds each")
        print("  " + ", ".join(f"{k} {good[k]}/{n}" for k, n in total.items()) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:] or ["gemma4:12b"])
