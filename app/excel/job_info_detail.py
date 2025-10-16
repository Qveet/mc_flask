from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase, WorkScheduleBase
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month


@app.route('/excel_generate/job_info_detail', methods=['POST'])
@login_required
@econom_required
def job_info_detail():

    month_year = request.form.get('month_year')
    year, month = map(int, month_year.split('-'))
    month_name = dict_month[month]

    query = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'),
        WorkScheduleBase.team.label('team'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod'),
        db.func.sum(ProdOutputBase.gross_prod).label('gross_prod'),
        db.func.sum(ProdOutputBase.downtime_repairs +
                    ProdOutputBase.downtime_maintenance +
                    ProdOutputBase.downtime_transition).label('downtime'),
        db.func.sum(ProdOutputBase.fit_prod_plan * ProdCatalogBase.price).label('fit_prod_plan_sum'),
        db.func.sum(ProdOutputBase.fit_prod * ProdCatalogBase.price).label('fit_prod_sum'),
        db.func.sum(ProdOutputBase.fit_prod_plan).label('fit_prod_plan')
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
        'oven', 'line', 'team', 'code_prod', 'monthly_plan'
    ).order_by(
        'oven', 'line', 'code_prod', 'team'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"ИНФОРМАЦИЯ О РАБОТЕ ЦЕХА за {month_name} {year}г"

    headers = ["Код\nпрод.",
               "Смена",
               "Годная",
               "% выполн.",
               "Брак",
               "% брака",
               "Простой\nв мин",
               "Сумма\nфакт (руб)",
               "Кол-во\nплан",
               "Сумма\nплан (руб)",
               "Отклон.\n(руб)"
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': None, 'right': None}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)

    current_oven = None
    current_line = None
    current_prod = None
    sums_prod = {
        "fit_prod": 0,
        "gross_prod": 0,
        "downtime": 0,
        "fit_prod_sum": 0,
        "fit_prod_plan": 0,
        "fit_prod_plan_sum": 0
    }

    sums_line = sums_prod.copy()
    sums_oven = sums_prod.copy()
    total_sums = sums_prod.copy()
    borders = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query:

        if current_oven is None:
            report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven} ЛИНИЯ {item.line}"],
                                borders=borders, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

        if ((current_oven, current_line, current_prod) != (item.oven, item.line, item.code_prod)
                and current_prod is not None):

            if current_prod != item.code_prod:
                add_total_row(report, sums_prod, 'ИТОГО ПО ПРОД-ИИ')
                sums_prod = {key: 0 for key in sums_prod.keys()}

            if current_line != item.line:
                add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
                sums_line = {key: 0 for key in sums_line.keys()}

                if current_oven == item.oven:
                    report.add_data_row(row_data=[f"ЛИНИЯ {item.line}"],
                                        borders=borders, bold=True)
                    report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                          end_row=report.row_num - 1, end_column=len(headers))

            if current_oven != item.oven:
                add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
                sums_oven = {key: 0 for key in sums_oven.keys()}

                report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven} ЛИНИЯ {item.line}"],
                                    borders=borders, bold=True)
                report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                      end_row=report.row_num - 1, end_column=len(headers))

        current_oven = item.oven
        current_line = item.line
        current_prod = item.code_prod

        report.add_data_row(row_data=[
            item.code_prod,
            item.team,
            item.fit_prod,
            (round(item.fit_prod / item.fit_prod_plan * 100, 1)
             if item.fit_prod_plan else 0),
            item.gross_prod - item.fit_prod,
            (round((item.gross_prod - item.fit_prod) / item.gross_prod * 100, 1)
             if item.gross_prod else 0),
            item.downtime,
            item.fit_prod_sum,
            item.fit_prod_plan,
            item.fit_prod_plan_sum,
            item.fit_prod_sum - item.fit_prod_plan_sum
        ], borders=borders)

        calculate_sums(sums_prod, item)
        calculate_sums(sums_line, item)
        calculate_sums(sums_oven, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums_prod, 'ИТОГО ПО ПРОД-ИИ')
        add_total_row(report, sums_line, 'ИТОГО ПО ЛИНИИ')
        add_total_row(report, sums_oven, 'ИТОГО ПО ПЕЧИ')
        add_total_row(report, total_sums, 'ВСЕГО')

    report.ws.column_dimensions['A'].width = 5
    report.ws.column_dimensions['H'].width = 11
    report.ws.column_dimensions['I'].width = 11
    report.ws.column_dimensions['J'].width = 11
    report.ws.column_dimensions['K'].width = 11

    report.set_margins(left=1.5)

    return report.save(f"Информация о работе цеха (п) за {month_name} {year}г.xlsx")


def calculate_sums(list_sums, item):
    list_sums["fit_prod"] += item.fit_prod
    list_sums["gross_prod"] += item.gross_prod
    list_sums["downtime"] += item.downtime
    list_sums["fit_prod_sum"] += item.fit_prod_sum
    list_sums["fit_prod_plan"] += item.fit_prod_plan
    list_sums["fit_prod_plan_sum"] += item.fit_prod_plan_sum


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "",
        list_sums["fit_prod"],
        (round(list_sums["fit_prod"] / list_sums["fit_prod_plan"] * 100, 1)
         if list_sums["fit_prod_plan"] else 0),
        list_sums["gross_prod"] - list_sums["fit_prod"],
        (round((list_sums["gross_prod"] - list_sums["fit_prod"]) / list_sums["gross_prod"] * 100, 1)
         if list_sums["gross_prod"] else 0),
        list_sums["downtime"],
        list_sums["fit_prod_sum"],
        list_sums["fit_prod_plan"],
        list_sums["fit_prod_plan_sum"],
        list_sums["fit_prod_sum"] - list_sums["fit_prod_plan_sum"]
    ], end_col=2, bord_top=('ИТОГО ПО ПРОД-ИИ', 'dotted'))
