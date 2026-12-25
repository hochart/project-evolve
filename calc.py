"""Sums and dates for chat. The model only writes down the calculation; this file works it out.

Small models often get arithmetic wrong, and get it wrong with confidence. They are much better at saying what has to be
calculated, so that is all they are asked for. Every number in the calculation must come from the conversation.
"""
import ast
import json
import math
import operator
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from typing import Dict, List, Optional

ASK = """You turn a message into calculations for a calculator. Never work out the result yourself.

First write "plan": one short sentence on what has to be calculated, in which order.
Then write "sums": one entry for each result the person wants. "label" says what it is, in the person's language. "calculation" uses only
numbers, + - * / and brackets. Write 9% as 9/100. Take numbers from the message as they are, without thousands separators.
For dates use add_days("2027-01-31", 10) or days_between("2027-01-31", "2027-02-10"), dates as year-month-day.
For a day before a date use a minus: add_days("2027-05-31", -30). For the day of the week use weekday("2027-01-31"). For an average use average(4, 6, 11).
When only whole things make sense, such as boxes or cars, use round_up(...).
If the message needs no calculation, for example it asks for a text, a summary, a translation or a fact, leave "sums" empty.

Examples
"A coat is 80 with 20% off, then 5% tax. What do I pay?" -> [{"label": "To pay", "calculation": "80 * (1 - 20/100) * (1 + 5/100)"}]
"4 pens cost 6. What do 10 cost?" -> [{"label": "10 pens", "calculation": "6 / 4 * 10"}]
"From 50 to 65, what is the increase in percent?" -> [{"label": "Increase in percent", "calculation": "(65 - 50) / 50 * 100"}]
"The total is 210 with 5% tax inside. Without tax?" -> [{"label": "Without tax", "calculation": "210 / (1 + 5/100)"}]
"Bought at 40, sold at 50. Profit, and percent of cost?" -> [{"label": "Profit", "calculation": "50 - 40"}, {"label": "Percent of cost", "calculation": "(50 - 40) / 40 * 100"}]
"How many cars of 4 seats for 10 people?" -> [{"label": "Cars needed", "calculation": "round_up(10 / 4)"}]
"The lease ends 31 August 2028, with 60 days notice. Last day to give notice?" -> [{"label": "Last day to give notice", "calculation": "add_days(\"2028-08-31\", -60)"}]
"Is 5 May 2028 a Friday?" -> [{"label": "5 May 2028", "calculation": "weekday(\"2028-05-05\")"}]
"Contract: rent 900 on the 3rd, leave with 60 days notice. When is rent due?" -> [] because the text already says it
"500 g for 3 or 2 kg for 10, which is cheaper per kilo?" -> [{"label": "500 g pack, per kilo", "calculation": "3 / (500/1000)"}, {"label": "2 kg pack, per kilo", "calculation": "10 / 2"}]"""
SHAPE = {"type": "object", "required": ["plan", "sums"], "properties": {"plan": {"type": "string", "maxLength": 300}, "sums": {
    "type": "array", "maxItems": 5, "items": {"type": "object", "required": ["label", "calculation"], "properties": {
        "label": {"type": "string", "maxLength": 80}, "calculation": {"type": "string", "maxLength": 200}}}}}}

_WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {
    "half": 2, "quarter": 4, "double": 2, "twice": 2, "third": 3, "dozen": 12, "couple": 2, "both": 2}
_NUMBER = re.compile(r"\d+(?:[ ,]\d{3})*(?:\.\d+)?|\d+")
_EVERYDAY = {0, 1, 2, 7, 12, 24, 30, 52, 60, 100, 365, 1000}  # halves, days, months, hours, percent, grams
_TEXT_WORK = re.compile(r"^\W*(please |can you |could you )?(summari[sz]e|translate|proofread|rewrite|rephrase|correct|shorten|make this|traduis|résume|write|draft|list)\b", re.I)
_TODAY = re.compile(r"\b(today|now|tomorrow|until|left|remain\w*|in \w+ (days|weeks)|age|old)\b", re.I)
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def numbers(text: str) -> List[float]:
    found = [float(re.sub(r"[ ,]", "", m)) for m in _NUMBER.findall(text)]
    found += [float(m.replace(",", ".")) for m in re.findall(r"(?<![\d.,])\d+,\d{1,2}(?!\d)", text)]  # 3,50 as written in French or German
    return found + [_WORDS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in _WORDS]


def worth_asking(text: str) -> bool:
    return 3 <= len(text) <= 1500 and bool(re.search(r"\d", text)) and len(numbers(text)) >= 2 and not _TEXT_WORK.search(text)


class Unusable(ValueError):
    pass


