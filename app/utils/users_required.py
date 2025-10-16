from flask import redirect, url_for
from flask_login import current_user
from functools import wraps


def admin_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function


def econom_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if current_user.role not in ['admin', 'econom']:
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function


def master_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if current_user.role not in ['admin', 'master']:
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function


def sklad_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if current_user.role not in ['admin', 'sklad']:
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return decorated_function
