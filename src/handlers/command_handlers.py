from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message


router = Router()


@router.message(Command("start"))
async def start_command(message: Message) -> None:
    await message.answer(
        "Salom! Menga .docx formatidagi test faylini yuboring. "
        "Men savollarni avtomatik tahlil qilib, quiz ko'rinishida yuboraman."
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "Fayl formati quyidagicha bo'lsin:\n"
        "1) Savol matni\n"
        "2) ======\n"
        "3) Variantlar (to'g'ri javob boshida # bilan)\n"
        "4) +++++ bilan blok yakunlanadi"
    )
