from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month
from openpyxl.styles import Border, Side, Font, Alignment
import calendar


@app.route('/excel_generate/report_prod_out_and_costs', methods=['POST'])
@login_required
@econom_required
def report_prod_out_and_costs():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]
    days = calendar.monthrange(year, month)[1]

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.oven_space.label('oven_space'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.name_prod.label('name_prod'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod'),
        db.func.sum(ProdOutputBase.gross_prod).label('gross_prod'),
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.fit_prod).label('fit_prod_kg'),
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.gross_prod).label('gross_prod_kg'),
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.drops_per_minute *
                    (ProdOutputBase.downtime_repairs +
                     ProdOutputBase.downtime_maintenance +
                     ProdOutputBase.downtime_transition)).label('waste')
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
        'oven', 'oven_space', 'code_prod', 'name_prod'
    ).order_by(
        'oven', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"СВОДНАЯ ВЕДОМОСТЬ ВЫПУСКА ПРОДУКЦИИ И ПРЯМЫХ ЗАТРАТ за {month_name} {year}г"

    headers = ["В/п",
               "Код прод.",
               "Наименование прод.",
               "Годная\nшт.",
               "Годная\nкг.",
               "Несоответ.\nпрод.\nшт.",
               "Несоответ.\nпрод.\nкг.",
               "Отходы\nкг.",
               "Валовая ст/м\nкг.",
               "Сред. вес\nкг.",
               "К.И.С.",
               "Сьем ст/м\nкг/кв.м."
               ]
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': 'dotted', 'right': 'dotted'}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)

    current_oven = None
    oven_space = 0
    sums = {
        "fit_prod": 0,
        "fit_prod_kg": 0,
        "defect": 0,
        "defect_kg": 0,
        "waste": 0,
        "total_gross_gg": 0
    }
    total_sums = sums.copy()
    borders = {'top': None, 'bottom': None, 'left': 'dotted', 'right': 'dotted'}

    for item in query:

        if current_oven != item.oven and current_oven is not None:

            add_total_row(report, sums, 'ИТОГО', days, oven_space, )
            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven
        unit_weight = round(item.gross_prod_kg / item.gross_prod, 4) if item.gross_prod else 0

        report.add_data_row(row_data=[
            item.oven,
            item.code_prod,
            item.name_prod,
            item.fit_prod,
            round(item.fit_prod_kg, 1),
            item.gross_prod - item.fit_prod,
            round((item.gross_prod_kg - item.fit_prod_kg), 1),
            round(item.waste, 1),
            round(item.gross_prod_kg + item.waste, 1),
            unit_weight
        ], borders=borders, cell_name_prod=3)

        calculate_sums(sums, item)
        calculate_sums(total_sums, item)

        oven_space = item.oven_space

    if current_oven is not None:
        add_total_row(report, sums, 'ИТОГО', days, oven_space)
        add_total_row(report, total_sums, label='ВСЕГО')

    report.row_num += 3

    values = ['Ф.И.О.', 'Подпись', 'Дата']

    for val in values:
        col_num = values.index(val) * 2 + 2
        cell = report.ws.cell(row=report.row_num, column=col_num)
        cell.value = val
        cell.font = Font(bold=True, size=9)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    report.ws.merge_cells(start_row=report.row_num, start_column=2,
                          end_row=report.row_num, end_column=3)

    for col_num in range(2, 7):
        cell = report.ws.cell(row=report.row_num, column=col_num)
        cell.border = Border(top=Side(border_style="thin"))

    report.ws.column_dimensions['A'].width = 4
    report.ws.column_dimensions['B'].width = 5
    report.ws.column_dimensions['C'].width = len(headers[2])
    report.ws.column_dimensions['F'].width = 11
    report.ws.column_dimensions['G'].width = 11

    report.set_margins()

    return report.save(f"Ведомость выпуска продукции и затрат за {month_name} {year}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["fit_prod"] += item.fit_prod
    list_sums["fit_prod_kg"] += item.fit_prod_kg
    list_sums["defect"] += item.gross_prod - item.fit_prod
    list_sums["defect_kg"] += item.gross_prod_kg - item.fit_prod_kg
    list_sums["waste"] += item.waste
    list_sums["total_gross_gg"] += item.gross_prod_kg + item.waste


def add_total_row(report, list_sums, label, days=0, oven_space=0):
    report.add_data_total_row(row_data=[
        label, "", "",
        list_sums["fit_prod"],
        round(list_sums["fit_prod_kg"], 1),
        list_sums["defect"],
        round(list_sums["defect_kg"], 1),
        round(list_sums["waste"], 1),
        round(list_sums["total_gross_gg"], 1), "",
        (round(list_sums["fit_prod_kg"] /
               (list_sums["fit_prod_kg"] + list_sums["defect_kg"] + list_sums["waste"]), 2)
         if label == "ИТОГО" else ""),
        round((list_sums["fit_prod_kg"] + list_sums["defect_kg"] + list_sums["waste"]) /
              days / oven_space, 1) if label == "ИТОГО" else ""
    ], end_col=3, bord_top=('ИТОГО', 'dotted'))
