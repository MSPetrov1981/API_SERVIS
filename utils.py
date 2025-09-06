import io
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Используем бэкенд, не требующий GUI
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import os
from matplotlib import cm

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
            return pd.read_excel(io.BytesIO(file_data),engine="xlrd")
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
                df_cleaned[column]=df_cleaned[column].fillna(mode_result[0])
            else:
                df_cleaned[column]=df_cleaned[column].fillna("Unknow")
           # df_cleaned[column] = df_cleaned[column].fillna(df_cleaned[column].mode()[0] if not df_cleaned[column].mode().empty else "Unknown")
    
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

def create_plot(df, column, plot_type="histogram"):
    plt.figure(figsize=(10, 6))
    
    if plot_type == "histogram":
        df[column].hist()
        plt.title(f"Гистограмма: {column}")
        plt.xlabel(column)
        plt.ylabel("Частота")
        
    elif plot_type == "boxplot":
        df.boxplot(column=[column])
        plt.title(f"Ящик с усами: {column}")
        
    elif plot_type == "scatter":
        # Для точечной диаграммы используем первый числовой столбец для оси X
        numeric_cols = df.select_dtypes(include=["number"]).columns
        if len(numeric_cols) >= 2:
            x_col = numeric_cols[0]
            plt.scatter(df[x_col], df[column])
            plt.title(f"Точечная диаграмма: {x_col} vs {column}")
            plt.xlabel(x_col)
            plt.ylabel(column)
        else:
            # Если нет второго числового столбца, используем индекс
            plt.scatter(df.index, df[column])
            plt.title(f"Точечная диаграмма: Индекс vs {column}")
            plt.xlabel("Индекс")
            plt.ylabel(column)
            
    elif plot_type == "line":
        # Для линейного графика используем индекс или создаем последовательность
        if df.index.dtype in ["int64", "float64"]:
            x_values = df.index
        else:
            x_values = range(len(df))
        
        plt.plot(x_values, df[column])
        plt.title(f"Линейный график: {column}")
        plt.xlabel("Индекс" if df.index.dtype in ["int64", "float64"] else "Порядковый номер")
        plt.ylabel(column)
        
    elif plot_type == "area":
        # Для area plot используем индекс или создаем последовательность
        if df.index.dtype in ["int64", "float64"]:
            x_values = df.index
        else:
            x_values = range(len(df))
        
        plt.fill_between(x_values, df[column], alpha=0.5)
        plt.title(f"Зона заполнения: {column}")
        plt.xlabel("Индекс" if df.index.dtype in ["int64", "float64"] else "Порядковый номер")
        plt.ylabel(column)
        
    elif plot_type == "pie":
        # Для круговой диаграммы считаем количество каждого значения
        value_counts = df[column].value_counts().head(10)  # Ограничиваем 10 значениями
        plt.pie(value_counts.values, labels=value_counts.index, autopct="%1.1f%%")
        plt.title(f"Круговая диаграмма: {column}")
        
    elif plot_type == "bar":
        value_counts = df[column].value_counts().head(10)  # Ограничиваем 10 значениями
        plt.bar(range(len(value_counts)), value_counts.values)
        plt.xticks(range(len(value_counts)), value_counts.index, rotation=45)
        plt.title(f"Столбчатая диаграмма: {column}")
        plt.xlabel(column)
        plt.ylabel("Количество")
        
    elif plot_type == "barh":
        value_counts = df[column].value_counts().head(10)  # Ограничиваем 10 значениями
        plt.barh(range(len(value_counts)), value_counts.values)
        plt.yticks(range(len(value_counts)), value_counts.index)
        plt.title(f"Горизонтальная столбчатая диаграмма: {column}")
        plt.xlabel("Количество")
        plt.ylabel(column)
        
    elif plot_type == "density":
        df[column].plot(kind="density")
        plt.title(f"График плотности: {column}")
        plt.xlabel(column)
        plt.ylabel("Плотность")
        
    elif plot_type == "violin":
        # Для скрипичной диаграммы нужны числовые данные
        if pd.api.types.is_numeric_dtype(df[column]):
            plt.violinplot(df[column].dropna())
            plt.title(f"Скрипичная диаграмма: {column}")
            plt.xlabel(column)
        else:
            # Если данные не числовые, строим гистограмму вместо скрипичной диаграммы
            df[column].hist()
            plt.title(f"Гистограмма (вместо скрипичной): {column}")
            plt.xlabel(column)
            plt.ylabel("Частота")
            
    elif plot_type == "heatmap":
        # Для тепловой карты нужна матрица корреляций
        numeric_df = df.select_dtypes(include=["number"])
        if len(numeric_df.columns) > 1:
            corr = numeric_df.corr()
            plt.imshow(corr, cmap="coolwarm", interpolation="nearest")
            plt.colorbar()
            plt.xticks(range(len(corr.columns)), corr.columns, rotation=45)
            plt.yticks(range(len(corr.columns)), corr.columns)
            plt.title(f"Тепловая карта корреляций")
        else:
            # Если нет достаточного количества числовых столбцов, строим гистограмму
            df[column].hist()
            plt.title(f"Гистограмма (вместо тепловой карты): {column}")
            plt.xlabel(column)
            plt.ylabel("Частота")
            
    elif plot_type == "stacked":
        # Для stacked area нужны несколько столбцов
        numeric_cols = df.select_dtypes(include=["number"]).columns
        if len(numeric_cols) > 1:
            # Берем первые 5 числовых столбцов
            cols_to_plot = numeric_cols[:5]
            plt.stackplot(df.index, [df[col] for col in cols_to_plot], labels=cols_to_plot)
            plt.legend(loc="upper left")
            plt.title("Стекированная диаграмма")
            plt.xlabel("Индекс")
            plt.ylabel("Значение")
        else:
            # Если только один числовой столбец, строим обычный area plot
            plt.fill_between(df.index, df[column], alpha=0.5)
            plt.title(f"Зона заполнения: {column}")
            plt.xlabel("Индекс")
            plt.ylabel(column)
            
    elif plot_type == "hexbin":
        # Для hexbin нужны два числовых столбца
        numeric_cols = df.select_dtypes(include=["number"]).columns
        if len(numeric_cols) >= 2:
            x_col = numeric_cols[0]
            plt.hexbin(df[x_col], df[column], gridsize=20, cmap="Blues")
            plt.colorbar()
            plt.title(f"Hexbin: {x_col} vs {column}")
            plt.xlabel(x_col)
            plt.ylabel(column)
        else:
            # Если нет второго числового столбца, используем scatter
            plt.scatter(df.index, df[column])
            plt.title(f"Точечная диаграмма: Индекс vs {column}")
            plt.xlabel("Индекс")
            plt.ylabel(column)
    
    plt.tight_layout()
    
    # Сохраняем график во временный файл
    if not os.path.exists("tmp"):
        os.makedirs("tmp")
    
    plot_path = f"tmp/plot_{column}_{plot_type}.png"
    plt.savefig(plot_path)
    plt.close()
    
    return plot_path

def create_multiple_plots(df, columns, plot_type="histogram"):
    """Создание нескольких графиков и возвращение путей к файлам"""
    plot_paths = []
    
    for column in columns:
        plot_path = create_plot(df, column, plot_type)
        plot_paths.append(plot_path)
    
    return plot_paths