def work_out(calculation: str, known: List[float]):
    """The result of a calculation: a number, or a date. Raises Unusable for anything that isn't plain arithmetic with known numbers."""
    allowed = {round(n, 9) for n in known} | _EVERYDAY | {float(n) for n in range(1, min(len(known), 12) + 1)}  # how many numbers there are, for an average

    def value(node):
        if isinstance(node, ast.Expression):
            return value(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if round(float(node.value), 9) not in allowed:
                raise Unusable(f"{node.value} isn't in the message")
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            v = value(node.operand)
            if not isinstance(v, float):
                raise Unusable("a date in a sum")
            return -v
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            a, b = value(node.left), value(node.right)
            if not (isinstance(a, float) and isinstance(b, float)):
                raise Unusable("a date in a sum")
            if isinstance(node.op, ast.Div) and b == 0:
                raise Unusable("division by zero")
            return _OPS[type(node.op)](a, b)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "round_up" and len(node.args) == 1 and not node.keywords:
            n = value(node.args[0])
            if not isinstance(n, float):
                raise Unusable("a date in a sum")
            return float(math.ceil(round(n, 6)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "weekday" and len(node.args) == 1 and not node.keywords:
            return f"{day(node.args[0]):%A}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "average" and node.args and not node.keywords:
            items = [value(a) for a in node.args]
            if not all(isinstance(i, float) for i in items):
                raise Unusable("a date in a sum")
            return sum(items) / len(items)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 2 and not node.keywords:
            first = day(node.args[0])
            if node.func.id == "add_days":
                n = value(node.args[1])
                if not isinstance(n, float) or n != int(n) or abs(n) > 40000:
                    raise Unusable("not a number of days")
                return first + timedelta(days=int(n))
            if node.func.id == "days_between":
                return float((day(node.args[1]) - first).days)
        raise Unusable("not plain arithmetic")

    def day(node):
        if isinstance(node, ast.Call):
            d = value(node)
            if isinstance(d, date):
                return d
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            d = date.fromisoformat(node.value)
            if d.day in known and (d.year in known or d.year % 100 in known):
                return d
        raise Unusable("a date that isn't in the message")

    try:
        out = value(ast.parse(calculation.strip().replace("×", "*").replace("÷", "/").replace("−", "-"), mode="eval"))
    except (SyntaxError, OverflowError, RecursionError, ValueError) as e:
        raise Unusable(str(e)) from None
    if isinstance(out, float) and abs(out) > 1e15:
        raise Unusable("too large")
    return out


def show(result) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, date):
        return f"{result:%A} {result.day} {result:%B %Y}"
    r = round(result, 2)
    if r == 0 and result:
        return f"{result:.4g}"
    return f"{int(r):,}" if r == int(r) else f"{r:,.2f}"


def _pretty(calculation: str) -> str:
    s = re.sub(r"\(1 ([+-]) ([\d.]+)\s*/\s*100\)", lambda m: f"(1 {m[1]} {m[2]}%)", calculation)
    return s.replace("*", "×").replace("/", "÷").replace("_", " ").replace('"', "")


def _ask_model(text: str, before: str, model: str, today: str) -> List[Dict]:
    from node_setup import ollama_url
    said = (f"EARLIER IN THE CHAT\n{before}\n\n" if before else "") + (f"Today is {today}.\n\n") + f"MESSAGE\n{text}"
    body = {"model": model, "stream": False, "think": False, "format": SHAPE, "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 500},
            "messages": [{"role": "system", "content": ASK}, {"role": "user", "content": said}]}
    for attempt in (body, {k: v for k, v in body.items() if k != "think"}):  # some models refuse "think"
        try:
            req = urllib.request.Request(ollama_url() + "/api/chat", data=json.dumps(attempt).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(json.loads(r.read())["message"]["content"])["sums"]
        except urllib.error.HTTPError as e:
            if e.code != 400 or "think" not in attempt:
                raise
    return []


def for_message(text: str, before: str, model: str, today: Optional[date] = None) -> List[Dict]:
    """Worked-out results for a chat message, or an empty list when there is nothing to calculate or it can't be trusted."""
    if not worth_asking(text):
        return []
    today = today or date.today()
    known = numbers(text) + numbers(before) + ([today.year, today.month, today.day] if _TODAY.search(text) else [])
    results = []
    try:
        for s in _ask_model(text, before[-600:], model, today.isoformat()):
            results.append({"label": str(s["label"]).strip(), "calculation": _pretty(str(s["calculation"])), "result": show(work_out(str(s["calculation"]), known))})
    except Unusable as e:
        print(f"  [NODE] calculator: {e}")
        return []  # one bad line makes the others doubtful too
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"  [NODE] calculator: {e!r}")
        return []
    return [r for r in results if re.search(r"[-+×÷]|days|round up|average|weekday", r["calculation"])]


def note(results: List[Dict]) -> str:
    return "A calculator worked this out. Use these results exactly, don't calculate again, and answer the question in one or two sentences. Add no currency sign that the person didn't use.\n" + "\n".join(
        f"{r['label']}: {r['calculation']} = {r['result']}" for r in results)


def contradicts(results: List[Dict], reply: str, before: str) -> bool:
    """True when the reply leaves out a result and gives a number of its own instead, or gives no result at all."""
    left_out = _left_out(results, reply)
    if len(left_out) == len(results):
        return True
    fine = {round(n, 2) for n in numbers(before)} | {round(n, 2) for r in results for n in numbers(f"{r['label']} {r['calculation']} {r['result']}")} | _EVERYDAY
    return bool(left_out) and any(round(n, 2) not in fine for n in numbers(reply))


def _left_out(results: List[Dict], reply: str) -> List[Dict]:
    """Results that the reply leaves out or changed."""
    def plain(s):
        return re.sub(r"(?<=\d)[ ,](?=\d{3})", "", s).lower()
    said = plain(reply)
    out = []
    for r in results:
        want = plain(r["result"])
        if re.fullmatch(r"-?[\d.]+", want):
            ok = re.search(r"(?<![\d.])" + re.escape(want.lstrip("-")) + r"(?:0|\.0+)?(?!\d|\.\d)", said)
        elif " " not in want:
            ok = want in said
        else:
            _, d, m, _ = want.split()
            ok = re.search(rf"\b{d}(st|nd|rd|th)?\b", said) and m[:3] in said
        if not ok:
            out.append(r)
    return out
