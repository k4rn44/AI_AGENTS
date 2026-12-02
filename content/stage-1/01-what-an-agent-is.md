---
id: "1.1"
stage: 1
title: "What an agent is: the loop"
order: 1
est_minutes: 20
objectives:
  - Describe an agent as a model calling tools in a loop
  - Name the three parts of each turn - decide, act, observe
  - Explain why an agent needs a stop condition
checklist:
  - Read the Concept section
  - Run the lab script and read its output
  - Change the stop condition and predict what happens before running it
---

## Concept

A plain LLM call is one step: you send text, you get text back. An **agent** is
a model that runs in a **loop**, and on each turn it can choose to use a tool:

1. **Decide**: the model looks at the goal and everything that happened so far,
   then either asks for a tool call or gives a final answer.
2. **Act**: your code (not the model) runs the requested tool.
3. **Observe**: the tool result is added to the conversation, and the loop
   goes back to step 1.

The loop ends when the model gives a final answer, or when your code stops it,
for example after too many steps. Everything else (memory, planning,
multi-agent systems) builds on this loop.

The model never runs anything itself. It only *asks*. Your loop decides
whether to do what it asks, and that is where safety and control live.

## Key code

The "model" below is a stand-in that follows a fixed script, so the loop runs
without any API calls. In Stage 2 you will swap it for a real model.

```python
def fake_model(history):
    """Pretend model: asks for one tool call, then answers."""
    if not any(m["role"] == "tool" for m in history):
        return {"type": "tool_call", "tool": "add", "args": {"a": 2, "b": 3}}
    result = history[-1]["content"]
    return {"type": "final", "content": f"2 + 3 = {result}"}

TOOLS = {"add": lambda a, b: a + b}

def run_agent(goal, max_steps=5):
    history = [{"role": "user", "content": goal}]
    for step in range(1, max_steps + 1):
        reply = fake_model(history)                    # decide
        if reply["type"] == "final":
            return reply["content"]
        result = TOOLS[reply["tool"]](**reply["args"])  # act
        print(f"step {step}: {reply['tool']}({reply['args']}) -> {result}")
        history.append({"role": "tool", "content": result})  # observe
    return "stopped: step limit reached"

print(run_agent("What is 2 + 3?"))
```

## Lab

1. Save the code above as `loop.py` in a scratch folder (not inside this
   project) and run `python3 loop.py`. You should see one tool step, then the
   final answer.
2. Change `fake_model` so it **always** returns a tool call. Before you run it,
   predict the output. Then run it and check that `max_steps` stopped the loop.
3. Write down, in your own words, what would happen without `max_steps`.

## Common mistakes

- Thinking the model executes tools. It only returns a request, and your code
  runs it.
- Forgetting to add the tool result back into the history, so the model never
  "sees" what happened and repeats itself.
- Having no step limit. A confused model can loop forever and burn tokens.

## Sources

- [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
- [Anthropic docs: Tool use with Claude](https://docs.anthropic.com/en/docs/agents-and-tools/tool-use/overview)
