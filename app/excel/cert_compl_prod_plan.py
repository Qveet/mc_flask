from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month, get_persons


@app.route('/excel_generate/cert_compl_prod_plan', methods=['POST'])
@login_required
@econom_required
def cert_compl_prod_plan():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]

    subquery = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'),
        db.func.sum(ProdOutputBase.fit_prod * ProdCatalogBase.price).label('gross_prod'),
        db.func.sum(ProdOutputBase.fit_prod * ProdCatalogBase.price_with_delivery).label('commerc_prod'),
        (ProdCatalogBase.monthly_plan * ProdCatalogBase.price).label('gross_prod_plan'),
        (ProdCatalogBase.monthly_plan * ProdCatalogBase.price_with_delivery).label('commerc_prod_plan')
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
        'oven', ProdCatalogBase.monthly_plan, ProdCatalogBase.price, ProdCatalogBase.price_with_delivery
    ).subquery()

    query = db.session.query(
        subquery.c.oven,
        db.func.sum(subquery.c.gross_prod).label('gross_prod'),
        db.func.sum(subquery.c.commerc_prod).label('commerc_prod'),
        db.func.sum(subquery.c.gross_prod_plan).label('gross_prod_plan'),
        db.func.sum(subquery.c.commerc_prod_plan).label('commerc_prod_plan')
    ).group_by(
        subquery.c.oven
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"СПРАВКА О ВЫПОЛHЕHИИ ПРОИЗВОДСТВЕHHОГО ПЛАHА\nза {month_name} {year}г"

    headers = ["В/п",
               "План\nтыс.руб.",
               "Факт\nтыс.руб.",
               "%\nвыполн."
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders,
                                 portrait=True)
    report.ws.row_dimensions[1].height = 45

    borders = {'top': None, 'bottom': None, 'left': None, 'right': None}
    report.add_data_row(row_data=["ТОВАРНАЯ ПРОДУКЦИЯ"],
                        borders=borders, bold=True)
    report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                          end_row=report.row_num - 1, end_column=len(headers))

    sums_oven = {
        "prod_plan": 0,
        "prod": 0
    }

    for item in query:

        report.add_data_row(row_data=[
            item.oven,
            round(item.commerc_prod_plan / 1000, 3),
            round(item.commerc_prod / 1000, 3),
            (round(item.commerc_prod / item.commerc_prod_plan * 100, 1)
             if item.commerc_prod_plan else 0)
        ], borders=borders)

        sums_oven["prod_plan"] += item.commerc_prod_plan
        sums_oven["prod"] += item.commerc_prod

    add_total_row(report, sums_oven)

    report.add_data_row(row_data=["ВАЛОВАЯ ПРОДУКЦИЯ"],
                        borders=borders, bold=True)
    report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                          end_row=report.row_num - 1, end_column=len(headers))

    sums_oven = {key: 0 for key in sums_oven.keys()}

    for item in query:

        report.add_data_row(row_data=[
            item.oven,
            round(item.gross_prod_plan / 1000, 3),
            round(item.gross_prod / 1000, 3),
            (round(item.gross_prod / item.gross_prod_plan * 100, 1)
             if item.gross_prod_plan else 0)
        ], borders=borders)

        sums_oven["prod_plan"] += item.gross_prod_plan
        sums_oven["prod"] += item.gross_prod

    add_total_row(report, sums_oven)
    report.row_num += 1

    persons = get_persons()

    report.add_data_sign_row({
        "Начальник ПСТ:": persons['director'],
        "Экономист цеха:": persons['econom'],
    })

    report.ws.column_dimensions['B'].width = 10
    report.ws.column_dimensions['C'].width = 10

    report.set_margins()

    return report.save(f"Cправка о выполнении плана за {month_name} {year}г.xlsx")


def add_total_row(report, list_sums):
    report.add_data_total_row(row_data=[
        "ВСЕГО",
        list_sums["prod_plan"],
        list_sums["prod"],
        (round(list_sums["prod"] / list_sums["prod_plan"] * 100, 1)
         if list_sums["prod_plan"] else 0)
    ], end_col=1, bord_top=('ВСЕГО', 'double'))
