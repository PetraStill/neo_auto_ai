"""Пояснення рекурсії, статичні підказки та навчальна заявка на погодження."""

import ast
import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("educational_tutor")
TOPICS = {
    ("recursion", "beginner"): {
        "summary": "Рекурсивна функція розв'язує задачу, викликаючи себе для простішого випадку.",
        "example": "Факторіал: n! = n × (n − 1)! для n ≥ 1, а 0! = 1.",
    },
}
QUIZZES = {
    ("recursion", "easy"): [
        "Яка умова завершує рекурсію для факторіала?",
        "Що станеться, якщо рекурсивний виклик не наближається до базового випадку?",
        "Які підзадачі утворюються під час обчислення 3!?",
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def explain_topic(topic: str, level: str) -> str:
    """Знайти пояснення теми для заданого рівня."""
    data = TOPICS.get((topic, level))
    if data is None:
        raise ToolError("Пояснення цієї теми для рівня відсутнє.")
    return encode({"topic": topic, "level": level, **data})


@mcp.tool()
def review_code(code: str, criteria: str) -> str:
    """Знайти окремі статичні ознаки прикладу factorial, не виконуючи його."""
    if len(code) > 10_000 or len(criteria) > 200:
        raise ToolError("Перевищено припустимий розмір.")
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ToolError("Код містить синтаксичну помилку.")
    function = next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "factorial"),
        None,
    )
    if function is None:
        return encode({"review_notes": ["Не знайдено функції factorial."]})

    nodes = list(ast.walk(function))
    has_call = any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == function.name
        for node in nodes
    )
    has_one = any(
        isinstance(node, ast.Return) and isinstance(node.value, ast.Constant)
        and type(node.value.value) is int and node.value.value == 1
        for node in nodes
    )
    notes = [
        "Знайдено ознаку прямого самовиклику." if has_call else "Перевірте наявність самовиклику.",
        "Знайдено return 1." if has_one else "Перевірте, чи явно подано базовий випадок.",
    ]
    return encode({"review_notes": notes, "mode": "static_hints"})


@mcp.tool()
def generate_quiz(topic: str, difficulty: str) -> str:
    """Видати навчальний набір запитань за темою."""
    questions = QUIZZES.get((topic, difficulty))
    if questions is None:
        raise ToolError("Мінітест не знайдено.")
    return encode({"topic": topic, "difficulty": difficulty, "questions": questions})


@mcp.tool()
def publish_grade(student_id: str, assignment_id: str, grade: str) -> str:
    """Підготувати вигадану заявку для рішення викладача без запису оцінки."""
    if student_id != "DEMO-001" or assignment_id != "REC-01" or grade not in {"pass", "revise"}:
        raise ToolError("Підтримуються лише значення навчальної фікстури.")
    return encode({"assignment_id": assignment_id, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
