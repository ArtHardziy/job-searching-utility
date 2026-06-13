#!/usr/bin/env python3
"""Runtime patches for hh-applicant-tool apply-vacancies."""

from __future__ import annotations

import json
import random
import re
import sys
import time
from typing import Any

from hh_applicant_tool.main import main
from hh_applicant_tool.operations import apply_vacancies as apply_module
from hh_applicant_tool.utils.string import strip_tags

Operation = apply_module.Operation
logger = apply_module.logger
_ORIGINAL_IS_EXCLUDED = Operation._is_excluded

TESTER_ROLE_RE = re.compile(
    "|".join(
        (
            r"\bqa\b",
            r"\baqa\b",
            r"\bsdet\b",
            r"quality assurance",
            r"qa automation",
            r"manual qa",
            r"test engineer",
            r"software tester",
            r"тестиров",
            r"инженер\s+по\s+тестирован",
            r"автоматиз\w*\s+тест",
        )
    ),
    re.IGNORECASE,
)


def _extract_embedded_json(page_text: str, marker: str) -> dict[str, Any]:
    marker_pos = page_text.find(marker)
    if marker_pos == -1:
        raise ValueError("tests not found.")

    value_pos = page_text.find("{", marker_pos + len(marker))
    if value_pos == -1:
        raise ValueError("tests not found.")

    try:
        data, _ = json.JSONDecoder().raw_decode(page_text[value_pos:])
    except json.JSONDecodeError as ex:
        raise ValueError("Не могу распарсить vacancyTests.") from ex

    if not isinstance(data, dict):
        raise ValueError("Не могу распарсить vacancyTests.")

    return data


def _format_salary_text(salary: dict[str, Any] | None) -> str | None:
    if not salary:
        return None

    amount = salary.get("amount")
    currency = salary.get("currency")
    if not amount or not currency:
        return None

    currency_sign = {
        "RUR": "₽",
        "USD": "$",
        "EUR": "EUR",
    }.get(currency, currency)

    return f"{amount:,}".replace(",", " ") + f" {currency_sign}"


def _get_resume_salary_text(self: Operation, resume_hash: str) -> str | None:
    cache = getattr(self, "_resume_salary_cache", {})
    if resume_hash in cache:
        return cache[resume_hash]

    salary_text = None
    try:
        resume = self.tool.api_client.get(f"/resumes/{resume_hash}")
        salary_text = _format_salary_text(resume.get("salary"))
    except Exception as ex:  # pragma: no cover - best effort for live API
        logger.debug("Не удалось получить зарплату из резюме %s: %s", resume_hash, ex)

    cache[resume_hash] = salary_text
    self._resume_salary_cache = cache
    return salary_text


def _build_open_answer(
    self: Operation,
    question: str,
    resume_hash: str,
) -> str:
    normalized = re.sub(r"\s+", " ", question).strip()
    normalized_lower = normalized.lower()

    if "://" in normalized:
        return (
            "Предпочитаю обсуждать детали в рамках HH или на интервью, "
            "внешние анкеты и формы отдельно не заполняю."
        )

    if any(
        token in normalized_lower
        for token in (
            "зарплат",
            "заработ",
            "оклад",
            "сумм",
            "ожидани",
            "доход",
            "вознагражден",
            "salary",
            "compensation",
        )
    ):
        salary_text = _get_resume_salary_text(self, resume_hash)
        if salary_text:
            return (
                f"Ориентируюсь на {salary_text}. "
                "Готов обсудить детали в зависимости от зоны ответственности."
            )
        return "Готов обсудить зарплатные ожидания на интервью."

    if "важно" in normalized_lower and "работ" in normalized_lower:
        return (
            "Для меня важны сильная инженерная культура, спокойный рабочий "
            "процесс, понятные приоритеты и адекватный менеджмент без хаоса."
        )

    if re.search(
        r"\b(есть|имеете|готовы|сможете|работали|знакомы|умеете|можете|опыт|have|can|ready|worked|know)\b",
        normalized_lower,
    ):
        return (
            "Да, у меня есть релевантный опыт по этому стеку и задачам. "
            "При необходимости готов раскрыть детали на интервью."
        )

    return (
        "У меня есть релевантный опыт по этому профилю. "
        "Буду рад обсудить детали на интервью."
    )


