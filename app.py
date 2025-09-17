from flask_restx import Api, Namespace, Resource, fields
import json
from datetime import datetime
from flask import Flask, request, jsonify, send_file
import io
import pandas as pd
from werkzeug.exceptions import BadRequest, UnsupportedMediaType
from models import db, UploadedFile, DataStats, User, UserSession, bcrypt
from utils import allowed_file, read_file, calculate_stats, clean_dataframe, create_plot
from config import Config
from flask_jwt_extended import (
    JWTManager, jwt_required, create_access_token, create_refresh_token,
    get_jwt_identity, get_jwt)
import io
import pandas as pd
from datetime import datetime, timedelta
import hashlib
import functools
import time

# Кэш для хранения результатов
stats_cache = {}
clean_cache = {}
plot_cache = {}
CACHE_EXPIRY = 3600  # 1 час в секундах

class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super(CustomJSONEncoder, self).default(obj)

app = Flask(__name__)
app.json_encoder = CustomJSONEncoder
app.config.from_object(Config)

db.init_app(app)
bcrypt.init_app(app)
jwt = JWTManager(app)

# Декоратор для кэширования результатов
def cache_response(cache_dict, expiry=CACHE_EXPIRY):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Генерируем ключ кэша на основе аргументов функции
            key_parts = [func.__name__] + [str(arg) for arg in args] + [f"{k}={v}" for k, v in kwargs.items()]
            cache_key = hashlib.md5("_".join(key_parts).encode()).hexdigest()
            
            # Проверяем, есть ли результат в кэше и не истек ли он
            if cache_key in cache_dict:
                cached_data, timestamp = cache_dict[cache_key]
                if time.time() - timestamp < expiry:
                    print(f"Returning cached result for {func.__name__}")
                    return cached_data
            
            # Вызываем оригинальную функцию
            result = func(*args, **kwargs)
            
            # Сохраняем результат в кэш
            cache_dict[cache_key] = (result, time.time())
            
            return result
        return wrapper
    return decorator

# Инициализация Flask-RESTx API
api = Api(app, 
          version='1.0', 
          title='Data Analytics API',
          description='API для сервиса аналитики данных',
          doc='/swagger/',  # URL для Swagger UI
          authorizations={
              'Bearer Auth': {
                  'type': 'apiKey',
                  'in': 'header',
                  'name': 'Authorization',
                  'description': 'Введите: Bearer <your_token>'
              }
          },
          security='Bearer Auth')

# Пространства имен для организации эндпоинтов
auth_ns = Namespace('auth', description='Аутентификация и управление пользователями')
files_ns = Namespace('files', description='Управление файлами')
data_ns = Namespace('data', description='Операции с данными')

# Модели для документации
login_model = api.model('Login', {
    'username': fields.String(required=True, description='Имя пользователя'),
    'password': fields.String(required=True, description='Пароль')
})

register_model = api.model('Register', {
    'username': fields.String(required=True, description='Имя пользователя'),
    'email': fields.String(required=True, description='Email адрес'),
    'password': fields.String(required=True, description='Пароль')
})

user_model = api.model('User', {
    'id': fields.Integer(description='ID пользователя'),
    'username': fields.String(description='Имя пользователя'),
    'email': fields.String(description='Email адрес'),
    'created_at': fields.DateTime(description='Дата создания'),
    'is_admin': fields.Boolean(description='Является администратором')
})

file_model = api.model('File', {
    'id': fields.Integer(description='ID файла'),
    'filename': fields.String(description='Имя файла'),
    'uploaded_at': fields.DateTime(description='Дата загрузки'),
    'is_owner': fields.Boolean(description='Владелец файла'),
    'is_public': fields.Boolean(description='Публичный доступ')
})

stats_model = api.model('Stats', {
    'mean': fields.Raw(description='Средние значения'),
    'median': fields.Raw(description='Медианные значения'),
    'correlation': fields.Raw(description='Матрица корреляций')
})

clean_response_model = api.model('CleanResponse', {
    'message': fields.String(description='Сообщение'),
    'id': fields.Integer(description='ID очищенного файла'),
    'filename': fields.String(description='Имя очищенного файла'),
    'stats': fields.Raw(description='Статистика очистки')
})

access_model = api.model('Access', {
    'is_public': fields.Boolean(required=True, description='Публичный доступ')
})

