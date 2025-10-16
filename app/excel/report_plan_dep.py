from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator
from datetime import datetime


@app.route('/excel_generate/report_plan_dep', methods=['POST'])
@login_required
@econom_required
def report_plan_dep():

    date = request.form.get('date')
    formatted_date = datetime.strptime(date, "%Y-%m-%d").strftime("%d.%m.%Y")

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.defect.label('defect'),
        ProdOutputBase.unit_weight.label('unit_weight'),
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
        'oven', 'line', 'code_prod', 'defect',
        'unit_weight'
    ).order_by(
        'oven', 'line', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"Сводка в плановый отдел за {formatted_date}"

    headers = ["В/п",
               "Лин",
               "Код прод.",
               "Годная",
               "Вал",
               "Брак\nфакт.",
               "% брака\nфакт.",
               "Брак\nплан.",
               "Простой\nв мин.",
               "ВалСьем\nст.м(кг)"
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)

    current_oven = None
    sums = {
        "fit_prod": 0,
        "gross_prod": 0,
        "defect": 0,
        "defect_percent": 0,
        "defect_pl": 0,
        "downtime": 0,
        "gg_gross": 0
    }
    total_sums = sums.copy()
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': None, 'right': None}

    for item in query:

        if current_oven != item.oven and current_oven is not None:

            add_total_row(report, sums, "ИТОГО")
            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven

        report.add_data_row(row_data=[
            item.oven,
            item.line,
            item.code_prod,
            item.fit_prod,
            item.gross_prod,
            item.gross_prod - item.fit_prod,
            (round(((item.gross_prod - item.fit_prod) / item.gross_prod * 100), 1)
             if item.gross_prod else 0),
            item.gross_prod * item.defect // 100,
            item.downtime,
            round(item.gross_prod * item.unit_weight, 2)
        ], borders=borders)

        calculate_sums(sums, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums, "ИТОГО")
        add_total_row(report, total_sums, "ВСЕГО")

    for col_num, header in enumerate(headers, 3):
        column_letter = chr(64 + col_num)
        report.ws.column_dimensions[column_letter].width = 120 / len(headers)

    report.ws.column_dimensions['A'].width = 4
    report.ws.column_dimensions['B'].width = 4
    report.ws.column_dimensions['C'].width = 5

    report.set_margins()

    return report.save(f"Сводка за {formatted_date}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["fit_prod"] += item.fit_prod
    list_sums["gross_prod"] += item.gross_prod
    list_sums["defect"] += item.gross_prod - item.fit_prod
    list_sums["defect_percent"] = list_sums["defect"] / list_sums["gross_prod"] * 100 \
        if list_sums["gross_prod"] else 0
    list_sums["defect_pl"] += item.gross_prod * item.defect / 100
    list_sums["downtime"] += item.downtime
    list_sums["gg_gross"] += item.gross_prod * item.unit_weight


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "", "",
        list_sums["fit_prod"],
        list_sums["gross_prod"],
        list_sums["defect"],
        round(list_sums["defect_percent"], 1),
        list_sums["defect_pl"],
        list_sums["downtime"],
        round(list_sums["gg_gross"], 2)
    ], end_col=3)
