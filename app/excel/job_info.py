from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month


@app.route('/excel_generate/job_info', methods=['POST'])
@login_required
@econom_required
def job_info():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        WorkScheduleBase.team.label('team'),
        db.func.sum(ProdOutputBase.fit_prod_plan).label('fit_prod_plan'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod'),
        db.func.sum(ProdOutputBase.gross_prod).label('gross_prod')
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).filter(
        db.func.extract('year', WorkScheduleBase.date) == year,
        db.func.extract('month', WorkScheduleBase.date) == month
    ).group_by(
        'oven', 'line', 'team'
    ).order_by(
        'oven', 'line', 'team'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"ИНФОРМАЦИЯ О РАБОТЕ ЦЕХА за {month_name} {year}г"

    headers = ["В/п",
               "Лин",
               "Смена",
               "Кол-во\nплан",
               "Кол-во\nфакт",
               "% выполн.",
               "Вал",
               "Брак",
               "% брака"
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders, portrait=True)

    current_oven = None
    current_line = None
    sums_line = {
        "fit_prod_plan": 0,
        "fit_prod": 0,
        "gross_prod": 0
    }

    sums_oven = sums_line.copy()
    total_sums = sums_line.copy()
    borders = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query:

        if current_oven is not None:

            if current_line != item.line:

                add_total_row(report, sums_line, f'ИТОГО ПО ЛИНИИ {current_line}')
                sums_line = {key: 0 for key in sums_line.keys()}

            if current_oven != item.oven:

                add_total_row(report, sums_oven, f'ИТОГО ПО ПЕЧИ {current_oven}')
                sums_oven = {key: 0 for key in sums_oven.keys()}

        current_oven = item.oven
        current_line = item.line

        report.add_data_row(row_data=[
            item.oven,
            item.line,
            item.team,
            item.fit_prod_plan,
            item.fit_prod,
            round(item.fit_prod / item.fit_prod_plan * 100, 1) if item.fit_prod_plan else 0,
            item.gross_prod,
            item.gross_prod - item.fit_prod,
            (round((item.gross_prod - item.fit_prod) / item.gross_prod * 100, 1)
             if item.gross_prod else 0)
        ], borders=borders)

        calculate_sums(sums_line, item)
        calculate_sums(sums_oven, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums_line, f'ИТОГО ПО ЛИНИИ {current_line}')
        add_total_row(report, sums_oven, f'ИТОГО ПО ПЕЧИ {current_oven}')
        add_total_row(report, total_sums, 'ВСЕГО')

    report.ws.column_dimensions['A'].width = 3.3
    report.ws.column_dimensions['B'].width = 3.8
    report.ws.column_dimensions['C'].width = 5.7

    report.set_margins(left=1)

    return report.save(f"Информация о работе цеха за {month_name} {year}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["fit_prod_plan"] += item.fit_prod_plan
    list_sums["fit_prod"] += item.fit_prod
    list_sums["gross_prod"] += item.gross_prod


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "", "",
        list_sums["fit_prod_plan"],
        list_sums["fit_prod"],
        (round(list_sums["fit_prod"] / list_sums["fit_prod_plan"] * 100, 1)
         if list_sums["fit_prod_plan"] else 0),
        list_sums["gross_prod"],
        list_sums["gross_prod"] - list_sums["fit_prod"],
        (round((list_sums["gross_prod"] - list_sums["fit_prod"]) / list_sums["gross_prod"] * 100, 1)
         if list_sums["gross_prod"] else 0)
    ], end_col=3, bord_top=('ИТОГО ПО ЛИНИИ', 'dotted'))