plot_params_model = api.model('PlotParams', {
    'file_id': fields.Integer(required=True, description='ID файла'),
    'plot_type': fields.String(required=True, description='Тип графика', enum=[
        'histogram', 'boxplot', 'scatter', 'line', 'area', 'pie', 
        'bar', 'barh', 'density', 'violin', 'heatmap', 'stacked', 'hexbin'
    ]),
    'x_column': fields.String(description='Столбец для оси X'),
    'y_column': fields.String(description='Столбец для оси Y')
})

# Регистрация пространств имен
api.add_namespace(auth_ns)
api.add_namespace(files_ns)
api.add_namespace(data_ns)

# Эндпоинты аутентификации
@auth_ns.route('/register')
class Register(Resource):
    @auth_ns.expect(register_model)
    @auth_ns.response(201, 'Успешная регистрация', user_model)
    @auth_ns.response(400, 'Ошибка валидации')
    @auth_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Регистрация нового пользователя"""
        try:
            data = request.get_json()
            
            if not data or not data.get('username') or not data.get('email') or not data.get('password'):
                return {"error": "Необходимо указать username, email и password"}, 400
            
            # Проверяем, существует ли пользователь
            if User.query.filter_by(username=data['username']).first():
                return {"error": "Пользователь с таким именем уже существует"}, 400
            
            if User.query.filter_by(email=data['email']).first():
                return {"error": "Пользователь с таким email уже существует"}, 400
            
            # Создаем нового пользователя
            new_user = User(
                username=data['username'],
                email=data['email']
            )
            new_user.set_password(data['password'])
            
            db.session.add(new_user)
            db.session.commit()
            
            return {
                "message": "Пользователь успешно зарегистрирован",
                "user": new_user.to_dict()
            }, 201
            
        except Exception as e:
            return {"error": str(e)}, 500

# Аутентификация пользователя
@auth_ns.route('/login')
class Login(Resource):
    @auth_ns.expect(login_model)
    @auth_ns.response(200, 'Успешный вход')
    @auth_ns.response(400, 'Ошибка валидации')
    @auth_ns.response(401, 'Неверные учетные данные')
    @auth_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Аутентификация пользователя"""
        try:
            data = request.get_json()
            
            if not data or not data.get('username') or not data.get('password'):
                return {"error": "Необходимо указать username и password"}, 400
            
            # Ищем пользователя
            user = User.query.filter_by(username=data['username']).first()
            
            if not user or not user.check_password(data['password']):
                return {"error": "Неверное имя пользователя или пароль"}, 401
            
            if not user.is_active:
                return {"error": "Аккаунт деактивирован"}, 401
            
            # Создаем токены
            access_token = create_access_token(identity=str(user.id))
            refresh_token = create_refresh_token(identity=str(user.id))
            
            # Сохраняем сессию в базе данных
            expires_at = datetime.utcnow() + timedelta(seconds=app.config['JWT_ACCESS_TOKEN_EXPIRES'])
            new_session = UserSession(
                user_id=user.id,
                token=access_token,
                expires_at=expires_at
            )
            
            db.session.add(new_session)
            db.session.commit()
            
            return {
                "message": "Успешный вход",
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": user.to_dict()
            }, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

# Обновление токена
@auth_ns.route('/refresh')
class Refresh(Resource):
    @jwt_required(refresh=True)
    @auth_ns.doc(security='Bearer Auth')
    @auth_ns.response(200, 'Токен обновлен')
    @auth_ns.response(401, 'Неавторизованный доступ')
    @auth_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Обновление access token"""
        try:
            current_user_id = get_jwt_identity()
            user = User.query.get(current_user_id)
            
            if not user or not user.is_active:
                return {"error": "Пользователь не найден или деактивирован"}, 401
            
            # Создаем новый access token
            new_access_token = create_access_token(identity=str(current_user_id))
            
            # Обновляем сессию в базе данных
            expires_at = datetime.utcnow() + timedelta(seconds=app.config['JWT_ACCESS_TOKEN_EXPIRES'])
            new_session = UserSession(
                user_id=current_user_id,
                token=new_access_token,
                expires_at=expires_at
            )
            
            db.session.add(new_session)
            db.session.commit()
            
            return {
                "access_token": new_access_token
            }, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

# Выход пользователя
@auth_ns.route('/logout')
class Logout(Resource):
    @jwt_required()
    @auth_ns.doc(security='Bearer Auth')
    @auth_ns.response(200, 'Успешный выход')
    @auth_ns.response(401, 'Неавторизованный доступ')
    @auth_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Выход из системы"""
        try:
            # Получаем токен из запроса
            jwt_token = get_jwt()
            jti = jwt_token['jti']
            
            # Помечаем сессию как отозванную
            session = UserSession.query.filter_by(token=jti).first()
            if session:
                session.is_revoked = True
                db.session.commit()
            
            return {"message": "Успешный выход"}, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

