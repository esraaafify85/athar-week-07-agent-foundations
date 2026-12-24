import logging

import gradio as gr
from openai import OpenAIError

import config
from agent import run_agent
from tools import TWIN_TOOLS

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
logging.getLogger("agent").setLevel(logging.INFO)

# this app is public, so one visitor can't send huge requests on my API key
MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_MESSAGES = 20


def text_of(content):
    """Gradio sends a message as a string or as a list of parts."""
    if isinstance(content, str):
        return content
    return "\n".join(part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))


def clean_history(history):
    # the history comes back from the browser, so only plain user and assistant text is trusted to go to the model
    return [
        {"role": m["role"], "content": text_of(m["content"])[:MAX_MESSAGE_CHARS]}
        for m in history[-MAX_HISTORY_MESSAGES:]
        if m["role"] in ("user", "assistant")
    ]


def chat(message, history):
    if len(message) > MAX_MESSAGE_CHARS:
        return f"That message is too long for me. Please keep it under {MAX_MESSAGE_CHARS} characters."
    try:
        return run_agent(message, clean_history(history), config.TWIN_PROMPT, TWIN_TOOLS)
    except (OpenAIError, RuntimeError) as e:
        # visitors get a short message, the reason goes to the log
        logging.error("chat failed: %s", type(e).__name__ if isinstance(e, OpenAIError) else e)
        return "Sorry, I can't answer right now. Please try again in a minute."


theme = gr.themes.Default(
    primary_hue=gr.themes.Color(
        c50="#F4F7FA", c100="#E3EAF3", c200="#C7D3E3", c300="#9FB3CC", c400="#6B87AB", c500="#3E6089",
        c600="#1E3A5F", c700="#183050", c800="#122540", c900="#0D1B30", c950="#081220",
    ),
    neutral_hue="slate",
    font=[gr.themes.GoogleFont("Atkinson Hyperlegible"), "system-ui", "sans-serif"],
)

demo = gr.ChatInterface(
    chat,
    title=f"{config.NAME}'s digital twin",
    description=(
        f"I'm an AI version of {config.NAME}. Ask me about my work and projects, or leave your name and email "
        "to get in touch. Your details and any question I can't answer are passed on."
    ),
    examples=["What do you work on?", "What have you built in your course?", "Which tools have you used?", "How can I contact you?"],
    chatbot=gr.Chatbot(show_label=False, height="60vh", avatar_images=(None, "mark.svg"), placeholder="Hi! What would you like to know about me?"),
    textbox=gr.Textbox(label="Your question", placeholder="Ask a question", show_label=False, max_length=MAX_MESSAGE_CHARS, submit_btn=True),
    flagging_mode="never",
    api_visibility="private",
)

if __name__ == "__main__":
    demo.launch(theme=theme, footer_links=["gradio"])
