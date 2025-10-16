from flask import (render_template, request, jsonify, flash, url_for, redirect,
                   current_app as app)
from flask_paginate import get_page_parameter
from flask_login import login_required, current_user
from .utils.tools import dict_month, create_pagination
from .models import (OvenAndLineCatalogBase, ProdCatalogBase, TrayCatalogBase, ProdOutputBase,
                     WorkScheduleBase, PackingBase, ChargeBase)
from .utils.users_required import econom_required
from . import db
from .utils.log_action import log_info, log_error
from datetime import datetime, timedelta


oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}


@app.route('/oven', methods=['GET'])
@login_required
@econom_required
def oven():
    oven_list = OvenAndLineCatalogBase.query.order_by(OvenAndLineCatalogBase.oven, OvenAndLineCatalogBase.line).all()
    return render_template('econom_oven.html', oven_list=oven_list, title_suffix='Справочник печей')


@app.route('/append_oven', methods=['POST'])
@login_required
@econom_required
def append_oven():

    if not request.json:
        return jsonify({'success': False, 'message': 'Нет данных'})

    check_oven = OvenAndLineCatalogBase.query.filter(
        OvenAndLineCatalogBase.oven == request.json.get('oven'),
        OvenAndLineCatalogBase.line == request.json.get('line')
    ).scalar()

    if check_oven:
        return jsonify({'success': False, 'message': 'Такая печь/линия уже существует'})

    try:
        new_record = OvenAndLineCatalogBase(
            oven=request.json.get('oven'),
            line=request.json.get('line'),
            oven_space=request.json.get('oven_space')
        )

        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'oven', new_record.id)
        return jsonify({'success': True, 'message': 'Запись успешно добавлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'oven', exc)
        return jsonify({'success': False, 'message': 'Ошибка добавления записи'})


@app.route('/edit_oven', methods=['PATCH'])
@login_required
@econom_required
def edit_oven():

    record = OvenAndLineCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    rec_before = (record.id, record.oven, record.line, record.oven_space)

    try:
        for field in ['oven', 'line', 'oven_space']:
            if field in request.json:
                setattr(record, field, request.json[field])

        db.session.commit()
        rec_after = (record.id, record.oven, record.line, record.oven_space)

        log_info('ed', 'oven', f"{rec_before} ->\n{rec_after}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('ed', 'oven', exc)
        return jsonify({'success': False, 'message': 'Ошибка при обновлении записи'})


@app.route('/del_oven', methods=['DELETE'])
@login_required
@econom_required
def del_oven():

    record = OvenAndLineCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.oven, record.line, record.oven_space)
        log_info('del', 'oven', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'oven', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})


@app.route('/prod', methods=['GET'])
@login_required
@econom_required
def prod():

    page = request.args.get(get_page_parameter(), type=int, default=1)
    per_page = 30
    search_query = request.args.get('search', '')

    query = db.session.query(
        ProdCatalogBase, OvenAndLineCatalogBase
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).order_by(
        ProdCatalogBase.code_prod,
        OvenAndLineCatalogBase.oven,
        OvenAndLineCatalogBase.line
    )

    if search_query:
        query = query.filter(
            db.or_(
                ProdCatalogBase.code_prod.ilike(f'%{search_query}%'),
                ProdCatalogBase.name_prod.ilike(f'%{search_query}%')
            )
        )

    prod_list = query.paginate(page=page, per_page=per_page, error_out=False)
    pagination = create_pagination(page, prod_list.total, per_page)

    return render_template('econom_prod.html',
                           prod_list=prod_list.items, pagination=pagination, title_suffix='Справочник продукции'
                           )


@app.route('/append_prod', methods=['POST'])
@login_required
@econom_required
def append_prod():

    if not request.json:
        return jsonify({'success': False, 'message': 'Нет данных'})

    oven_and_line = OvenAndLineCatalogBase.query.filter(
        OvenAndLineCatalogBase.oven == request.json.get('oven'),
        OvenAndLineCatalogBase.line == request.json.get('line')
    ).scalar()

    if not oven_and_line:
        return jsonify({'success': False, 'message': 'Такой печи и линии нет в справочнике'})

    check_prod = ProdCatalogBase.query.filter(
        ProdCatalogBase.id_oven_and_line == oven_and_line.id,
        ProdCatalogBase.code_prod == request.json.get('code_prod')
    ).scalar()

    if check_prod:
        return jsonify({'success': False, 'message': 'Продукция уже существует'})

    try:
        new_record = ProdCatalogBase(
            id_oven_and_line=oven_and_line.id,
            code_prod=request.json.get('code_prod'),
            name_prod=request.json.get('name_prod'),
            monthly_plan=request.json.get('monthly_plan'),
            daily_plan=request.json.get('daily_plan'),
            defect=request.json.get('defect'),
            broken=request.json.get('broken'),
            unit_weight_monthly=request.json.get('unit_weight_monthly'),
            unit_weight_norm=request.json.get('unit_weight_norm'),
            price=request.json.get('price'),
            production_norm=request.json.get('production_norm'),
            price_with_delivery=request.json.get('price_with_delivery')
        )

        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'prod', new_record.id)
        return jsonify({'success': True, 'message': 'Запись успешно добавлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'prod', exc)
        return jsonify({'success': False, 'message': 'Ошибка добавления записи'})


@app.route('/edit_prod', methods=['PATCH'])
@login_required
@econom_required
def edit_prod():

    record = ProdCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    updatable_fields = [
        'monthly_plan', 'daily_plan', 'defect', 'broken',
        'unit_weight_monthly', 'unit_weight_norm',
        'price', 'price_with_delivery', 'production_norm'
    ]

    rec_before = (
        record.id, record.id_oven_and_line, record.code_prod, record.name_prod,
        *[getattr(record, field) for field in updatable_fields]
    )

    try:
        for field in updatable_fields:
            if field in request.json:
                setattr(record, field, request.json[field])

        db.session.commit()
        rec_after = (
            record.id, record.id_oven_and_line, record.code_prod, record.name_prod,
            *[getattr(record, field) for field in updatable_fields]
        )

        log_info('ed', 'prod', f"{rec_before} ->\n{rec_after}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('ed', 'prod', exc)
        return jsonify({'success': False, 'message': 'Ошибка изменения записи'})


@app.route('/del_prod', methods=['DELETE'])
@login_required
@econom_required
def del_prod():

    record = ProdCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.id_oven_and_line, record.code_prod, record.name_prod,
                  record.monthly_plan, record.daily_plan, record.defect, record.broken,
                  record.unit_weight_monthly, record.unit_weight_norm,
                  record.price, record.price_with_delivery, record.production_norm)
        log_info('del', 'prod', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'prod', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})


@app.route('/tray', methods=['GET'])
@login_required
@econom_required
def tray():

    tray_list = TrayCatalogBase.query.order_by(TrayCatalogBase.tray_type).all()

    return render_template(
        'econom_tray.html',
        tray_list=tray_list,
        title_suffix='Справочник лотков'
    )


@app.route('/append_tray', methods=['POST'])
@login_required
@econom_required
def append_tray():

    tray_type = request.json.get('tray_type')
    name_tray = request.json.get('name_tray')

    if not tray_type or not name_tray:
        return jsonify({'success': False, 'message': 'Нет данных'})

    try:
        new_record = TrayCatalogBase(
            tray_type=tray_type,
            name_tray=name_tray
        )
        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'tray', new_record.id)
        return jsonify({'success': True, 'message': 'Запись успешно добавлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'tray', exc)
        return jsonify({'success': True, 'message': 'Ошибка добавления записи'})


@app.route('/edit_tray', methods=['PATCH'])
@login_required
@econom_required
def edit_tray():

    record = TrayCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    rec_before = (record.id, record.tray_type, record.name_tray)

    try:
        for field in ['tray_type', 'name_tray']:
            if field in request.json:
                setattr(record, field, request.json[field])

        db.session.commit()
        rec_after = (record.id, record.tray_type, record.name_tray)

        log_info('ed', 'tray', f"{rec_before} ->\n{rec_after}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('ed', 'tray', exc)
        return jsonify({'success': False, 'message': 'Ошибка при обновлении записи'})


@app.route('/del_tray', methods=['DELETE'])
@login_required
@econom_required
def del_tray():

    record = TrayCatalogBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.tray_type, record.name_tray)
        log_info('del', 'tray', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'tray', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})


@app.route('/prod_output_day', methods=['GET', 'POST'])
@login_required
@econom_required
def prod_output_day():
    if request.method == 'POST':

        date = request.form.get('date')

        if not date:
            flash('Нет данных', 'danger')
            return render_template(
                'econom_prod_out_day.html',
                current_date=datetime.now(),
                prod_out_list=None,
                title_suffix='Корректировка выработки'
            )

        prod_out_list = db.session.query(
            WorkScheduleBase.date,
            WorkScheduleBase.team,
            OvenAndLineCatalogBase.oven,
            OvenAndLineCatalogBase.line,
            ProdCatalogBase.code_prod,
            ProdOutputBase.id, ProdOutputBase.fit_prod, ProdOutputBase.gross_prod,
            ProdOutputBase.downtime_repairs, ProdOutputBase.downtime_maintenance,
            ProdOutputBase.downtime_transition, ProdOutputBase.drops_per_minute,
            ProdOutputBase.unit_weight, ProdOutputBase.grid_progress, ProdOutputBase.fit_prod_plan
        ).outerjoin(
            WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
        ).outerjoin(
            ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
        ).outerjoin(
            OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
        ).filter(
            WorkScheduleBase.date == date
        )

        prod_out_list = prod_out_list.filter(oven_filter.get(current_user.grp, True))

        return render_template(
            'econom_prod_out_day.html',
            current_date=datetime.strptime(date, '%Y-%m-%d').date(),
            prod_out_list=prod_out_list,
            title_suffix='Корректировка выработки'
        )

    return render_template(
        'econom_prod_out_day.html',
        current_date=datetime.now(),
        prod_out_list=None,
        title_suffix='Корректировка выработки'
    )


@app.route('/pack_day', methods=['GET', 'POST'])
@login_required
@econom_required
def pack_day():
    if request.method == 'POST':

        date = datetime.strptime(request.form.get('current_date'), "%Y-%m-%d")

        if not date:
            flash('Нет данных', 'danger')
            return render_template(
                'econom_pack_day.html',
                current_date=datetime.now(),
                pack_list=None,
                title_suffix='Корректировка упаковки'
            )

        pack_list = db.session.query(
            WorkScheduleBase.team,
            OvenAndLineCatalogBase.oven, OvenAndLineCatalogBase.line,
            ProdCatalogBase.code_prod, PackingBase.packed_prod, PackingBase.pallet_rows,
            PackingBase.row_count, PackingBase.pallet_count, TrayCatalogBase.tray_type,
            PackingBase.tray_count, PackingBase.id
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
            WorkScheduleBase.date == date
        )

        pack_list = pack_list.filter(oven_filter.get(current_user.grp, True))

        return render_template(
            'econom_pack_day.html',
            current_date=date,
            pack_list=pack_list,
            title_suffix='Корректировка упаковки'
        )

    return render_template('econom_pack_day.html',
                           current_date=datetime.now(),
                           pack_list=None,
                           title_suffix='Корректировка упаковки')


@app.route('/calc_drops', methods=['GET', 'POST'])
@login_required
@econom_required
def calc_drops():

    if request.method == 'POST':

        oven = request.form.get('oven')
        line = request.form.get('line')
        code_prod = request.form.get('code_prod')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')

        try:
            prod_out = db.session.query(
                ProdOutputBase.drops_per_minute
            ).outerjoin(
                WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
            ).outerjoin(
                ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
            ).outerjoin(
                OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
            ).filter(
                OvenAndLineCatalogBase.oven == oven, OvenAndLineCatalogBase.line == line,
                ProdCatalogBase.code_prod == code_prod,
                WorkScheduleBase.date >= start_date, WorkScheduleBase.date <= end_date
            )

            dict_drops = {}

            for drops in prod_out:
                if drops[0] in dict_drops:
                    dict_drops[drops[0]] += 1
                    continue

                dict_drops[drops[0]] = 1

            total = round(sum(key * value for key, value in dict_drops.items()) / sum(dict_drops.values()), 2)

        except Exception as exc:
            flash('Произошла ошибка при обращении к БД', 'danger')
            app.logger.error(f"[{current_user.username}] - Ошибка при расчете капель:\n{exc}")
            return render_template(
                'econom_calc_drops.html',
                title_suffix='Просмотр накопителя'
            )

        return render_template(
            'econom_calc_drops.html',
            start_date=datetime.strptime(start_date, "%Y-%m-%d").date(),
            end_date=datetime.strptime(end_date, "%Y-%m-%d").date(),
            total=total,
            oven=oven,
            line=line,
            code_prod=code_prod,
            title_suffix='Просмотр накопителя'
        )

    return render_template(
        'econom_calc_drops.html',
        title_suffix='Просмотр накопителя'
    )


@app.route('/charge', methods=['GET', 'POST'])
@login_required
@econom_required
def charge():

    if request.method == 'POST' or request.args.get('month_year'):

        month_year = request.form.get('month_year') or request.args.get('month_year')
        year, month = map(int, month_year.split('-'))

        charge_list = ChargeBase.query.filter(
            db.func.extract('year', ChargeBase.date) == year,
            db.func.extract('month', ChargeBase.date) == month
        ).order_by(
            ChargeBase.oven
        )

        charge_list = charge_list.filter(oven_filter.get(current_user.grp, True))

        return render_template(
            'econom_charge.html',
            month=f"{dict_month[month]} {year}г",
            month_year=month_year,
            charge_list=charge_list,
            title_suffix='Шихта'
        )

    return render_template(
        'econom_charge.html',
        title_suffix='Шихта'
    )


@app.route('/append_charge', methods=['POST'])
@login_required
@econom_required
def append_charge():

    year, month = map(int, request.form.get('month_year').split('-'))
    date = datetime(year, month, 1).date()

    try:
        new_record = ChargeBase(
            oven=request.form.get('oven'),
            date=date,
            wet_charge=request.form.get('wet_charge'),
            dry_charge=request.form.get('dry_charge'),
            imported_scrap=request.form.get('imported_scrap'),
            submitted_cph=request.form.get('submitted_cph'),
            burn_rate=request.form.get('burn_rate') if request.form.get('burn_rate') else 0
        )

        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'charge', new_record.id)

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'charge', exc)
        flash('Ошибка добавления записи', 'danger')

    return redirect(url_for('charge', month_year=f"{year}-{month}"))


