import io
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Используем бэкенд, не требующий GUI
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
import hashlib
import functools
import time

# Кэш для хранения результатов графиков
plot_cache = {}
CACHE_EXPIRY = 3600  # 1 час в секундах

def allowed_file(filename):
    return "." in filename and \
           filename.rsplit(".", 1)[1].lower() in {"csv", "xlsx", "xls"}

def read_file(file_data, filename):
    extension = filename.rsplit(".", 1)[1].lower()
    try:
        if extension == "csv":
            return pd.read_csv(io.BytesIO(file_data))
        elif extension == "xlsx":
            return pd.read_excel(io.BytesIO(file_data), engine="openpyxl")
        elif extension == "xls":
            return pd.read_excel(io.BytesIO(file_data), engine="xlrd")
    except Exception as e:
        raise ValueError(f"Ошибка при чтении файла {filename}: {str(e)}")

def read_file_from_response(response, filename):
    """Чтение файла из ответа API"""
    extension = filename.split(".")[-1].lower()
    
    if extension == "csv":
        return pd.read_csv(io.BytesIO(response.content))
    elif extension == "xlsx":
        return pd.read_excel(io.BytesIO(response.content))
    elif extension == "xls":
        return pd.read_excel(io.BytesIO(response.content), engine="xlrd")
    else:
        raise ValueError("Неподдерживаемый формат файла")

def calculate_stats(df):
    numeric_df = df.select_dtypes(include=["number"])
    stats = {
        "mean": numeric_df.mean().to_dict(),
        "median": numeric_df.median().to_dict(),
        "correlation": numeric_df.corr().to_dict()
    }
    return stats

def clean_dataframe(df):
    # Сохраняем исходное количество строк
    original_count = len(df)
    
    # Удаляем дубликаты и считаем количество удаленных
    df_cleaned = df.drop_duplicates()
    duplicates_removed = original_count - len(df_cleaned)
    
    # Считаем пропущенные значения до заполнения
    missing_before = df_cleaned.isnull().sum().to_dict()
    
    # Заполнение пропущенных значений
    for column in df_cleaned.columns:
        if df_cleaned[column].dtype in ["int64", "float64"]:
            df_cleaned[column] = df_cleaned[column].fillna(df_cleaned[column].mean())
        else:
            mode_result = df_cleaned[column].mode()
            if not mode_result.empty:
                df_cleaned[column] = df_cleaned[column].fillna(mode_result[0])
            else:
                df_cleaned[column] = df_cleaned[column].fillna("Unknow")
    
    # Считаем пропущенные значения после заполнения
    missing_after = df_cleaned.isnull().sum().to_dict()
    
    # Вычисляем количество заполненных пропусков для каждого столбца
    missing_filled = {}
    for col in missing_before:
        missing_filled[col] = missing_before[col] - missing_after[col]
    
    # Общее количество заполненных пропусков
    total_missing_filled = sum(missing_filled.values())
    
    # Собираем статистику
    stats = {
        "original_count": original_count,
        "final_count": len(df_cleaned),
        "duplicates_removed": duplicates_removed,
        "missing_filled": missing_filled,
        "total_missing_filled": total_missing_filled,
        "remaining_missing": missing_after
    }
    
    return df_cleaned, stats

def format_large_number(x, pos):
    """Форматирование больших чисел для подписей на графиках"""
    if x >= 1e6:
        return f"{x/1e6:.1f}M"
    elif x >= 1e3:
        return f"{x/1e3:.1f}K"
    else:
        return f"{x:.0f}"

# Декоратор для кэширования результатов графиков
def cache_plot_result(func):
    @functools.wraps(func)
    def wrapper(df, x_column, y_column, plot_type="histogram"):
        # Генерируем ключ кэша на основе параметров
        params_str = f"{hashlib.md5(pd.util.hash_pandas_object(df).values.tobytes()).hexdigest()}_{x_column}_{y_column}_{plot_type}"
        cache_key = hashlib.md5(params_str.encode()).hexdigest()
        
        # Проверяем, есть ли результат в кэше и не истек ли он
        if cache_key in plot_cache:
            cached_data, timestamp = plot_cache[cache_key]
            if time.time() - timestamp < CACHE_EXPIRY:
                print(f"Returning cached plot for {plot_type}")
                return cached_data
        
        # Вызываем оригинальную функцию
        result = func(df, x_column, y_column, plot_type)
        
        # Сохраняем результат в кэш
        plot_cache[cache_key] = (result, time.time())
        
        return result
    return wrapper