# Получение информации о текущем пользователе
@auth_ns.route('/me')
class CurrentUser(Resource):
    @jwt_required()
    @auth_ns.doc(security='Bearer Auth')
    @auth_ns.response(200, 'Успешный запрос', user_model)
    @auth_ns.response(401, 'Неавторизованный доступ')
    @auth_ns.response(404, 'Пользователь не найден')
    @auth_ns.response(500, 'Внутренняя ошибка сервера')
    def get(self):
        """Получение информации о текущем пользователе"""
        try:
            current_user_id = int(get_jwt_identity())
            user = User.query.get(current_user_id)
            
            if not user:
                return {"error": "Пользователь не найден"}, 404
            
            return {"user": user.to_dict()}, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

# Эндпоинт для очистки данных
@data_ns.route('/clean')
class Clean(Resource):
    @jwt_required()
    @data_ns.doc(security='Bearer Auth')
    @data_ns.param('file_id', 'ID файла', required=True)
    @data_ns.response(200, 'Данные успешно очищены', clean_response_model)
    @data_ns.response(400, 'Ошибка валидации')
    @data_ns.response(403, 'Доступ запрещен')
    @data_ns.response(404, 'Файл не найден')
    @data_ns.response(500, 'Внутренняя ошибка сервера')
    @cache_response(clean_cache)
    def get(self):
        """Очистка данных в файле"""
        try:
            current_user_id = int(get_jwt_identity())
            file_id = request.args.get("file_id")
            
            if not file_id:
                return {"error": "Параметр file_id обязателен"}, 400
            
            # Проверяем права доступа
            has_access, message = check_file_access(current_user_id, file_id)
            if not has_access:
                return {"error": message}, 403
            
            file_record = UploadedFile.query.get(file_id)
            if not file_record:
                return {"error": "Файл не найден"}, 404
            
            # Читаем файл
            df = read_file(file_record.data, file_record.filename)
            
            # Очищаем данные
            df_cleaned, stats = clean_dataframe(df)
            
            # Сохраняем очищенный файл
            cleaned_filename = f"cleaned_{file_record.filename}"
            
            # Определяем формат сохранения по расширению
            extension = file_record.filename.rsplit('.', 1)[1].lower() if '.' in file_record.filename else 'csv'
            
            # Сохраняем в буфер
            buffer = io.BytesIO()
            if extension == 'csv':
                df_cleaned.to_csv(buffer, index=False)
                mimetype = 'text/csv'
            elif extension in ['xlsx', 'xls']:
                df_cleaned.to_excel(buffer, index=False, engine='openpyxl')
                mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            else:
                return {"error": "Неподдерживаемый формат файла"}, 400
            
            buffer.seek(0)
            
            # Создаем новую запись в базе для очищенного файла
            new_file = UploadedFile(
                filename=cleaned_filename,
                data=buffer.getvalue(),
                user_id=current_user_id,
                is_public=file_record.is_public
            )
            db.session.add(new_file)
            db.session.commit()
            
            # Возвращаем результат
            return {
                "message": "Данные успешно очищены",
                "id": new_file.id,
                "filename": new_file.filename,
                "stats": stats
            }, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

# Эндпоинт для построения графиков
@data_ns.route('/plot')
class Plot(Resource):
    @jwt_required()
    @data_ns.doc(security='Bearer Auth')
    @data_ns.param('file_id', 'ID файла', required=True)
    @data_ns.param('plot_type', 'Тип графика', required=True)
    @data_ns.param('x_column', 'Столбец для оси X')
    @data_ns.param('y_column', 'Столбец для оси Y')
    @data_ns.response(200, 'Изображение графика')
    @data_ns.response(400, 'Ошибка валидации')
    @data_ns.response(403, 'Доступ запрещен')
    @data_ns.response(404, 'Файл не найден')
    @data_ns.response(500, 'Внутренняя ошибка сервера')
    def get(self):  # Убрали декоратор cache_response
        """Генерация графика по данным"""
        try:
            current_user_id = int(get_jwt_identity())
            file_id = request.args.get("file_id")
            plot_type = request.args.get("plot_type", "histogram")
            x_column = request.args.get("x_column")
            y_column = request.args.get("y_column")
            
            if not file_id:
                return {"error": "Параметр file_id обязателен"}, 400
            
            # Проверяем права доступа
            has_access, message = check_file_access(current_user_id, file_id)
            if not has_access:
                return {"error": message}, 403
            
            file_record = UploadedFile.query.get(file_id)
            if not file_record:
                return {"error": "Файл не найден"}, 404
            
            # Читаем файл
            df = read_file(file_record.data, file_record.filename)
            
            # Генерируем график и получаем байты изображения
            image_bytes = create_plot(df, x_column, y_column, plot_type)
            
            # Создаем ответ с байтами изображения
            return send_file(
                io.BytesIO(image_bytes),
                mimetype='image/png',
                as_attachment=False
            )
            
        except ValueError as e:
            return {"error": str(e)}, 400
        except Exception as e:
            return {"error": str(e)}, 500

