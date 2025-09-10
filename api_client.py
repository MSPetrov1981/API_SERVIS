# api_client.py - обновление путей API
import requests
import json
import os

BASE_URL = "http://localhost:5000"

# Глобальные переменные для хранения токенов
access_token = None
refresh_token = None

def set_tokens(new_access_token, new_refresh_token):
    global access_token, refresh_token
    access_token = new_access_token
    refresh_token = new_refresh_token
    print(f"Tokens set: access_token={new_access_token}, refresh_token={new_refresh_token}")

def get_auth_headers():
    global access_token
    if access_token:
        return {"Authorization": f"Bearer {access_token}"}
    return {}

def refresh_access_token():
    global refresh_token
    if not refresh_token:
        return False
    
    try:
        response = requests.post(
            f"{BASE_URL}/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"}
        )
        
        if response.status_code == 200:
            data = response.json()
            set_tokens(data['access_token'], refresh_token)
            return True
    except:
        pass
    
    return False

def make_authenticated_request(method, url, **kwargs):
    # Добавляем заголовок авторизации
    headers = kwargs.get('headers', {})
    auth_headers = get_auth_headers()
    headers.update(auth_headers)
    kwargs['headers'] = headers

    print(f"Making request to {url} with headers: {headers}")  # Отладочная информация
    
    # Выполняем запрос
    response = method(url, **kwargs)
    
    # Если токен истек, пытаемся обновить его и повторить запрос
    if response.status_code == 401 and refresh_access_token():
        headers = kwargs.get('headers', {})
        headers.update(get_auth_headers())
        kwargs['headers'] = headers
        response = method(url, **kwargs)
    
    return response

# Функции аутентификации
def register_api(username, email, password):
    try:
        data = {
            "username": username,
            "email": email,
            "password": password
        }
        response = requests.post(f"{BASE_URL}/auth/register", json=data)
        print(f"Register response: {response.status_code} {response.text}")  # Отладочная информация

        return response
    except Exception as e:
        print(f"Register exception: {str(e)}")  # Отладочная информация
        raise e

def login_api(username, password):
    try:
        data = {
            "username": username,
            "password": password
        }
        response = requests.post(f"{BASE_URL}/auth/login", json=data)
        
        if response.status_code == 200:
            data = response.json()
            set_tokens(data['access_token'], data['refresh_token'])
        
            return response
        else:
            return response
    except Exception as e:
        raise e

def logout_api():
    try:
        response = make_authenticated_request(
            requests.post, f"{BASE_URL}/auth/logout"
        )
        
        if response.status_code == 200:
            set_tokens(None, None)
        
        return response
    except Exception as e:
        raise e

def get_current_user_api():
    try:
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/auth/me"
        )
        return response
    except Exception as e:
        raise e

def upload_file_api(file_path):
    try:
        with open(file_path, "rb") as f:
            files = {"file":(os.path.basename(file_path), f)}
            response = make_authenticated_request(
                requests.post, f"{BASE_URL}/files/upload", files=files
            )
        return response
    except Exception as e:
        print(f"Upload error: {str(e)}")
        # Создаем mock response для обработки ошибок
        from requests.models import Response
        mock_response = Response()
        mock_response.status_code = 500
        mock_response._content = json.dumps({"error": str(e)}).encode()
        return mock_response
        

def get_files_api():
    try:
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/files"
        )
        return response
    except Exception as e:
        raise e

def get_stats_api(file_id):
    try:
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/data/stats?file_id={file_id}"
        )
        return response
    except Exception as e:
        raise e

def clean_data_api(file_id):
    try:
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/data/clean?file_id={file_id}"
        )
        return response
    except Exception as e:
        raise e

def download_file_api(file_id):
    try:
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/files/download/{file_id}"
        )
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
            
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/data/plot", params=params
        )
        return response
    except Exception as e:
        raise e

def update_file_access_api(file_id, is_public):
    try:
        data = {"is_public": is_public}
        response = make_authenticated_request(
            requests.put, f"{BASE_URL}/files/{file_id}/access", json=data
        )
        return response
    except Exception as e:
        raise e