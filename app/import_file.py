from flask import render_template, request, redirect, url_for, flash, current_app as app
from flask_login import login_required, current_user
from .models import (OvenAndLineCatalogBase, ProdCatalogBase, TrayCatalogBase, WorkScheduleBase,
                     ProdOutputBase, PackingBase)
from .utils.users_required import admin_required
from datetime import date, timedelta
from dbfread import DBF
from . import db
import tempfile
import os


@app.route('/import_dbf', methods=['GET', 'POST'])
@login_required
@admin_required
def import_dbf():
    if request.method == 'POST':

        file = request.files['file']

        if (file and file.filename.endswith('.dbf')) or (file and file.filename.endswith('.DBF')):

            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                file.save(temp_file.name)
                temp_file_path = temp_file.name

            table = DBF(temp_file_path, encoding='cp866')

            try:
                if request.form.get('oven'):
                    for record in table:
                        new_oven = OvenAndLineCatalogBase(
                            oven=record.get('NW'),
                            line=record.get('NL'),
                            oven_space=record.get('PLOHHAD')
                        )

                        db.session.add(new_oven)

                elif request.form.get('prod'):

                    for record in table:
                        oven_and_line = OvenAndLineCatalogBase.query.filter(
                            OvenAndLineCatalogBase.oven == record.get('NW'),
                            OvenAndLineCatalogBase.line == record.get('NL')
                        ).scalar()

                        id_oven_and_line = oven_and_line.id if oven_and_line else None

                        new_prod = ProdCatalogBase(
                            id_oven_and_line=id_oven_and_line,
                            code_prod=record.get('KOD_PROD'),
                            name_prod=record.get('NAMPROD'),
                            monthly_plan=record.get('KOLPM'),
                            daily_plan=record.get('KOLPS'),
                            defect=record.get('PRBRAKA'),
                            broken=record.get('PRBOY'),
                            unit_weight_monthly=record.get('VES_ED'),
                            unit_weight_norm=record.get('VESEDNOR'),
                            price=record.get('CENAV'),
                            production_norm=record.get('NORMAVYR')
                        )

                        db.session.add(new_prod)

                elif request.form.get('tray'):

                    for record in table:
                        new_tray = TrayCatalogBase(
                            tray_type=record.get('TIPLOT'),
                            name_tray=record.get('NAM_LOT'),
                        )

                        db.session.add(new_tray)

                elif request.form.get('prod_out'):

                    for record in table:

                        team = WorkScheduleBase.query.filter(
                            WorkScheduleBase.date == record.get('DAT'),
                            WorkScheduleBase.team == record.get('NS')
                        ).scalar()

                        oven_and_line = OvenAndLineCatalogBase.query.filter(
                            OvenAndLineCatalogBase.oven == record.get('NW'),
                            OvenAndLineCatalogBase.line == record.get('NL')
                        ).scalar()

                        prod = ProdCatalogBase.query.filter(
                            ProdCatalogBase.id_oven_and_line == oven_and_line.id,
                            ProdCatalogBase.code_prod == record.get('KOD_PROD')
                        ).scalar()

                        new_prod_out = ProdOutputBase(
                            id_team=team.id,
                            id_prod=prod.id,
                            fit_prod=record.get('KOL_PROD'),
                            gross_prod=record.get('VAL_PROD'),
                            downtime_repairs=record.get('PROSMAH'),
                            downtime_maintenance=0,
                            downtime_transition=0,
                            drops_per_minute=record.get('KAP_MIN'),
                            unit_weight=record.get('VES_ED'),
                            grid_progress=record.get('XOD_SET')
                        )

                        db.session.add(new_prod_out)

                elif request.form.get('pack'):

                    for record in table:

                        prod_out = db.session.query(
                            ProdOutputBase.id
                        ).outerjoin(
                            ProdCatalogBase, ProdOutputBase.id_prod == ProdCatalogBase.id
                        ).outerjoin(
                            OvenAndLineCatalogBase, ProdCatalogBase.id_oven_and_line == OvenAndLineCatalogBase.id
                        ).outerjoin(
                            WorkScheduleBase, ProdOutputBase.id_team == WorkScheduleBase.id
                        ).filter(
                            WorkScheduleBase.date == record.get('DAT'),
                            WorkScheduleBase.team == record.get('NS'),
                            OvenAndLineCatalogBase.oven == record.get('NW'),
                            OvenAndLineCatalogBase.line == record.get('NL'),
                            ProdCatalogBase.code_prod == record.get('KOD_PROD')
                        ).scalar()

                        tray = TrayCatalogBase.query.filter(
                            TrayCatalogBase.tray_type == record.get('TIPLOT')
                        ).scalar()

                        new_pack = PackingBase(
                            id_prod_out=prod_out,
                            packed_prod=record.get('KOL_UPAK'),
                            pallet_rows=record.get('RJDNOST'),
                            row_count=record.get('KOL_VRJD'),
                            pallet_count=record.get('PODDONY'),
                            id_tray=tray.id,
                            tray_count=record.get('LOTKI')
                        )

                        db.session.add(new_pack)

                db.session.commit()
                flash('Данные успешно загружены', 'success')

            except Exception as exc:
                db.session.rollback()
                flash('Ошибка загрузки данных', 'danger')
                app.logger.error(f"[{current_user.username}] - Ошибка при импорте:\n{exc}")

            os.remove(temp_file_path)

        else:
            flash('Пожалуйста, загрузите файл с расширением .dbf', 'danger')

    return render_template('import_dbf.html', title_suffix='Импорт баз')


@app.route('/schedule', methods=['POST'])
@login_required
@admin_required
def schedule():

    year = int(request.form.get('year'))

    existing_years = db.session.query(db.func.max(WorkScheduleBase.date)).scalar()
    if existing_years:
        last_year = existing_years.year
        if year != last_year + 1:
            flash(f'Последний год формирования графиков: {last_year}', 'danger')
            flash('Нужно ввести следующий календарный год', 'info')
            return redirect(url_for('import_dbf'))

    else:
        flash('Таблица пуста', 'danger')
        return redirect(url_for('import_dbf'))

    last_four_records = WorkScheduleBase.query.order_by(WorkScheduleBase.id.desc()).limit(4).all()
    if last_four_records and len(last_four_records) > 3:

        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
        time_of_day = 'night'

        if last_four_records[0].team != last_four_records[2].team:
            team_day = last_four_records[0].team
            count_day = 1

        else:
            team_day = last_four_records[0].team - 1
            count_day = 2

        if last_four_records[1].team != last_four_records[3].team:
            team_night = last_four_records[1].team
            count_night = 1

        else:
            team_night = last_four_records[1].team - 1
            count_night = 0

        team = team_night

        while start_date <= end_date:

            new_record = WorkScheduleBase(date=start_date, time_of_day=time_of_day, team=team)
            db.session.add(new_record)
            db.session.commit()

            if count_day == 2:
                team_day = (team_day - 1) if team_day > 1 else 4
                count_day = 0

            if count_night == 2:
                team_night = (team_night - 1) if team_night > 1 else 4
                count_night = 0

            if time_of_day == 'night':
                time_of_day = 'day'
                count_night += 1
                team = team_day

            else:
                start_date += timedelta(days=1)
                time_of_day = 'night'
                count_day += 1
                team = team_night

    else:
        flash('Записей смен недостаточно для формирования', 'danger')
        return redirect(url_for('import_dbf'))

    flash('График успешно заполнен', 'success')
    return redirect(url_for('import_dbf'))
