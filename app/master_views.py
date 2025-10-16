from flask import (render_template, request, redirect, url_for, jsonify, flash,
                   current_app as app)
from flask_login import login_required, current_user
from .models import (OvenAndLineCatalogBase, ProdCatalogBase, TrayCatalogBase,
                     WorkScheduleBase, ProdOutputBase, PackingBase)
from .utils.users_required import master_required
from . import db
from .utils.log_action import log_info, log_error
from datetime import datetime


oven_filter = {1: OvenAndLineCatalogBase.oven != 4, 2: OvenAndLineCatalogBase.oven == 4}


@app.route('/prod_output', methods=['GET', 'POST'])
@login_required
@master_required
def prod_output():

    if request.method == 'POST':
        date = request.form.get('date')
        time_of_day = request.form.get('time_of_day')

        if not date and not time_of_day:
            flash('Нет данных', 'danger')
            return render_template(
                'master_prod_out.html',
                current_date=datetime.now(),
                prod_out_list=None,
                title_suffix='Выработка'
            )

        team = WorkScheduleBase.query.filter(
            WorkScheduleBase.date == date,
            WorkScheduleBase.time_of_day == time_of_day
        ).scalar()

        if team:

            prod_out_list = db.session.query(
                ProdOutputBase, OvenAndLineCatalogBase, ProdCatalogBase
            ).outerjoin(
                ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
            ).outerjoin(
                OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
            ).filter(
                ProdOutputBase.id_team == team.id
            )

            prod_out_list = prod_out_list.filter(oven_filter.get(current_user.grp, True))

            return render_template(
                'master_prod_out.html',
                current_date=team.date,
                team=team.team,
                id_team=team.id,
                time_of_day=time_of_day,
                prod_out_list=prod_out_list,
                title_suffix='Выработка'
            )

    return render_template(
        'master_prod_out.html',
        current_date=datetime.now(),
        prod_out_list=None,
        title_suffix='Выработка'
    )


