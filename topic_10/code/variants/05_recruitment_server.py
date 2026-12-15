"""Демонстрація рекрутингового процесу на одному вигаданому профілі."""

import json
import re

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("hr_assistant")
CANDIDATES = {
    "CAND-001": {"skills": ["Python", "FastAPI", "PostgreSQL", "Docker"], "experience_years": 4},
}
VACANCIES = {
    "VAC-101": {
        "title": "Python Backend Developer",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "min_experience_years": 3,
    },
}
INTERVIEW_PLANS = {
    ("CAND-001", "VAC-101"): [
        "Основи Python", "Проєктування API", "Робота з базою даних", "Практичне завдання",
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
def parse_resume(candidate_id: str) -> str:
    """Прочитати вигаданий профіль із локального набору."""
    candidate = CANDIDATES.get(candidate_id)
    if candidate is None:
        raise ToolError("Демонстраційний профіль не знайдено.")
    return encode({"candidate_id": candidate_id, **candidate})


@mcp.tool()
def match_candidate(candidate_id: str, vacancy_id: str) -> str:
    """Показати збіги з формальними вимогами навчальної вакансії."""
    candidate = CANDIDATES.get(candidate_id)
    vacancy = VACANCIES.get(vacancy_id)
    if candidate is None or vacancy is None:
        raise ToolError("Профіль або вакансію не знайдено.")
    matched = [skill for skill in vacancy["required_skills"] if skill in candidate["skills"]]
    missing = [skill for skill in vacancy["required_skills"] if skill not in candidate["skills"]]
    return encode({
        "candidate_id": candidate_id, "vacancy_id": vacancy_id,
        "matched_skills": matched, "missing_skills": missing,
        "meets_mock_experience_threshold": candidate["experience_years"] >= vacancy["min_experience_years"],
    })


@mcp.tool()
def prepare_interview_plan(candidate_id: str, vacancy_id: str) -> str:
    """Отримати план навчальної співбесіди."""
    plan = INTERVIEW_PLANS.get((candidate_id, vacancy_id))
    if plan is None:
        raise ToolError("План співбесіди не знайдено.")
    return encode({"candidate_id": candidate_id, "vacancy_id": vacancy_id, "sections": plan})


@mcp.tool()
def send_offer(candidate_id: str, vacancy_id: str, salary_offer: str) -> str:
    """Підготувати вигадану заявку на розгляд без зовнішнього надсилання."""
    if candidate_id not in CANDIDATES or vacancy_id not in VACANCIES:
        raise ToolError("Дозволені лише профіль і вакансія з фікстури.")
    if not re.fullmatch(r"[1-9][0-9]{2,6} UAH", salary_offer):
        raise ToolError("Вкажіть цілу суму та код UAH.")
    return encode({"vacancy_id": vacancy_id, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
