from __future__ import annotations

import logging
import asyncio
import re

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

from src.services.docx_parser import QuizQuestion


logger = logging.getLogger(__name__)

TARGET_CHANNEL_ID = -1003923805161
MAX_QUESTION_LENGTH = 300
MAX_OPTION_LENGTH = 100
MIN_OPTIONS = 2
MAX_OPTIONS = 10


def _trim_text(text: str, limit: int) -> str:
    cleaned = text.strip()
    return cleaned[:limit]


def _prepare_question(question: QuizQuestion) -> QuizQuestion | None:
    if not (MIN_OPTIONS <= len(question.options) <= MAX_OPTIONS):
        return None

    options = [_trim_text(option, MAX_OPTION_LENGTH) for option in question.options]
    if not (MIN_OPTIONS <= len(options) <= MAX_OPTIONS):
        return None

    correct_index = question.correct_index
    if not 0 <= correct_index < len(options):
        correct_index = 0

    return QuizQuestion(
        question=_trim_text(question.question, MAX_QUESTION_LENGTH),
        options=options,
        correct_index=correct_index,
    )


async def send_quiz_questions(bot: Bot, user_chat_id: int, questions: list[QuizQuestion]) -> None:
    """Send parsed quiz questions as Telegram quiz polls."""

    sent_count = 0
    skipped_count = 0

    target_chat = await bot.get_chat(TARGET_CHANNEL_ID)
    if target_chat.type == "channel":
        me = await bot.get_me()
        member = await bot.get_chat_member(TARGET_CHANNEL_ID, me.id)
        if getattr(member, "status", None) != "administrator" or not getattr(member, "can_post_messages", False):
            await bot.send_message(
                chat_id=user_chat_id,
                text=(
                    "⚠️ Quiz yuborilmadi. Bot kanalda post qilish huquqiga ega emas.\n"
                    "Iltimos, botga ushbu kanal uchun 'Post Messages' ruxsatini bering va qayta urinib ko'ring."
                ),
            )
            logger.warning(
                "Bot lacks can_post_messages in channel %s (status=%s)",
                TARGET_CHANNEL_ID,
                getattr(member, "status", None),
            )
            return

    # pacing to avoid flood limits: default 1s between polls
    PACE_SECONDS = 1

    for index, question in enumerate(questions, start=1):
        prepared = _prepare_question(question)
        if prepared is None:
            skipped_count += 1
            logger.warning(
                "Skipping quiz question %s because it does not satisfy Telegram option limits",
                index,
            )
            continue
        # Try sending with retry handling for flood control
        max_attempts = 3
        attempt = 0
        while attempt < max_attempts:
            try:
                await bot.send_poll(
                    chat_id=TARGET_CHANNEL_ID,
                    question=prepared.question,
                    options=prepared.options,
                    type="quiz",
                    correct_option_id=prepared.correct_index,
                )
                sent_count += 1
                # pace between polls to reduce chance of hitting flood limits
                await asyncio.sleep(PACE_SECONDS)
                break
            except TelegramRetryAfter as tre:
                wait = getattr(tre, "timeout", None) or getattr(tre, "retry_after", None)
                try:
                    wait_seconds = int(wait) if wait is not None else 5
                except Exception:
                    wait_seconds = 5
                logger.warning(
                    "Flood control: retry after %s seconds when sending question %s",
                    wait_seconds,
                    index,
                )
                await asyncio.sleep(wait_seconds + 1)
                attempt += 1
                continue
            except Exception as e:
                # If error contains retry info, respect it
                m = re.search(r"retry after (\d+)", str(e).lower())
                if m:
                    wait_seconds = int(m.group(1))
                    logger.warning("Detected retry-after=%s from error, sleeping", wait_seconds)
                    await asyncio.sleep(wait_seconds + 1)
                    attempt += 1
                    continue

                logger.exception("Failed to send quiz question %s", index)
                # Attempt a fallback: send as a regular poll (so it still posts to the channel)
                try:
                    await bot.send_poll(
                        chat_id=TARGET_CHANNEL_ID,
                        question=prepared.question,
                        options=prepared.options,
                        type="regular",
                    )
                    sent_count += 1
                    try:
                        await bot.send_message(
                            chat_id=user_chat_id,
                            text=(
                                f"⚠️ Savol {index}: quiz sifatida yuborilmadi, rezerv (regular poll) orqali yuborildi.\n"
                                f"Telegram xatosi: {e}"
                            ),
                        )
                    except Exception:
                        logger.exception("Failed to notify user about fallback for question %s", index)
                except Exception as e2:
                    skipped_count += 1
                    logger.exception("Fallback (regular poll) also failed for quiz question %s", index)
                    try:
                        await bot.send_message(
                            chat_id=user_chat_id,
                            text=(
                                f"❌ Savol {index} yuborilmadi. Ikkala urinuv ham xato berdi.\n"
                                f"Birinchi xato: {e}\nIkkinchi xato: {e2}"
                            ),
                        )
                    except Exception:
                        logger.exception("Failed to notify user about final failure for question %s", index)
                break

    logger.info("Finished sending quiz polls: %s sent, %s skipped", sent_count, skipped_count)

    try:
        await bot.send_message(
            chat_id=user_chat_id,
            text=f"✅ Quiz muvaffaqiyatli yakunlandi!\n📊 Jami taqdim etilgan savollar soni: {sent_count} ta.",
        )
    except Exception:
        logger.exception("Failed to send completion summary to user chat %s", user_chat_id)