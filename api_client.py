import requests
import json
import os
import hashlib
import pickle

BASE_URL = "http://localhost:5000"

# Глобальные переменные для хранения токенов
access_token = None
refresh_token = None

# Кэш для хранения результатов
stats_cache = {}
clean_cache = {}
plot_cache = {}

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
        # Генерируем ключ для кэша
        cache_key = hashlib.md5(f"stats_{file_id}".encode()).hexdigest()
        
        # Проверяем, есть ли результат в кэше
        if cache_key in stats_cache:
            print(f"Returning cached stats for file {file_id}")
            from requests.models import Response
            cached_response = Response()
            cached_response.status_code = 200
            cached_response._content = json.dumps(stats_cache[cache_key]).encode()
            return cached_response
        
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/data/stats?file_id={file_id}"
        )
        
        # Сохраняем результат в кэш, если запрос успешен
        if response.status_code == 200:
            stats_cache[cache_key] = response.json()
        
        return response
    except Exception as e:
        raise e

def clean_data_api(file_id):
    try:
        # Генерируем ключ для кэша
        cache_key = hashlib.md5(f"clean_{file_id}".encode()).hexdigest()
        
        # Проверяем, есть ли результат в кэше
        if cache_key in clean_cache:
            print(f"Returning cached clean result for file {file_id}")
            from requests.models import Response
            cached_response = Response()
            cached_response.status_code = 200
            cached_response._content = json.dumps(clean_cache[cache_key]).encode()
            return cached_response
        
        response = make_authenticated_request(
            requests.get, f"{BASE_URL}/data/clean?file_id={file_id}"
        )
        
        # Сохраняем результат в кэш, если запрос успешен
        if response.status_code == 200:
            clean_cache[cache_key] = response.json()
        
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
        # Генерируем ключ для кэша
        params_str = f"plot_{file_id}_{x_column}_{y_column}_{plot_type}"
        cache_key = hashlib.md5(params_str.encode()).hexdigest()
        
        # Проверяем, есть ли результат в кэше
        if cache_key in plot_cache:
            print(f"Returning cached plot for {params_str}")
            from requests.models import Response
            cached_response = Response()
            cached_response.status_code = 200
            cached_response._content = plot_cache[cache_key]
            cached_response.headers['Content-Type'] = 'image/png'
            return cached_response
        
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
        
        # Сохраняем результат в кэш, если запрос успешен
        if response.status_code == 200 and response.content:
            plot_cache[cache_key] = response.content
        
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

# Функция для очистки кэша
def clear_cache():
    global stats_cache, clean_cache, plot_cache
    stats_cache = {}
    clean_cache = {}
    plot_cache = {}
    print("Cache cleared")

# Функция для сохранения кэша на диск
def save_cache_to_disk():
    cache_data = {
        'stats_cache': stats_cache,
        'clean_cache': clean_cache,
        'plot_cache': plot_cache
    }
    
    with open('api_cache.pkl', 'wb') as f:
        pickle.dump(cache_data, f)
    
    print("Cache saved to disk")

# Функция для загрузки кэша с диска
def load_cache_from_disk():
    global stats_cache, clean_cache, plot_cache
    
    try:
        with open('api_cache.pkl', 'rb') as f:
            cache_data = pickle.load(f)
        
        stats_cache = cache_data.get('stats_cache', {})
        clean_cache = cache_data.get('clean_cache', {})
        plot_cache = cache_data.get('plot_cache', {})
        
        print("Cache loaded from disk")
    except FileNotFoundError:
        print("No cache file found")