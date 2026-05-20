from pathlib import Path
import logging

from aiogram import Bot, F, Router
from aiogram.types import Message

from src.services.docx_parser import parse_docx_quiz
from src.services.quiz_handler import send_quiz_questions


router = Router()
DOWNLOAD_DIR = Path("downloads")
logger = logging.getLogger(__name__)


@router.message(F.document)
async def handle_document_upload(message: Message, bot: Bot) -> None:
    document = message.document
    if document is None:
        await message.answer("Fayl topilmadi. Iltimos, .docx fayl yuboring.")
        return

    filename = (document.file_name or "").lower()
    if not filename.endswith(".docx"):
        await message.answer("Faqat .docx formatidagi fayllar qabul qilinadi.")
        return

    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = DOWNLOAD_DIR / f"{document.file_unique_id}.docx"

    try:
        tg_file = await bot.get_file(document.file_id)
        await bot.download_file(tg_file.file_path, destination=destination)

        questions = parse_docx_quiz(destination)
        if not questions:
            await message.answer(
                "Savollar topilmadi. Formatni tekshiring: '======', '#', '+++++'."
            )
            return

        await message.answer(f"{len(questions)} ta savol topildi. Quiz boshlanmoqda...")
        await send_quiz_questions(bot=bot, user_chat_id=message.chat.id, questions=questions)

    except Exception:
        logger.exception("Failed to process uploaded document: %s", document.file_name)
        await message.answer(
            "Faylni qayta ishlashda xatolik yuz berdi. Formatni tekshirib qayta urinib ko'ring."
        )