@app.route('/append_prod_out', methods=['POST'])
@login_required
@master_required
def append_prod_out():

    try:
        if not request.json:
            return jsonify({'success': False, 'message': 'Нет данных'})

        team = WorkScheduleBase.query.filter(
            WorkScheduleBase.date == request.json.get('date'),
            WorkScheduleBase.team == request.json.get('team')
        ).scalar()

        if not team:
            return jsonify({'success': False, 'message': 'Такой смены нет в графике'})

        oven_and_line = OvenAndLineCatalogBase.query.filter(
            OvenAndLineCatalogBase.oven == request.json.get('oven'),
            OvenAndLineCatalogBase.line == request.json.get('line')
        ).scalar()

        if not oven_and_line:
            return jsonify({'success': False, 'message': 'Такой печи и линии нет в справочнике'})

        prod = ProdCatalogBase.query.filter(
            ProdCatalogBase.id_oven_and_line == oven_and_line.id,
            ProdCatalogBase.code_prod == request.json.get('code_prod')
        ).scalar()

        if not prod:
            return jsonify({'success': False, 'message': 'Такой продукции нет в справочнике'})

        new_record = ProdOutputBase(
            id_team=team.id,
            id_prod=prod.id,
            fit_prod=request.json.get('fit_prod'),
            gross_prod=request.json.get('gross_prod'),
            downtime_repairs=request.json.get('downtime_repairs'),
            downtime_maintenance=request.json.get('downtime_maintenance'),
            downtime_transition=request.json.get('downtime_transition'),
            drops_per_minute=request.json.get('drops_per_minute'),
            unit_weight=request.json.get('unit_weight'),
            grid_progress=request.json.get('grid_progress'),
            fit_prod_plan=prod.daily_plan / 2
        )

        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'prod_out', new_record.id)
        return jsonify({'success': True, 'message': 'Запись успешно добавлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'prod_out', exc)
        return jsonify({'success': False, 'message': 'Ошибка добавления записи'})


@app.route('/edit_prod_out', methods=['PATCH'])
@login_required
@master_required
def edit_prod_out():

    record = ProdOutputBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    updatable_fields = [
        'fit_prod', 'gross_prod', 'downtime_repairs', 'downtime_maintenance',
        'downtime_transition', 'drops_per_minute', 'unit_weight', 'grid_progress'
    ]

    rec_before = (
        record.id, record.id_team, record.id_prod,
        *[getattr(record, field) for field in updatable_fields],
        record.fit_prod_plan

    )

    try:
        for field in updatable_fields:
            if field in request.json:
                setattr(record, field, request.json[field])

        if request.json.get('fit_prod_plan').strip():
            record.fit_prod_plan = request.json.get('fit_prod_plan')

        db.session.commit()
        rec_after = (
            record.id, record.id_team, record.id_prod,
            *[getattr(record, field) for field in updatable_fields],
            record.fit_prod_plan
        )

        log_info('ed', 'prod_out', f"{rec_before} ->\n{rec_after}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('ed', 'prod_out', exc)
        return jsonify({'success': False, 'message': 'Ошибка изменения записи'})


@app.route('/del_prod_out', methods=['DELETE'])
@login_required
@master_required
def del_prod_out():

    record = ProdOutputBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.id_team, record.id_prod, record.fit_prod,
                  record.gross_prod, record.downtime_repairs, record.downtime_maintenance,
                  record.downtime_transition, record.drops_per_minute, record.unit_weight,
                  record.grid_progress, record.fit_prod_plan)
        log_info('del', 'prod_out', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'prod_out', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})


@app.route('/pack', methods=['POST'])
@login_required
@master_required
def pack():

    id_team = request.form.get('id_team')
    current_date = datetime.strptime(request.form.get('current_date'), "%Y-%m-%d")
    team = request.form.get('team')
    time_of_day = request.form.get('time_of_day')

    if not id_team and not current_date and not team:
        flash('Ошибка получения данных', 'danger')
        return redirect(url_for('main_menu'))

    pack_list = db.session.query(
        OvenAndLineCatalogBase.oven, OvenAndLineCatalogBase.line,
        ProdCatalogBase.code_prod, PackingBase.packed_prod, PackingBase.pallet_rows,
        PackingBase.row_count, PackingBase.pallet_count, TrayCatalogBase.tray_type,
        PackingBase.tray_count, PackingBase.id
    ).select_from(
        ProdOutputBase
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).join(
        PackingBase, ProdOutputBase.id == PackingBase.id_prod_out
    ).outerjoin(
        TrayCatalogBase, PackingBase.id_tray == TrayCatalogBase.id
    ).filter(
        ProdOutputBase.id_team == id_team
    )

    prod_list = db.session.query(
        ProdOutputBase.id, OvenAndLineCatalogBase.oven, OvenAndLineCatalogBase.line,
        ProdCatalogBase.code_prod
    ).outerjoin(
        ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
    ).outerjoin(
        OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
    ).filter(
        ProdOutputBase.id_team == id_team
    ).order_by(
        OvenAndLineCatalogBase.oven, OvenAndLineCatalogBase.line,
        ProdCatalogBase.code_prod
    )

    pack_list = pack_list.filter(oven_filter.get(current_user.grp, True))
    prod_list = prod_list.filter(oven_filter.get(current_user.grp, True))

    return render_template(
        'master_pack.html',
        current_date=current_date,
        id_team=id_team,
        team=team,
        time_of_day=time_of_day,
        pack_list=pack_list,
        prod_list=prod_list,
        title_suffix='Упаковка'
    )


@app.route('/append_pack', methods=['POST'])
@login_required
@master_required
def append_pack():

    if not request.json:
        return jsonify({'success': False, 'message': 'Нет данных'})

    try:
        tray = TrayCatalogBase.query.filter(
            TrayCatalogBase.tray_type == request.json.get('tray_type')
        ).scalar()

        new_record = PackingBase(
            id_prod_out=request.json.get('id_prod_out'),
            packed_prod=request.json.get('packed_prod'),
            pallet_rows=request.json.get('pallet_rows'),
            row_count=request.json.get('row_count'),
            pallet_count=request.json.get('pallet_count'),
            id_tray=tray.id,
            tray_count=request.json.get('tray_count')
        )

        db.session.add(new_record)
        db.session.commit()

        log_info('add', 'pack', new_record.id)
        return jsonify({'success': True, 'message': 'Запись успешно добавлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('add', 'pack', exc)
        return jsonify({'success': False, 'message': 'Ошибка добавления записи'})


@app.route('/edit_pack', methods=['PATCH'])
@login_required
@master_required
def edit_pack():

    record = PackingBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    updatable_fields = [
        'packed_prod', 'pallet_rows', 'row_count',
        'pallet_count', 'tray_count'
    ]

    rec_before = (record.id, record.id_prod_out, record.packed_prod,
                  record.pallet_rows, record.row_count, record.row_count,
                  record.pallet_count, record.id_tray, record.tray_count)

    try:
        if request.json.get('tray_type'):
            tray = TrayCatalogBase.query.filter(
                TrayCatalogBase.tray_type == request.json.get('tray_type')
            ).scalar()
            record.id_tray = tray.id

        for field in updatable_fields:
            if field in request.json:
                setattr(record, field, request.json[field])

        db.session.commit()
        rec_after = (record.id, record.id_prod_out, record.packed_prod,
                     record.pallet_rows, record.row_count, record.row_count,
                     record.pallet_count, record.id_tray, record.tray_count)

        log_info('ed', 'pack', f"{rec_before} ->\n{rec_after}")
        return jsonify({'success': True, 'message': 'Запись успешно обновлена'})

    except Exception as exc:
        db.session.rollback()
        log_error('ed', 'pack', exc)
        return jsonify({'success': False, 'message': 'Ошибка изменения записи'})


@app.route('/del_pack', methods=['DELETE'])
@login_required
@master_required
def del_pack():

    record = PackingBase.query.get(request.json.get('id'))

    if not record:
        return jsonify({'success': False, 'message': 'Запись не найдена'})

    try:
        db.session.delete(record)
        db.session.commit()
        record = (record.id, record.id_prod_out, record.packed_prod,
                  record.pallet_rows, record.row_count, record.row_count,
                  record.pallet_count, record.id_tray, record.tray_count)
        log_info('del', 'pack', record)
        return jsonify({'success': True, 'message': 'Запись успешно удалена'})

    except Exception as exc:
        db.session.rollback()
        log_error('del', 'pack', exc)
        return jsonify({'success': False, 'message': 'Ошибка при удалении записи'})
