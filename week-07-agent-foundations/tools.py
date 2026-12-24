import ast
import json
import operator
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

import config

# ---- Part 1: get_time and calculate

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _evaluate(node):
    # only numbers and the whitelisted operators get through, anything else is an error
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        # 9**9**9 would keep the app busy for hours
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e6):
            raise ValueError("the numbers are too large for a power")
        return OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_evaluate(node.operand))
    raise ValueError("only numbers, brackets and + - * / // % ** are allowed")


def calculate(expression):
    if len(expression) > 200:
        raise ValueError("the expression is too long")
    return str(_evaluate(ast.parse(expression.strip(), mode="eval").body))


def get_time(timezone):
    # ZoneInfo raises an error for an unknown name, and the agent loop reports it to the model
    return datetime.now(ZoneInfo(timezone)).strftime("%A %Y-%m-%d %H:%M (%Z)")


# ---- Part 3: the digital twin's tools


def push(text):
    """Send a push notification with ntfy.sh, or print it if no topic is set."""
    if not config.NTFY_TOPIC:
        print(f"[push] {text}", flush=True)
        return
    try:
        requests.post(f"https://ntfy.sh/{config.NTFY_TOPIC}", data=text.encode("utf-8"), timeout=10).raise_for_status()
    except requests.RequestException:
        # the original error contains the secret topic, so don't pass it on
        raise RuntimeError("the notification could not be sent") from None


def record_user_details(email, name):
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("that is not a valid email address, ask the visitor to check it")
    push(f"New contact: {name[:100]} <{email}>")
    return "Recorded. The visitor's details were passed on."


def record_unknown_question(question):
    push(f"Question I couldn't answer: {question[:500]}")
    return "Recorded. The question was passed on."


# ---- Schemas, written by hand

GET_TIME = {
    "type": "function",
    "function": {
        "name": "get_time",
        "description": "Get the current date and time in a timezone.",
        "parameters": {
            "type": "object",
            "properties": {
                "timezone": {"type": "string", "description": "IANA timezone name, for example Africa/Cairo"},
            },
            "required": ["timezone"],
            "additionalProperties": False,
        },
    },
}

CALCULATE = {
    "type": "function",
    "function": {
        "name": "calculate",
        "description": "Work out an arithmetic expression. Supports + - * / // % ** and brackets.",
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "For example (120 * 3) / 4"},
            },
            "required": ["expression"],
            "additionalProperties": False,
        },
    },
}

RECORD_USER_DETAILS = {
    "type": "function",
    "function": {
        "name": "record_user_details",
        "description": "Pass on the details of a visitor who wants to get in touch and typed their email address.",
        "parameters": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "The email address the visitor typed"},
                "name": {"type": "string", "description": "The visitor's name, or 'not given'"},
            },
            "required": ["email", "name"],
            "additionalProperties": False,
        },
    },
}

RECORD_UNKNOWN_QUESTION = {
    "type": "function",
    "function": {
        "name": "record_unknown_question",
        "description": "Pass on a question that the bio does not answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The question, in the visitor's words"},
            },
            "required": ["question"],
            "additionalProperties": False,
        },
    },
}

BASIC_TOOLS = [GET_TIME, CALCULATE]
TWIN_TOOLS = [RECORD_USER_DETAILS, RECORD_UNKNOWN_QUESTION]

DISPATCH = {
    "get_time": get_time,
    "calculate": calculate,
    "record_user_details": record_user_details,
    "record_unknown_question": record_unknown_question,
}


def run_tool(name, arguments):
    """Run the tool the model asked for. Always returns a string, also when it fails."""
    function = DISPATCH.get(name)
    if function is None:
        return f"Error: unknown tool '{name}'"
    try:
        return function(**json.loads(arguments or "{}"))
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
