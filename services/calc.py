"""Calculs dictés ou écrits, sans eval()."""
import ast
import operator
import re

from core.speech import words_to_digits

OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
       ast.Mult: operator.mul, ast.Div: operator.truediv}
WORDS = ((r"\bdivisée? par\b|÷", "/"), (r"\bmultipliée? par\b|\bfois\b|×|(?<=\d)\s*x\s*(?=\d)", "*"),
         (r"\bplus\b", "+"), (r"\bmoins\b", "-"), (r"\bvirgule\b|,", "."),
         (r"(?:%|\bpour ?cents?\b) (?:de |d')", "/100*"))


def _eval(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval(node.operand)
    raise ValueError


def compute(text: str) -> str:
    expr = words_to_digits(text.lower().rstrip(" ?="))
    for pattern, symbol in WORDS:
        expr = re.sub(pattern, symbol, expr)
    try:
        if len(expr) > 100:
            raise ValueError
        result = round(float(_eval(ast.parse(expr.strip(), mode="eval").body)), 6)
    except ZeroDivisionError:
        return "On ne peut pas diviser par zéro."
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        return "Je ne sais pas calculer ça. Exemple : combien font 12 fois 7."
    shown = str(int(result)) if result.is_integer() else str(result).replace(".", ",")
    return f"Ça fait {shown}."
