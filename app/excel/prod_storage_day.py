from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import (OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase,
                        WorkScheduleBase)
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator
from datetime import datetime


@app.route('/excel_generate/prod_storage_day', methods=['POST'])
@login_required
@econom_required
def prod_storage_day():

    date = request.form.get('date')
    formatted_date = datetime.strptime(date, "%Y-%m-%d").strftime("%d.%m.%Y")

    query = db.session.query(
        WorkScheduleBase.team,
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.daily_plan.label('daily_plan'),
        ProdCatalogBase.production_norm.label('production_norm'), ProdCatalogBase.price.label('price'),
        ProdOutputBase.unit_weight.label('unit_weight'), ProdOutputBase.drops_per_minute.label('drops_per_minute'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod'),
        db.func.sum(ProdOutputBase.gross_prod).label('gross_prod'),
        db.func.sum(ProdOutputBase.downtime_repairs +
                    ProdOutputBase.downtime_maintenance +
                    ProdOutputBase.downtime_transition).label('downtime')
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).filter(
        WorkScheduleBase.date == date
    ).group_by(
        'team', 'oven', 'line', 'code_prod', 'defect', 'unit_weight',
        'drops_per_minute', 'daily_plan', 'production_norm', 'price'
    ).order_by(
        'oven', 'line', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"Накопитель по выработке продукции за {formatted_date}"

    headers = ["Смена",
               "В/п",
               "Лин",
               "Код прод.",
               "Годная",
               "Вал",
               "% брака",
               "Простой\nв мин.",
               "Вес ед.",
               "Капли",
               "План за\nсмену",
               "Норма выр.\nза смену",
               "Цена",
               "Код\nпленки"
               ]
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)

    for item in query:

        report.add_data_row(row_data=[
            item.team,
            item.oven,
            item.line,
            item.code_prod,
            item.fit_prod,
            item.gross_prod,
            round((item.gross_prod - item.fit_prod) / item.gross_prod * 100, 1) if item.gross_prod else 0,
            item.downtime,
            item.unit_weight,
            item.drops_per_minute,
            item.daily_plan,
            item.production_norm,
            item.price,
            8326
        ], borders=borders)

    report.ws.column_dimensions['A'].width = 5.7
    report.ws.column_dimensions['B'].width = 4
    report.ws.column_dimensions['C'].width = 4
    report.ws.column_dimensions['D'].width = 5
    report.ws.column_dimensions['L'].width = 10

    report.set_margins()

    return report.save(f"Накопитель по выработке за {formatted_date}г.xlsx")
