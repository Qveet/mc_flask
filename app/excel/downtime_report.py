from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month


@app.route('/excel_generate/downtime_report', methods=['POST'])
@login_required
@econom_required
def downtime_report():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.name_prod.label('name_prod'),
        WorkScheduleBase.team.label('team'),
        db.func.sum(ProdOutputBase.downtime_repairs).label('downtime_repairs'),
        db.func.sum(ProdOutputBase.downtime_maintenance).label('downtime_maintenance'),
        db.func.sum(ProdOutputBase.downtime_transition).label('downtime_transition')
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
        'oven', 'line', 'team', 'code_prod', 'name_prod'
    ).order_by(
        'oven', 'line', 'code_prod', 'team'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"ПРОСТОИ ПО СМЕНАМ за {month_name} {year}г"

    headers = ["В/п",
               "Код\nпрод.",
               "Наименование прод.",
               "Линия",
               "Смена",
               "Всего\nв мин",
               "На ремонт\nв мин",
               "На профилак.\nв мин",
               "На переходы\nв мин"
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders, portrait=True)

    current_oven = None
    current_line = None
    current_prod = None
    sums_prod = {
        "downtime_repairs": 0,
        "downtime_maintenance": 0,
        "downtime_transition": 0
    }

    sums_line = sums_prod.copy()
    sums_oven = sums_prod.copy()
    total_sums = sums_prod.copy()
    borders = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query:

        if ((current_oven, current_line, current_prod) != (item.oven, item.line, item.code_prod)
                and current_prod is not None):

            if current_prod != item.code_prod:
                add_total_row(report, sums_prod, 'ИТОГО ПО ПРОДУКЦИИ')
                sums_prod = {key: 0 for key in sums_prod.keys()}

            if current_line != item.line:
                add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
                sums_line = {key: 0 for key in sums_line.keys()}

            if current_oven != item.oven:
                add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
                sums_oven = {key: 0 for key in sums_oven.keys()}

        current_oven = item.oven
        current_line = item.line
        current_prod = item.code_prod

        report.add_data_row(row_data=[
            item.oven,
            item.code_prod,
            item.name_prod,
            item.line,
            item.team,
            item.downtime_repairs + item.downtime_maintenance + item.downtime_transition,
            item.downtime_repairs,
            item.downtime_maintenance,
            item.downtime_transition
        ], borders=borders, cell_name_prod=3)

        calculate_sums(sums_prod, item)
        calculate_sums(sums_line, item)
        calculate_sums(sums_oven, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums_line, 'ИТОГО ПО ПРОДУКЦИИ')
        add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
        add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
        add_total_row(report, total_sums, 'ВСЕГО')

    report.ws.column_dimensions['C'].width = len(headers[2])
    report.ws.column_dimensions['D'].width = len(headers[3]) + 1
    report.ws.column_dimensions['E'].width = len(headers[4]) + 1

    report.set_margins()

    return report.save(f"Cвод по простоям за {month_name} {year}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["downtime_repairs"] += item.downtime_repairs
    list_sums["downtime_maintenance"] += item.downtime_maintenance
    list_sums["downtime_transition"] += item.downtime_transition


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "", "", "", "",
        list_sums["downtime_repairs"] + list_sums["downtime_maintenance"] + list_sums["downtime_transition"],
        list_sums["downtime_repairs"],
        list_sums["downtime_maintenance"],
        list_sums["downtime_transition"]
    ], end_col=5, bord_top=('ИТОГО ПО ПРОДУКЦИИ', 'dotted'))
