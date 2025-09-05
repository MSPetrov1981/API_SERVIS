from flask import Flask, request, jsonify, send_file
from werkzeug.exceptions import BadRequest, UnsupportedMediaType
from models import db, UploadedFile, DataStats
from utils import allowed_file, read_file, calculate_stats, clean_dataframe, create_plot, create_multiple_plots
from config import Config
import io
import zipfile

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        raise BadRequest('Файл не предоставлен')
    
    file = request.files['file']
    if file.filename == '':
        raise BadRequest('Файл не выбран')
    
    if not allowed_file(file.filename):
        raise UnsupportedMediaType('Тип файла не поддерживается. Поддерживаются только CSV и Excel файлы.')
    
    file_data = file.read()
    new_file = UploadedFile(filename=file.filename, data=file_data)
    db.session.add(new_file)
    db.session.commit()
    
    return jsonify({
        'message': 'Файл успешно загружен', 
        'id': new_file.id,
        'filename': new_file.filename
    })

@app.route('/data/stats', methods=['GET'])
def get_stats():
    file_id = request.args.get('file_id')
    if not file_id:
        raise BadRequest('Параметр file_id обязателен')
    
    file_record = UploadedFile.query.get(file_id)
    if not file_record:
        raise BadRequest('Файл не найден')
    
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

@app.route('/data/clean', methods=['GET'])
def clean_data():
    file_id = request.args.get('file_id')
    if not file_id:
        raise BadRequest('Параметр file_id обязателен')
    
    file_record = UploadedFile.query.get(file_id)
    if not file_record:
        raise BadRequest('Файл не найден')
    
    df = read_file(file_record.data, file_record.filename)
    df_cleaned = clean_dataframe(df)
    
    # Сохранение очищенных данных
    cleaned_filename = f"cleaned_{file_record.filename}"
    cleaned_data = df_to_bytes(df_cleaned, cleaned_filename)
    
    new_file = UploadedFile(filename=cleaned_filename, data=cleaned_data)
    db.session.add(new_file)
    db.session.commit()
    
    return jsonify({
        'message': 'Данные успешно очищены', 
        'id': new_file.id,
        'filename': new_file.filename
    })

@app.route('/data/plot', methods=['GET'])
def plot_data():
    file_id = request.args.get('file_id')
    column = request.args.get('column')
    plot_type = request.args.get('plot_type', 'histogram')
    
    if not file_id or not column:
        raise BadRequest('Параметры file_id и column обязательны')
    
    file_record = UploadedFile.query.get(file_id)
    if not file_record:
        raise BadRequest('Файл не найден')
    
    df = read_file(file_record.data, file_record.filename)
    if column not in df.columns:
        raise BadRequest('Столбец не найден в данных')
    
    # Построение графика
    plot_path = create_plot(df, column, plot_type)
    
    return send_file(plot_path, mimetype='image/png')

@app.route('/data/plots', methods=['GET'])
def plot_multiple_data():
    file_id = request.args.get('file_id')
    columns = request.args.getlist('columns')
    plot_type = request.args.get('plot_type', 'histogram')
    
    if not file_id or not columns:
        raise BadRequest('Параметры file_id и columns обязательны')
    
    file_record = UploadedFile.query.get(file_id)
    if not file_record:
        raise BadRequest('Файл не найден')
    
    df = read_file(file_record.data, file_record.filename)
    
    # Проверяем, что все столбцы существуют
    for column in columns:
        if column not in df.columns:
            raise BadRequest(f'Столбец {column} не найден в данных')
    
    # Создаем ZIP-архив с графиками
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for column in columns:
            plot_path = create_plot(df, column, plot_type)
            zip_file.write(plot_path, f'plot_{column}_{plot_type}.png')
    
    zip_buffer.seek(0)
    
    return send_file(
        zip_buffer,
        as_attachment=True,
        download_name=f'plots_{file_id}.zip',
        mimetype='application/zip'
    )

@app.route('/files', methods=['GET'])
def list_files():
    files = UploadedFile.query.all()
    result = [{'id': f.id, 'filename': f.filename, 'uploaded_at': f.uploaded_at} for f in files]
    return jsonify(result)

@app.route('/download/<int:file_id>', methods=['GET'])
def download_file(file_id):
    file_record = UploadedFile.query.get(file_id)
    if not file_record:
        raise BadRequest('Файл не найден')
    
    return send_file(
        io.BytesIO(file_record.data),
        as_attachment=True,
        download_name=file_record.filename
    )

# Вспомогательные функции
def df_to_bytes(df, filename):
    extension = filename.rsplit('.', 1)[1].lower()
    buffer = io.BytesIO()
    if extension == 'csv':
        df.to_csv(buffer, index=False)
    elif extension == 'xlsx':
        df.to_excel(buffer, index=False)
    buffer.seek(0)
    return buffer.getvalue()

# Обработка ошибок
@app.errorhandler(BadRequest)
def handle_bad_request(e):
    return jsonify(error=str(e)), 400

@app.errorhandler(UnsupportedMediaType)
def handle_unsupported_media_type(e):
    return jsonify(error=str(e)), 415

@app.errorhandler(404)
def handle_not_found(e):
    return jsonify(error='Ресурс не найден'), 404

@app.errorhandler(500)
def handle_server_error(e):
    return jsonify(error='Внутренняя ошибка сервера'), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)