@cache_plot_result
def create_plot(df, x_column, y_column, plot_type="histogram"):
    plt.figure(figsize=(12, 8))  # Увеличиваем размер для лучшей читаемости

    # Определяем типы графиков, требующие специальной обработки
    if plot_type == "histogram":
        if not y_column:
            raise ValueError("Для гистограммы необходимо указать столбец с значениями")
        counts, bins, patches = plt.hist(df[y_column].dropna(), bins=30, 
                                        edgecolor="black", alpha=0.7)
        plt.title(f"Гистограмма: {y_column}", fontsize=14, fontweight="bold")
        plt.xlabel(y_column, fontsize=12)
        plt.ylabel("Частота", fontsize=12)
        
        # Добавляем подписи значений на столбцы
        bin_centers = 0.5 * (bins[:-1] + bins[1:])
        for count, x in zip(counts, bin_centers):
            if count > 0:
                plt.text(x, count + max(counts)*0.01, str(int(count)), 
                        ha="center", va="bottom", fontsize=9)
        
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "boxplot":
        if not y_column:
            raise ValueError("Для ящика с усами необходимо указать столбец с значениями")
        boxplot = plt.boxplot(df[y_column].dropna(), patch_artist=True)
        plt.title(f"Ящик с усами: {y_column}", fontsize=14, fontweight="bold")
        plt.ylabel(y_column, fontsize=12)
        
        # Добавляем подписи для выбросов и квартилей
        stats = df[y_column].describe()
        plt.text(0.7, 0.9, f"Медиана: {stats['50%']:.2f}", 
                transform=plt.gca().transAxes, 
                bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.5))
        
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "scatter":
        if not x_column or not y_column:
            raise ValueError("Для точечной диаграммы необходимо указать оба столбца: X и Y")
        scatter = plt.scatter(df[x_column], df[y_column], alpha=0.6, s=50)
        plt.title(f"Точечная диаграмма: {x_column} vs {y_column}", 
                 fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel(y_column, fontsize=12)
        
        # Добавляем линию тренда
        z = np.polyfit(df[x_column], df[y_column], 1)
        p = np.poly1d(z)
        plt.plot(df[x_column], p(df[x_column]), "r--", alpha=0.8, 
                label="Линия тренда")
        plt.legend()
        
        plt.grid(True, alpha=0.3)
            
    elif plot_type == "line":
        if not x_column or not y_column:
            raise ValueError("Для линейного графика необходимо указать оба столбца: X и Y")
        plt.plot(df[x_column], df[y_column], marker="o", linestyle="-", 
                linewidth=2, markersize=4)
        plt.title(f"Линейный график: {x_column} vs {y_column}", 
                 fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel(y_column, fontsize=12)
        
        # Добавляем подписи к точкам
        for i, (x, y) in enumerate(zip(df[x_column], df[y_column])):
            if i % max(1, len(df) // 10) == 0:  # Подписываем каждую 10-ю точку
                plt.annotate(f"{y:.1f}", (x, y), textcoords="offset points", 
                            xytext=(0, 10), ha="center", fontsize=8)
        
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "area":
        if not x_column or not y_column:
            raise ValueError("Для зоны заполнения необходимо указать оба столбца: X и Y")
        plt.fill_between(df[x_column], df[y_column], alpha=0.5)
        plt.title(f"Зона заполнения: {x_column} vs {y_column}", 
                 fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel(y_column, fontsize=12)
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "pie":
        if not y_column:
            raise ValueError("Для круговой диаграммы необходимо указать столбец с значениями")
        value_counts = df[y_column].value_counts().head(8)  # Ограничиваем до 8 категорий
        wedges, texts, autotexts = plt.pie(value_counts.values, 
                                          labels=value_counts.index, 
                                          autopct="%1.1f%%", startangle=90)
        plt.title(f"Круговая диаграмма: {y_column}", fontsize=14, fontweight="bold")
        
        # Делаем подписи более читаемыми
        for autotext in autotexts:
            autotext.set_color("white")
            autotext.set_fontweight("bold")
        
        # Добавляем легенду
        plt.legend(wedges, value_counts.index, title="Категории", 
                  loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
        
    elif plot_type == "bar":
        if not x_column or not y_column:
            raise ValueError("Для столбчатой диаграммы необходимо указать оба столбца: X и Y")
        bars = plt.bar(df[x_column], df[y_column], alpha=0.7, edgecolor="black")
        plt.title(f"Столбчатая диаграмма: {x_column} vs {y_column}", 
                 fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel(y_column, fontsize=12)
        
        # Добавляем подписи значений на столбцы
        for bar in bars:
            height = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2., height + max(df[y_column])*0.01,
                    f"{height:.1f}", ha="center", va="bottom", fontsize=9)
        
        plt.xticks(rotation=45, ha="right")
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "barh":
        if not x_column or not y_column:
            raise ValueError("Для горизонтальной столбчатой диаграммы необходимо указать оба столбца: X и Y")
        bars = plt.barh(df[x_column], df[y_column], alpha=0.7, edgecolor="black")
        plt.title(f"Горизонтальная столбчатая диаграмма: {x_column} vs {y_column}", 
                 fontsize=14, fontweight="bold")
        plt.xlabel(y_column, fontsize=12)
        plt.ylabel(x_column, fontsize=12)
        
        # Добавляем подписи значений на столбцы
        for bar in bars:
            width = bar.get_width()
            plt.text(width + max(df[y_column])*0.01, 
                    bar.get_y() + bar.get_height()/2.,
                    f"{width:.1f}", ha="left", va="center", fontsize=9)
        
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "density":
        if not y_column:
            raise ValueError("Для графика плотности необходимо указать столбец с значениями")
        df[y_column].plot(kind="density", linewidth=2)
        plt.title(f"График плотности: {y_column}", fontsize=14, fontweight="bold")
        plt.xlabel(y_column, fontsize=12)
        plt.ylabel("Плотность", fontsize=12)
        plt.grid(True, alpha=0.3)
        
    elif plot_type == "violin":
        if not y_column:
            raise ValueError("Для скрипичной диаграммы необходимо указать столбец с значениями")
        plt.violinplot(df[y_column].dropna(), showmeans=True, showmedians=True)
        plt.title(f"Скрипичная диаграмма: {y_column}", fontsize=14, fontweight="bold")
        plt.xlabel(y_column, fontsize=12)
        plt.grid(True, alpha=0.3)
            
    elif plot_type == "heatmap":
        numeric_df = df.select_dtypes(include=["number"])
        if len(numeric_df.columns) < 2:
            raise ValueError("Для тепловой карты требуется минимум 2 числовых столбца")
        corr = numeric_df.corr()
        im = plt.imshow(corr, cmap="coolwarm", interpolation="nearest", vmin=-1, vmax=1)
        plt.colorbar(im)
        plt.xticks(range(len(corr.columns)), corr.columns, rotation=45, ha="right")
        plt.yticks(range(len(corr.columns)), corr.columns)
        plt.title("Тепловая карта корреляций", fontsize=14, fontweight="bold")
        
        # Добавляем значения корреляций в ячейки
        for i in range(len(corr.columns)):
            for j in range(len(corr.columns)):
                text = plt.text(j, i, f"{corr.iloc[i, j]:.2f}",
                               ha="center", va="center", color="black", fontsize=9)
            
    elif plot_type == "stacked":
        if not x_column:
            raise ValueError("Для стекированной диаграммы необходимо указать столбец категорий")
        numeric_cols = df.select_dtypes(include=["number"]).columns
        if len(numeric_cols) < 2:
            raise ValueError("Для стекированной диаграммы требуется минимум 2 числовых столбца")
        cols_to_plot = numeric_cols[:5]  # Ограничиваем до 5 столбцов
        grouped = df.groupby(x_column)[cols_to_plot].sum()
        ax = grouped.plot(kind="bar", stacked=True, figsize=(12, 8))
        plt.title("Стекированная диаграмма", fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel("Значение", fontsize=12)
        
        # Добавляем подписи значений
        for container in ax.containers:
            ax.bar_label(container, label_type="center", fmt="%.1f", fontsize=8)
        
        plt.legend(title="Столбцы", bbox_to_anchor=(1.05, 1), loc="upper left")
        plt.xticks(rotation=45, ha="right")
        plt.grid(True, alpha=0.3)
            
    elif plot_type == "hexbin":
        if not x_column or not y_column:
            raise ValueError("Для hexbin необходимо указать оба столбца: X и Y")
        hexbin = plt.hexbin(df[x_column], df[y_column], gridsize=20, cmap="Blues")
        plt.colorbar(hexbin, label="Количество точек")
        plt.title(f"Hexbin: {x_column} vs {y_column}", fontsize=14, fontweight="bold")
        plt.xlabel(x_column, fontsize=12)
        plt.ylabel(y_column, fontsize=12)
        plt.grid(True, alpha=0.3)
    
    # Форматирование больших чисел на осях
    if plot_type not in ["pie", "heatmap"]:
        formatter = FuncFormatter(format_large_number)
        if plot_type not in ["barh", "density", "violin"]:
            plt.gca().yaxis.set_major_formatter(formatter)
        if plot_type not in ["histogram", "boxplot", "density", "violin"]:
            plt.gca().xaxis.set_major_formatter(formatter)
    
    plt.tight_layout()
    
    # Сохраняем график во временный файл
    #if not os.path.exists("tmp"):
    #    os.makedirs("tmp")


       # Сохраняем график в буфер байтов вместо файла
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', dpi=150, bbox_inches="tight")
    buffer.seek(0)
    image_bytes = buffer.getvalue()
    buffer.close()
    plt.close()
    
    return image_bytes


    
    plot_path = f"tmp/plot_{x_column}_{y_column}_{plot_type}.png"
    plt.savefig(plot_path, dpi=150, bbox_inches="tight")  # Увеличиваем DPI для лучшего качества
    plt.close()
    
    return plot_path

def create_multiple_plots(df, plots_config):
    """Создание нескольких графиков и возвращение путей к файлам"""
    plot_paths = []
    
    for config in plots_config:
        x_col = config.get("x_column")
        y_col = config.get("y_column")
        plot_type = config.get("plot_type")
        
        plot_path = create_plot(df, x_col, y_col, plot_type)
        plot_paths.append(plot_path)
    
    return plot_paths

# Функция для очистки кэша графиков
def clear_plot_cache():
    global plot_cache
    plot_cache = {}
    print("Plot cache cleared")