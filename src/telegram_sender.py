#!/usr/bin/env python3
"""
Мини-интеграция с Telegram.
Скрипт отправляет текст из файла .txt в приватный Telegram-чат через бота.
"""

import argparse
import logging
import os
import sys
import time
import re
from typing import List, Optional, Union

import requests

# Константы
DEFAULT_TOKEN = "8278099808:AAEBm79pnXOuTRmc6AgiA2KpqfdNao_Skss"
TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}"
MAX_MESSAGE_LENGTH = 4096
DEFAULT_MAX_RETRIES = 3
RETRY_DELAY = 2  # секунды

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def read_file(filepath: str) -> str:
    """Читает содержимое текстового файла в кодировке UTF-8."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"Файл не найден: {filepath}")
        sys.exit(1)
    except UnicodeDecodeError:
        logger.error(f"Ошибка декодирования файла {filepath}. Убедитесь, что файл в UTF-8.")
        sys.exit(1)


def split_text(text: str, max_length: int = MAX_MESSAGE_LENGTH) -> List[str]:
    """
    Разбивает текст на части, не превышающие max_length символов.
    Старается разбивать по переносу строк, чтобы не рвать строки.
    """
    if len(text) <= max_length:
        return [text]

    parts = []
    while text:
        if len(text) <= max_length:
            parts.append(text)
            break
        # Ищем последний перенос строки в пределах max_length
        split_pos = text.rfind("\n", 0, max_length)
        if split_pos == -1:
            # Если переноса нет, разбиваем по последнему пробелу
            split_pos = text.rfind(" ", 0, max_length)
        if split_pos == -1:
            # Если пробелов нет, вынужденно разбиваем по символу
            split_pos = max_length
        parts.append(text[:split_pos].rstrip())
        text = text[split_pos:].lstrip()
    return parts


def normalize_chat_input(chat_input: str) -> str:
    """
    Приводит chat_input к формату, понятному Telegram API.
    - Если chat_input состоит только из цифр (возможно с минусом), возвращаем как есть (числовой ID).
    - Если chat_input начинается с '@', возвращаем как есть.
    - Иначе считаем username и добавляем '@' в начало.
    """
    # Удаляем лишние пробелы
    chat_input = chat_input.strip()
    # Проверка на числовой ID (может быть отрицательным для супергрупп)
    if re.fullmatch(r"-?\d+", chat_input):
        return chat_input
    # Если начинается с '@', возвращаем
    if chat_input.startswith("@"):
        return chat_input
    # Иначе добавляем '@'
    return "@" + chat_input


def resolve_chat_id(token: str, chat_input: str) -> str:
    """
    Если chat_input является username (начинается с '@'), пытаемся найти числовой chat_id через getUpdates.
    Если не найдено, возвращаем исходный chat_input (Telegram API может сам разрешить username).
    """
    normalized = normalize_chat_input(chat_input)
    if not normalized.startswith("@"):
        return normalized  # числовой ID, возвращаем как есть

    username = normalized.lower()
    url = f"{TELEGRAM_API_BASE.format(token=token)}/getUpdates"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            logger.warning(f"Не удалось получить updates: {data}")
            return normalized

        for update in data.get("result", []):
            # Ищем chat в сообщении
            message = update.get("message") or update.get("channel_post") or update.get("edited_message")
            if not message:
                continue
            chat = message.get("chat")
            if chat and chat.get("username", "").lower() == username[1:]:
                chat_id = chat.get("id")
                if chat_id:
                    logger.info(f"Найден chat_id {chat_id} для username {normalized}")
                    return str(chat_id)
            # Также проверяем from (пользователь, отправивший сообщение)
            user = message.get("from")
            if user and user.get("username", "").lower() == username[1:]:
                user_id = user.get("id")
                if user_id:
                    logger.info(f"Найден user_id {user_id} для username {normalized}")
                    return str(user_id)

        logger.warning(f"Username {normalized} не найден в updates. Используем как есть.")
        return normalized
    except requests.exceptions.RequestException as e:
        logger.warning(f"Ошибка при получении updates: {e}. Используем username как есть.")
        return normalized


def send_message(
    token: str,
    chat_id: str,
    text: str,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> bool:
    """Отправляет одно сообщение в Telegram чат."""
    url = f"{TELEGRAM_API_BASE.format(token=token)}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",  # можно изменить на Markdown или убрать
    }

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(url, json=payload, timeout=30)
            response.raise_for_status()
            result = response.json()
            if result.get("ok"):
                logger.info(f"Сообщение успешно отправлено (часть {len(text)} символов).")
                return True
            else:
                error_desc = result.get("description", "Неизвестная ошибка")
                logger.error(f"Ошибка Telegram API: {error_desc}")
                if "retry after" in error_desc.lower():
                    # Если Telegram просит подождать (флуд-контроль)
                    wait_time = int(error_desc.split("retry after ")[-1])
                    logger.warning(f"Флуд-контроль, ждём {wait_time} секунд.")
                    time.sleep(wait_time)
                    continue
                # Другие ошибки (например, неверный chat_id) не стоит повторять
                break
        except requests.exceptions.RequestException as e:
            logger.warning(f"Сетевая ошибка (попытка {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(RETRY_DELAY * attempt)
            else:
                logger.error("Не удалось отправить сообщение после всех попыток.")
                return False
    return False


def main():
    parser = argparse.ArgumentParser(
        description="Отправляет текст из файла .txt в Telegram-чат через бота."
    )
    parser.add_argument(
        "file",
        help="Путь к файлу .txt с текстом для отправки.",
    )
    parser.add_argument(
        "--chat-id",
        required=True,
        help="Идентификатор Telegram-чата (число или @username).",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("TELEGRAM_BOT_TOKEN", DEFAULT_TOKEN),
        help="Токен Telegram-бота. По умолчанию используется переменная окружения "
             "TELEGRAM_BOT_TOKEN или предоставленный в коде токен.",
    )
    parser.add_argument(
        "--max-length",
        type=int,
        default=MAX_MESSAGE_LENGTH,
        help=f"Максимальная длина одного сообщения (по умолчанию {MAX_MESSAGE_LENGTH}).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_MAX_RETRIES,
        help=f"Количество повторных попыток при ошибках сети (по умолчанию {DEFAULT_MAX_RETRIES}).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Задержка между отправкой частей (в секундах).",
    )
    args = parser.parse_args()

    # Логирование введённых параметров (без токена)
    logger.info(f"Чтение файла: {args.file}")
    logger.info(f"Chat ID: {args.chat_id}")
    logger.info(f"Максимальная длина сообщения: {args.max_length}")

    # Попытка разрешить username в числовой chat_id
    resolved_chat_id = resolve_chat_id(args.token, args.chat_id)
    if resolved_chat_id != args.chat_id:
        logger.info(f"Используем resolved chat_id: {resolved_chat_id}")

    # Чтение файла
    text = read_file(args.file)
    if not text:
        logger.warning("Файл пуст. Ничего не отправлено.")
        return

    # Разбивка на части
    parts = split_text(text, args.max_length)
    logger.info(f"Текст разбит на {len(parts)} частей.")

    # Отправка каждой части
    success_count = 0
    for i, part in enumerate(parts, 1):
        logger.info(f"Отправка части {i}/{len(parts)} ({len(part)} символов)...")
        if send_message(args.token, resolved_chat_id, part, args.retries):
            success_count += 1
        else:
            logger.error(f"Не удалось отправить часть {i}. Прерывание.")
            break
        if i < len(parts):
            time.sleep(args.delay)

    logger.info(f"Готово. Успешно отправлено {success_count} из {len(parts)} частей.")


if __name__ == "__main__":
    main()