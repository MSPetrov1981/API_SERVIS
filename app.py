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

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
bcrypt.init_app(app)
jwt = JWTManager(app)

# Регистрация пользователя
@app.route("/register", methods=["POST"])
def register():
    try:
        data = request.get_json()
        
        if not data or not data.get('username') or not data.get('email') or not data.get('password'):
            return jsonify({"error": "Необходимо указать username, email и password"}), 400
        
        # Проверяем, существует ли пользователь
        if User.query.filter_by(username=data['username']).first():
            return jsonify({"error": "Пользователь с таким именем уже существует"}), 400
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({"error": "Пользователь с таким email уже существует"}), 400
        
        # Создаем нового пользователя
        new_user = User(
            username=data['username'],
            email=data['email']
        )
        new_user.set_password(data['password'])
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({
            "message": "Пользователь успешно зарегистрирован",
            "user": new_user.to_dict()
        }), 201
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Аутентификация пользователя
@app.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        
        if not data or not data.get('username') or not data.get('password'):
            return jsonify({"error": "Необходимо указать username и password"}), 400
        
        # Ищем пользователя
        user = User.query.filter_by(username=data['username']).first()
        
        if not user or not user.check_password(data['password']):
            return jsonify({"error": "Неверное имя пользователя или пароль"}), 401
        
        if not user.is_active:
            return jsonify({"error": "Аккаунт деактивирован"}), 401
        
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
        
        return jsonify({
            "message": "Успешный вход",
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": {
                "id":user.id,
                "username":user.username,
                "email":user.email,
                "created_at": user.created_at.isoformat(),
                "is_admin":user.is_admin
            }
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Обновление токена
@app.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user or not user.is_active:
            return jsonify({"error": "Пользователь не найден или деактивирован"}), 401
        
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
        
        return jsonify({
            "access_token": new_access_token
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Выход пользователя
@app.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    try:
        # Получаем токен из запроса
        jwt_token = get_jwt()
        jti = jwt_token['jti']
        
        # Помечаем сессию как отозванную
        session = UserSession.query.filter_by(token=jti).first()
        if session:
            session.is_revoked = True
            db.session.commit()
        
        return jsonify({"message": "Успешный выход"}), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Получение информации о текущем пользователе
@app.route("/me", methods=["GET"])
@jwt_required()
def get_current_user():
    try:
        current_user_id = int(get_jwt_identity())
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({"error": "Пользователь не найден"}), 404
        
        return jsonify({"user": user.to_dict()}), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
# Эндпоинт для очистки данных
@app.route("/data/clean", methods=["GET"])
@jwt_required()
def clean_data():
    try:
        current_user_id = int(get_jwt_identity())
        file_id = request.args.get("file_id")
        
        if not file_id:
            return jsonify({"error": "Параметр file_id обязателен"}), 400
        
        # Проверяем права доступа
        has_access, message = check_file_access(current_user_id, file_id)
        if not has_access:
            return jsonify({"error": message}), 403
        
        file_record = UploadedFile.query.get(file_id)
        if not file_record:
            return jsonify({"error": "Файл не найден"}), 404
        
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
            return jsonify({"error": "Неподдерживаемый формат файла"}), 400
        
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
        return jsonify({
            "message": "Данные успешно очищены",
            "id": new_file.id,
            "filename": new_file.filename,
            "stats": stats
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Эндпоинт для построения графиков
@app.route("/data/plot", methods=["GET"])
@jwt_required()
def generate_plot():
    try:
        current_user_id = int(get_jwt_identity())
        file_id = request.args.get("file_id")
        plot_type = request.args.get("plot_type", "histogram")
        x_column = request.args.get("x_column")
        y_column = request.args.get("y_column")
        
        if not file_id:
            return jsonify({"error": "Параметр file_id обязателен"}), 400
        
        # Проверяем права доступа
        has_access, message = check_file_access(current_user_id, file_id)
        if not has_access:
            return jsonify({"error": message}), 403
        
        file_record = UploadedFile.query.get(file_id)
        if not file_record:
            return jsonify({"error": "Файл не найден"}), 404
        
        # Читаем файл
        df = read_file(file_record.data, file_record.filename)
        
        # Генерируем график
        plot_path = create_plot(df, x_column, y_column, plot_type)
        
        # Отправляем файл с графиком
        return send_file(plot_path, mimetype='image/png')
        
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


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
@app.route("/upload", methods=["POST"])
@jwt_required()
def upload_file():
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
        
        return jsonify({
            "message": "Файл успешно загружен", 
            "id": new_file.id,
            "filename": new_file.filename
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Модифицируем эндпоинт получения статистики
@app.route("/data/stats", methods=["GET"])
@jwt_required()
def get_stats():
    try:
        current_user_id = int(get_jwt_identity())
        file_id = request.args.get("file_id")
        
        if not file_id:
            raise BadRequest("Параметр file_id обязателен")
        
        # Проверяем права доступа
        has_access, message = check_file_access(current_user_id, file_id)
        if not has_access:
            return jsonify({"error": message}), 403
        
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
        
        return jsonify(stats)
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Модифицируем остальные эндпоинты аналогичным образом...
# Эндпоинт для скачивания файла
@app.route("/download/<int:file_id>", methods=["GET"])
@jwt_required()
def download_file(file_id):
    try:
        current_user_id = int(get_jwt_identity())
        
        # Проверяем права доступа
        has_access, message = check_file_access(current_user_id, file_id)
        if not has_access:
            return jsonify({"error": message}), 403
        
        file_record = UploadedFile.query.get(file_id)
        if not file_record:
            return jsonify({"error": "Файл не найден"}), 404
        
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
        return jsonify({"error": str(e)}), 500



# Эндпоинт для получения списка файлов (только файлы пользователя)
@app.route("/files", methods=["GET"])
@jwt_required()
def list_files():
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
                "uploaded_at": f.uploaded_at,
                "is_owner": is_owner,
                "is_public": f.is_public
            })
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Эндпоинт для изменения настроек доступа к файлу
@app.route("/files/<int:file_id>/access", methods=["PUT"])
@jwt_required()
def update_file_access(file_id):
    try:
        current_user_id = int(get_jwt_identity())
        
        # Проверяем, является ли пользователь владельцем файла
        file = UploadedFile.query.get(file_id)
        if not file:
            return jsonify({"error": "Файл не найден"}), 404
        
        if file.user_id != current_user_id:
            return jsonify({"error": "Только владелец может изменять настройки доступа"}), 403
        
        data = request.get_json()
        if not data or 'is_public' not in data:
            return jsonify({"error": "Необходимо указать is_public"}), 400
        
        file.is_public = bool(data['is_public'])
        db.session.commit()
        
        return jsonify({
            "message": "Настройки доступа обновлены",
            "is_public": file.is_public
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Добавляем обработчик для проверки отозванных токенов
@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload["jti"]
    session = UserSession.query.filter_by(token=jti).first()
    return session and session.is_revoked

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)