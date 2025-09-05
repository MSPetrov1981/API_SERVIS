# Вспомогательные функции, которые могут использоваться в нескольких модулях
import pandas as pd
import io

def read_file_from_response(response, filename):
    """Чтение файла из ответа API"""
    extension = filename.split('.')[-1].lower()
    
    if extension == 'csv':
        return pd.read_csv(io.BytesIO(response.content))
    elif extension == 'xlsx':
        return pd.read_excel(io.BytesIO(response.content))
    else:
        raise ValueError("Неподдерживаемый формат файла")