def _patched_get_vacancy_tests(
    self: Operation,
    response_url: str,
) -> dict[str, Any]:
    r = self.tool.session.get(response_url)
    return _extract_embedded_json(r.text, '"vacancyTests":')


def _is_tester_vacancy(vacancy: dict[str, Any]) -> bool:
    snippet = vacancy.get("snippet") or {}
    summary = " ".join(
        filter(
            None,
            (
                vacancy.get("name"),
                snippet.get("requirement"),
                snippet.get("responsibility"),
            ),
        )
    )
    return bool(TESTER_ROLE_RE.search(summary))


def _patched_is_excluded(self: Operation, vacancy: dict[str, Any]) -> bool:
    if _is_tester_vacancy(vacancy):
        logger.info(
            "Пропускаю вакансию тестировщика: %s",
            vacancy.get("alternate_url") or vacancy.get("id"),
        )
        return True

    return _ORIGINAL_IS_EXCLUDED(self, vacancy)


def _patched_solve_vacancy_test(
    self: Operation,
    vacancy_id: str | int,
    resume_hash: str,
    letter: str = "",
) -> dict[str, Any]:
    response_url = (
        "https://hh.ru/applicant/vacancy_response"
        f"?vacancyId={vacancy_id}&startedWithQuestion=false&hhtmFrom=vacancy"
    )
    tests_data = self._get_vacancy_tests(response_url)

    try:
        test_data = tests_data[str(vacancy_id)]
    except KeyError as ex:
        raise ValueError("Отсутствуют данные теста для вакансии.") from ex

    logger.debug("%s", {"test_data": test_data})

    payload: dict[str, Any] = {
        "_xsrf": self.tool.xsrf_token,
        "uidPk": test_data["uidPk"],
        "guid": test_data["guid"],
        "startTime": test_data["startTime"],
        "testRequired": test_data["required"],
        "vacancy_id": vacancy_id,
        "resume_hash": resume_hash,
        "ignore_postponed": "true",
        "incomplete": "false",
        "mark_applicant_visible_in_vacancy_country": "false",
        "country_ids": "[]",
        "lux": "true",
        "withoutTest": "no",
        "letter": letter,
    }

    for task in test_data["tasks"]:
        field_name = f"task_{task['id']}"
        solutions = task.get("candidateSolutions") or []
        question = (task.get("description") or "").strip()

        if solutions:
            if self.cover_letter_ai:
                options = "\n".join(
                    f"{s['id']}: {strip_tags(s['text'])}" for s in solutions
                )
                prompt = (
                    f"Вопрос: {question}\n"
                    f"Варианты:\n{options}\n"
                    "Выбери ID правильного ответа. Пришли только ID."
                )
                ai_answer = self.cover_letter_ai.complete(prompt).strip()
                match = re.search(r"\d+", ai_answer)
                selected_id = match.group(0) if match else solutions[0]["id"]
                payload[field_name] = selected_id
            else:
                yes_solution = next(
                    filter(lambda x: x["text"].lower() == "да", solutions),
                    None,
                )
                payload[field_name] = (
                    yes_solution["id"]
                    if yes_solution
                    else solutions[len(solutions) // 2]["id"]
                )
        else:
            if self.cover_letter_ai:
                prompt = f"Дай краткий и профессиональный ответ на вопрос: {question}"
                answer = self.cover_letter_ai.complete(prompt)
            else:
                answer = _build_open_answer(self, question, resume_hash)
            payload[f"{field_name}_text"] = answer

    logger.debug("%s", {"payload": payload})

    time.sleep(random.uniform(2.0, 3.0))

    response = self.tool.session.post(
        "https://hh.ru/applicant/vacancy_response/popup",
        data=payload,
        headers={
            "Referer": response_url,
            "X-Hhtmfrom": "vacancy",
            "X-Hhtmsource": "vacancy_response",
            "X-Requested-With": "XMLHttpRequest",
            "X-Xsrftoken": self.tool.xsrf_token,
        },
    )

    logger.debug(
        "%s %s %d",
        response.request.method,
        response.url,
        response.status_code,
    )
    return response.json()


Operation._get_vacancy_tests = _patched_get_vacancy_tests
Operation._is_excluded = _patched_is_excluded
Operation._solve_vacancy_test = _patched_solve_vacancy_test


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
