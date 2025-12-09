#!/usr/bin/env python3
"""
Единый файл запуска для проектов:
1. Проверка email-доменов
2. Мини-интеграция с Telegram
3. Вывод на экран файла 'email-outreach-architecture.md'

Запуск без аргументов открывает интерактивное меню.
"""

import sys
import os
import argparse
from pathlib import Path

# Добавляем путь к src для импорта модулей
sys.path.insert(0, str(Path(__file__).parent))

def run_email_checker(filepath, workers, timeout, retries):
    """Запуск проверки email-доменов."""
    from email_checker import main as email_main
    try:
        email_main(filepath, workers, timeout, retries)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0
    return 0

def run_telegram_sender(args):
    """Запуск мини-интеграции с Telegram."""
    from telegram_sender import main as telegram_main
    sys.argv = ['telegram_sender.py'] + args
    try:
        telegram_main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0

def show_architecture():
    """Вывод содержимого файла email-outreach-architecture.md на экран."""
    filepath = Path(__file__).parent.parent / 'email-outreach-architecture.md'
    if not filepath.exists():
        print(f"Файл {filepath} не найден.", file=sys.stderr)
        return 1
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        print(content)
        return 0
    except Exception as e:
        print(f"Ошибка при чтении файла: {e}", file=sys.stderr)
        return 1

def interactive_menu():
    """Интерактивное меню с нумерованными пунктами."""
    while True:
        print("\n" + "="*50)
        print("МЕНЮ ПРОЕКТОВ")
        print("="*50)
        print("1. Проверка email-доменов")
        print("2. Мини-интеграция с Telegram")
        print("3. Вывод архитектуры системы (email-outreach-architecture.md)")
        print("0. Выход")
        print("="*50)

        choice = input("Выберите пункт (0-3): ").strip()
        if choice == '0':
            print("Выход.")
            break
        elif choice == '1':
            run_email_interactive()
        elif choice == '2':
            run_telegram_interactive()
        elif choice == '3':
            show_architecture()
        else:
            print("Неверный выбор. Попробуйте снова.")

def run_email_interactive():
    """Интерактивный запуск проверки email."""
    print("\n--- Проверка email-доменов ---")
    filepath = input(f"Путь к файлу с email-адресами [data/emails.txt]: ").strip()
    if not filepath:
        filepath = 'data/emails.txt'
    workers = input("Количество потоков [10]: ").strip()
    workers = int(workers) if workers.isdigit() else 10
    timeout = input("Таймаут DNS-запроса (сек) [10]: ").strip()
    timeout = int(timeout) if timeout.isdigit() else 10
    retries = input("Повторные попытки при таймауте [2]: ").strip()
    retries = int(retries) if retries.isdigit() else 2

    print(f"\nЗапуск с параметрами: файл={filepath}, workers={workers}, timeout={timeout}, retries={retries}")
    run_email_checker(filepath, workers, timeout, retries)

def run_telegram_interactive():
    """Интерактивный запуск отправки в Telegram."""
    print("\n--- Мини-интеграция с Telegram ---")
    filepath = input("Путь к файлу .txt с текстом: ").strip()
    if not filepath:
        print("Файл обязателен.")
        return
    chat_id = input("Chat ID (число или @username): ").strip()
    if not chat_id:
        print("Chat ID обязателен.")
        return
    token = input(f"Токен бота [использовать переменную окружения или дефолтный]: ").strip()
    max_length = input("Максимальная длина сообщения [4096]: ").strip()
    max_length = int(max_length) if max_length.isdigit() else 4096
    retries = input("Повторные попытки при ошибках сети [3]: ").strip()
    retries = int(retries) if retries.isdigit() else 3
    delay = input("Задержка между частями (сек) [1.0]: ").strip()
    delay = float(delay) if delay.replace('.', '', 1).isdigit() else 1.0

    cmd_args = [filepath, '--chat-id', chat_id]
    if token:
        cmd_args.extend(['--token', token])
    if max_length != 4096:
        cmd_args.extend(['--max-length', str(max_length)])
    if retries != 3:
        cmd_args.extend(['--retries', str(retries)])
    if delay != 1.0:
        cmd_args.extend(['--delay', str(delay)])

    print(f"\nЗапуск с параметрами: файл={filepath}, chat_id={chat_id}, max_length={max_length}, retries={retries}, delay={delay}")
    run_telegram_sender(cmd_args)

def main():
    parser = argparse.ArgumentParser(
        description="Единый запуск проектов: проверка email-доменов, интеграция с Telegram, вывод архитектуры."
    )
    subparsers = parser.add_subparsers(dest='command', help='Доступные команды')

    # Парсер для email-checker
    email_parser = subparsers.add_parser('email', help='Проверка MX-записей доменов email-адресов')
    email_parser.add_argument('file', nargs='?', default='data/emails.txt',
                              help='Путь к файлу со списком email-адресов (по умолчанию data/emails.txt)')
    email_parser.add_argument('-w', '--workers', type=int, default=10,
                              help='Количество потоков для параллельной проверки (по умолчанию 10)')
    email_parser.add_argument('-t', '--timeout', type=int, default=10,
                              help='Таймаут DNS-запроса в секундах (по умолчанию 10)')
    email_parser.add_argument('-r', '--retries', type=int, default=2,
                              help='Количество повторных попыток при таймауте (по умолчанию 2)')

    # Парсер для telegram-sender
    telegram_parser = subparsers.add_parser('telegram', help='Отправка текста из файла в Telegram-чат')
    telegram_parser.add_argument('file', help='Путь к файлу .txt с текстом для отправки.')
    telegram_parser.add_argument('--chat-id', required=True,
                                 help='Идентификатор Telegram-чата (число или @username).')
    telegram_parser.add_argument('--token', default=os.getenv('TELEGRAM_BOT_TOKEN'),
                                 help='Токен Telegram-бота. По умолчанию используется переменная окружения TELEGRAM_BOT_TOKEN.')
    telegram_parser.add_argument('--max-length', type=int, default=4096,
                                 help='Максимальная длина одного сообщения (по умолчанию 4096).')
    telegram_parser.add_argument('--retries', type=int, default=3,
                                 help='Количество повторных попыток при ошибках сети (по умолчанию 3).')
    telegram_parser.add_argument('--delay', type=float, default=1.0,
                                 help='Задержка между отправкой частей (в секундах).')

    # Парсер для architecture
    arch_parser = subparsers.add_parser('architecture', help='Вывод на экран файла email-outreach-architecture.md')

    args = parser.parse_args()

    # Если не указана команда, запускаем интерактивное меню
    if not args.command:
        interactive_menu()
        return 0

    if args.command == 'email':
        return run_email_checker(args.file, args.workers, args.timeout, args.retries)
    elif args.command == 'telegram':
        cmd_args = [args.file, '--chat-id', args.chat_id]
        if args.token:
            cmd_args.extend(['--token', args.token])
        if args.max_length != 4096:
            cmd_args.extend(['--max-length', str(args.max_length)])
        if args.retries != 3:
            cmd_args.extend(['--retries', str(args.retries)])
        if args.delay != 1.0:
            cmd_args.extend(['--delay', str(args.delay)])
        return run_telegram_sender(cmd_args)
    elif args.command == 'architecture':
        return show_architecture()
    else:
        parser.print_help()
        return 1

if __name__ == '__main__':
    sys.exit(main())