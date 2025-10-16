from flask_paginate import Pagination


dict_month = {
    1: 'Январь', 2: 'Февраль', 3: 'Март', 4: 'Апрель', 5: 'Май', 6: 'Июнь',
    7: 'Июль', 8: 'Август', 9: 'Сентябрь', 10: 'Октябрь', 11: 'Ноябрь', 12: 'Декабрь'
              }


def create_pagination(page, total, per_page):
    return Pagination(
        page=page,
        total=total,
        per_page=per_page,
        css_framework='bootstrap5',
        link_size='sm',
        show_single_page=False,
        record_name='продукции',
        format_total=True,
        format_number=True,
        page_parameter='page',
        prev_label='Предыдущая',
        next_label='Следующая',
        alignment='center'
    )
