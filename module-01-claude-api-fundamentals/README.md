# Module 1 — Claude API fundamentals (2–3 days)

[← Module 0](../module-00-setup/README.md) · [Syllabus](../README.md) · [Next: Module 2 →](../module-02-text-analysis/README.md)

**You start with:** Module 0 done — `.env`, MongoDB running, both users working.
**You finish with:** `lib_claude_multimodal.py` containing `ask()`, `text_of()`, `cost_of()`, `log_call()` and a tool loop; a command-line chat (`m01_chat.py`) with a calculator tool; and every API call logged with its cost in MongoDB.

**What this lab is about.** This module teaches the one API call every later module is built on. You write a small shared library that sends a request to Claude, reads the reply, and records the tokens and cost of every call in MongoDB. Then you give Claude a tool (a safe calculator) and build a chat that keeps the conversation going. By the end you know what each call costs and can check it with one database query.

## Key ideas (read once)

- **One call does everything.** Every module uses the Messages API: you send a list of messages and get a reply.
- **No memory.** Claude remembers nothing between calls. A "conversation" is a list *you* keep and resend each time, so longer chats cost more per turn.
- **The reply is a list of blocks.** Usually one `text` block; with tools, also `tool_use` blocks. `stop_reason` says why it stopped: `end_turn` (finished), `max_tokens` (cut off — a bug to fix), `tool_use` (Claude wants your code to run a function).
- **Tools.** You describe a function with a JSON schema. Claude asks for it with a `tool_use` block; your code runs it and sends back a `tool_result`. Every later module uses this.

## Before you start or resume

You probably won't finish this module in one sitting. Run these three blocks at the start of **every** session.

**1. Start the session**

```bash
cd DataAnalysis_with_LLM
docker compose up -d
until docker compose ps mongodb | grep -q "(healthy)"; do sleep 3; done; echo "MongoDB ready"
```

Then open a shell in the Python container. Every `python` command in this module runs at that prompt, which ends in `/app#`:

```bash
docker compose exec python_app bash
```

**2. Check the prerequisites** (Module 0)

```bash
python -c "
print('\n')
import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv()
for name in ('MONGODB_URI_RW', 'MONGODB_URI'):
    MongoClient(os.environ[name], serverSelectionTimeoutMS=5000).course.command('ping')
print('Module 0: .env and both database users ok')"
```

