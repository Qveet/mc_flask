from flask import Flask
from dotenv import load_dotenv
import os
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
import logging
from logging.handlers import RotatingFileHandler
from flask_cors import CORS
from urllib.parse import quote_plus
from datetime import timedelta


load_dotenv()
db = SQLAlchemy()
login_manager = LoginManager()

server = os.getenv('DB_SERVER')
database = os.getenv('DB_DATABASE')
uid = os.getenv('DB_UID')
pwd = os.getenv('DB_PWD')

if not all([server, database, uid, pwd]):
    raise ValueError("Отсутствуют обязательные переменные окружения для подключения к базе данных")


def create_app():
    app = Flask(__name__)
    CORS(app)

    params = quote_plus("DRIVER={ODBC Driver 18 for SQL Server};"
                        f"SERVER={server};"
                        f"DATABASE={database};"
                        f"UID={uid};"
                        f"PWD={pwd};"
                        "TrustServerCertificate=yes")

    app.config['SQLALCHEMY_DATABASE_URI'] = f"mssql+pyodbc:///?odbc_connect={params}"
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=5)
    app.config['SESSION_COOKIE_NAME'] = 'mc_cookie'

    db.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = 'login'
    login_manager.login_message = 'Пожалуйста, войдите, чтобы получить доступ к сайту.'
    login_manager.login_message_category = 'info'

    if not os.path.exists('logs'):
        os.mkdir('logs')

    file_handler = RotatingFileHandler('logs/app.log', maxBytes=1048576, backupCount=3)
    formatter = logging.Formatter("%(asctime)s - [%(levelname)s] - %(message)s")
    formatter.datefmt = "%d.%m.%Y %H:%M:%S"
    file_handler.setFormatter(formatter)
    app.logger.setLevel(logging.DEBUG)
    app.logger.addHandler(file_handler)

    app.logger.info('Запуск приложения')

    for handler in app.logger.handlers[:]:
        if handler != file_handler:
            app.logger.removeHandler(handler)

    @login_manager.user_loader
    def load_user(user_id):
        from .models import UserBase
        return UserBase.query.get(int(user_id))

    with (app.app_context()):
        from . import sys_views, econom_views, master_views, import_file, models
        from .excel import (report_plan_dep, invoice_for_prod, cert_analyse_work, job_info,
                            job_info_detail, downtime_report, cert_compl_prod_plan, cert_defect_and_broken,
                            report_prod_out_and_costs, report_for_master, prod_storage_day, charge_sheet,
                            defect_prod_team, defect_prod_line)
        db.create_all()

    return app
