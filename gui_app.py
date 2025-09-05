import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk
import requests
import json
import os
import pandas as pd
import io
import tempfile
import zipfile

BASE_URL = "http://localhost:5000"

class AnalyticsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Сервис аналитики данных")
        self.root.geometry("1000x800")
        
        # Создаем вкладки
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(pady=10, expand=True, fill='both')
        
        # Создаем фреймы для вкладок
        self.upload_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.files_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.view_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.stats_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.clean_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.plot_frame = ttk.Frame(self.notebook, width=800, height=600)
        
        self.upload_frame.pack(fill='both', expand=True)
        self.files_frame.pack(fill='both', expand=True)
        self.view_frame.pack(fill='both', expand=True)
        self.stats_frame.pack(fill='both', expand=True)
        self.clean_frame.pack(fill='both', expand=True)
        self.plot_frame.pack(fill='both', expand=True)
        
        self.notebook.add(self.upload_frame, text='Загрузка файла')
        self.notebook.add(self.files_frame, text='Список файлов')
        self.notebook.add(self.view_frame, text='Просмотр данных')
        self.notebook.add(self.stats_frame, text='Статистика')
        self.notebook.add(self.clean_frame, text='Очистка данных')
        self.notebook.add(self.plot_frame, text='Графики')
        
        # Инициализируем интерфейс
        self.init_upload_tab()
        self.init_files_tab()
        self.init_view_tab()
        self.init_stats_tab()
        self.init_clean_tab()
        self.init_plot_tab()
        
        # Загружаем список файлов при запуске
        self.load_files()
    
    def init_upload_tab(self):
        # Загрузка файла
        ttk.Label(self.upload_frame, text="Выберите файл для загрузки:").pack(pady=5)
        
        self.file_path = ttk.Entry(self.upload_frame, width=70)
        self.file_path.pack(pady=5)
        
        ttk.Button(self.upload_frame, text="Обзор", command=self.browse_file).pack(pady=5)
        ttk.Button(self.upload_frame, text="Загрузить", command=self.upload_file).pack(pady=5)
        
        self.upload_status = ttk.Label(self.upload_frame, text="")
        self.upload_status.pack(pady=5)
    
    def init_files_tab(self):
        # Список файлов
        ttk.Button(self.files_frame, text="Обновить список", command=self.load_files).pack(pady=5)
        
        # Таблица для отображения файлов
        columns = ("ID", "Имя файла", "Дата загрузки")
        self.files_tree = ttk.Treeview(self.files_frame, columns=columns, show="headings", height=15)
        
        for col in columns:
            self.files_tree.heading(col, text=col)
            self.files_tree.column(col, width=150)
        
        self.files_tree.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Полоса прокрутки для таблицы
        scrollbar = ttk.Scrollbar(self.files_frame, orient="vertical", command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def init_view_tab(self):
        """Инициализация вкладки для просмотра данных"""
        ttk.Label(self.view_frame, text="Выберите файл для просмотра:").pack(pady=5)
        
        self.view_file_var = tk.StringVar()
        self.view_file_combo = ttk.Combobox(self.view_frame, textvariable=self.view_file_var, state="readonly")
        self.view_file_combo.pack(pady=5)
        
        ttk.Button(self.view_frame, text="Загрузить данные", command=self.load_data).pack(pady=5)
        
        # Таблица для отображения данных
        self.data_tree = ttk.Treeview(self.view_frame, height=20)
        self.data_tree.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Полосы прокрутки
        v_scrollbar = ttk.Scrollbar(self.view_frame, orient="vertical", command=self.data_tree.yview)
        h_scrollbar = ttk.Scrollbar(self.view_frame, orient="horizontal", command=self.data_tree.xview)
        self.data_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")
    
    def init_stats_tab(self):
        """Обновленная инициализация вкладки статистики"""
        ttk.Label(self.stats_frame, text="Выберите файл для анализа:").pack(pady=5)
        
        self.stats_file_var = tk.StringVar()
        self.stats_file_combo = ttk.Combobox(self.stats_frame, textvariable=self.stats_file_var, state="readonly")
        self.stats_file_combo.pack(pady=5)
        
        ttk.Button(self.stats_frame, text="Получить статистику", command=self.get_stats).pack(pady=5)
        
        # Notebook для разных типов статистики
        self.stats_notebook = ttk.Notebook(self.stats_frame)
        self.stats_notebook.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Вкладка для средних значений
        self.mean_frame = ttk.Frame(self.stats_notebook)
        self.stats_notebook.add(self.mean_frame, text="Средние значения")
        self.init_stats_table(self.mean_frame)
        
        # Вкладка для медиан
        self.median_frame = ttk.Frame(self.stats_notebook)
        self.stats_notebook.add(self.median_frame, text="Медианы")
        self.init_stats_table(self.median_frame)
        
        # Вкладка для корреляций
        self.corr_frame = ttk.Frame(self.stats_notebook)
        self.stats_notebook.add(self.corr_frame, text="Корреляции")
        self.init_corr_table(self.corr_frame)
    
    def init_stats_table(self, parent):
        """Инициализация таблицы для статистики"""
        tree = ttk.Treeview(parent, columns=("value",), height=10)
        tree.heading("#0", text="Столбец")
        tree.heading("value", text="Значение")
        tree.column("#0", width=150)
        tree.column("value", width=100)
        tree.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def init_corr_table(self, parent):
        """Инициализация таблицы для корреляций"""
        self.corr_tree = ttk.Treeview(parent, height=10)
        self.corr_tree.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=self.corr_tree.yview)
        self.corr_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def init_clean_tab(self):
        # Очистка данных
        ttk.Label(self.clean_frame, text="Выберите файл для очистки:").pack(pady=5)
        
        self.clean_file_var = tk.StringVar()
        self.clean_file_combo = ttk.Combobox(self.clean_frame, textvariable=self.clean_file_var, state="readonly")
        self.clean_file_combo.pack(pady=5)
        
        ttk.Button(self.clean_frame, text="Очистить данные", command=self.clean_data).pack(pady=5)
        
        self.clean_status = ttk.Label(self.clean_frame, text="")
        self.clean_status.pack(pady=5)
    
    def init_plot_tab(self):
        # Построение графиков
        ttk.Label(self.plot_frame, text="Выберите файл для построения графиков:").pack(pady=5)
        
        self.plot_file_var = tk.StringVar()
        self.plot_file_combo = ttk.Combobox(self.plot_frame, textvariable=self.plot_file_var, state="readonly")
        self.plot_file_combo.pack(pady=5)
        self.plot_file_combo.bind('<<ComboboxSelected>>', self.on_plot_file_selected)
        
        # Фрейм для выбора столбцов
        columns_frame = ttk.Frame(self.plot_frame)
        columns_frame.pack(pady=5, fill='x')
        
        ttk.Label(columns_frame, text="Доступные столбцы:").pack(side='left')
        ttk.Label(columns_frame, text="Выбранные столбцы:").pack(side='right')
        
        # Фреймы для списков столбцов
        lists_frame = ttk.Frame(self.plot_frame)
        lists_frame.pack(pady=5, fill='both', expand=True)
        
        # Список доступных столбцов
        available_frame = ttk.Frame(lists_frame)
        available_frame.pack(side='left', fill='both', expand=True, padx=5)
        
        ttk.Label(available_frame, text="Доступные").pack()
        self.available_columns = tk.Listbox(available_frame, selectmode=tk.MULTIPLE, height=10)
        self.available_columns.pack(fill='both', expand=True)
        
        # Кнопки для перемещения столбцов
        buttons_frame = ttk.Frame(lists_frame)
        buttons_frame.pack(side='left', fill='y', padx=5)
        
        ttk.Button(buttons_frame, text=">", command=self.add_columns).pack(pady=5)
        ttk.Button(buttons_frame, text="<", command=self.remove_columns).pack(pady=5)
        ttk.Button(buttons_frame, text=">>", command=self.add_all_columns).pack(pady=5)
        ttk.Button(buttons_frame, text="<<", command=self.remove_all_columns).pack(pady=5)
        
        # Список выбранных столбцов
        selected_frame = ttk.Frame(lists_frame)
        selected_frame.pack(side='right', fill='both', expand=True, padx=5)
        
        ttk.Label(selected_frame, text="Выбранные").pack()
        self.selected_columns = tk.Listbox(selected_frame, selectmode=tk.MULTIPLE, height=10)
        self.selected_columns.pack(fill='both', expand=True)
        
        # Выбор типа графика
        ttk.Label(self.plot_frame, text="Выберите тип графика:").pack(pady=5)
        self.plot_type_var = tk.StringVar(value="histogram")
        plot_types = ["Гистограмма", "Ящик с усами", "Точечная диаграмма"]
        self.plot_type_combo = ttk.Combobox(self.plot_frame, textvariable=self.plot_type_var, 
                                           values=plot_types, state="readonly")
        self.plot_type_combo.pack(pady=5)
        
        # Количество графиков в ряду
        ttk.Label(self.plot_frame, text="Количество графиков в ряду:").pack(pady=5)
        self.plots_per_row_var = tk.StringVar(value="2")
        plots_per_row_options = ["1", "2", "3", "4"]
        self.plots_per_row_combo = ttk.Combobox(self.plot_frame, textvariable=self.plots_per_row_var, 
                                               values=plots_per_row_options, state="readonly", width=10)
        self.plots_per_row_combo.pack(pady=5)
        
        # Кнопки построения
        buttons_frame = ttk.Frame(self.plot_frame)
        buttons_frame.pack(pady=5)
        
        ttk.Button(buttons_frame, text="Построить один график", command=self.generate_single_plot).pack(side='left', padx=5)
        ttk.Button(buttons_frame, text="Построить несколько графиков", command=self.generate_multiple_plots).pack(side='left', padx=5)
        ttk.Button(buttons_frame, text="Экспорт всех графиков", command=self.export_all_plots).pack(side='left', padx=5)
        
        # Область для отображения графиков
        self.plots_frame = ttk.Frame(self.plot_frame)
        self.plots_frame.pack(pady=5, fill='both', expand=True)
        
        # Полоса прокрутки для области графиков
        self.plots_canvas = tk.Canvas(self.plots_frame)
        self.plots_scrollbar = ttk.Scrollbar(self.plots_frame, orient="vertical", command=self.plots_canvas.yview)
        self.plots_scrollable_frame = ttk.Frame(self.plots_canvas)
        
        self.plots_scrollable_frame.bind(
            "<Configure>",
            lambda e: self.plots_canvas.configure(scrollregion=self.plots_canvas.bbox("all"))
        )
        
        self.plots_canvas.create_window((0, 0), window=self.plots_scrollable_frame, anchor="nw")
        self.plots_canvas.configure(yscrollcommand=self.plots_scrollbar.set)
        
        self.plots_canvas.pack(side="left", fill="both", expand=True)
        self.plots_scrollbar.pack(side="right", fill="y")
    
    def add_columns(self):
        """Добавление выбранных столбцов в список выбранных"""
        selected = self.available_columns.curselection()
        for index in selected:
            column = self.available_columns.get(index)
            if column not in self.selected_columns.get(0, tk.END):
                self.selected_columns.insert(tk.END, column)
    
    def remove_columns(self):
        """Удаление выбранных столбцов из списка выбранных"""
        selected = self.selected_columns.curselection()
        for index in reversed(selected):
            self.selected_columns.delete(index)
    
    def add_all_columns(self):
        """Добавление всех столбцов в список выбранных"""
        self.selected_columns.delete(0, tk.END)
        for column in self.available_columns.get(0, tk.END):
            self.selected_columns.insert(tk.END, column)
    
    def remove_all_columns(self):
        """Удаление всех столбцов из списка выбранных"""
        self.selected_columns.delete(0, tk.END)
    
    def browse_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv"), ("Excel files", "*.xlsx")])
        if file_path:
            self.file_path.delete(0, tk.END)
            self.file_path.insert(0, file_path)
    
    def upload_file(self):
        file_path = self.file_path.get()
        if not file_path:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        try:
            with open(file_path, 'rb') as f:
                files = {'file': f}
                response = requests.post(f"{BASE_URL}/upload", files=files)
            
            if response.status_code == 200:
                self.upload_status.config(text=f"Файл успешно загружен. ID: {response.json()['id']}")
                self.load_files()
            else:
                messagebox.showerror("Ошибка", response.json().get('error', 'Ошибка загрузки'))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить файл: {str(e)}")
    
    def load_files(self):
        try:
            response = requests.get(f"{BASE_URL}/files")
            if response.status_code == 200:
                files = response.json()
                
                # Очищаем таблицу
                for item in self.files_tree.get_children():
                    self.files_tree.delete(item)
                
                # Заполняем таблицу
                for file in files:
                    self.files_tree.insert("", "end", values=(
                        file['id'], 
                        file['filename'], 
                        file['uploaded_at']
                    ))
                
                # Обновляем комбо-боксы
                file_options = [f"{f['id']}: {f['filename']}" for f in files]
                self.stats_file_combo['values'] = file_options
                self.clean_file_combo['values'] = file_options
                self.plot_file_combo['values'] = file_options
                self.view_file_combo['values'] = file_options
                
                if file_options:
                    self.stats_file_combo.current(0)
                    self.clean_file_combo.current(0)
                    self.plot_file_combo.current(0)
                    self.view_file_combo.current(0)
            else:
                messagebox.showerror("Ошибка", "Не удалось загрузить список файлов")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить список файлов: {str(e)}")
    
    def load_data(self):
        """Загрузка и отображение данных выбранного файла"""
        selected = self.view_file_var.get()
        if not selected:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected.split(":")[0]
        
        try:
            # Получаем файл с сервера
            response = requests.get(f"{BASE_URL}/download/{file_id}")
            if response.status_code == 200:
                # Определяем расширение файла
                filename = selected.split(":")[1].strip()
                extension = filename.split('.')[-1].lower()
                
                if extension == 'csv':
                    df = pd.read_csv(io.BytesIO(response.content))
                elif extension == 'xlsx':
                    df = pd.read_excel(io.BytesIO(response.content))
                else:
                    messagebox.showerror("Ошибка", "Неподдерживаемый формат файла")
                    return
                
                # Очищаем таблицу
                for item in self.data_tree.get_children():
                    self.data_tree.delete(item)
                
                # Настраиваем колонки таблицы
                columns = list(df.columns)
                self.data_tree['columns'] = columns
                self.data_tree.heading("#0", text="Индекс")
                self.data_tree.column("#0", width=50)
                
                for col in columns:
                    self.data_tree.heading(col, text=col)
                    self.data_tree.column(col, width=100)
                
                # Заполняем таблицу данными (ограничиваем 100 строками для производительности)
                for i, row in df.head(100).iterrows():
                    values = [row[col] for col in columns]
                    self.data_tree.insert("", "end", text=i+1, values=values)
                    
            else:
                messagebox.showerror("Ошибка", "Не удалось загрузить данные файла")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить данные: {str(e)}")
    
    def get_stats(self):
        selected = self.stats_file_var.get()
        if not selected:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected.split(":")[0]
        
        try:
            response = requests.get(f"{BASE_URL}/data/stats?file_id={file_id}")
            if response.status_code == 200:
                stats = response.json()
                
                # Отображаем средние значения
                self.display_stats(self.mean_frame, stats.get('mean', {}))
                
                # Отображаем медианы
                self.display_stats(self.median_frame, stats.get('median', {}))
                
                # Отображаем корреляции
                self.display_correlations(stats.get('correlation', {}))
                
            else:
                messagebox.showerror("Ошибка", response.json().get('error', 'Не удалось получить статистику'))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось получить статистику: {str(e)}")
    
    def display_stats(self, parent, stats_dict):
        """Отображение статистики в таблице"""
        # Находим treeview в родительском фрейме
        tree = None
        for widget in parent.winfo_children():
            if isinstance(widget, ttk.Treeview):
                tree = widget
                break
        
        if tree:
            # Очищаем таблицу
            for item in tree.get_children():
                tree.delete(item)
            
            # Заполняем данными
            for col, value in stats_dict.items():
                tree.insert("", "end", text=col, values=(f"{value:.4f}",))

    def display_correlations(self, corr_dict):
        """Отображение матрицы корреляций"""
        # Очищаем таблицу
        for item in self.corr_tree.get_children():
            self.corr_tree.delete(item)
        
        # Настраиваем колонки
        columns = list(corr_dict.keys())
        self.corr_tree['columns'] = columns
        self.corr_tree.heading("#0", text="Столбец")
        
        for col in columns:
            self.corr_tree.heading(col, text=col)
            self.corr_tree.column(col, width=80)
        
        # Заполняем таблицу
        for row_col in columns:
            values = [f"{corr_dict[row_col][col]:.4f}" for col in columns]
            self.corr_tree.insert("", "end", text=row_col, values=values)
    
    def clean_data(self):
        selected = self.clean_file_var.get()
        if not selected:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected.split(":")[0]
        
        try:
            response = requests.get(f"{BASE_URL}/data/clean?file_id={file_id}")
            if response.status_code == 200:
                result = response.json()
                self.clean_status.config(text=f"Данные успешно очищены. ID нового файла: {result['id']}")
                self.load_files()
                
                # Предлагаем посмотреть очищенные данные
                if messagebox.askyesno("Успех", "Данные успешно очищены. Хотите посмотреть очищенные данные?"):
                    self.view_file_var.set(f"{result['id']}: {result['filename']}")
                    self.notebook.select(self.view_frame)
                    self.load_data()
            else:
                messagebox.showerror("Ошибка", response.json().get('error', 'Ошибка очистки данных'))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось очистить данные: {str(e)}")
    
    def on_plot_file_selected(self, event):
        selected = self.plot_file_var.get()
        if not selected:
            return
        
        file_id = selected.split(":")[0]
        
        # Загружаем статистику для получения списка колонок
        try:
            response = requests.get(f"{BASE_URL}/data/stats?file_id={file_id}")
            if response.status_code == 200:
                stats = response.json()
                columns = list(stats.get('mean', {}).keys())
                
                # Обновляем списки столбцов
                self.available_columns.delete(0, tk.END)
                self.selected_columns.delete(0, tk.END)
                
                for column in columns:
                    self.available_columns.insert(tk.END, column)
                    
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить столбцы: {str(e)}")
    
    def generate_single_plot(self):
        """Построение одного графика"""
        selected_columns = self.selected_columns.curselection()
        if not selected_columns:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
            return
        
        column = self.selected_columns.get(selected_columns[0])
        self.generate_plot(column)
    
    def generate_multiple_plots(self):
        """Построение нескольких графиков"""
        selected_columns = self.selected_columns.curselection()
        if not selected_columns:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
            return
        
        # Очищаем область графиков
        for widget in self.plots_scrollable_frame.winfo_children():
            widget.destroy()
        
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        plots_per_row = int(self.plots_per_row_var.get())
        
        # Преобразуем русское название типа графика в английское
        plot_type_map = {
            "Гистограмма": "histogram",
            "Ящик с усами": "boxplot",
            "Точечная диаграмма": "scatter"
        }
        plot_type = plot_type_map.get(plot_type_ru, "histogram")
        
        if not selected_file:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected_file.split(":")[0]
        
        # Создаем прогресс-бар
        progress = ttk.Progressbar(self.plots_frame, mode='indeterminate')
        progress.pack(fill='x', pady=5)
        progress.start()
        
        try:
            # Делаем запросы для каждого выбранного столбца
            row, col = 0, 0
            for i, column_index in enumerate(selected_columns):
                column = self.selected_columns.get(column_index)
                
                try:
                    response = requests.get(f"{BASE_URL}/data/plot?file_id={file_id}&column={column}&plot_type={plot_type}")
                    if response.status_code == 200:
                        # Сохраняем изображение во временный файл
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp:
                            tmp.write(response.content)
                            tmp_path = tmp.name
                        
                        # Отображаем изображение
                        img = Image.open(tmp_path)
                        img = img.resize((300, 250), Image.Resampling.LANCZOS)
                        photo = ImageTk.PhotoImage(img)
                        
                        # Создаем фрейм для графика
                        plot_frame = ttk.Frame(self.plots_scrollable_frame)
                        plot_frame.grid(row=row, column=col, padx=5, pady=5)
                        
                        # Добавляем заголовок
                        ttk.Label(plot_frame, text=column, font=('Arial', 10, 'bold')).pack()
                        
                        # Добавляем изображение
                        label = ttk.Label(plot_frame, image=photo)
                        label.image = photo  # сохраняем ссылку
                        label.pack()
                        
                        # Увеличиваем счетчик колонок
                        col += 1
                        if col >= plots_per_row:
                            col = 0
                            row += 1
                    
                    else:
                        messagebox.showerror("Ошибка", f"Не удалось построить график для столбца {column}")
                
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Ошибка при построении графика для {column}: {str(e)}")
            
            # Обновляем область прокрутки
            self.plots_canvas.configure(scrollregion=self.plots_canvas.bbox("all"))
            
        finally:
            # Останавливаем и скрываем прогресс-бар
            progress.stop()
            progress.destroy()
    
    def export_all_plots(self):
        """Экспорт всех выбранных графиков в ZIP-архив"""
        selected_columns = list(self.selected_columns.get(0, tk.END))
        if not selected_columns:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
            return
        
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        
        # Преобразуем русское название типа графика в английское
        plot_type_map = {
            "Гистограмма": "histogram",
            "Ящик с усами": "boxplot",
            "Точечная диаграмма": "scatter"
        }
        plot_type = plot_type_map.get(plot_type_ru, "histogram")
        
        if not selected_file:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected_file.split(":")[0]
        filename = selected_file.split(":")[1].strip()
        
        try:
            # Формируем URL с несколькими столбцами
            params = {
                'file_id': file_id,
                'plot_type': plot_type
            }
            
            # Добавляем параметры для каждого столбца
            for column in selected_columns:
                params['columns'] = column
            
            response = requests.get(f"{BASE_URL}/data/plots", params=params)
            
            if response.status_code == 200:
                # Сохраняем ZIP-архив
                zip_path = filedialog.asksaveasfilename(
                    defaultextension=".zip",
                    filetypes=[("ZIP files", "*.zip")],
                    initialfile=f"графики_{filename}_{plot_type}.zip"
                )
                
                if zip_path:
                    with open(zip_path, 'wb') as f:
                        f.write(response.content)
                    
                    messagebox.showinfo("Успех", f"Графики успешно экспортированы в {zip_path}")
            else:
                messagebox.showerror("Ошибка", response.json().get('error', 'Не удалось экспортировать графики'))
        
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось экспортировать графики: {str(e)}")
    
    def generate_plot(self, column):
        """Построение графика для одного столбца (вспомогательная функция)"""
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        
        # Преобразуем русское название типа графика в английское
        plot_type_map = {
            "Гистограмма": "histogram",
            "Ящик с усами": "boxplot",
            "Точечная диаграмма": "scatter"
        }
        plot_type = plot_type_map.get(plot_type_ru, "histogram")
        
        if not selected_file:
            messagebox.showerror("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected_file.split(":")[0]
        
        try:
            response = requests.get(f"{BASE_URL}/data/plot?file_id={file_id}&column={column}&plot_type={plot_type}")
            if response.status_code == 200:
                # Очищаем область графиков
                for widget in self.plots_scrollable_frame.winfo_children():
                    widget.destroy()
                
                # Сохраняем изображение во временный файл
                with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp:
                    tmp.write(response.content)
                    tmp_path = tmp.name
                
                # Отображаем изображение
                img = Image.open(tmp_path)
                img = img.resize((600, 400), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                
                label = ttk.Label(self.plots_scrollable_frame, image=photo)
                label.image = photo  # сохраняем ссылку
                label.pack()
                
                # Обновляем область прокрутки
                self.plots_canvas.configure(scrollregion=self.plots_canvas.bbox("all"))
            else:
                messagebox.showerror("Ошибка", response.json().get('error', 'Не удалось построить график'))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось построить график: {str(e)}")

def run_gui():
    root = tk.Tk()
    app = AnalyticsApp(root)
    root.mainloop()

if __name__ == "__main__":
    # Создаем временную папку для графиков
    if not os.path.exists('tmp'):
        os.makedirs('tmp')
    
    run_gui()