@app.route('/del_charge', methods=['DELETE'])
@login_required
@econom_required
def del_charge():

    record = ChargeBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.oven, record.wet_charge, record.dry_charge,
                  record.imported_scrap, record.submitted_cph, record.burn_rate)
        log_info('del', 'charge', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'charge', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})


@app.route('/excel_generate')
@login_required
@econom_required
def excel_generate():

    current_date = datetime.now()

    first_day_of_current_month = current_date.replace(day=1)
    last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
    first_day_of_previous_month = last_day_of_previous_month.replace(day=1)

    first_day_month = first_day_of_previous_month.strftime("%Y-%m-%d")
    last_day_month = last_day_of_previous_month.strftime("%Y-%m-%d")

    current_month = f"{last_day_of_previous_month.year}-{last_day_of_previous_month.month:02d}"

    return render_template(
        'excel_generate.html',
        current_month=current_month,
        current_date=current_date.strftime("%Y-%m-%d"),
        first_day_month=first_day_month,
        last_day_month=last_day_month,
        title_suffix='Отчеты')



# ВЫВОДИТ ВСЕ ДУБЛИКАТЫ
#
# @app.route('/proddd', methods=['GET'])
# @login_required
# @econom_required
# def proddd():
#
#     page = request.args.get(get_page_parameter(), type=int, default=1)
#     per_page = 30  # Количество элементов на странице
#     search_query = request.args.get('search', '')
#
#     subquery = db.session.query(
#         ProdCatalogBase.code_prod,
#         ProdCatalogBase.id_oven_and_line,
#         db.func.count().label('count')
#     ).group_by(
#         ProdCatalogBase.id_oven_and_line,
#         ProdCatalogBase.code_prod
#     ).having(
#         db.func.count() > 1
#     ).subquery()
#
#     query = db.session.query(
#         ProdCatalogBase, OvenAndLineCatalogBase
#     ).outerjoin(
#         OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
#     ).join(
#         subquery,
#         (ProdCatalogBase.id_oven_and_line == subquery.c.id_oven_and_line) & (subquery.c.code_prod == ProdCatalogBase.code_prod)
#     ).order_by(
#         ProdCatalogBase.code_prod,
#         OvenAndLineCatalogBase.oven,
#         OvenAndLineCatalogBase.line
#     )
#
#     if search_query:
#         query = query.filter(
#             db.or_(
#                 ProdCatalogBase.code_prod.ilike(f'%{search_query}%'),
#                 ProdCatalogBase.name_prod.ilike(f'%{search_query}%')
#             )
#         )
#
#     prod_list = query.paginate(page=page, per_page=per_page, error_out=False)
#     pagination = create_pagination(page, prod_list.total, per_page)
#
#     return render_template('econom_prod.html',
#                            prod_list=prod_list.items, pagination=pagination, title_suffix='Справочник продукции'
#                            )
