from flask import request, current_app as app
from flask_login import login_required, current_user
from app.models import (OvenAndLineCatalogBase, ProdCatalogBase, ProdOutputBase,
                        WorkScheduleBase, PackingBase, TrayCatalogBase)
from app.utils.users_required import econom_required
from app import db
from .base_exc import BaseReportGenerator, get_persons
from openpyxl.styles import Font, Alignment
from datetime import datetime


@app.route('/excel_generate/invoice_for_prod', methods=['POST'])
@login_required
@econom_required
def invoice_for_prod():

    start_date = request.form.get('start_date')
    formatted_start_date = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    end_date = request.form.get('end_date')
    formatted_end_date = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    str_date = f"с {formatted_start_date} по {formatted_end_date}"

    query_prod = db.session.query(
        OvenAndLineCatalogBase.oven.label('oven'), OvenAndLineCatalogBase.line.label('line'),
        ProdCatalogBase.code_prod.label('code_prod'), ProdCatalogBase.name_prod.label('name_prod'),
        db.func.isnull(PackingBase.row_count, 0).label('row_count'),
        db.func.isnull(PackingBase.pallet_rows, 0).label('pallet_rows'),
        db.func.isnull(TrayCatalogBase.tray_type, 0).label('tray_type'),
        db.func.sum(ProdOutputBase.fit_prod).label('fit_prod'),
        db.func.isnull(db.func.sum(PackingBase.packed_prod), 0).label('packed_prod'),
        db.func.isnull(db.func.sum(PackingBase.pallet_count), 0).label('pallet_count'),
        db.func.isnull(db.func.sum(PackingBase.tray_count), 0).label('tray_count')
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).outerjoin(
        PackingBase, ProdOutputBase.id == PackingBase.id_prod_out
    ).outerjoin(
        TrayCatalogBase, PackingBase.id_tray == TrayCatalogBase.id
    ).filter(
        WorkScheduleBase.date >= start_date, WorkScheduleBase.date <= end_date
    ).group_by(
        'oven', 'line', 'code_prod', 'name_prod',
        'row_count', 'pallet_rows', 'tray_type'
    ).order_by(
        'oven', 'line', 'code_prod'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query_prod = query_prod.filter(oven_filter.get(current_user.grp, True))

    query_tray = db.session.query(
        db.func.isnull(TrayCatalogBase.tray_type, 0).label('tray_type'),
        db.func.isnull(TrayCatalogBase.name_tray, 0).label('name_tray'),
        db.func.isnull(db.func.sum(PackingBase.tray_count), 0).label('tray_count')
    ).select_from(
        ProdOutputBase
    ).outerjoin(
        WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
    ).outerjoin(
        PackingBase, ProdOutputBase.id == PackingBase.id_prod_out
    ).join(
        TrayCatalogBase, PackingBase.id_tray == TrayCatalogBase.id
    ).filter(
        WorkScheduleBase.date >= start_date, WorkScheduleBase.date <= end_date
    ).group_by(
        'tray_type', 'name_tray'
    ).order_by(
        'tray_type'
    )

    oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}
    query_tray = query_tray.filter(oven_filter.get(current_user.grp, True))

    title = f"Свод по выработанной и упакованной продукции\n{str_date}"

    headers = ["В/п",
               "Лин",
               "Код\nпрод.",
               "Наименование прод.",
               "Кол-во прод.\nвыработ.",
               "Кол-во прод.\nупаков.",
               "Разница",
               "Кол-во\nпрод.\nв ряду",
               "Кол-во\nрядов\nв поддоне",
               "Кол-во поддонов",
               "Тип\nлотка",
               "Кол-во\nлотков"
               ]

    borders = {'top': 'thin', 'bottom': 'thin', 'left': 'dotted', 'right': 'dotted'}

    report = BaseReportGenerator(title=title, headers=headers, borders=borders)
    report.ws.row_dimensions[1].height = 30

    current_oven = None
    current_line = None
    current_prod = None
    sums = {
        "prod": 0,
        "pack": 0,
        "pallet": 0,
        "tray": 0
    }
    total_sums = sums.copy()

    for item in query_prod:

        if ((current_oven, current_line, current_prod)
                != (item.oven, item.line, item.code_prod) and current_prod is not None):

            add_total_row(report, sums, "ИТОГО")
            sums = {key: 0 for key in sums.keys()}

        current_oven = item.oven
        current_line = item.line
        current_prod = item.code_prod

        report.add_data_row(row_data=[
            item.oven,
            item.line,
            item.code_prod,
            item.name_prod,
            item.fit_prod,
            item.packed_prod,
            item.fit_prod - item.packed_prod,
            item.row_count,
            item.pallet_rows,
            item.pallet_count,
            item.tray_type,
            item.tray_count
        ], borders=borders, cell_name_prod=4)

        calculate_sums(sums, item)
        calculate_sums(total_sums, item)

    if current_oven is not None:
        add_total_row(report, sums, "ИТОГО")
        add_total_row(report, total_sums, "ВСЕГО")

    report.ws.column_dimensions['A'].width = 4
    report.ws.column_dimensions['B'].width = 4
    report.ws.column_dimensions['C'].width = 5
    report.ws.column_dimensions['D'].width = len(headers[3])
    report.ws.column_dimensions['K'].width = 5

    report.row_num += 2

    title_cell = report.ws.cell(row=report.row_num, column=1)
    title_cell.value = f"Расход лотков {str_date}"
    title_cell.font = Font(bold=True, size=9)
    report.row_num += 1

    headers = ["Тип\nлот",
               "Наименование лотка",
               "", "",
               "Кол-во\nлотков"
               ]

    borders = {'top': 'thin', 'bottom': 'thin', 'left': 'dotted', 'right': 'dotted'}

    report.headers = headers
    report.format_headers(borders=borders, row_num=report.row_num - 1)
    report.ws.merge_cells(start_row=report.row_num, start_column=2,
                          end_row=report.row_num, end_column=4)
    report.row_num += 1

    for item in query_tray:

        report.add_data_row(row_data=[
            item.tray_type,
            item.name_tray,
            "", "",
            item.tray_count
        ], borders=borders)

        report.ws.merge_cells(start_row=report.row_num - 1, start_column=2,
                              end_row=report.row_num - 1, end_column=4)

    report.ws.append(["ВСЕГО", "", "", "", total_sums["tray"]])
    report.ws.merge_cells(start_row=report.row_num, start_column=1,
                          end_row=report.row_num, end_column=4)
    cell = report.ws.cell(row=report.row_num, column=5)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    report.row_num += 2

    persons = get_persons()

    report.headers += ["", ""]
    report.add_data_sign_row({
        "Начальник ПСТ:": persons['director'],
        "Экономист цеха:": persons['econom'],
        "Кладовщик цеха:": persons['sklad']
    })
    report.set_margins()

    return report.save(f'Свод {str_date}.xlsx')


def calculate_sums(list_sums, item):
    list_sums["prod"] += item.fit_prod
    list_sums["pack"] += item.packed_prod
    list_sums["pallet"] += item.pallet_count
    list_sums["tray"] += item.tray_count


def add_total_row(report, list_sums, label):
    report.add_data_total_row(row_data=[
        label, "", "", "",
        list_sums["prod"],
        list_sums["pack"],
        list_sums["prod"] - list_sums["pack"],
        "", "",
        list_sums["pallet"],
        "",
        list_sums["tray"]
    ], end_col=5)
