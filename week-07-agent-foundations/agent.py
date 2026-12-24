import logging

from openai import OpenAI

import config
from tools import BASIC_TOOLS, run_tool

log = logging.getLogger("agent")


def make_client():
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not set")
    return OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL, timeout=60)


def run_agent(
    user_message,
    history=(),
    system_prompt="You are a helpful assistant. Use the tools for the time and for any maths.",
    tools=BASIC_TOOLS,
    max_iterations=config.MAX_ITERATIONS,
    client=None,
):
    """Answer one user message. The model only asks for tools, this loop is what runs them."""
    client = client or make_client()
    messages = [{"role": "system", "content": system_prompt}, *history, {"role": "user", "content": user_message}]

    iteration = 0
    while iteration < max_iterations:
        iteration += 1
        response = client.chat.completions.create(
            model=config.LLM_MODEL,
            messages=messages,
            tools=tools,
            max_tokens=config.MAX_REPLY_TOKENS,
        )
        message = response.choices[0].message
        if not message.tool_calls:
            return message.content or "Sorry, I couldn't come up with an answer. Please try again."

        # the assistant message with the tool calls has to come before their results
        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [call.model_dump(exclude_none=True) for call in message.tool_calls],
            }
        )
        for call in message.tool_calls:
            result = run_tool(call.function.name, call.function.arguments)
            log.info(
                "step %d | tool=%s | arguments=%s | result=%s",
                iteration,
                call.function.name,
                call.function.arguments,
                result,
            )
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    log.warning("stopped after %d iterations", max_iterations)
    return "Sorry, I had to stop because this took too many steps. Please try asking in a simpler way."


if __name__ == "__main__":
    # Parts 1 and 2 on their own: python agent.py "your question"
    import sys

    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    log.setLevel(logging.INFO)
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    question = " ".join(sys.argv[1:]) or "What time is it in Cairo and in Tokyo, and what is (17.5 * 4) + 2 ** 5?"
    print(f"User: {question}")
    print(f"Agent: {run_agent(question)}")
