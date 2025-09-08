import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext
import pandas as pd
import io
from plot_tab import PlotTab
from api_client import upload_file_api, get_files_api, get_stats_api
from api_client import clean_data_api, download_file_api
from error_handling import show_error, show_info, ask_yesno


class AnalyticsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Сервис аналитики данных")
        self.root.geometry("1200x900")
        
        # Создаем вкладки
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(pady=10, expand=True, fill="both")
        
        # Создаем фреймы для вкладки
        self.upload_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.files_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.view_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.stats_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.clean_frame = ttk.Frame(self.notebook, width=800, height=600)
        
        self.upload_frame.pack(fill="both", expand=True)
        self.files_frame.pack(fill="both", expand=True)
        self.view_frame.pack(fill="both", expand=True)
        self.stats_frame.pack(fill="both", expand=True)
        self.clean_frame.pack(fill="both", expand=True)
        
        self.notebook.add(self.upload_frame, text="Загрузка файла")
        self.notebook.add(self.files_frame, text="Список файлов")
        self.notebook.add(self.view_frame, text="Просмотр данных")
        self.notebook.add(self.stats_frame, text="Статистика")
        self.notebook.add(self.clean_frame, text="Очистка данных")
        
        # Инициализируем интерфейс
        self.init_upload_tab()
        self.init_files_tab()
        self.init_view_tab()
        self.init_stats_tab()
        self.init_clean_tab()
        
        # Создаем вкладку для графиков
        self.plot_tab = PlotTab(self.notebook, self.load_files)
        self.notebook.add(self.plot_tab.frame, text="Графики")
        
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
        ttk.Button(self.files_frame, text="Обновить список", 
                  command=self.load_files).pack(pady=5)
        
        # Таблица для отображения файлов
        columns = ("ID", "Имя файла", "Дата загрузки")
        self.files_tree = ttk.Treeview(self.files_frame, columns=columns, 
                                      show="headings", height=15)
        
        for col in columns:
            self.files_tree.heading(col, text=col, anchor=tk.CENTER)
            self.files_tree.column(col, width=150, anchor=tk.CENTER)

        # Настраиваем теги для чередования цветов
        self.files_tree.tag_configure("evenrow", background="#f0f0f0")
        self.files_tree.tag_configure("oddrow", background="white")
        
        self.files_tree.pack(pady=5, padx=10, fill="both", expand=True)
        
        # Полоса прокрутки для таблицы
        scrollbar = ttk.Scrollbar(self.files_frame, orient="vertical", 
                                 command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def init_view_tab(self):
        """Инициализация вкладки для просмотра данных"""
        ttk.Label(self.view_frame, text="Выберите файл для просмотра:").pack(pady=5)
        
        self.view_file_var = tk.StringVar()
        self.view_file_combo = ttk.Combobox(self.view_frame, 
                                           textvariable=self.view_file_var, 
                                           state="readonly")
        self.view_file_combo.pack(pady=5)
        
        ttk.Button(self.view_frame, text="Загрузить данные", 
                  command=self.load_data).pack(pady=5)
        
        # Таблица для отображения данных
        self.data_tree = ttk.Treeview(self.view_frame, height=20)
        
        # Настраиваем теги для чередования цветов
        self.data_tree.tag_configure("evenrow", background="#f0f0f0")
        self.data_tree.tag_configure("oddrow", background="white")
        
        self.data_tree.pack(pady=5, padx=10, fill="both", expand=True)
        
        # Полосы прокрутки
        v_scrollbar = ttk.Scrollbar(self.view_frame, orient="vertical", 
                                   command=self.data_tree.yview)
        h_scrollbar = ttk.Scrollbar(self.view_frame, orient="horizontal", 
                                   command=self.data_tree.xview)
        self.data_tree.configure(yscrollcommand=v_scrollbar.set, 
                                xscrollcommand=h_scrollbar.set)
        
        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")
    
    def init_stats_tab(self):
        """Обновленная инициализация вкладки статистики"""
        ttk.Label(self.stats_frame, text="Выберите файл для анализа:").pack(pady=5)
        
        self.stats_file_var = tk.StringVar()
        self.stats_file_combo = ttk.Combobox(self.stats_frame, 
                                            textvariable=self.stats_file_var, 
                                            state="readonly", justify=tk.CENTER)
        self.stats_file_combo.pack(pady=5)
        
        ttk.Button(self.stats_frame, text="Получить статистику", 
                  command=self.get_stats).pack(pady=5)
        
        # Notebook для разных типов статистики
        self.stats_notebook = ttk.Notebook(self.stats_frame)
        self.stats_notebook.pack(pady=5, padx=10, fill="both", expand=True)
        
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
        tree.heading("#0", text="Столбец", anchor=tk.CENTER)
        tree.heading("value", text="Значение", anchor=tk.CENTER)
        tree.column("#0", width=150, anchor=tk.CENTER)
        tree.column("value", width=100, anchor=tk.CENTER)

        # Настраиваем теги для чередования цветов
        tree.tag_configure("evenrow", background="#f0f0f0")
        tree.tag_configure("oddrow", background="white")

        tree.pack(fill="both", expand=True)
                
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        return tree
    
    def init_corr_table(self, parent):
        """Инициализация таблицы для корреляций"""
        self.corr_tree = ttk.Treeview(parent, height=10)

        # Настраиваем теги для чередования цветов
        self.corr_tree.tag_configure("evenrow", background="#f0f0f0")
        self.corr_tree.tag_configure("oddrow", background="white")

        self.corr_tree.pack(fill="both", expand=True)
        
        scrollbar = ttk.Scrollbar(parent, orient="vertical", 
                                 command=self.corr_tree.yview)
        self.corr_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def init_clean_tab(self):
        # Очистка данных
        ttk.Label(self.clean_frame, text="Выберите файл для очистки:", 
                 justify=tk.CENTER).pack(pady=5)
    
        self.clean_file_var = tk.StringVar()
        self.clean_file_combo = ttk.Combobox(self.clean_frame, 
                                            textvariable=self.clean_file_var, 
                                            state="readonly", justify=tk.CENTER)
        self.clean_file_combo.pack(pady=5)
    
        ttk.Button(self.clean_frame, text="Очистить данные", 
                  command=self.clean_data).pack(pady=5)
    
        self.clean_status = ttk.Label(self.clean_frame, text="", justify=tk.CENTER)
        self.clean_status.pack(pady=5, padx=10, fill="both", expand=True)
    
        # Добавим текстовое поле для отображения подробной статистики
        self.clean_stats_text = scrolledtext.ScrolledText(
            self.clean_frame, width=80, wrap=tk.WORD, 
            font=("Consolas", 10)  # Моноширинный шрифт для лучшего выравниявания
        )
        
        # Для текстового поля настроим выравнивание по центру через теги
        self.clean_stats_text.tag_configure("center", justify="center")
        self.clean_stats_text.pack(pady=5, padx=10, fill="both", expand=True)
        
    
    def browse_file(self):
        file_path = filedialog.askopenfilename(
            title="Выберите файл для загрузки",
            filetypes=[
                ("CSV files", "*.csv"),
                ("Excel files (новый формат)", "*.xlsx"),
                ("Excel files (старый формат)", "*.xls")
            ]
        )
        
        if file_path:
            self.file_path.delete(0, tk.END)
            self.file_path.insert(0, file_path)
    
    def upload_file(self):
        file_path = self.file_path.get()
        if not file_path:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
        
        try:
            response = upload_file_api(file_path)
            if response.status_code == 200:
                self.upload_status.config(
                    text=f"Файл успешно загружен. ID: {response.json()["id"]}"
                )
                self.load_files()
            else:
                show_error("Ошибка", response.json().get("error", "Ошибка загрузки"))
        except Exception as e:
            show_error("Ошибка", f"Не удалось загрузить файл: {str(e)}")
    
    def load_files(self):
        try:
            response = get_files_api()
            if response.status_code == 200:
                files = response.json()
                
                # Очищаем таблицу
                for item in self.files_tree.get_children():
                    self.files_tree.delete(item)
                
                # Заполняем таблицу
                for i, file in enumerate(files):
                    tag = "evenrow" if i % 2 == 0 else "oddrow"
                    self.files_tree.insert("", "end", values=(
                        file["id"], 
                        file["filename"], 
                        file["uploaded_at"]
                    ), tags=(tag,))
                
                # Обновляем комбо-боксы
                file_options = [f"{f["id"]}: {f["filename"]}" for f in files]
                self.stats_file_combo["values"] = file_options
                self.clean_file_combo["values"] = file_options
                self.view_file_combo["values"] = file_options
                
                # Обновляем комбо-бокс в plot_tab
                self.plot_tab.update_file_options(file_options)
                
                if file_options:
                    self.stats_file_combo.current(0)
                    self.clean_file_combo.current(0)
                    self.view_file_combo.current(0)
            else:
                show_error("Ошибка", "Не удалось загрузить список файлов")
        except Exception as e:
            show_error("Ошибка", f"Не удалось загрузить список файлов: {str(e)}")
    
    def load_data(self):
        """Загрузка и отображение данных выбранного файла"""
        selected = self.view_file_var.get()
        if not selected:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected.split(":")[0]
        
        try:
            # Получаем файл с сервера
            response = download_file_api(file_id)
            if response.status_code == 200:
                # Определяем расширение файла
                filename = selected.split(":")[1].strip()
                extension = filename.split(".")[-1].lower()
                
                if extension == "csv":
                    df = pd.read_csv(io.BytesIO(response.content))
                elif extension == "xlsx":
                    df = pd.read_excel(io.BytesIO(response.content), engine="openpyxl")
                elif extension == "xls":
                    df = pd.read_excel(io.BytesIO(response.content), engine="xlrd")
                else:
                    show_error("Ошибка", "Неподдерживаемый формат файла")
                    return
                
                # Очищаем таблицу
                for item in self.data_tree.get_children():
                    self.data_tree.delete(item)
                
                # Настраиваем колонки таблицы
                columns = list(df.columns)
                self.data_tree["columns"] = columns
                self.data_tree.heading("#0", text="Индекс", anchor=tk.CENTER)
                self.data_tree.column("#0", width=50, anchor=tk.CENTER)
                
                for col in columns:
                    self.data_tree.heading(col, text=col, anchor=tk.CENTER)
                    self.data_tree.column(col, width=100, anchor=tk.CENTER)
                
                # Заполняем таблицу данными (ограничиваем 100 строками)
                for i, row in df.head(100).iterrows():
                    values = [row[col] for col in columns]
                    tag = "evenrow" if i % 2 == 0 else "oddrow"
                    self.data_tree.insert("", "end", text=i+1, values=values, tags=(tag,))
                    
            else:
                show_error("Ошибка", "Не удалось загрузить данные файла")
        except Exception as e:
            show_error("Ошибка", f"Не удалось загрузить данные: {str(e)}")
    
    def get_stats(self):
        selected = self.stats_file_var.get()
        if not selected:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected.split(":")[0]
        
        try:
            response = get_stats_api(file_id)
            if response.status_code == 200:
                stats = response.json()
                
                # Отображаем средние значения
                self.display_stats(self.mean_frame, stats.get("mean", {}))
                
                # Отображаем медианы
                self.display_stats(self.median_frame, stats.get("median", {}))
                
                # Отображаем корреляции
                self.display_correlations(stats.get("correlation", {}))
                
            else:
                error_msg = response.json().get("error", "Не удалось получить статистику")
                show_error("Ошибка", error_msg)
        except Exception as e:
            show_error("Ошибка", f"Не удалось получить статистику: {str(e)}")
    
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
            for i, (col, value) in enumerate(stats_dict.items()):
                tag = "evenrow" if i % 2 == 0 else "oddrow"
                tree.insert("", "end", text=col, values=(f"{value:.4f}",), tags=(tag,))

    def display_correlations(self, corr_dict):
        """Отображение матрицы корреляций"""
        # Очищаем таблицу
        for item in self.corr_tree.get_children():
            self.corr_tree.delete(item)
        
        # Настраиваем колонки
        columns = list(corr_dict.keys())
        self.corr_tree["columns"] = columns
        self.corr_tree.heading("#0", text="Столбец", anchor=tk.CENTER)
        self.corr_tree.column("#0", width=100, anchor=tk.CENTER, stretch=False)
        
        for col in columns:
            self.corr_tree.heading(col, text=col, anchor=tk.CENTER)
            self.corr_tree.column(col, width=80, anchor=tk.CENTER)
        
        # Заполняем таблицу
        for i, row_col in enumerate(columns):
            values = [f"{corr_dict[row_col][col]:.4f}" for col in columns]
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.corr_tree.insert("", "end", text=row_col, values=values, tags=(tag,))
    
    def clean_data(self):
        selected = self.clean_file_var.get()
        if not selected:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
    
        file_id = selected.split(":")[0]
    
        try:
            response = clean_data_api(file_id)
            print(f"Status code:{response.status_code}")
            print(f"Response Text: {response.text}")
            if response.status_code == 200:
                try:
                    result = response.json()
                except Exception as e:
                    show_error("Ошибка", 
                              f"Ошибка при разборе ответа сервера:{str(e)}")
                    return
                stats = result.get("stats", {})
            
                # Формируем подробное сообщение о результатах очистки
                message = f"Данные успешно очищены. ID нового файла: {result["id"]}\n\n"
                message += f"Статистика очистки:\n"
                message += f"- Исходное количество строк: {stats.get("original_count", 0)}\n"
                message += f"- Конечное количество строк: {stats.get("final_count", 0)}\n"
                message += f"- Удалено дубликатов: {stats.get("duplicates_removed", 0)}\n"
                message += f"- Всего заполнено пропущенных значений: {stats.get("total_missing_filled", 0)}\n\n"
            
                # Добавляем информацию по каждому столбцу
                missing_filled = stats.get("missing_filled", {})
                if missing_filled:
                    message += "Заполнено пропущенных значений по столбцам:\n"
                    for col, count in missing_filled.items():
                        if count > 0:
                            message += f"  - {col}: {count}\n"
            
                # Добавляем информацию о оставшихся пропусках
                remaining_missing = stats.get("remaining_missing", {})
                if any(remaining_missing.values()):
                    message += "\nОставшиеся пропущенные значения:\n"
                    for col, count in remaining_missing.items():
                        if count > 0:
                            message += f"  - {col}: {count}\n"

                # обновляем текстовое поле со статистикой
                self.clean_stats_text.delete(1.0, tk.END)
                self.clean_stats_text.insert(tk.END, message)

                # Применяем выравнивание по центру ко всему тексту
                self.clean_stats_text.tag_add("center", "1.0", "end")    

                # устанавливаем теги для форматирования
                self.clean_stats_text.tag_configure("header", 
                                                   foreground="blue", 
                                                   font=("Consolas", 10, "bold"))
                self.clean_stats_text.tag_configure("highlight", 
                                                   foreground="green", 
                                                   font=("Consolas", 10, "bold"))

                # Применяем теги к определенным частям текста
                self.clean_stats_text.tag_add("header", "1.0", "2.0")  # Первая строка
                self.clean_stats_text.tag_add("header", "3.0", "4.0")  # Заголовок статистики
            
                # Обновляем статус
                self.clean_status.config(
                    text=f"Данные успешно очищены. Создан файл: {result["filename"]}"
                )
                self.load_files()    
            
                # Предлагаем посмотреть очищенные данные
                if ask_yesno("Успех", 
                            "Данные успешно очищены. Хотите посмотреть очищенные данные?"):
                    self.view_file_var.set(f"{result["id"]}: {result["filename"]}")
                    self.notebook.select(self.view_frame)
                    self.load_data()
            else:
                error_text = response.text
                show_error("Ошибка", 
                          f"Ошибка очистки данных: {response.status_code} - {error_text}")
        except Exception as e:
            show_error("Ошибка", f"Не удалось очистить данные: {str(e)}")