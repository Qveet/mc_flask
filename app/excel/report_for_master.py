from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import (OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase,
                        WorkScheduleBase, PackingBase, TrayCatalogBase)
from app.utils.users_required import master_required
from app import db
from .base_exc import BaseReportGenerator
from openpyxl.styles import Font, Alignment
from datetime import datetime


@app.route('/excel_generate/report_for_master', methods=['POST'])
@login_required
@master_required
def report_for_master():

    id_team = request.form.get('id_team')
    date = request.form.get('date')
    formatted_date = datetime.strptime(date, "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y")
    team = request.form.get('team')
    time_of_day = request.form.get('time_of_day')

    query_prod = db.session.query(
        WorkScheduleBase.date, WorkScheduleBase.time_of_day, WorkScheduleBase.team,
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdOutputBase.fit_prod, ProdOutputBase.gross_prod,
        (ProdOutputBase.downtime_repairs + ProdOutputBase.downtime_maintenance +
            ProdOutputBase.downtime_transition).label('downtime'),
        ProdOutputBase.drops_per_minute, ProdOutputBase.unit_weight, ProdOutputBase.grid_progress,
        ProdCatalogBase.code_prod.label('code_prod')
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).filter(
        WorkScheduleBase.id == id_team
    ).order_by(
        'oven', 'line', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query_prod = query_prod.filter(oven_filter.get(current_user.grp, True))

    query_pack = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), ProdCatalogBase.code_prod.label('code_prod'),
        PackingBase.packed_prod, PackingBase.pallet_rows, PackingBase.row_count,
        PackingBase.pallet_count, PackingBase.tray_count,
        TrayCatalogBase.tray_type, TrayCatalogBase.name_tray
    ).select_from(
        ProdOutputBase
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).join(
        PackingBase, ProdOutputBase.id == PackingBase.id_prod_out
    ).outerjoin(
        TrayCatalogBase, PackingBase.id_tray == TrayCatalogBase.id
    ).filter(
        WorkScheduleBase.id == id_team
    ).order_by(
        'oven', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query_pack = query_pack.filter(oven_filter.get(current_user.grp, True))

    title = (f"Смена: {team}   Дата: {formatted_date}   "
             f"Время: {'08:00 - 20:00' if time_of_day == 'day' else '20:00 - 08:00'}\n"
             f"ВЫРАБОТКА")

    headers = ["Линия",
               "Код\nпрод.",
               "Годная",
               "Вал",
               "Простои",
               "Капли",
               "Вес",
               "Ход\nсетки"
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': 'dotted', 'right': 'dotted'}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders,
                                 portrait=True)
    report.ws.row_dimensions[1].height = 30

    current_oven = None
    sums = {
        "fit_prod": 0,
        "gross_prod": 0
    }
    total_sums = sums.copy()
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': 'dotted', 'right': 'dotted'}
    borders_mr_cell = {'top': None, 'bottom': None, 'left': None, 'right': None}

    for item in query_prod:

        if current_oven is None:
            report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven}"], borders=borders_mr_cell, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

        if current_oven != item.oven and current_oven is not None:

            add_total_row_prod(report, sums, 'ИТОГО')

            report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven}"], borders=borders_mr_cell, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven

        report.add_data_row(row_data=[
            item.line,
            item.code_prod,
            item.fit_prod,
            item.gross_prod,
            item.downtime,
            item.drops_per_minute,
            item.unit_weight,
            item.grid_progress
        ], borders=borders)

        calculate_sums_prod(sums, item)
        calculate_sums_prod(total_sums, item)

    if current_oven is not None:
        add_total_row_prod(report, sums, 'ИТОГО')
        add_total_row_prod(report, total_sums, 'ВСЕГО')

    report.row_num += 2

    report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                          end_row=report.row_num - 1, end_column=len(headers) + 2)

    cell = report.ws.cell(row=report.row_num, column=1)
    cell.value = "УПАКОВКА"
    cell.font = Font(bold=True, size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    report.ws.merge_cells(start_row=report.row_num, start_column=1,
                          end_row=report.row_num, end_column=len(headers) + 2)
    report.row_num += 1

    headers = ["Код\nпрод.",
               "Упак-но",
               "Кол-во\nрядов",
               "Кол-во\nв ряду",
               "Кол-во подд.",
               "Тип\nлотка",
               "Кол-во\nлотков",
               "Наименование лотков", "", ""
               ]
    borders = {'top': 'thin', 'bottom': 'thin', 'left': 'dotted', 'right': 'dotted'}

    report.headers = headers
    report.format_headers(borders=borders, size=8, row_num=report.row_num - 1)

    report.ws.merge_cells(start_row=report.row_num, start_column=8,
                          end_row=report.row_num, end_column=len(headers))

    sums = {
        "packed_prod": 0,
        "pallet_count": 0,
        "tray_count": 0
    }
    total_sums = sums.copy()
    report.row_num += 1
    current_oven = None
    borders = {'top': 'dotted', 'bottom': 'dotted', 'left': 'dotted', 'right': 'dotted'}

    for item in query_pack:

        if current_oven is None:
            report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven}"],
                                borders=borders_mr_cell, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

        if current_oven != item.oven and current_oven is not None:

            add_total_row_pack(report, sums, 'ИТОГО')

            report.add_data_row(row_data=[f"ВАННАЯ ПЕЧЬ {item.oven}"],
                                borders=borders_mr_cell, bold=True)
            report.ws.merge_cells(start_row=report.row_num - 1, start_column=1,
                                  end_row=report.row_num - 1, end_column=len(headers))

            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven

        report.add_data_row(row_data=[
            item.code_prod,
            item.packed_prod,
            item.pallet_rows,
            item.row_count,
            item.pallet_count,
            item.tray_type,
            item.tray_count,
            item.name_tray, "", ""
        ], borders=borders)

        report.ws.merge_cells(start_row=report.row_num - 1, start_column=8,
                              end_row=report.row_num - 1, end_column=len(headers))

        calculate_sums_pack(sums, item)
        calculate_sums_pack(total_sums, item)

    if current_oven is not None:
        add_total_row_pack(report, sums, 'ИТОГО')
        add_total_row_pack(report, total_sums, 'ВСЕГО')

    report.row_num += 1

    report.ws.column_dimensions['A'].width = 5
    report.ws.column_dimensions['E'].width = 7
    report.ws.column_dimensions['F'].width = 6
    report.ws.column_dimensions['G'].width = 7

    persons = {
        "Учетчик:":  current_user.name
    }

    report.add_data_sign_row(persons)
    report.set_margins(left=0.2)

    return report.save(f"Ведомость по выработке за {formatted_date}.xlsx")


def calculate_sums_prod(list_sums, item):
    list_sums["fit_prod"] += item.fit_prod
    list_sums["gross_prod"] += item.gross_prod


def calculate_sums_pack(list_sums, item):
    list_sums["packed_prod"] += item.packed_prod
    list_sums["pallet_count"] += item.pallet_count
    list_sums["tray_count"] += item.tray_count


def add_total_row_prod(report, sums, label):
    report.add_data_total_row([
        label, "",
        sums["fit_prod"],
        sums["gross_prod"]
    ], end_col=2)


def add_total_row_pack(report, sums, label):
    report.add_data_total_row([
        label,
        sums["packed_prod"], "", "",
        sums["pallet_count"], "",
        sums["tray_count"], "", ""
    ], end_col=2)
