from flask import request, current_app as app
from flask_login import login_required, current_user
from sqlalchemy import and_
from app.models import (OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase,
                        WorkScheduleBase, ChargeBase)
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, dict_month, get_persons


@app.route('/excel_generate/charge_sheet', methods=['POST'])
@login_required
@econom_required
def charge_sheet():

    year, month = map(int, request.form.get('month_year').split('-'))
    month_name = dict_month[month]

    query = db.session.query(
        ChargeBase.oven, ChargeBase.wet_charge, ChargeBase.dry_charge,
        ChargeBase.imported_scrap, ChargeBase.submitted_cph, ChargeBase.burn_rate,
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.gross_prod).label('gross_prod_kg'),
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.fit_prod).label('fit_prod_kg'),
        db.func.sum(ProdCatalogBase.unit_weight_monthly * ProdOutputBase.drops_per_minute *
                    (ProdOutputBase.downtime_repairs +
                     ProdOutputBase.downtime_maintenance +
                     ProdOutputBase.downtime_transition)).label('waste')
    ).outerjoin(
        OvenAndLineCatalogBase, ChargeBase.oven == OvenAndLineCatalogBase.oven
    ).outerjoin(
        WorkScheduleBase, and_(db.func.extract('year', WorkScheduleBase.date) == year,
                               db.func.extract('month', WorkScheduleBase.date) == month)
    ).outerjoin(
        ProdCatalogBase, OvenAndLineCatalogBase.id == ProdCatalogBase.id_oven_and_line
    ).outerjoin(
        ProdOutputBase, and_(ProdOutputBase.id_team == WorkScheduleBase.id,
                             ProdOutputBase.id_prod == ProdCatalogBase.id)
    ).filter(
        db.func.extract('year', ChargeBase.date) == year,
        db.func.extract('month', ChargeBase.date) == month
    ).group_by(
        ChargeBase.oven, ChargeBase.wet_charge, ChargeBase.dry_charge,
        ChargeBase.burn_rate, ChargeBase.imported_scrap, ChargeBase.submitted_cph
    ).order_by(
        ChargeBase.burn_rate, ChargeBase.oven
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query = query.filter(oven_filter.get(current_user.grp, True))

    title = f"СВОДНАЯ ВЕДОМОСТЬ ВЫПУСКА ПРОДУКЦИИ И ПРЯМЫХ ЗАТРАТ за {month_name} {year}г"

    headers = ["В/п",
               "Шихта влажная\n(т)",
               "Шихта сухая\n(т)",
               "Коэфф.\nугара",
               "Ст/масса\nиз шихты\n(т)",
               "Бой\nпривоз-й\n (т)",
               "Ст/масса\nвместе с привоз-м\nст/боем (т)",
               "Возвр-й ст/бой\nна варку (т)",
               "Возвр-й ст/бой\nсдан в ЦПШ (т)",
               "Ст/масса\nобщая\n(т)",
               "% угара"
               ]
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': 'dotted', 'right': 'dotted'}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)

    sums = {
        "wet_charge": 0,
        "dry_charge": 0,
        "glass_from_charge": 0,
        "imported_scrap": 0,
        "glass_with_imp": 0,
        "return_boil": 0,
        "submitted_cph": 0,
        "total_glass": 0
    }
    borders = {'top': None, 'bottom': None, 'left': 'dotted', 'right': 'dotted'}

    for item in query:

        if item.burn_rate:
            report.add_data_row(row_data=[f"НАВАРКА НА В/П {item.oven}"], borders=borders, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

            return_boil = 0
            total_glass = item.dry_charge * item.burn_rate + item.imported_scrap
            glass_from_charge = item.dry_charge * item.burn_rate
            burn_rate = item.burn_rate
            glass_with_imp = item.dry_charge * item.burn_rate + item.imported_scrap

        else:
            return_boil = item.gross_prod_kg - item.fit_prod_kg + item.waste
            total_glass = item.gross_prod_kg + item.waste
            glass_from_charge = total_glass - item.imported_scrap - return_boil
            burn_rate = glass_from_charge / item.dry_charge
            glass_with_imp = glass_from_charge + item.imported_scrap

        report.add_data_row(row_data=[
            "" if item.burn_rate else item.oven,
            round(item.wet_charge / 1000, 3),
            round(item.dry_charge / 1000, 3),
            round(burn_rate, 7),
            round(glass_from_charge / 1000, 3),
            round(item.imported_scrap / 1000, 3),
            round(glass_with_imp / 1000, 3),
            round(return_boil / 1000, 3),
            round(item.submitted_cph / 1000, 3),
            round(total_glass / 1000, 3),
            round((1 - burn_rate) * 100, 2)
        ], borders=borders)

        sums["wet_charge"] += item.wet_charge
        sums["dry_charge"] += item.dry_charge
        sums["glass_from_charge"] += glass_from_charge
        sums["imported_scrap"] += item.imported_scrap
        sums["glass_with_imp"] += glass_with_imp
        sums["return_boil"] += return_boil
        sums["submitted_cph"] += item.submitted_cph
        sums["total_glass"] += total_glass

    sums = {key: round(value / 1000, 3) for key, value in sums.items()}
    report.add_data_total_row(row_data=[
        "ВСЕГО",
        sums["wet_charge"],
        sums["dry_charge"], "",
        sums["glass_from_charge"],
        sums["imported_scrap"],
        sums["glass_with_imp"],
        sums["return_boil"],
        sums["submitted_cph"],
        sums["total_glass"], ""
    ], end_col=1, bord_top=('ВСЕГО', 'dotted'))

    report.ws.column_dimensions['G'].width = 9
    report.row_num += 2

    persons = get_persons()

    report.add_data_sign_row({
        "Технолог:": persons['technolog'],
        "Начальник ПСТ:": persons['director']
    })
    report.set_margins()

    return report.save(f"Ведомость выпуска продукции и затрат (Шихта) за {month_name} {year}г.xlsx")
