import requests


BASE_URL = "http://localhost:5000"


def upload_file_api(file_path):
    try:
        with open(file_path, "rb") as f:
            files = {"file": f}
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


def get_plot_api(file_id, x_column=None, y_column=None, plot_type="histogram"):
    try:
        params = {
            "file_id": file_id,
            "plot_type": plot_type
        }
        
        if x_column:
            params["x_column"] = x_column
        if y_column:
            params["y_column"] = y_column
            
        response = requests.get(f"{BASE_URL}/data/plot", params=params)
        return response
    except Exception as e:
        raise e


def get_plots_api(file_id, columns, plot_type):
    try:
        # Формируем параметры для нескольких графиков
        params = {
            "file_id": file_id,
            "plot_type": plot_type
        }
        
        # Добавляем столбцы как отдельные параметры
        for i, column in enumerate(columns):
            params[f"columns[{i}]"] = column
            
        response = requests.get(f"{BASE_URL}/data/plot", params=params)
        return response
    except Exception as e:
        raise e