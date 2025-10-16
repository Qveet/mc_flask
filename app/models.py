from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from . import db


class UserBase(db.Model, UserMixin):
    """
    Пользователи
    """
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True)
    password = db.Column(db.String(256))
    grp = db.Column(db.Integer)
    role = db.Column(db.String(50))
    name = db.Column(db.String(256))

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)


class ProdCatalogBase(db.Model):
    """
    Справочник выпускаемой продукции
    """
    __tablename__ = 'prod_catalog'

    id = db.Column(db.Integer, primary_key=True)
    id_oven_and_line = db.Column(db.Integer, db.ForeignKey('oven_and_line_catalog.id'))
    code_prod = db.Column(db.Integer)
    name_prod = db.Column(db.String(150))
    monthly_plan = db.Column(db.Integer)
    daily_plan = db.Column(db.Integer)
    defect = db.Column(db.Float)
    broken = db.Column(db.Float)
    unit_weight_monthly = db.Column(db.Float, nullable=True)
    unit_weight_norm = db.Column(db.Float, nullable=True)
    price = db.Column(db.Float)
    price_with_delivery = db.Column(db.Float)
    production_norm = db.Column(db.Integer)


class OvenAndLineCatalogBase(db.Model):
    """
    Справочник линий и печей
    """
    __tablename__ = 'oven_and_line_catalog'

    id = db.Column(db.Integer, primary_key=True)
    oven = db.Column(db.Integer)
    line = db.Column(db.Integer)
    oven_space = db.Column(db.Float, nullable=True)


class TrayCatalogBase(db.Model):
    """
    Справочник лотков
    """
    __tablename__ = 'tray_catalog'

    id = db.Column(db.Integer, primary_key=True)
    tray_type = db.Column(db.Integer)
    name_tray = db.Column(db.String(150))


class WorkScheduleBase(db.Model):
    """
    График смен
    """
    __tablename__ = 'work_schedule'

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date)
    time_of_day = db.Column(db.String(5))
    team = db.Column(db.Integer)


class ProdOutputBase(db.Model):
    """
    Данные о выработке
    """
    __tablename__ = 'prod_output'

    id = db.Column(db.Integer, primary_key=True)
    id_team = db.Column(db.Integer, db.ForeignKey('work_schedule.id'))
    id_prod = db.Column(db.Integer, db.ForeignKey('prod_catalog.id'))
    fit_prod = db.Column(db.Integer)
    gross_prod = db.Column(db.Integer)
    downtime_repairs = db.Column(db.Float, nullable=True)
    downtime_maintenance = db.Column(db.Float, nullable=True)
    downtime_transition = db.Column(db.Float, nullable=True)
    drops_per_minute = db.Column(db.Float)
    unit_weight = db.Column(db.Float, nullable=True)
    grid_progress = db.Column(db.Integer)
    fit_prod_plan = db.Column(db.Integer, nullable=True)


class PackingBase(db.Model):
    """
    Данные о упаковке
    """
    __tablename__ = 'packing'

    id = db.Column(db.Integer, primary_key=True)
    id_prod_out = db.Column(db.Integer, db.ForeignKey('prod_output.id'))
    packed_prod = db.Column(db.Integer)
    pallet_rows = db.Column(db.Integer)
    row_count = db.Column(db.Integer)
    pallet_count = db.Column(db.Integer)
    id_tray = db.Column(db.Integer, db.ForeignKey('tray_catalog.id'))
    tray_count = db.Column(db.Integer)


class ChargeBase(db.Model):
    """
    Данные по шихте
    """
    __tablename__ = 'charge'

    id = db.Column(db.Integer, primary_key=True)
    oven = db.Column(db.Integer)
    date = db.Column(db.Date)
    wet_charge = db.Column(db.Integer)
    dry_charge = db.Column(db.Integer)
    imported_scrap = db.Column(db.Integer, nullable=True)
    submitted_cph = db.Column(db.Integer, nullable=True)
    burn_rate = db.Column(db.Float, nullable=True)
