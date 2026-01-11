from flask import Flask, render_template, request, redirect, url_for, flash, session
from models import db, User, Job, Department, Category
from datetime import datetime
from werkzeug.security import generate_password_hash
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'mars_explorer_secret_key_very_secure'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mars_explorer.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)


@app.before_request
def require_login():
    allowed_routes = ['index', 'login_page', 'register_page', 'static']
    if request.endpoint not in allowed_routes and 'user_id' not in session:
        return redirect(url_for('login_page'))


@app.route('/')
def index():
    jobs = Job.query.all()
    return render_template('index.html', title='Миссия Колонизация Марса', jobs=jobs)


@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            session['user_id'] = user.id
            session['user_name'] = f"{user.surname} {user.name}"
            flash('Вы успешно вошли в систему!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Неверный email или пароль', 'danger')

    return render_template('login.html', title='Вход')


@app.route('/register', methods=['GET', 'POST'])
def register_page():
    if 'user_id' in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        try:
            password = request.form['password']
            confirm_password = request.form['confirm_password']

            if password != confirm_password:
                flash('Пароли не совпадают!', 'danger')
                return redirect(url_for('register_page'))

            user = User(
                surname=request.form['surname'],
                name=request.form['name'],
                age=int(request.form['age']) if request.form['age'] else None,
                position=request.form['position'],
                speciality=request.form['speciality'],
                address=request.form['address'],
                email=request.form['email'],
                modified_date=datetime.utcnow()
            )

            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            session['user_id'] = user.id
            session['user_name'] = f"{user.surname} {user.name}"

            flash('Регистрация успешна! Вы вошли в систему.', 'success')
            return redirect(url_for('index'))

        except Exception as e:
            db.session.rollback()
            if 'UNIQUE constraint failed' in str(e):
                flash('Пользователь с таким email уже существует!', 'danger')
            else:
                flash(f'Ошибка при регистрации: {str(e)}', 'danger')

    return render_template('register.html', title='Регистрация')


@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))


@app.route('/users', methods=['GET', 'POST'])
def users_page():
    users = User.query.all()

    if request.method == 'POST':
        if 'delete_id' in request.form:
            try:
                user_id = int(request.form['delete_id'])
                user = User.query.get(user_id)

                if user:
                    jobs_count = Job.query.filter_by(team_leader=user_id).count()
                    if jobs_count > 0:
                        flash(f'Нельзя удалить пользователя: у него {jobs_count} связанных работ!', 'danger')
                    else:
                        db.session.delete(user)
                        db.session.commit()
                        flash('Пользователь успешно удален!', 'success')
                else:
                    flash('Пользователь не найден!', 'danger')

            except Exception as e:
                db.session.rollback()
                flash(f'Ошибка при удалении пользователя: {str(e)}', 'danger')

        else:
            try:
                password = request.form['password']
                confirm_password = request.form['confirm_password']

                if password != confirm_password:
                    flash('Пароли не совпадают!', 'danger')
                    return redirect(url_for('users_page'))

                hashed_password = generate_password_hash(password)

                user = User(
                    surname=request.form['surname'],
                    name=request.form['name'],
                    age=int(request.form['age']) if request.form['age'] else None,
                    position=request.form['position'],
                    speciality=request.form['speciality'],
                    address=request.form['address'],
                    email=request.form['email'],
                    hashed_password=hashed_password,
                    modified_date=datetime.utcnow()
                )

                db.session.add(user)
                db.session.commit()
                flash('Пользователь успешно зарегистрирован!', 'success')

            except Exception as e:
                db.session.rollback()
                if 'UNIQUE constraint failed' in str(e):
                    flash('Пользователь с таким email уже существует!', 'danger')
                else:
                    flash(f'Ошибка при регистрации пользователя: {str(e)}', 'danger')

        return redirect(url_for('users_page'))

    return render_template('users.html', title='Пользователи', users=users)


