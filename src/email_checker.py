#!/usr/bin/env python3
"""
Проверка MX-записей доменов email-адресов.
"""

import sys
import re
import argparse
import dns.resolver
from concurrent.futures import ThreadPoolExecutor, as_completed

# Глобальные настройки по умолчанию
DEFAULT_TIMEOUT = 10  # секунд
DEFAULT_RETRIES = 2   # количество попыток при таймауте
DEFAULT_WORKERS = 10  # количество потоков
DEFAULT_FILE = 'data/emails.txt'


def extract_domain(email: str) -> str | None:
    """
    Извлекает домен из email-адреса.
    Возвращает домен или None, если email некорректен.
    """
    # Простое регулярное выражение для проверки формата email
    pattern = r'^[a-zA-Z0-9._%+-]+@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})$'
    match = re.match(pattern, email)
    if not match:
        return None
    return match.group(1)


def check_mx(domain: str, timeout: int, retries: int) -> str:
    """
    Проверяет MX-записи для домена.
    Возвращает статус:
        'VALID'          - MX-записи найдены
        'NO_MX'          - MX-записи отсутствуют
        'NO_DOMAIN'      - домен не существует
        'TIMEOUT'        - таймаут при запросе
        'ERROR'          - другая ошибка (например, NoNameservers)
    """
    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout

    for attempt in range(retries):
        try:
            answers = resolver.resolve(domain, 'MX')
            if len(answers) > 0:
                return 'VALID'
            else:
                return 'NO_MX'
        except dns.resolver.NoAnswer:
            return 'NO_MX'
        except dns.resolver.NXDOMAIN:
            return 'NO_DOMAIN'
        except dns.resolver.NoNameservers:
            # Серверы не отвечают, возможно временная ошибка
            if attempt < retries - 1:
                continue
            return 'ERROR'
        except dns.resolver.Timeout:
            if attempt < retries - 1:
                continue
            return 'TIMEOUT'
        except Exception:
            return 'ERROR'
    return 'ERROR'


def check_email(email: str, timeout: int, retries: int) -> tuple[str, str]:
    """
    Проверяет один email-адрес.
    Возвращает кортеж (email, статус).
    Статусы:
        'INVALID'        - некорректный email
        'VALID'          - домен валиден
        'NO_DOMAIN'      - домен отсутствует
        'NO_MX'          - MX-записи отсутствуют
        'TIMEOUT'        - таймаут
        'ERROR'          - другая ошибка
    """
    domain = extract_domain(email)
    if not domain:
        return email, 'INVALID'
    status = check_mx(domain, timeout, retries)
    return email, status


def main(filepath: str, max_workers: int, timeout: int, retries: int) -> None:
    """
    Основная функция: читает email-адреса из файла и проверяет их параллельно.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            emails = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Файл {filepath} не найден", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Ошибка при чтении файла: {e}", file=sys.stderr)
        sys.exit(1)

    if not emails:
        print("Файл не содержит email-адресов", file=sys.stderr)
        return

    # Для сохранения порядка исходного списка используем executor.map
    # Но тогда мы ждем завершения всех задач в порядке email.
    # Используем map для простоты и порядка вывода.
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Создаем список задач с передачей параметров timeout и retries
        from functools import partial
        task = partial(check_email, timeout=timeout, retries=retries)
        results = executor.map(task, emails)

        for email, status in results:
            if status == 'VALID':
                print(f"{email} - домен валиден")
            elif status == 'NO_DOMAIN':
                print(f"{email} - домен отсутствует")
            elif status == 'INVALID':
                print(f"{email} - некорректный email")
            else:
                # Все остальные статусы (NO_MX, TIMEOUT, ERROR) объединяем
                print(f"{email} - MX-записи отсутствуют или некорректны")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Проверка MX-записей доменов email-адресов.'
    )
    parser.add_argument(
        'file',
        nargs='?',  # делает аргумент опциональным
        default=DEFAULT_FILE,
        help=f'Путь к файлу со списком email-адресов (по умолчанию {DEFAULT_FILE})'
    )
    parser.add_argument(
        '-w', '--workers',
        type=int,
        default=DEFAULT_WORKERS,
        help=f'Количество потоков для параллельной проверки (по умолчанию {DEFAULT_WORKERS})'
    )
    parser.add_argument(
        '-t', '--timeout',
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f'Таймаут DNS-запроса в секундах (по умолчанию {DEFAULT_TIMEOUT})'
    )
    parser.add_argument(
        '-r', '--retries',
        type=int,
        default=DEFAULT_RETRIES,
        help=f'Количество повторных попыток при таймауте (по умолчанию {DEFAULT_RETRIES})'
    )
    args = parser.parse_args()

    main(args.file, max_workers=args.workers, timeout=args.timeout, retries=args.retries)