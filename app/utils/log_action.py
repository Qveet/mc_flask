from flask import current_app as app
from flask_login import current_user


def log_info(action, table, message):

    if action == 'add':
        app.logger.info(f"[{current_user.username}] - [{table}] - Новая запись ID: {message}")

    elif action == 'ed':
        app.logger.info(f"[{current_user.username}] - [{table}] - Редактирование:\n{message}")

    elif action == 'del':
        app.logger.info(f"[{current_user.username}] - [{table}] - Удаление: {message}")


def log_error(action, table, exc):

    if action == 'add':
        app.logger.error(f"[{current_user.username}] - [{table}] - Ошибка добавления записи:\n{exc}")

    elif action == 'ed':
        app.logger.error(f"[{current_user.username}] - [{table}] - Ошибка изменения записи:\n{exc}")

    elif action == 'del':
        app.logger.error(f"[{current_user.username}] - [{table}] - Ошибка удаления записи:\n{exc}")
