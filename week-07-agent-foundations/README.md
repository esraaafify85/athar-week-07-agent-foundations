---
title: Digital Twin
sdk: gradio
sdk_version: 6.34.0
python_version: "3.12"
app_file: app.py
---

# Week 07: Agent Foundations

An agent loop written by hand, with no framework, and a public chat page where a digital twin of me answers visitors. The point of the week is that the model never executes anything. It only sends back the name of a tool and its arguments, and my code decides what to run.

![Start page](screenshots/01-start.png)

## Files

```
config.py      Settings from the environment, and the twin's system prompt
tools.py       The four tools, their JSON schemas, the DISPATCH dict and run_tool()
agent.py       run_agent(), the loop
app.py         The Gradio chat page
about_me.md    The short bio the twin answers from
tests/         pytest tests with a fake client, so they don't call the API
```

## How it works

**Tools and dispatch.** The schemas are plain dictionaries written by hand. `DISPATCH` maps each tool name to its function, and a name that isn't in it returns an error string. `calculate` parses the expression with `ast` and only allows numbers and the operators in a whitelist, so it never calls `eval`. It also refuses very large powers.

| Tool | Used by | What it does |
|---|---|---|
| `get_time(timezone)` | basic agent | Current date and time in a timezone |
| `calculate(expression)` | basic agent | Arithmetic |
| `record_user_details(email, name)` | digital twin | Sends me the visitor's contact details |
| `record_unknown_question(question)` | digital twin | Sends me a question the bio doesn't answer |

**Loop.** `run_agent(user_message)` calls the model in a while-loop. If the reply has tool calls, it appends the assistant message, runs every call, appends each result and asks again. If not, it returns the text. After 8 rounds it stops with a short message. An error in a tool goes back to the model as the tool's result, so it can explain or try again.

Each tool call is logged. This is a real run of `python agent.py "What is 17.5 * 4, and what is 2 ** 5 - 1? Also what is 10 / 0?"`, with three calls in one response:

```
step 1 | tool=calculate | arguments={"expression":"17.5 * 4"} | result=70.0
step 1 | tool=calculate | arguments={"expression":"2 ** 5 - 1"} | result=31
step 1 | tool=calculate | arguments={"expression":"10 / 0"} | result=Error: ZeroDivisionError: division by zero
```

**Digital twin.** The system prompt contains `about_me.md` and tells the model to answer only from it. Both tools send a push notification through ntfy.sh, or print it if there is no topic.

![A conversation](screenshots/02-chat.png)

## Run it

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python app.py
```

Put a Gemini API key in `.env` as `LLM_API_KEY` first. `python agent.py "your question"` runs the basic agent alone, and `pytest` runs the tests.

For real notifications, make up a long random topic name, set it as `NTFY_TOPIC` and subscribe to it in the ntfy app.

## Deploy to Hugging Face Spaces

1. Create a Space with the Gradio SDK and make it public. Hugging Face asks for a paid plan for Gradio on normal CPU hardware. Free accounts can only host Gradio on ZeroGPU.
2. In Settings, under Variables and secrets, add `LLM_API_KEY` and `NTFY_TOPIC` as **secrets**. They are never in the repo.
3. Upload the files of this repo, without `.env`. The block at the top of this README is the Space's configuration.

## Limits

- Anyone who knows an ntfy.sh topic can read its messages, which is why the topic is a secret. The log also shows the visitor's email, because every tool call is logged with its arguments.
- The page is public and uses my API key. Messages, history and reply length are limited, but there is no limit per visitor.
