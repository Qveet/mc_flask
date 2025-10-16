from flask import (render_template, request, redirect, url_for, jsonify, flash,
                   current_app as app)
from flask_login import login_user, logout_user, login_required, current_user
from .models import UserBase
from .utils.users_required import admin_required
from . import db


@app.route('/')
@login_required
def main_menu():
    return render_template('main_menu.html', title_suffix='Главная')


@app.route('/register', methods=['GET', 'POST'])
@login_required
@admin_required
def register():

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role').split()
        name = request.form.get('name')

        check_user = UserBase.query.filter(
            UserBase.username == username
        ).scalar()

        print(check_user.id)

        if check_user:
            flash('Пользователь уже существует', 'danger')
            return redirect(url_for('register'))

        new_user = UserBase(
            username=username,
            role=role[0],
            name=name,
            grp=role[1]
        )

        new_user.set_password(password)

        try:
            db.session.add(new_user)
            db.session.commit()
            flash('Регистрация прошла успешно', 'success')
            app.logger.info(f"[{current_user.username}] - Создан новый пользователь: {username}")

            return redirect(url_for('register'))

        except Exception as exc:
            db.session.rollback()
            flash('Имя пользователя уже существует.', 'danger')
            app.logger.error(f"[{current_user.username}] - Ошибка при создании пользователя:\n{exc}")

    users = UserBase.query.order_by('role', 'username')

    return render_template('register.html', users=users, title_suffix='Пользователи')


@app.route('/edit_user', methods=['PATCH'])
@login_required
@admin_required
def edit_user():

    user = UserBase.query.get(request.json.get('id'))

    if not user:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    rec_before = (user.username, user.name)
    pass_before = user.password

    try:
        if request.json.get('name'):
            user.name = request.json.get('name')

        if request.json.get('password'):
            user.set_password(request.json.get('password'))

        db.session.commit()
        rec_after = (user.username, user.name)
        pass_after = user.password
        app.logger.info(f"[{current_user.username}] - [users] - Редактирование:\n{rec_before} -> {rec_after} "
                        f"{'(Изменен пароль)' if pass_before != pass_after else ''}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        app.logger.error(f"[{current_user.username}] - Ошибка изменения пользователя:\n{exc}")
        return jsonify({'success': False, 'message': 'Ошибка изменения записи'})


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form.get('username')
        password = request.form.get('password')
        next_page = request.args.get('next')

        user = UserBase.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            app.logger.info(f"[{current_user.username}] - Удачный вход IP [{request.remote_addr}]")
            if next_page:
                return redirect(next_page)
            return redirect(url_for('main_menu'))
        else:
            flash('Неверный логин или пароль', 'danger')
    return render_template('login.html', title_suffix='Вход')


@app.route('/change_password', methods=['POST'])
@login_required
def change_password():

    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')

    if not current_user.check_password(current_password):
        flash('Введен неверный пароль', 'danger')
        return redirect(url_for('login'))

    try:
        current_user.set_password(new_password)
        db.session.commit()
        app.logger.info(f"[{current_user.username}] - Изменен пароль")
        flash('Пароль успешно изменен', 'success')

    except Exception as exc:
        db.session.rollback()
        app.logger.error(f"[{current_user.username}] - Ошибка изменения пароля:\n{exc}")
        flash('Ошибка изменения пароля', 'danger')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.errorhandler(404)
def handler_exc404(exc):
    app.logger.error(f"[{current_user.username}] - Ошибка:\n{exc}")
    flash('Что-то пошло не так..', 'danger')
    return redirect(url_for('main_menu'))
