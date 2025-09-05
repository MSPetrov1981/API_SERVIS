import io
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Используем бэкенд, не требующий GUI
import matplotlib.pyplot as plt
import seaborn as sns
import os

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'csv', 'xlsx'}

def read_file(file_data, filename):
    extension = filename.rsplit('.', 1)[1].lower()
    if extension == 'csv':
        return pd.read_csv(io.BytesIO(file_data))
    elif extension == 'xlsx':
        return pd.read_excel(io.BytesIO(file_data))

def calculate_stats(df):
    numeric_df = df.select_dtypes(include=['number'])
    stats = {
        'mean': numeric_df.mean().to_dict(),
        'median': numeric_df.median().to_dict(),
        'correlation': numeric_df.corr().to_dict()
    }
    return stats

def clean_dataframe(df):
    df_cleaned = df.drop_duplicates()
    
    # Заполнение пропущенных значений
    for column in df_cleaned.columns:
        if df_cleaned[column].dtype in ['int64', 'float64']:
            df_cleaned[column] = df_cleaned[column].fillna(df_cleaned[column].mean())
        else:
            df_cleaned[column] = df_cleaned[column].fillna(df_cleaned[column].mode()[0] if not df_cleaned[column].mode().empty else 'Unknown')
    
    return df_cleaned

def create_plot(df, column, plot_type='histogram'):
    plt.figure(figsize=(10, 6))
    
    if plot_type == 'histogram':
        df[column].hist()
        plt.title(f'Histogram of {column}')
        plt.xlabel(column)
        plt.ylabel('Frequency')
    elif plot_type == 'boxplot':
        df.boxplot(column=[column])
        plt.title(f'Boxplot of {column}')
    elif plot_type == 'scatter' and len(df.columns) >= 2:
        # Для точечной диаграммы используем первый числовой столбец для оси X
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) >= 2:
            x_col = numeric_cols[0]
            plt.scatter(df[x_col], df[column])
            plt.title(f'Scatter plot: {x_col} vs {column}')
            plt.xlabel(x_col)
            plt.ylabel(column)
        else:
            # Если нет второго числового столбца, используем индекс
            plt.scatter(df.index, df[column])
            plt.title(f'Scatter plot: Index vs {column}')
            plt.xlabel('Index')
            plt.ylabel(column)
    
    plt.tight_layout()
    
    # Сохраняем график во временный файл
    if not os.path.exists('tmp'):
        os.makedirs('tmp')
    
    plot_path = f'tmp/plot_{column}_{plot_type}.png'
    plt.savefig(plot_path)
    plt.close()
    
    return plot_path

def create_multiple_plots(df, columns, plot_type='histogram'):
    """Создание нескольких графиков и возвращение путей к файлам"""
    plot_paths = []
    
    for column in columns:
        plot_path = create_plot(df, column, plot_type)
        plot_paths.append(plot_path)
    
    return plot_paths