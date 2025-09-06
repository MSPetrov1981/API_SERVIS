import requests

BASE_URL = "http://localhost:5000"

def upload_file_api(file_path):
    try:
        with open(file_path, 'rb') as f:
            files = {'file': f}
            response = requests.post(f"{BASE_URL}/upload", files=files)
        return response
    except Exception as e:
        raise e

def get_files_api():
    try:
        response = requests.get(f"{BASE_URL}/files")
        return response
    except Exception as e:
        raise e

def get_stats_api(file_id):
    try:
        response = requests.get(f"{BASE_URL}/data/stats?file_id={file_id}")
        return response
    except Exception as e:
        raise e

def clean_data_api(file_id):
    try:
        response = requests.get(f"{BASE_URL}/data/clean?file_id={file_id}")
        return response
    except Exception as e:
        raise e

def download_file_api(file_id):
    try:
        response = requests.get(f"{BASE_URL}/download/{file_id}")
        return response
    except Exception as e:
        raise e

def get_plot_api(file_id, column, plot_type):
    try:
        response = requests.get(f"{BASE_URL}/data/plot?file_id={file_id}&column={column}&plot_type={plot_type}")
        return response
    except Exception as e:
        raise e

def get_plots_api(file_id, columns, plot_type):
    try:
        params = {
            'file_id': file_id,
            'plot_type': plot_type
        }
        # Добавляем каждый столбец как отдельный параметр
        for column in columns:
            params['columns'] = column
        response = requests.get(f"{BASE_URL}/data/plots", params=params)
        return response
    except Exception as e:
        raise e