# Вспомогательная функция для проверки прав доступа к файлу
def check_file_access(user_id, file_id, require_owner=False):
    if isinstance(user_id, str):
        user_id=int(user_id)
    file = UploadedFile.query.get(file_id)
    
    if not file:
        return False, "Файл не найден"
    
    # Проверяем, является ли пользователь владельцем
    if file.user_id == user_id:
        return True, "Владелец"
    
    # Проверяем, является ли файл публичным
    if file.is_public and not require_owner:
        return True, "Публичный доступ"
    
    # Здесь можно добавить дополнительную логику проверки прав доступа
    # Например, проверку shared access
    
    return False, "Доступ запрещен"

# Модифицируем эндпоинт загрузки файла
@files_ns.route('/upload')
class Upload(Resource):
    @jwt_required()
    @files_ns.doc(security='Bearer Auth')
    @files_ns.response(200, 'Файл успешно загружен')
    @files_ns.response(400, 'Файл не предоставлен')
    @files_ns.response(415, 'Неподдерживаемый формат файла')
    @files_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Загрузка файла на сервер"""
        try:
            current_user_id = int(get_jwt_identity())
            
            if "file" not in request.files:
                raise BadRequest("Файл не предоставлен")
            
            file = request.files["file"]
            if file.filename == "":
                raise BadRequest("Файл не выбран")
            
            if not allowed_file(file.filename):
                raise UnsupportedMediaType("Тип файла не поддерживается. "
                                          "Поддерживаются только CSV и Excel файлы.")
            
            file_data = file.read()
            new_file = UploadedFile(
                filename=file.filename, 
                data=file_data,
                user_id=current_user_id
            )
            db.session.add(new_file)
            db.session.commit()
            
            return {
                "message": "Файл успешно загружен", 
                "id": new_file.id,
                "filename": new_file.filename
            }
            
        except Exception as e:
            return {"error": str(e)}, 500

@files_ns.route('')
class FileList(Resource):
    @jwt_required()
    @files_ns.doc(security='Bearer Auth')
    @files_ns.response(200, 'Успешный запрос', [file_model])
    @files_ns.response(500, 'Внутренняя ошибка сервера')
    def get(self):
        """Получение списка файлов пользователя"""
        try:
            current_user_id = int(get_jwt_identity())
            
            # Получаем файлы пользователя и публичные файлы
            files = UploadedFile.query.filter(
                (UploadedFile.user_id == current_user_id) | (UploadedFile.is_public == True)
            ).all()
            
            result = []
            for f in files:
                is_owner = f.user_id == current_user_id
                result.append({
                    "id": f.id, 
                    "filename": f.filename, 
                    "uploaded_at": f.uploaded_at.isoformat() if f.uploaded_at else None,
                    "is_owner": is_owner,
                    "is_public": f.is_public
                })
            
            return result
            
        except Exception as e:
            return {"error": str(e)}, 500

@files_ns.route('/<int:file_id>/access')
@files_ns.param('file_id', 'ID файла')
class FileAccess(Resource):
    @jwt_required()
    @files_ns.doc(security='Bearer Auth')
    @files_ns.expect(access_model)
    @files_ns.response(200, 'Настройки доступа обновлены')
    @files_ns.response(400, 'Ошибка валидации')
    @files_ns.response(403, 'Доступ запрещен')
    @files_ns.response(404, 'Файл не найден')
    @files_ns.response(500, 'Внутренняя ошибка сервера')
    def put(self, file_id):
        """Изменение настроек доступа к файлу"""
        try:
            current_user_id = int(get_jwt_identity())
            
            # Проверяем, является ли пользователь владельцем файла
            file = UploadedFile.query.get(file_id)
            if not file:
                return {"error": "Файл не найден"}, 404
            
            if file.user_id != current_user_id:
                return {"error": "Только владелец может изменять настройки доступа"}, 403
            
            data = request.get_json()
            if not data or 'is_public' not in data:
                return {"error": "Необходимо указать is_public"}, 400
            
            file.is_public = bool(data['is_public'])
            db.session.commit()
            
            return {
                "message": "Настройки доступа обновлены",
                "is_public": file.is_public
            }, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

@files_ns.route('/download/<int:file_id>')
@files_ns.param('file_id', 'ID файла')
class Download(Resource):
    @jwt_required()
    @files_ns.doc(security='Bearer Auth')
    @files_ns.response(200, 'Файл для скачивания')
    @files_ns.response(403, 'Доступ запрещен')
    @files_ns.response(404, 'Файл не найден')
    @files_ns.response(500, 'Внутренняя ошибка сервера')
    def get(self, file_id):
        """Скачивание файла"""
        try:
            current_user_id = int(get_jwt_identity())
            
            # Проверяем права доступа
            has_access, message = check_file_access(current_user_id, file_id)
            if not has_access:
                return {"error": message}, 403
            
            file_record = UploadedFile.query.get(file_id)
            if not file_record:
                return {"error": "Файл не найден"}, 404
            
            # Определяем MIME-тип по расширению файла
            filename = file_record.filename
            extension = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
            mimetype = {
                'csv': 'text/csv',
                'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'xls': 'application/vnd.ms-excel'
            }.get(extension, 'application/octet-stream')
            
            return send_file(
                io.BytesIO(file_record.data),
                mimetype=mimetype,
                as_attachment=True,
                download_name=filename
            )
            
        except Exception as e:
            return {"error": str(e)}, 500

# Модифицируем эндпоинт получения статистики
# Эндпоинты для работы с данными
@data_ns.route('/stats')
class Stats(Resource):
    @jwt_required()
    @data_ns.doc(security='Bearer Auth')
    @data_ns.param('file_id', 'ID файла', required=True)
    @data_ns.response(200, 'Успешный запрос', stats_model)
    @data_ns.response(400, 'Ошибка валидации')
    @data_ns.response(403, 'Доступ запрещен')
    @data_ns.response(404, 'Файл не найден')
    @data_ns.response(500, 'Внутренняя ошибка сервера')
    @cache_response(stats_cache)
    def get(self):
        """Получение статистики по файлу"""
        try:
            current_user_id = int(get_jwt_identity())
            file_id = request.args.get("file_id")
            
            if not file_id:
                raise BadRequest("Параметр file_id обязателен")
            
            # Проверяем права доступа
            has_access, message = check_file_access(current_user_id, file_id)
            if not has_access:
                return {"error": message}, 403
            
            file_record = UploadedFile.query.get(file_id)
            if not file_record:
                raise BadRequest("Файл не найден")
            
            # Проверяем, есть ли уже статистика для этого файла
            stats_record = DataStats.query.filter_by(file_id=file_id).first()
            if stats_record:
                return jsonify(stats_record.stats)
            
            # Чтение и анализ данных
            df = read_file(file_record.data, file_record.filename)
            stats = calculate_stats(df)
            
            # Сохранение статистики
            new_stats = DataStats(file_id=file_id, stats=stats)
            db.session.add(new_stats)
            db.session.commit()
            
            return stats
            
        except Exception as e:
            return {"error": str(e)}, 500

# Добавляем обработчик для проверки отозванных токенов
@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload["jti"]
    session = UserSession.query.filter_by(token=jti).first()
    return session and session.is_revoked

# Эндпоинт для очистки кэша (только для администраторов)
@data_ns.route('/clear_cache')
class ClearCache(Resource):
    @jwt_required()
    @data_ns.doc(security='Bearer Auth')
    @data_ns.response(200, 'Кэш очищен')
    @data_ns.response(403, 'Доступ запрещен')
    @data_ns.response(500, 'Внутренняя ошибка сервера')
    def post(self):
        """Очистка кэша сервера"""
        try:
            current_user_id = int(get_jwt_identity())
            user = User.query.get(current_user_id)
            
            if not user or not user.is_admin:
                return {"error": "Только администраторы могут очищать кэш"}, 403
            
            # Очищаем кэш
            stats_cache.clear()
            clean_cache.clear()
            plot_cache.clear()
            
            return {"message": "Кэш успешно очищен"}, 200
            
        except Exception as e:
            return {"error": str(e)}, 500

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)