**Check:** prints `Module 0: … ok`. If not, run the "Before you start or resume" check in [Module 0](../module-00-setup/README.md#before-you-start-or-resume).

**3. Find where you stopped**

```bash
(
  step() { if eval "$2" >/dev/null 2>&1; then echo "done  $1"; else echo "todo  $1"; fi; }
  step "Step 1   lib_claude_multimodal.py imports"  'python -c "import lib_claude_multimodal"'
  step "Step 2   text_of(), cost_of()"          'grep -qF "def cost_of(" lib_claude_multimodal.py'
  step "Step 3   log_call()"                    'grep -qF "def log_call(" lib_claude_multimodal.py'
  step "Step 4   ask()"                         'grep -qF "def ask(" lib_claude_multimodal.py'
  step "Step 6   m01_stream.py"                 'test -f m01_stream.py'
  step "Step 7   m01_temperature.py"            'test -f m01_temperature.py'
  step "Step 8   calc() and CALC_TOOL"          'grep -qF "def calc(" lib_claude_multimodal.py'
  step "Step 9   run_with_tools()"              'grep -qF "def run_with_tools(" lib_claude_multimodal.py'
  step "Step 10  m01_chat.py"                   'test -f m01_chat.py'
  step "Step 11  m01_costs.py"                  'test -f m01_costs.py'
)
```

**Check:** resume at the first `todo` line. Step 5 only reads the log, so it has no line.

**Resuming safely**

- Never paste an "Append to `lib_claude_multimodal.py`" block a second time: a function defined twice silently uses the last copy. If a step's line says `done`, skip its append.
- If the Step 1 line says `todo` but the file exists, the file has an error, often a block pasted halfway before a break. Run this to see the line, and fix it in place:

  ```bash
  python -c "import lib_claude_multimodal"
  ```
- Steps 4–7 and 10 call the API again when rerun. Each call costs a fraction of a cent and adds a row to `llm_calls`, which is fine.
- Step 11 compares the cost before and after one chat session. Do the "before", the chat, and the "after" in the same sitting.
- Not sure your `lib_claude_multimodal.py` is right after a break? Compare it with the [complete file for this module](#complete-lib_claude_multimodalpy-after-module-1) at the end of the page.
- **To stop for the day**, stop MongoDB (or leave it running; your data stays):

  ```bash
  docker compose stop
  ```

  Never `docker compose down -v`: it deletes the database.

---

## Step 1 — Create `lib_claude_multimodal.py` with the shared setup

**What you're doing:** starting the course's shared library with the setup every script needs: loading `.env`, naming the model and its price, and opening the Claude client and both database connections. Later steps and modules add functions to this same file, so every script can import them instead of repeating code.

Create `lib_claude_multimodal.py` in the project root. This is the course's one shared library: every reusable function goes into this file, and each later step or module that says "Append to the shared library" adds to this same file. The `lib_` prefix marks it as the shared library; every other file you create is a runnable script named after its module (`m01_….py`, `m02_….py`, …).

**How appending works in this course:** every later block for this file is pasted at the **end** of the file, below everything already there, and starts with a `# ── Module N, Step M ──` comment line. Never insert a block in the middle of the file, and never paste the same block twice.

```python
# ── Module 1, Step 1 ──
"""Shared helpers for the Multimodal Data Analysis with Claude course."""
import os
import time
from datetime import datetime, timezone

import anthropic
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()  # reads .env from the project root

HAIKU = "claude-haiku-4-5-20251001"     # the one model used throughout the course

# USD per million tokens: (input, output). Check Anthropic's pricing page.
PRICES = {
    HAIKU: (1.00, 5.00),
}

client = anthropic.Anthropic(max_retries=4, timeout=120.0)
db_rw = MongoClient(os.environ["MONGODB_URI_RW"]).course   # scripts write with this
db_ro = MongoClient(os.environ["MONGODB_URI"]).course      # queries read with this
```

- `max_retries=4`: the SDK already retries rate-limit (429), overload (529) and server errors with backoff. Don't write your own retry loop on top.
- Every call in the course uses `model="claude-haiku-4-5-20251001"` and `max_tokens=512`. Check Haiku's price on Anthropic's pricing page and correct `PRICES` if it has changed.

**Check:**

```bash
python -c "print('\n'); import lib_claude_multimodal; print('ok')"
```

Output prints:

```
ok
```

## Step 2 — Add `text_of()` and `cost_of()`

**What you're doing:** adding two small helpers for reading a reply. `text_of()` pulls out just the text Claude wrote, and `cost_of()` turns the reply's token counts into US dollars using the prices from Step 1.

Append to the shared library `lib_claude_multimodal.py` (the file you created in Module 1, Step 1).

**Where it goes:** at the very **end** of `lib_claude_multimodal.py`, below the Step 1 code. Don't paste it above or inside an earlier function. Copy the whole block, including the `# ── Module 1, Step 2 ──` comment on its first line: it labels the code so you can see later which step added it.

```python
# ── Module 1, Step 2 ──
def text_of(resp):
    """Join all text blocks of a reply into one string."""
    return "".join(b.text for b in resp.content if b.type == "text")


def _price(model):
    """Look up (input, output) prices for a model name, or (None, None) if unknown."""
    for name, price in PRICES.items():
        if model.startswith(name) or name.startswith(model):
            return price
    return (None, None)


def cost_of(resp, batch=False):
    """Cost of one reply in USD, or None if the model's price isn't filled in."""
    pin, pout = _price(resp.model)
    if pin is None or pout is None:
        print(f"WARNING: no price for {resp.model}; fill in PRICES")
        return None
    cost = (resp.usage.input_tokens * pin + resp.usage.output_tokens * pout) / 1e6
    return cost * 0.5 if batch else cost   # the Batches API costs half
```

**Check:**

```bash
python -c "print('\n'); from lib_claude_multimodal import text_of, cost_of; print('ok')"
```

Output prints:

```
ok
```

You'll test them with a real reply in Step 4.

## Step 3 — Add `log_call()` to record every call in MongoDB

**What you're doing:** adding a function that saves one row per API call (time, module, tokens, cost, speed) in the `llm_calls` collection. With every call recorded, you can later answer "what did this cost?" with a query instead of guessing.

Append to `lib_claude_multimodal.py`.

**Where it goes:** at the very **end** of `lib_claude_multimodal.py`, below the Step 2 code. Don't paste it above or inside an earlier function. Copy the whole block, including the `# ── Module 1, Step 3 ──` comment on its first line: it labels the code so you can see later which step added it.

```python
# ── Module 1, Step 3 ──
def log_call(resp, module, latency_ms, batch=False):
    """Save tokens, cost and latency of one reply to the llm_calls collection."""
    db_rw.llm_calls.insert_one({
        "ts": datetime.now(timezone.utc),       # a real datetime, never a string
        "module": module,
        "model": resp.model,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "cost_usd": cost_of(resp, batch),
        "latency_ms": latency_ms,
        "stop_reason": resp.stop_reason,
    })
```

From now on, every cost question in the course is a query on `llm_calls`.

**Check:**

```bash
python -c "print('\n'); from lib_claude_multimodal import log_call; print('ok')"
```

Output prints:

```
ok
```

## Step 4 — Add `ask()`, the one function every module calls

**What you're doing:** writing the single function the whole course uses to talk to Claude. It builds the request, sends it, logs it with `log_call()`, and warns you if the reply was cut off. Then you make your first real call through it.

Append to `lib_claude_multimodal.py`.

**Where it goes:** at the very **end** of `lib_claude_multimodal.py`, below the Step 3 code. Don't paste it above or inside an earlier function. Copy the whole block, including the `# ── Module 1, Step 4 ──` comment on its first line: it labels the code so you can see later which step added it.

```python
# ── Module 1, Step 4 ──
def ask(prompt=None, *, messages=None, system=None, model=HAIKU, max_tokens=512,
        temperature=None, tools=None, tool_choice=None, module="adhoc"):
    """Send one request to Claude, log it, and return the reply."""
    if messages is None:
        messages = [{"role": "user", "content": prompt}]
    args = dict(model=model, max_tokens=max_tokens, messages=messages)
    if system:
        args["system"] = system
    if temperature is not None:
        args["extra_body"] = {"temperature": temperature}   # SDK 1.0+ removed the temperature argument
    if tools:
        args["tools"] = tools
    if tool_choice:
        args["tool_choice"] = tool_choice
    start = time.perf_counter()
    resp = client.messages.create(**args)
    log_call(resp, module, int((time.perf_counter() - start) * 1000))
    if resp.stop_reason == "max_tokens":
        print(f"WARNING: reply cut off at max_tokens={max_tokens}")
    return resp
```

- `prompt` is for one-off questions; `messages` is for conversations (Step 10).
- `module` tags the call in `llm_calls`, so you can see cost per module later.

**Check:**

```bash
python -c "
print('\n')
from lib_claude_multimodal import ask, text_of, cost_of
r = ask('In one sentence, what is a Docker volume?', module='m1')
print(text_of(r)); print(r.usage); print('cost USD', cost_of(r))"
```

Prints one sentence about Docker volumes, a `Usage(...)` line with `input_tokens` and `output_tokens`, and `cost USD` followed by a small number (a fraction of a cent, such as `0.0002`).

## Step 5 — Look at the log in MongoDB

**What you're doing:** reading back the row that `ask()` saved in Step 4, to see exactly what gets recorded for each call. You read it with the read-only user, the way all queries in the course do.

The call from Step 4 is now a document in `llm_calls`. Read it with the read-only connection:

```bash
python -c "
print('\n')
from lib_claude_multimodal import db_ro
for d in db_ro.llm_calls.find({}, {'_id': 0}).sort('ts', -1).limit(3): print(d)"
```

**Check:** up to three dictionaries, newest first. The first is your Step 4 call, with `'module': 'm1'`, `'model': 'claude-haiku-4-5-20251001'`, token counts, `'cost_usd'`, `'latency_ms'` and `'stop_reason': 'end_turn'`.

## Step 6 — Stream a long reply

**What you're doing:** asking for a longer answer and printing it word by word as Claude writes it, instead of waiting for the whole reply. Streaming doesn't go through `ask()`, so the script logs the finished message itself.

For long answers, streaming prints text as it's generated. Create `m01_stream.py`:

```python
from lib_claude_multimodal import client, log_call, HAIKU

with client.messages.stream(
    model=HAIKU, max_tokens=512,
    messages=[{"role": "user", "content": "Explain how Kubernetes liveness and readiness probes differ, in 6 sentences."}],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
    final = stream.get_final_message()

log_call(final, "m1", 0)
print("\n\n", final.usage, final.stop_reason)
```

```bash
python m01_stream.py
```

**Check:** text appears gradually, then one line with `Usage(...)` and `end_turn` at the end.

## Step 7 — See why the same prompt gives different answers

**What you're doing:** sending the same prompt four times at two temperature settings and comparing the answers. This shows that Claude's output varies from run to run, and how much `temperature` changes that.

Claude picks each word by sampling; `temperature` controls how random that is. Create `m01_temperature.py`:

```python
from lib_claude_multimodal import ask, text_of

for t in (1.0, 0.0):
    print(f"--- temperature {t}")
    for _ in range(4):
        r = ask("Suggest one unusual name for a cat. Reply with the name only.",
                temperature=t, max_tokens=512, module="m1")
        print(text_of(r))
```

```bash
python m01_temperature.py
```

**Check:** prints `--- temperature 1.0` with four names under it, then `--- temperature 0.0` with four more. At 1.0 the names vary; at 0.0 they're the same or nearly the same. Temperature 0 is *more consistent*, not guaranteed identical. The other levers for consistency come later: tighter instructions and examples (Module 2), forced structured output (Module 2), and pinning a dated model version (you already do: `claude-haiku-4-5-20251001`).

## Step 8 — Add a safe calculator tool

**What you're doing:** writing a calculator function and the description (schema) that tells Claude how to call it. The calculator accepts only numbers and arithmetic, so even a malicious expression can't run code on your machine.

Claude is not reliable at arithmetic, so give it a calculator. The calculator must never run arbitrary code: tool inputs are written by the model, and in later modules the model reads untrusted files. So it parses the expression and allows only numbers and arithmetic operators — never `eval()`.

Append to the shared library `lib_claude_multimodal.py` (the file you created in Module 1, Step 1). This is the same file you added to in Steps 1–4, not a new one.

**Where it goes:** at the very **end** of `lib_claude_multimodal.py`, below the Step 4 code. Don't paste it above or inside an earlier function. Copy the whole block, including the `# ── Module 1, Step 8 ──` comment on its first line: it labels the code so you can see later which step added it.

The `import` lines sit in the middle of the file rather than at the top. That's deliberate: it keeps every step a single paste at the end, and Python allows imports anywhere.

```python
# ── Module 1, Step 8 ──
import ast
import operator

# Each allowed syntax node mapped to the Python function that computes it
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(expression):
    """Evaluate +, -, *, /, %, ** on numbers only."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("only numbers and + - * / % ** are allowed")
    result = ev(ast.parse(expression.replace(",", ""), mode="eval"))
    return round(result, 10) if isinstance(result, float) else result   # 92.35, not 92.35000000000001


CALC_TOOL = {
    "name": "calculator",
    "description": "Evaluate an arithmetic expression. Use it for every calculation.",
    "input_schema": {
        "type": "object",
        "properties": {"expression": {"type": "string", "description": "e.g. 1847 * 0.05"}},
        "required": ["expression"],
    },
}
```

**Check:**

```bash
python -c "
print('\n')
from lib_claude_multimodal import calc
print(calc('1,847 * 0.05'))
try: calc('__import__(\"os\").system(\"ls\")')
except ValueError as e: print('blocked:', e)"
```

Prints `92.35` and `blocked: only numbers and + - * / % ** are allowed`. No API call is made: this tests the calculator on its own.

## Step 9 — Add the tool loop

**What you're doing:** adding the loop that lets Claude use tools. Claude can't run your functions itself; it asks for one, your code runs it and sends the result back, and this repeats until Claude gives a final answer. Every later module that uses tools calls this function.

When Claude wants a tool, your code must run it and send the result back, repeating until Claude gives a final answer.

Append to `lib_claude_multimodal.py`.

**Where it goes:** at the very **end** of `lib_claude_multimodal.py`, below the Step 8 code. Don't paste it above or inside an earlier function. Copy the whole block, including the `# ── Module 1, Step 9 ──` comment on its first line: it labels the code so you can see later which step added it.

Your file should now end with the `CALC_TOOL = {…}` dictionary from Step 8; this block goes right after its closing `}`.

```python
# ── Module 1, Step 9 ──
def tool_input(resp):
    """Return the input of the first tool_use block (used with forced tool calls)."""
    return next(b.input for b in resp.content if b.type == "tool_use")


def run_with_tools(history, tools, handlers, *, module, model=HAIKU, system=None,
                   max_tokens=512, max_rounds=10):
    """Run Claude with tools until it answers. Returns (final reply, all replies)."""
    replies = []
    for _ in range(max_rounds):                  # a cap, so a confused model can't loop forever
        resp = ask(messages=history, tools=tools, model=model, system=system,
                   max_tokens=max_tokens, module=module)
        replies.append(resp)
        history.append({"role": "assistant", "content": resp.content})   # keep Claude's turn
        if resp.stop_reason != "tool_use":       # a final answer: we're done
            return resp, replies
        # Claude asked for one or more tools: run each one and collect the results
        results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            print(f"  [tool] {block.name} {block.input}")
            try:
                output = handlers[block.name](**block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": str(output)})
            except Exception as e:  # send the error back so Claude can fix its call
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Error: {e}", "is_error": True})
        history.append({"role": "user", "content": results})   # results go back as a user turn
    raise RuntimeError("too many tool rounds")
```

- `history` is the conversation list; the function appends Claude's replies and the tool results to it.
- `handlers` maps a tool name to the Python function that runs it, e.g. `{"calculator": calc}`.

**Check:**

```bash
python -c "print('\n'); from lib_claude_multimodal import run_with_tools, tool_input; print('ok')"
```

Output prints:

```
ok
```

## Step 10 — Build the command-line chat

**What you're doing:** putting the pieces together in a chat you run in the terminal. It keeps the whole conversation in a list and resends it each turn (Claude has no memory), lets Claude use the calculator, and shows the running cost so you can see longer chats get more expensive.

Create `m01_chat.py`:

```python
from lib_claude_multimodal import run_with_tools, text_of, cost_of, calc, CALC_TOOL

history = []      # the whole conversation, resent on every turn
total = 0.0       # running cost in USD

print("Chat with Claude. Type 'quit' to exit.")
while True:
    user = input("\nyou> ").strip()
    if user.lower() in ("quit", "exit"):
        break
    if not user:
        continue
    history.append({"role": "user", "content": user})
    resp, replies = run_with_tools(history, [CALC_TOOL], {"calculator": calc}, module="m1")
    total += sum(cost_of(r) or 0 for r in replies)
    print(f"\nclaude> {text_of(resp)}")
    print(f"  [{len(replies)} call(s) | input tokens this turn: {resp.usage.input_tokens} "
          f"| running cost: ${total:.5f}]")
print(f"Session cost: ${total:.5f}")
```

Run it and type these three messages in order:

```bash
python m01_chat.py
```

1. `What's 18% VAT on 1,847 AED?` → you should see `[tool] calculator …` before the answer.
2. `What is the capital of Japan?` → no tool call.
3. `Add 5% to the VAT amount from before.` → works only because `history` carries the earlier answer.

The script keeps asking at the `you>` prompt until you type `quit` or `exit`. Type `quit` and note the **Session cost** it prints last.

**Check:** the tool is called for 1 and 3 but not 2, and input tokens grow on every turn (the whole history is resent).

## Step 11 — Confirm the cost from MongoDB

**What you're doing:** adding up the cost of every Module 1 call from `llm_calls` with an aggregation pipeline, and checking it agrees with what the chat reported. This is the cost check you'll reuse in every module.

Your chat's running total must match what `llm_calls` recorded. Create `m01_costs.py`:

```python
from lib_claude_multimodal import db_ro

pipeline = [
    {"$match": {"module": "m1"}},                      # like SQL WHERE
    {"$group": {"_id": "$model",                        # like SQL GROUP BY
                "calls": {"$sum": 1},
                "cost_usd": {"$sum": "$cost_usd"},
                "avg_ms": {"$avg": "$latency_ms"}}},
]
for row in db_ro.llm_calls.aggregate(pipeline):
    print(row)
```

```bash
python m01_costs.py
```

An **aggregation pipeline** is a list of stages; each stage transforms the documents and passes them on. You'll use them in every module.

**Check:** prints one line like `{'_id': 'claude-haiku-4-5-20251001', 'calls': 20, 'cost_usd': 0.0123, 'avg_ms': 1500.0}` (your numbers differ). The total includes your chat session (plus Steps 4–7). To compare exactly, note the cost before and after one more short chat session — the increase must equal the chat's **Session cost**.

## Step 12 — Commit your work

**What you're doing:** saving the shared library and this module's scripts to your fork on GitHub. `.env` and `data/` stay out because `.gitignore` excludes them.

Leave the container shell first, because git runs on your own machine:

```bash
exit
```

Stage the files:

```bash
git add lib_claude_multimodal.py m01_stream.py m01_temperature.py m01_chat.py m01_costs.py
```

Commit them:

```bash
git commit -m "Module 1: ask(), logging, tool loop, CLI chat"
```

**Check:** prints `5 files changed`.

Push to your fork:

```bash
git push
```

**Check:** ends with a line like `master -> master` (your default branch name) and no error.

Run the check:

```bash
git status --short
```

**Check:** prints nothing, or only `??` lines for files you chose not to add.

## Complete `lib_claude_multimodal.py` after Module 1

Use this to cross-check your file once the steps are done, or after a break. It is every block the course has told you to add to `lib_claude_multimodal.py` through Module 1, in order. The `# ── Module N, Step M ──` lines show which step added the code below them. Each step's block starts with its own marker line, so pasting it keeps your file labelled in step order; if your file is missing some markers, that's fine — the diff below ignores them.

To compare automatically, save the file below as `data/expected.py` (`data/` is git-ignored, so it never gets committed), then:

```bash
diff -Bw <(grep -v '^# ── ' data/expected.py) <(grep -v '^# ── ' lib_claude_multimodal.py) && echo "your file matches"
```

`-Bw` ignores blank lines and spacing. Every other line `diff` prints is a real difference: a missing step, a block pasted twice, or a typo.

<details>
<summary>Show the complete file (158 lines)</summary>

```python
# ── Module 1, Step 1 ──
"""Shared helpers for the Multimodal Data Analysis with Claude course."""
import os
import time
from datetime import datetime, timezone

import anthropic
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()  # reads .env from the project root

HAIKU = "claude-haiku-4-5-20251001"     # the one model used throughout the course

# USD per million tokens: (input, output). Check Anthropic's pricing page.
PRICES = {
    HAIKU: (1.00, 5.00),
}

client = anthropic.Anthropic(max_retries=4, timeout=120.0)
db_rw = MongoClient(os.environ["MONGODB_URI_RW"]).course   # scripts write with this
db_ro = MongoClient(os.environ["MONGODB_URI"]).course      # queries read with this


# ── Module 1, Step 2 ──
def text_of(resp):
    """Join all text blocks of a reply into one string."""
    return "".join(b.text for b in resp.content if b.type == "text")


def _price(model):
    """Look up (input, output) prices for a model name, or (None, None) if unknown."""
    for name, price in PRICES.items():
        if model.startswith(name) or name.startswith(model):
            return price
    return (None, None)


def cost_of(resp, batch=False):
    """Cost of one reply in USD, or None if the model's price isn't filled in."""
    pin, pout = _price(resp.model)
    if pin is None or pout is None:
        print(f"WARNING: no price for {resp.model}; fill in PRICES")
        return None
    cost = (resp.usage.input_tokens * pin + resp.usage.output_tokens * pout) / 1e6
    return cost * 0.5 if batch else cost   # the Batches API costs half


# ── Module 1, Step 3 ──
def log_call(resp, module, latency_ms, batch=False):
    """Save tokens, cost and latency of one reply to the llm_calls collection."""
    db_rw.llm_calls.insert_one({
        "ts": datetime.now(timezone.utc),       # a real datetime, never a string
        "module": module,
        "model": resp.model,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "cost_usd": cost_of(resp, batch),
        "latency_ms": latency_ms,
        "stop_reason": resp.stop_reason,
    })


# ── Module 1, Step 4 ──
def ask(prompt=None, *, messages=None, system=None, model=HAIKU, max_tokens=512,
        temperature=None, tools=None, tool_choice=None, module="adhoc"):
    """Send one request to Claude, log it, and return the reply."""
    if messages is None:
        messages = [{"role": "user", "content": prompt}]
    args = dict(model=model, max_tokens=max_tokens, messages=messages)
    if system:
        args["system"] = system
    if temperature is not None:
        args["extra_body"] = {"temperature": temperature}   # SDK 1.0+ removed the temperature argument
    if tools:
        args["tools"] = tools
    if tool_choice:
        args["tool_choice"] = tool_choice
    start = time.perf_counter()
    resp = client.messages.create(**args)
    log_call(resp, module, int((time.perf_counter() - start) * 1000))
    if resp.stop_reason == "max_tokens":
        print(f"WARNING: reply cut off at max_tokens={max_tokens}")
    return resp


# ── Module 1, Step 8 ──
import ast
import operator

# Each allowed syntax node mapped to the Python function that computes it
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(expression):
    """Evaluate +, -, *, /, %, ** on numbers only."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("only numbers and + - * / % ** are allowed")
    result = ev(ast.parse(expression.replace(",", ""), mode="eval"))
    return round(result, 10) if isinstance(result, float) else result   # 92.35, not 92.35000000000001


CALC_TOOL = {
    "name": "calculator",
    "description": "Evaluate an arithmetic expression. Use it for every calculation.",
    "input_schema": {
        "type": "object",
        "properties": {"expression": {"type": "string", "description": "e.g. 1847 * 0.05"}},
        "required": ["expression"],
    },
}


# ── Module 1, Step 9 ──
def tool_input(resp):
    """Return the input of the first tool_use block (used with forced tool calls)."""
    return next(b.input for b in resp.content if b.type == "tool_use")


def run_with_tools(history, tools, handlers, *, module, model=HAIKU, system=None,
                   max_tokens=512, max_rounds=10):
    """Run Claude with tools until it answers. Returns (final reply, all replies)."""
    replies = []
    for _ in range(max_rounds):                  # a cap, so a confused model can't loop forever
        resp = ask(messages=history, tools=tools, model=model, system=system,
                   max_tokens=max_tokens, module=module)
        replies.append(resp)
        history.append({"role": "assistant", "content": resp.content})   # keep Claude's turn
        if resp.stop_reason != "tool_use":       # a final answer: we're done
            return resp, replies
        # Claude asked for one or more tools: run each one and collect the results
        results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            print(f"  [tool] {block.name} {block.input}")
            try:
                output = handlers[block.name](**block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": str(output)})
            except Exception as e:  # send the error back so Claude can fix its call
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Error: {e}", "is_error": True})
        history.append({"role": "user", "content": results})   # results go back as a user turn
    raise RuntimeError("too many tool rounds")
```

</details>


## Done when

- [ ] Step 10: the chat calls the calculator when needed and prints a running cost.
- [ ] Step 11: the increase in `llm_calls` cost matches the chat's session cost.
- [ ] Step 7: you can explain why the same prompt gives different answers and name the levers that make it more consistent.

**Next:** [Module 2 — Text analysis](../module-02-text-analysis/README.md)
