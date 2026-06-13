#!/usr/bin/env python3
"""Runtime patches for hh-applicant-tool reply-employers."""

from __future__ import annotations

import random
import sys
from datetime import datetime
from typing import Any

from hh_applicant_tool.ai.base import AIError
from hh_applicant_tool.api import ApiError, datatypes
from hh_applicant_tool.main import main
from hh_applicant_tool.operations import reply_employers as reply_module
from hh_applicant_tool.utils.date import parse_api_datetime
from hh_applicant_tool.utils.string import rand_text

Operation = reply_module.Operation
logger = reply_module.logger


def _patched_run(self: Operation, tool: Any, args: Any) -> None:
    self.tool = tool
    self.api_client = tool.api_client
    self.resume_id = args.resume_id
    self.reply_message = args.reply_message or tool.config.get("reply_message")
    self.max_pages = args.max_pages
    self.dry_run = args.dry_run
    self.only_invitations = args.only_invitations
    self.message_prompt = args.message_prompt
    self.cover_letter_ai = (
        tool.get_cover_letter_ai(args.system_prompt) if args.use_ai else None
    )
    self.period = args.period

    logger.debug("%s", {"reply_message": self.reply_message})
    self.reply_employers()


def _iter_negotiations(self: Operation):
    for page in range(self.max_pages):
        result = self.api_client.get(
            "/negotiations",
            page=page,
            per_page=100,
            status="active",
        )
        items = result.get("items") or []
        if not items:
            break
        yield from items
        if page + 1 >= int(result.get("pages") or 0):
            break


def _patched_reply_chats(
    self: Operation,
    user: datatypes.User,
    resumes: list[datatypes.Resume],
    blacklist: set[str],
) -> None:
    resume_map = {r["id"]: r for r in resumes}

    base_placeholders = {
        "first_name": user.get("first_name") or "",
        "last_name": user.get("last_name") or "",
        "email": user.get("email") or "",
        "phone": user.get("phone") or "",
    }

    for negotiation in _iter_negotiations(self):
        try:
            try:
                self.tool.storage.negotiations.save(negotiation)
            except Exception as ex:  # pragma: no cover - best effort sync
                logger.debug(
                    "Не удалось сохранить negotiation %s: %s",
                    negotiation.get("id"),
                    ex,
                )

            resume_data = negotiation.get("resume") or {}
            if not (resume := resume_map.get(resume_data.get("id"))):
                continue

            updated_at = parse_api_datetime(negotiation["updated_at"])
            if (
                self.period
                and (datetime.now(updated_at.tzinfo) - updated_at).days
                > self.period
            ):
                continue

            state_id = (negotiation.get("state") or {}).get("id", "")
            if state_id == "discard":
                continue

            if self.only_invitations and not state_id.startswith("inv"):
                continue

            nid = negotiation["id"]
            vacancy = negotiation.get("vacancy") or {}
            employer = vacancy.get("employer") or {}
            salary = vacancy.get("salary") or {}

            if employer.get("id") in blacklist:
                print(
                    "🚫 Пропускаем заблокированного работодателя",
                    employer.get("alternate_url"),
                )
                continue

            placeholders = {
                "vacancy_name": vacancy.get("name", ""),
                "employer_name": employer.get("name", ""),
                "resume_title": resume.get("title") or "",
                **base_placeholders,
            }

            logger.debug(
                "Вакансия %(vacancy_name)s от %(employer_name)s" % placeholders
            )

            page = 0
            last_message: datatypes.Message | None = None
            message_history: list[str] = []
            while True:
                messages_res: datatypes.PaginatedItems[datatypes.Message] = (
                    self.api_client.get(f"/negotiations/{nid}/messages", page=page)
                )
                items = messages_res.get("items") or []
                if not items:
                    break

                last_message = items[-1]
                for message in items:
                    if not message.get("text"):
                        continue
                    author = (
                        "Работодатель"
                        if message["author"]["participant_type"] == "employer"
                        else "Я"
                    )
                    message_date = parse_api_datetime(
                        message.get("created_at")
                    ).strftime("%d.%m.%Y %H:%M:%S")
                    message_history.append(
                        f"[ {message_date} ] {author}: {message['text']}"
                    )

                if page + 1 >= messages_res["pages"]:
                    break
                page += 1

            if not last_message:
                continue

            is_employer_message = (
                last_message["author"]["participant_type"] == "employer"
            )
            if not is_employer_message:
                logger.debug(
                    "Пропускаем чат %s: последнее сообщение не от работодателя",
                    nid,
                )
                continue

            if self.reply_message:
                send_message = rand_text(self.reply_message) % placeholders
                logger.debug("Template message: %s", send_message)
            elif self.cover_letter_ai:
                try:
                    ai_query = (
                        f"Вакансия: {placeholders['vacancy_name']}\n"
                        f"История переписки:\n"
                        + "\n".join(message_history[-10:])
                        + f"\n\nИнструкция: {self.message_prompt}"
                    )
                    send_message = self.cover_letter_ai.complete(ai_query)
                    logger.debug("AI message: %s", send_message)
                except AIError as ex:
                    logger.warning("Ошибка OpenAI для чата %s: %s", nid, ex)
                    continue
            else:
                print("🏢", placeholders["employer_name"])
                print("💼", placeholders["vacancy_name"])
                if salary:
                    print(
                        "💵 от",
                        salary.get("from") or salary.get("to") or 0,
                        "до",
                        salary.get("to") or salary.get("from") or 0,
                        salary.get("currency", "RUR"),
                    )

                print("\nПоследние сообщения чата:\n")
                for msg in (
                    message_history[-5:]
                    if len(message_history) > 5
                    else message_history
                ):
                    print(msg)

                try:
                    print("-" * 40)
                    print("Активное резюме:", resume.get("title") or "")
                    print("/ban, /cancel необязательное сообщение для отмены")
                    send_message = input("Ваше сообщение: ").strip()
                except EOFError:
                    continue

                if not send_message:
                    print("🚶 Пропускаем чат")
                    continue

                if send_message.startswith("/ban"):
                    self.api_client.put(f"/employers/blacklisted/{employer['id']}")
                    blacklist.add(employer["id"])
                    print(
                        "🚫 Работодатель заблокирован",
                        employer.get("alternate_url"),
                    )
                    continue
                if send_message.startswith("/cancel"):
                    _, decline_msg = send_message.split("/cancel", 1)
                    self.api_client.delete(
                        f"/negotiations/active/{nid}",
                        with_decline_message=decline_msg.strip(),
                    )
                    print("❌ Отмена заявки", vacancy["alternate_url"])
                    continue

            if self.dry_run:
                logger.debug(
                    "dry-run: ответ на %s: %s",
                    vacancy.get("alternate_url"),
                    send_message,
                )
                continue

            self.api_client.post(
                f"/negotiations/{nid}/messages",
                message=send_message,
                delay=random.uniform(1, 3),
            )
            print(f"📨 Отправлено для {vacancy['alternate_url']}")

        except ApiError as ex:
            logger.error(ex)

    print("📝 Сообщения разосланы!")


Operation.run = _patched_run
Operation._reply_chats = _patched_reply_chats


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
