from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month


@app.route('/excel_generate/cert_analyse_work', methods=['POST'])
@login_required
@econom_required
def cert_analyse_work():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]

    analyse_format = request.form.get('analyse_format') == "True"

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.name_prod.label('name_prod')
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
        'oven', 'code_prod', 'name_prod',
        ProdCatalogBase.monthly_plan, ProdCatalogBase.price
    ).order_by(
        'oven', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    if analyse_format:
        query = query.add_columns(
            (ProdCatalogBase.monthly_plan * ProdCatalogBase.price).label('monthly_plan'),
            db.func.sum(ProdOutputBase.fit_prod * ProdCatalogBase.price).label('fit_prod')
        )
    else:
        query = query.add_columns(
            ProdCatalogBase.monthly_plan,
            db.func.sum(ProdOutputBase.fit_prod).label('fit_prod')
        )

    title = f"СПРАВКА\nанализа работы по ассортименту за {month_name} {year}г\nв количественном выражении"

    if analyse_format:
        title = f"СПРАВКА\nанализа работы по ассортименту за {month_name} {year}г\nв суммовом выражении"

    headers = ["В/п",
               "Код\nпрод.",
               "Наименование прод.",
               "План\n(руб.)" if analyse_format else "План",
               "Факт\n(руб.)" if analyse_format else "Факт",
               "% выполн.",
               "Отклон."
               ]

    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders, portrait=True)
    report.ws.row_dimensions[1].height = 45

    current_oven = None
    sums = {
        "monthly_plan": 0,
        "fit_prod": 0
    }
    total_sums = sums.copy()
    borders = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query:

        if current_oven != item.oven and current_oven is not None:

            add_total_row(report, sums, "ИТОГО")
            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven

        report.add_data_row(row_data=[
            item.oven,
            item.code_prod,
            item.name_prod,
            item.monthly_plan,
            item.fit_prod,
            (100 if item.fit_prod >= item.monthly_plan
             else round(item.fit_prod / item.monthly_plan * 100, 1)),
            item.fit_prod - item.monthly_plan
        ], borders=borders, cell_name_prod=3)

        calculate_sums(sums, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums, "ИТОГО")
        add_total_row(report, sums, "ВСЕГО")

    report.ws.column_dimensions['A'].width = 5
    report.ws.column_dimensions['B'].width = 9
    report.ws.column_dimensions['C'].width = len(headers[2])
    report.ws.column_dimensions['D'].width = 11
    report.ws.column_dimensions['E'].width = 11
    report.ws.column_dimensions['G'].width = 9

    report.set_margins(left=1)

    return report.save(f"Справка анализа в {'суммовом' if analyse_format else 'количественном'} "
                       f"выражении за {month_name} {year}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["monthly_plan"] += item.monthly_plan
    list_sums["fit_prod"] += item.fit_prod


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "", "",
        list_sums["monthly_plan"],
        list_sums["fit_prod"],
        (100 if (list_sums["fit_prod"] >= list_sums["monthly_plan"])
         else round(list_sums["fit_prod"] / list_sums["monthly_plan"] * 100, 1)),
        list_sums["fit_prod"] - list_sums["monthly_plan"]
    ], end_col=3, bord_top=('ИТОГО', 'dotted'))
