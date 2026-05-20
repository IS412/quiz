from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from docx import Document


QUESTION_SEPARATOR_PATTERN = re.compile(r"=+")
BLOCK_DELIMITER_PATTERN = re.compile(r"\++")
# Lines that likely start an option when separators are missing, e.g. "A) ...", "1.", "a."
OPTION_LEADING_PATTERN = re.compile(r"^[A-Za-z0-9]+\s*[\)\.:\-]\s*")
LEADING_QUESTION_NUMBER_PATTERN = re.compile(r"^\s*\d+[\.).\-:]\s*")


@dataclass
class QuizQuestion:
    question: str
    options: list[str]
    correct_index: int


def _clean_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""

    translation_table = str.maketrans(
        {
            "\u201c": '"',
            "\u201d": '"',
            "\u2018": "'",
            "\u2019": "'",
            "\u00ab": '"',
            "\u00bb": '"',
        }
    )
    cleaned = cleaned.translate(translation_table)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _is_question_separator(text: str) -> bool:
    return bool(QUESTION_SEPARATOR_PATTERN.fullmatch(text.strip()))


def _is_block_delimiter(text: str) -> bool:
    return bool(BLOCK_DELIMITER_PATTERN.fullmatch(text.strip()))


def _normalize_question_text(text: str) -> str:
    cleaned = _clean_text(text)
    cleaned = LEADING_QUESTION_NUMBER_PATTERN.sub("", cleaned)
    return cleaned.strip()


def _finalize_question(question_lines: list[str], option_lines: list[str]) -> QuizQuestion | None:
    if not question_lines or not option_lines:
        return None

    question_text = _normalize_question_text(" ".join(question_lines))
    if not question_text:
        return None

    options: list[str] = []
    correct_index = -1

    for raw_line in option_lines:
        line = _clean_text(raw_line)
        if not line:
            continue
        if _is_question_separator(line) or _is_block_delimiter(line):
            continue

        is_correct = line.startswith("#")
        option_text = _clean_text(line[1:] if is_correct else line)
        if not option_text:
            continue

        if is_correct and correct_index == -1:
            correct_index = len(options)

        options.append(option_text)

    if len(options) < 2:
        return None

    if correct_index == -1:
        correct_index = 0

    if correct_index >= len(options):
        correct_index = 0

    return QuizQuestion(question=question_text, options=options, correct_index=correct_index)


def _iter_document_lines(document: Document) -> list[str]:
    lines: list[str] = []
    for paragraph in document.paragraphs:
        text = _clean_text(paragraph.text)
        if text:
            lines.append(text)
    return lines


def parse_docx_quiz(file_path: str | Path) -> list[QuizQuestion]:
    document = Document(str(file_path))
    lines = _iter_document_lines(document)

    questions: list[QuizQuestion] = []
    question_lines: list[str] = []
    option_lines: list[str] = []
    in_question = True

    def flush_current_block() -> None:
        nonlocal question_lines, option_lines, in_question
        parsed = _finalize_question(question_lines, option_lines)
        if parsed is not None:
            questions.append(parsed)
        question_lines = []
        option_lines = []
        in_question = True

    for line in lines:
        if _is_block_delimiter(line):
            flush_current_block()
            continue

        if _is_question_separator(line):
            in_question = False
            continue

        # If we're still in the question but encounter a line that looks like an option
        # (e.g. "A) ...", "1.", "a."), treat it as the start of options.
        if in_question and OPTION_LEADING_PATTERN.match(line):
            in_question = False

        if in_question:
            question_lines.append(line)
        else:
            option_lines.append(line)

    flush_current_block()
    return questions