@app.route('/add_job', methods=['GET', 'POST'])
def add_job():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    users = User.query.all()
    jobs = Job.query.all()
    categories = Category.query.all()

    if request.method == 'POST':
        try:
            start_date_str = request.form.get('start_date')
            start_date = datetime.utcnow()
            if start_date_str:
                start_date = datetime.strptime(start_date_str, '%Y-%m-%d')

            end_date_str = request.form.get('end_date')
            end_date = None
            if end_date_str:
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d')

            job = Job(
                team_leader=int(session['user_id']),
                job=request.form['job'],
                work_size=int(request.form['work_size']) if request.form['work_size'] else None,
                collaborators=request.form['collaborators'],
                start_date=start_date,
                end_date=end_date,
                is_finished=request.form.get('is_finished') == 'on'
            )

            db.session.add(job)
            db.session.flush()

            selected_categories = request.form.getlist('categories')
            for cat_id in selected_categories:
                category = Category.query.get(int(cat_id))
                if category:
                    job.categories.append(category)

            db.session.commit()
            flash('Работа успешно добавлена!', 'success')
            return redirect(url_for('add_job'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при добавлении работы: {str(e)}', 'danger')

    return render_template('add_job.html', title='Добавить работу', users=users, jobs=jobs, categories=categories)


@app.route('/edit_job/<int:job_id>', methods=['GET', 'POST'])
def edit_job(job_id):
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    job = Job.query.get_or_404(job_id)
    current_user_id = session['user_id']

    if job.team_leader != current_user_id and current_user_id != 1:
        flash('У вас нет прав для редактирования этой работы', 'danger')
        return redirect(url_for('index'))

    users = User.query.all()

    if request.method == 'POST':
        try:
            job.job = request.form['job']
            job.work_size = int(request.form['work_size']) if request.form['work_size'] else None
            job.collaborators = request.form['collaborators']
            job.is_finished = request.form.get('is_finished') == 'on'

            start_date_str = request.form.get('start_date')
            if start_date_str:
                job.start_date = datetime.strptime(start_date_str, '%Y-%m-%d')

            end_date_str = request.form.get('end_date')
            if end_date_str:
                job.end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
            else:
                job.end_date = None

            db.session.commit()
            flash('Работа успешно обновлена!', 'success')
            return redirect(url_for('index'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при обновлении работы: {str(e)}', 'danger')

    return render_template('edit_job.html', title='Редактировать работу', job=job, users=users)


@app.route('/edit_job_categories/<int:job_id>', methods=['GET', 'POST'])
def edit_job_categories(job_id):
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    job = Job.query.get_or_404(job_id)
    current_user_id = session['user_id']

    if job.team_leader != current_user_id and current_user_id != 1:
        flash('У вас нет прав для редактирования этой работы', 'danger')
        return redirect(url_for('index'))

    categories = Category.query.all()

    if request.method == 'POST':
        try:
            selected_categories = request.form.getlist('categories')

            job.categories = []

            for cat_id in selected_categories:
                category = Category.query.get(int(cat_id))
                if category:
                    job.categories.append(category)

            db.session.commit()
            flash('Категории работы успешно обновлены!', 'success')
            return redirect(url_for('index'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при обновлении категорий: {str(e)}', 'danger')

    return render_template('edit_job_categories.html', title='Редактировать категории', job=job, categories=categories)


@app.route('/delete_job/<int:job_id>', methods=['POST'])
def delete_job(job_id):
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    job = Job.query.get_or_404(job_id)
    current_user_id = session['user_id']

    if job.team_leader != current_user_id and current_user_id != 1:
        flash('У вас нет прав для удаления этой работы', 'danger')
        return redirect(url_for('index'))

    try:
        db.session.delete(job)
        db.session.commit()
        flash('Работа успешно удалена!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении работы: {str(e)}', 'danger')

    return redirect(url_for('index'))


@app.route('/departments', methods=['GET', 'POST'])
def departments_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    users = User.query.all()
    departments = Department.query.all()

    if request.method == 'POST':
        if 'delete_id' in request.form:
            try:
                dept_id = int(request.form['delete_id'])
                department = Department.query.get(dept_id)

                if department:
                    db.session.delete(department)
                    db.session.commit()
                    flash('Отдел успешно удален!', 'success')
                else:
                    flash('Отдел не найден!', 'danger')

            except Exception as e:
                db.session.rollback()
                flash(f'Ошибка при удалении отдела: {str(e)}', 'danger')

        else:
            try:
                department = Department(
                    title=request.form['title'],
                    chief=int(request.form['chief']),
                    members=request.form['members'],
                    email=request.form['email']
                )

                db.session.add(department)
                db.session.commit()
                flash('Отдел успешно добавлен!', 'success')

            except Exception as e:
                db.session.rollback()
                flash(f'Ошибка при добавлении отдела: {str(e)}', 'danger')

        return redirect(url_for('departments_page'))

    return render_template('departments.html', title='Отделы', departments=departments, users=users)


@app.route('/edit_department/<int:dept_id>', methods=['GET', 'POST'])
def edit_department(dept_id):
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    department = Department.query.get_or_404(dept_id)
    current_user_id = session['user_id']

    if department.chief != current_user_id and current_user_id != 1:
        flash('У вас нет прав для редактирования этого отдела', 'danger')
        return redirect(url_for('departments_page'))

    users = User.query.all()

    if request.method == 'POST':
        try:
            department.title = request.form['title']
            department.chief = int(request.form['chief'])
            department.members = request.form['members']
            department.email = request.form['email']

            db.session.commit()
            flash('Отдел успешно обновлен!', 'success')
            return redirect(url_for('departments_page'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ошибка при обновлении отдела: {str(e)}', 'danger')

    return render_template('edit_department.html', title='Редактировать отдел', department=department, users=users)


@app.route('/categories', methods=['GET', 'POST'])
def categories_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))

    categories = Category.query.all()

    if request.method == 'POST':
        if 'delete_id' in request.form:
            try:
                cat_id = int(request.form['delete_id'])
                category = Category.query.get(cat_id)

                if category:
                    db.session.delete(category)
                    db.session.commit()
                    flash('Категория успешно удалена!', 'success')
                else:
                    flash('Категория не найдена!', 'danger')

            except Exception as e:
                db.session.rollback()
                flash(f'Ошибка при удалении категории: {str(e)}', 'danger')

        else:
            try:
                category = Category(
                    name=request.form['name'],
                    description=request.form['description']
                )

                db.session.add(category)
                db.session.commit()
                flash('Категория успешно добавлена!', 'success')

            except Exception as e:
                db.session.rollback()
                if 'UNIQUE constraint failed' in str(e):
                    flash('Категория с таким названием уже существует!', 'danger')
                else:
                    flash(f'Ошибка при добавлении категории: {str(e)}', 'danger')

        return redirect(url_for('categories_page'))

    return render_template('categories.html', title='Категории', categories=categories)


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("База данных подключена")

        if Category.query.count() == 0:
            base_categories = [
                Category(name='Научные исследования', description='Исследования и научные работы'),
                Category(name='Техническое обслуживание', description='Обслуживание оборудования и систем'),
                Category(name='Строительство', description='Строительные и монтажные работы'),
                Category(name='Экспедиционные работы', description='Выездные работы и исследования'),
                Category(name='Административные задачи', description='Организационные и административные работы'),
                Category(name='Безопасность', description='Работы по обеспечению безопасности'),
                Category(name='Коммуникации', description='Работы с системами связи'),
                Category(name='Экология', description='Экологические исследования и работы')
            ]

            for category in base_categories:
                db.session.add(category)

            db.session.commit()
            print(f"Добавлено {len(base_categories)} базовых категорий")

    os.makedirs('static/css', exist_ok=True)
    os.makedirs('templates', exist_ok=True)

    app.run(host='127.0.0.1', port=8080, debug=True)
