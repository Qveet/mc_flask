from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator
from datetime import datetime


@app.route('/excel_generate/cert_defect_and_broken', methods=['POST'])
@login_required
@econom_required
def cert_defect_and_broken():

    start_date = request.form.get('start_date')
    formatted_start_date = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    end_date = request.form.get('end_date')
    formatted_end_date = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    str_date = f"с {formatted_start_date} по {formatted_end_date}"

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.name_prod.label('name_prod'),
        ProdCatalogBase.defect.label('defect'), ProdCatalogBase.broken.label('broken'),
        db.func.sum(ProdOutputBase.gross_prod).label('gross_prod'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod')
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).filter(
        WorkScheduleBase.date >= start_date, WorkScheduleBase.date <= end_date
    ).group_by(
        'oven', 'line', 'code_prod', 'name_prod', 'defect', 'broken'
    ).order_by(
        'oven', 'line', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"ПОСТАДИЙНЫЙ БОЙ И БРАК {str_date}"

    headers = ["В/п",
               "Наименование прод.",
               "Код\nпрод.",
               "Вал",
               "Годная",
               "Брак\nшт.",
               "% брака",
               "% брака\nпо плану",
               "Отклон."
               ]

    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders, portrait=True)

    current_oven = None
    current_line = None
    sums_line = {
        "gross_prod": 0,
        "fit_prod": 0,
        "defect_plan": 0
    }

    sums_oven = sums_line.copy()
    total_sums = sums_line.copy()
    borders = {'top': None, 'bottom': None, 'left': 'dotted', 'right': 'dotted'}
    borders_mr_cell = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query:

        if ((current_oven, current_line) != (item.oven, item.line)
                and current_oven is not None):

            if current_line != item.line:
                add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
                sums_line = {key: 0 for key in sums_line.keys()}

            if current_oven != item.oven:
                add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
                sums_oven = {key: 0 for key in sums_oven.keys()}

        if current_line != item.line:
            report.add_data_row(row_data=[f"ЛИНИЯ {item.line}"],
                                borders=borders_mr_cell, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

        current_oven = item.oven
        current_line = item.line

        report.add_data_row(row_data=[
            item.oven,
            item.name_prod,
            item.code_prod,
            item.gross_prod,
            item.fit_prod,
            item.gross_prod - item.fit_prod,
            round((item.gross_prod - item.fit_prod) / item.gross_prod * 100, 2),
            item.defect + item.broken,
            (item.defect + item.broken) - round((item.gross_prod - item.fit_prod) / item.gross_prod * 100, 2)
        ], borders=borders, cell_name_prod=2)

        calculate_sums(sums_line, item)
        calculate_sums(sums_oven, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
        add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
        add_total_row(report, total_sums, 'ВСЕГО')

    report.ws.column_dimensions['A'].width = len(headers[0]) + 1
    report.ws.column_dimensions['B'].width = len(headers[1])
    report.ws.column_dimensions['C'].width = 5

    report.set_margins()

    return report.save(f"Справка по бою и браку {str_date}.xlsx")


def calculate_sums(list_sums, item):
    list_sums["gross_prod"] += item.gross_prod
    list_sums["fit_prod"] += item.fit_prod
    list_sums["defect_plan"] += round(item.gross_prod * (item.defect + item.broken) / 100, 2)


def add_total_row(report, list_sums, label):
    report.add_data_total_row([
        label, "", "",
        list_sums["gross_prod"],
        list_sums["fit_prod"],
        list_sums["gross_prod"] - list_sums["fit_prod"],
        round((list_sums["gross_prod"] - list_sums["fit_prod"]) / list_sums["gross_prod"] * 100, 2),
        round(list_sums["defect_plan"] / list_sums["gross_prod"] * 100, 2),
        round(list_sums["defect_plan"] / list_sums["gross_prod"] * 100, 2) -
        round((list_sums["gross_prod"] - list_sums["fit_prod"]) / list_sums["gross_prod"] * 100, 2)
    ], end_col=3, bord_top=('ИТОГО ПО ЛИНИИ', 'dotted'))
