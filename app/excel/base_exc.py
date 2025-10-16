from flask import send_file
from flask_login import current_user
from app.models import UserBase
from app import db
from openpyxl import Workbook
from openpyxl.worksheet.page import PageMargins
from openpyxl.styles import Border, Side, Font, Alignment
from io import BytesIO
from ..utils.tools import dict_month


dict_month = dict_month


def get_persons():

    user_filter = {1: UserBase.username == 'prosklad1', 2: UserBase.username == 'cptsklad1'}
    persons = {
        'director': 'Северюхин О.С.' if current_user.grp == 1 else 'Кадыров А.Х.',
        'econom': current_user.name,
        'technolog': '',
        'sklad': db.session.query(UserBase.name).filter(user_filter.get(current_user.grp, False)).scalar()
    }
    return persons


class BaseReportGenerator:
    def __init__(self, title, headers, borders, portrait=False, size=10, headers_size=9):
        self.wb = Workbook()
        self.ws = self.wb.active
        self.create_excel_file(title=title, size=size, portrait=portrait)
        self.headers = headers
        self.row_num = 3
        self.format_headers(borders, headers_size)

    def create_excel_file(self, title, size, portrait=None):
        if portrait:
            self.ws.page_setup.orientation = self.ws.ORIENTATION_PORTRAIT

        else:
            self.ws.page_setup.orientation = self.ws.ORIENTATION_LANDSCAPE

        self.ws.page_setup.paperSize = self.ws.PAPERSIZE_A4

        title_cell = self.ws.cell(row=1, column=1)
        title_cell.value = title
        title_cell.font = Font(bold=True, size=size)
        title_cell.alignment = Alignment(horizontal="center", wrap_text=True)

    def format_headers(self, borders, size=8, row_num=1):
        self.ws.append(self.headers)
        self.ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=len(self.headers))
        for col_num, header in enumerate(self.headers, 1):
            cell = self.ws.cell(row=row_num + 1, column=col_num)
            cell.border = Border(
                top=Side(border_style=borders['top']),
                bottom=Side(border_style=borders['bottom']),
                left=Side(border_style=borders['left']),
                right=Side(border_style=borders['right'])
            )
            cell.font = Font(bold=True, size=size)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    def add_data_row(self, row_data, borders, size=8, bold=False, cell_name_prod=None):
        self.ws.append(row_data)
        for col_num in range(1, len(self.headers) + 1):
            cell = self.ws.cell(row=self.row_num, column=col_num)
            cell.font = Font(size=size, bold=bold)
            cell.border = Border(
                top=Side(border_style=borders['top']),
                bottom=Side(border_style=borders['bottom']),
                left=Side(border_style=borders['left']),
                right=Side(border_style=borders['right'])
            )
            if col_num == cell_name_prod:
                continue
            cell.alignment = Alignment(horizontal="center", vertical="center")
        self.row_num += 1

    def add_data_total_row(self, row_data, end_col, size=8, bord_top=[]):
        self.ws.append(row_data)
        self.ws.merge_cells(start_row=self.row_num, start_column=1, end_row=self.row_num, end_column=end_col)
        for col_num in range(1, len(self.headers) + 1):
            cell = self.ws.cell(row=self.row_num, column=col_num)
            cell.font = Font(size=size)
            if col_num > end_col:
                cell.alignment = Alignment(horizontal="center", vertical="center")

        if bord_top and row_data[0].startswith(bord_top[0]):
            for col_num in range(1, len(self.headers) + 1):
                cell = self.ws.cell(row=self.row_num, column=col_num)
                cell.border = Border(top=Side(border_style=bord_top[1]))

        if row_data[0].startswith('ИТОГО ПО ПЕЧИ'):
            for col_num in range(1, len(self.headers) + 1):
                cell = self.ws.cell(row=self.row_num, column=col_num)
                cell.border = Border(bottom=Side(border_style='double'))
        self.row_num += 1

    def add_data_sign_row(self, persons):
        const = len(self.headers) - 4
        if len(self.headers) < 5:
            const = len(self.headers) - 3

        for person, name in persons.items():
            self.row_num += 1
            self.ws.merge_cells(start_row=self.row_num, start_column=const,
                                end_row=self.row_num, end_column=len(self.headers) - 2)
            cell = self.ws.cell(row=self.row_num, column=const)
            cell.value = person
            cell.font = Font(bold=True, size=9)
            cell.alignment = Alignment(horizontal="left", vertical="center")

            self.ws.merge_cells(start_row=self.row_num, start_column=len(self.headers) - 1,
                                end_row=self.row_num, end_column=len(self.headers))
            cell = self.ws.cell(row=self.row_num, column=len(self.headers) - 1)
            cell.value = name
            cell.font = Font(bold=True, size=9)
            cell.alignment = Alignment(horizontal="right", vertical="center")

            for col_num in range(const + 2, len(self.headers) + 1):
                cell = self.ws.cell(row=self.row_num, column=col_num)
                cell.border = Border(bottom=Side(border_style="thin"))

    def set_margins(self, top=0.2, bottom=0.2, left=0.7, right=0.7):
        self.ws.page_margins = PageMargins(
            top=top,
            bottom=bottom,
            left=left,
            right=right
        )

    def save(self, filename):
        output = BytesIO()
        self.wb.save(output)
        output.seek(0)
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            download_name=filename,
            as_attachment=True
        )
