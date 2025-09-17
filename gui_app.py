import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext
import pandas as pd
import io
from plot_tab import PlotTab
from api_client import upload_file_api, get_files_api, get_stats_api
from api_client import clean_data_api, download_file_api
from api_client import clean_data_api, download_file_api, register_api, login_api
from api_client import logout_api, get_current_user_api, update_file_access_api
from error_handling import show_error, show_info, ask_yesno

class AuthDialog:
    """Диалоговое окно для регистрации и входа"""
    def __init__(self, parent, on_login_success):
        self.parent = parent
        self.on_login_success = on_login_success
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Аутентификация")
        self.dialog.geometry("400x300")
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Переменные для хранения данных
        self.username = tk.StringVar()
        self.email = tk.StringVar()
        self.password = tk.StringVar()
        
        self.create_widgets()
    
    def create_widgets(self):
        # Создаем notebook для переключения между входом и регистрацией
        notebook = ttk.Notebook(self.dialog)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Вкладка входа
        login_frame = ttk.Frame(notebook, padding=10)
        notebook.add(login_frame, text="Вход")
        
        ttk.Label(login_frame, text="Имя пользователя:").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(login_frame, textvariable=self.username).grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(login_frame, text="Пароль:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(login_frame, textvariable=self.password, show="*").grid(row=1, column=1, pady=5, padx=5)
        
        ttk.Button(login_frame, text="Войти", command=self.login).grid(row=2, column=0, columnspan=2, pady=10)
        
        # Вкладка регистрации
        register_frame = ttk.Frame(notebook, padding=10)
        notebook.add(register_frame, text="Регистрация")
        
        ttk.Label(register_frame, text="Имя пользователя:").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(register_frame, textvariable=self.username).grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(register_frame, text="Email:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(register_frame, textvariable=self.email).grid(row=1, column=1, pady=5, padx=5)
        
        ttk.Label(register_frame, text="Пароль:").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(register_frame, textvariable=self.password, show="*").grid(row=2, column=1, pady=5, padx=5)
        
        ttk.Button(register_frame, text="Зарегистрироваться", command=self.register).grid(row=3, column=0, columnspan=2, pady=10)
    
    def login(self):
        username = self.username.get()
        password = self.password.get()
        
        if not username or not password:
            show_error("Ошибка", "Заполните все поля")
            return
        
        try:
            response = login_api(username, password)
            if response.status_code == 200:
                user_data = response.json()
                self.on_login_success(user_data)
                
                self.dialog.destroy()
            else:
                error_msg = response.json().get('error', 'Ошибка входа')
                show_error("Ошибка", error_msg)
        except Exception as e:
            show_error("Ошибка", f"Не удалось войти: {str(e)}")
    
    def register(self):
        username = self.username.get()
        email = self.email.get()
        password = self.password.get()
        
        if not username or not email or not password:
            show_error("Ошибка", "Заполните все поля")
            return
        
        try:
            response = register_api(username, email, password)
            if response.status_code == 201:
                show_info("Успех", "Регистрация прошла успешно. Теперь вы можете войти.")
                # Очищаем поля пароля
                self.password.set("")
            else:
                error_msg = response.json().get('error', 'Ошибка регистрации')
                show_error("Ошибка", error_msg)
        except Exception as e:
            show_error("Ошибка", f"Не удалось зарегистрироваться: {str(e)}")


class AnalyticsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Сервис аналитики данных")
        self.root.geometry("1200x900")
        
        # Текущий пользователь
        self.current_user = None
        
        # Создаем меню
        self.menubar = tk.Menu(self.root)
        self.user_menu = tk.Menu(self.menubar, tearoff=0)
        self.create_menu()
        
        # Создаем статусную строку
        self.status_var = tk.StringVar()
        self.status_var.set("Не авторизован")
        status_bar = ttk.Label(root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Создаем вкладки
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(pady=10, expand=True, fill='both')
        
        # Создаем фреймы для вкладки
        self.upload_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.files_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.view_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.stats_frame = ttk.Frame(self.notebook, width=800, height=600)
        self.clean_frame = ttk.Frame(self.notebook, width=800, height=600)
        
        self.upload_frame.pack(fill='both', expand=True)
        self.files_frame.pack(fill='both', expand=True)
        self.view_frame.pack(fill='both', expand=True)
        self.stats_frame.pack(fill='both', expand=True)
        self.clean_frame.pack(fill='both', expand=True)
        
        self.notebook.add(self.upload_frame, text='Загрузка файла')
        self.notebook.add(self.files_frame, text='Список файлов')
        self.notebook.add(self.view_frame, text='Просмотр данных')
        self.notebook.add(self.stats_frame, text='Статистика')
        self.notebook.add(self.clean_frame, text='Очистка данных')
        
        # Инициализируем интерфейс
        self.init_upload_tab()
        self.init_files_tab()
        self.init_view_tab()
        self.init_stats_tab()
        self.init_clean_tab()
        
        # Создаем вкладку для графиков
        self.plot_tab = PlotTab(self.notebook, self.load_files)
        self.notebook.add(self.plot_tab.frame, text='Графики')
        
        # Показываем диалог аутентификации
        self.show_auth_dialog()
    
    def create_menu(self):
        """Создание меню приложения"""
        # Меню пользователя
        self.user_menu.add_command(label="Войти", command=self.show_auth_dialog)
        self.user_menu.add_command(label="Выйти", command=self.logout, state="disabled")
        self.user_menu.add_separator()
        self.user_menu.add_command(label="Обновить данные", command=self.load_files)
        self.user_menu.add_separator()
        self.user_menu.add_command(label="Выход", command=self.root.quit)
        
        self.menubar.add_cascade(label="Пользователь", menu=self.user_menu)
        self.root.config(menu=self.menubar)
    
    def show_auth_dialog(self):
        """Показ диалога аутентификации"""
        AuthDialog(self.root, self.on_login_success)
    
    def on_login_success(self, response_data):
        """Обработка успешного входа"""
        print(f"Response data: {response_data}")  # Отладочная информация
        self.current_user = response_data.get('user')
        print(f"Current user: {self.current_user}")  # Отладочная информация
        if self.current_user and "username" in self.current_user:
            username = self.current_user['username']
            print(f"Setting status to: Пользователь: {username}")  # Отладочная информация
        #self.status_var.set(f"Вошли как: {self.current_user['username']}")
            self.status_var.set(f"Пользователь: {self.current_user['username']}")

            self.root.update_idletasks()
        
        # Обновляем меню
            self.user_menu.entryconfig("Войти", state="disabled")
            self.user_menu.entryconfig("Выйти", state="normal")
        
        # Загружаем файлы пользователя
            self.load_files()
        else:
             # Если данные пользователя не получены, показываем ошибку
            show_error("Ошибка", "Не удалось получить данные пользователя")
            self.status_var.set("Не авторизован")


    
    def logout(self):
        """Выход из системы"""
        try:
            response = logout_api()
            if response.status_code == 200:
                self.current_user = None
                self.status_var.set("Не авторизован")
                
                # Обновляем меню
                self.user_menu.entryconfig("Войти", state="normal")
                self.user_menu.entryconfig("Выйти", state="disabled")
                
                # Очищаем данные
                self.clear_all_tabs()
                
                # Показываем диалог аутентификации
                self.show_auth_dialog()
            else:
                show_error("Ошибка", "Не удалось выйти из системы")
        except Exception as e:
            show_error("Ошибка", f"Не удалось выйти: {str(e)}")
    
    def clear_all_tabs(self):
        """Очистка всех вкладок при выходе"""
        # Очищаем список файлов
        for item in self.files_tree.get_children():
            self.files_tree.delete(item)
        
        # Очищаем просмотр данных
        for item in self.data_tree.get_children():
            self.data_tree.delete(item)
        
        # Очищаем статистику
        for frame in [self.mean_frame, self.median_frame, self.corr_frame]:
            for widget in frame.winfo_children():
                if isinstance(widget, ttk.Treeview):
                    for item in widget.get_children():
                        widget.delete(item)
        
        # Очищаем вкладку очистки данных
        self.clean_stats_text.delete(1.0, tk.END)
        self.clean_status.config(text="")
    
    def init_upload_tab(self):
        # Загрузка файла
        ttk.Label(self.upload_frame, text="Выберите файл для загрузки:").pack(pady=5)
        
        self.file_path = ttk.Entry(self.upload_frame, width=70)
        self.file_path.pack(pady=5)
        
        ttk.Button(self.upload_frame, text="Обзор", command=self.browse_file).pack(pady=5)
        ttk.Button(self.upload_frame, text="Загрузить", command=self.upload_file).pack(pady=5)
        
        self.upload_status = ttk.Label(self.upload_frame, text="")
        self.upload_status.pack(pady=5)
    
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
        if not self.current_user:
            show_error("Ошибка", "Необходимо войти в систему")
            self.show_auth_dialog()
            return
        
        file_path = self.file_path.get()
        if not file_path:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
        
        try:
            response = upload_file_api(file_path)
            print(f"Upload response status: {response.status_code}")  # Debug
            print(f"Upload response text: {response.text}")  # Debug
            if response.status_code == 200:
                self.upload_status.config(
                    text=f"Файл успешно загружен. ID: {response.json()['id']}"
                )
                self.load_files()
            else:
                try:
                     error_data = response.json()
                     error_msg = error_data.get('error', 'Ошибка загрузки')
                except:
                     error_msg = response.text

                show_error("Ошибка", response.json().get('error', 'Ошибка загрузки'))
        except Exception as e:
            show_error("Ошибка", f"Не удалось загрузить файл: {str(e)}")

    def load_files(self):
        """Загрузка списка файлов с сервера"""
        if not self.current_user:
            print("Пользователь не авторизован")
            return
        
        try:
            response = get_files_api()
            print(f"Status code: {response.status_code}")  # Отладочная информация
            if response.status_code == 200:
                files = response.json()
                self.all_files = files
                self.total_files = len(files)
                
                self.display_files_page()
                print(f"Files received: {files}")  # Отладочная информация

                # Очищаем таблицу
                for item in self.files_tree.get_children():
                    self.files_tree.delete(item)
                
                # Заполняем таблицу
                for i, file in enumerate(files):
                    # Определяем тег в зависимости от владельца
                    tags = ("evenrow",)
                    if i %2 == 0:
                        tags = ("evenrow",)
                    
                    else:
                        tags = ('oddrow',)
                    
                    self.files_tree.insert("", "end", values=(
                        file['id'], 
                        file['filename'], 
                        file['uploaded_at'],
                        "Вы" if file.get('is_owner', False) else "Другой пользователь",
                        "Да" if file.get('is_public', False) else "Нет"
                    ), tags=tags)
                
                # Обновляем комбо-боксы
                file_options = [f"{f['id']}: {f['filename']}" for f in files]
                self.stats_file_combo['values'] = file_options
                self.clean_file_combo['values'] = file_options
                self.view_file_combo['values'] = file_options
                
                # Обновляем комбо-бокс в plot_tab
                self.plot_tab.update_file_options(file_options)
                
                if file_options:
                    self.stats_file_combo.current(0)
                    self.clean_file_combo.current(0)
                    self.view_file_combo.current(0)
            else:
                print(f"Error response: {response.text}")  # Отладочная информация
                show_error("Ошибка", "Не удалось загрузить список файлов")
        except Exception as e:
            print(f"Exception in load_files: {str(e)}")  # Отладочная информация
            show_error("Ошибка", f"Не удалось загрузить список файлов: {str(e)}")




    def init_files_tab(self):
        # Список файлов
        ttk.Button(self.files_frame, text="Обновить список", 
                  command=self.load_files).pack(pady=5)
        
        # Таблица для отображения файлов
        columns = ("ID", "Имя файла", "Дата загрузки", "Владелец", "Публичный")
        self.files_tree = ttk.Treeview(self.files_frame, columns=columns, 
                                      show="headings", height=15)
        
        for col in columns:
            self.files_tree.heading(col, text=col, anchor=tk.CENTER)
            self.files_tree.column(col, width=120, anchor=tk.CENTER)

        # Настраиваем теги для чередования цветов
        self.files_tree.tag_configure('evenrow', background='#f0f0f0')
        self.files_tree.tag_configure('oddrow', background='white')
        #self.files_tree.tag_configure('own_file', background='#e0f0e0')
        
        self.files_tree.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Полоса прокрутки для таблицы
        scrollbar = ttk.Scrollbar(self.files_frame, orient="vertical", 
                                 command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        
          
# Добавляем пагинацию
        pagination_frame = ttk.Frame(self.files_frame)
        pagination_frame.pack(pady=5)
    
        self.files_page = 1
        self.files_per_page = 10
        self.total_files = 0
    
        ttk.Button(pagination_frame, text="←", width=3, 
                   command=lambda: self.change_files_page(-1)).pack(side=tk.LEFT, padx=2)
    
        self.page_label = ttk.Label(pagination_frame, text="Страница 1")
        self.page_label.pack(side=tk.LEFT, padx=5)
    
        ttk.Button(pagination_frame, text="→", width=3, 
                   command=lambda: self.change_files_page(1)).pack(side=tk.LEFT, padx=2)
    
    # Выбор количества файлов на странице
        ttk.Label(pagination_frame, text="Файлов на странице:").pack(side=tk.LEFT, padx=5)
        self.per_page_var = tk.StringVar(value="10")
        per_page_combo = ttk.Combobox(pagination_frame, textvariable=self.per_page_var, 
                                     values=["5", "10", "20", "50"], width=5, state="readonly")
        per_page_combo.pack(side=tk.LEFT, padx=5)
        per_page_combo.bind("<<ComboboxSelected>>", self.change_per_page)

    def change_files_page(self, direction):
        new_page = self.files_page + direction
        total_pages = max(1, (self.total_files + self.files_per_page - 1) // self.files_per_page)
    
        if 1 <= new_page <= total_pages:
            self.files_page = new_page
            self.display_files_page()

    def change_per_page(self, event):
        self.files_per_page = int(self.per_page_var.get())
        self.files_page = 1
        self.display_files_page()

    def display_files_page(self):
    # Очищаем таблицу
        for item in self.files_tree.get_children():
         self.files_tree.delete(item)
    
    # Вычисляем начальный и конечный индекс
        start_idx = (self.files_page - 1) * self.files_per_page
        end_idx = min(start_idx + self.files_per_page, self.total_files)
    
    # Заполняем таблицу файлами для текущей страницы
        for i, file in enumerate(self.all_files[start_idx:end_idx]):
            tags = ("evenrow",) if (start_idx + i) % 2 == 0 else ("oddrow",)
        
            self.files_tree.insert("", "end", values=(
            file['id'], 
            file['filename'], 
            file['uploaded_at'],
            "Вы" if file.get('is_owner', False) else "Другой пользователь",
            "Да" if file.get('is_public', False) else "Нет"
        ), tags=tags)
    
    # Обновляем информацию о странице
        total_pages = max(1, (self.total_files + self.files_per_page - 1) // self.files_per_page)
        self.page_label.config(text=f"Страница {self.files_page} из {total_pages}")   
        # Контекстное меню для управления доступом
       # self.setup_context_menu()
    
    def setup_context_menu(self):
        """Настройка контекстного меню для управления доступом к файлам"""
        self.context_menu = tk.Menu(self.files_tree, tearoff=0)
        self.context_menu.add_command(label="Сделать публичным", 
                                     command=lambda: self.toggle_file_access(True))
        self.context_menu.add_command(label="Сделать приватным", 
                                     command=lambda: self.toggle_file_access(False))
        
        # Привязываем контекстное меню к дереву файлов
        self.files_tree.bind("<Button-3>", self.show_context_menu)
    
    def show_context_menu(self, event):
        """Показ контекстного меню при правом клике"""
        item = self.files_tree.identify_row(event.y)
        if item:
            self.files_tree.selection_set(item)
            file_id = self.files_tree.item(item)['values'][0]
            is_owner = self.files_tree.item(item)['values'][3] == "Вы"
            
            # Показываем меню только для собственных файлов
            if is_owner:
                self.context_menu.post(event.x_root, event.y_root)
    
    def toggle_file_access(self, make_public):
        """Изменение уровня доступа к файлу"""
        selected_item = self.files_tree.selection()
        if not selected_item:
            show_error("Ошибка", "Файл не выбран")
            return
        
        item = selected_item[0]
        file_id = self.files_tree.item(item)['values'][0]
        
        try:
            response = update_file_access_api(file_id, make_public)
            if response.status_code == 200:
                result = response.json()
                show_info("Успех", f"Файл теперь {'публичный' if make_public else 'приватный'}")
                
                # Обновляем отображение в таблице
                self.files_tree.set(item, "Публичный", "Да" if make_public else "Нет")
                
                # Перезагружаем файлы для обновления списка
                self.load_files()
            else:
                error_msg = response.json().get('error', 'Не удалось изменить доступ')
                show_error("Ошибка", error_msg)
        except Exception as e:
            show_error("Ошибка", f"Не удалось изменить доступ: {str(e)}")
    
    def load_data(self):
        """Загрузка и отображение данных выбранного файла"""
        if not self.current_user:
            show_error("Ошибка", "Необходимо войти в систему")
            self.show_auth_dialog()
            return
        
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
                extension = filename.split('.')[-1].lower()
                
                if extension == "csv":
                    df = pd.read_csv(io.BytesIO(response.content))
                elif extension == "xlsx":
                    df = pd.read_excel(io.BytesIO(response.content), engine="openpyxl")
                elif extension == "xls":
                    df = pd.read_excel(io.BytesIO(response.content), engine="xlrd")
                else:
                    show_error("Ошибка", "Неподдерживаемый формат файла")
                    return
                self.current_df = df
                self.data_page = 1
                self.display_data_page()
                # Очищаем таблицу
                for item in self.data_tree.get_children():
                    self.data_tree.delete(item)
                
                # Настраиваем колонки таблицы
                columns = list(df.columns)
                self.data_tree['columns'] = columns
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
        
        # Добавляем пагинацию для данных
        data_pagination_frame = ttk.Frame(self.view_frame)
        data_pagination_frame.pack(pady=5)
    
        self.data_page = 1
        self.rows_per_page = 50
        self.rows_per_page_var = tk.StringVar(value="50")
    
        ttk.Button(data_pagination_frame, text="←", width=3, 
                  command=lambda: self.change_data_page(-1)).pack(side=tk.LEFT, padx=2)
    
        self.data_page_label = ttk.Label(data_pagination_frame, text="Страница 1")
        self.data_page_label.pack(side=tk.LEFT, padx=5)
    
        ttk.Button(data_pagination_frame, text="→", width=3, 
                  command=lambda: self.change_data_page(1)).pack(side=tk.LEFT, padx=2)
    
        # Выбор количества строк на странице
        ttk.Label(data_pagination_frame, text="Строк на странице:").pack(side=tk.LEFT, padx=5)
        rows_combo = ttk.Combobox(data_pagination_frame, textvariable=self.rows_per_page_var, 
                                 values=["20", "50", "100", "200"], width=5, state="readonly")
        rows_combo.pack(side=tk.LEFT, padx=5)
        rows_combo.bind("<<ComboboxSelected>>", self.change_rows_per_page)

        # Настраиваем теги для чередования цветов
        self.data_tree.tag_configure('evenrow', background='#f0f0f0')
        self.data_tree.tag_configure('oddrow', background='white')
        
        self.data_tree.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Полосы прокрутки
        v_scrollbar = ttk.Scrollbar(self.view_frame, orient="vertical", 
                                   command=self.data_tree.yview)
        h_scrollbar = ttk.Scrollbar(self.view_frame, orient="horizontal", 
                                   command=self.data_tree.xview)
        self.data_tree.configure(yscrollcommand=v_scrollbar.set, 
                                xscrollcommand=h_scrollbar.set)
        
        v_scrollbar.pack(side="right", fill="y")
        h_scrollbar.pack(side="bottom", fill="x")

    def change_data_page(self, direction):
        if not hasattr(self, 'current_df') or self.current_df is None:
            return
        
        new_page = self.data_page + direction
        total_pages = max(1, (len(self.current_df) + self.rows_per_page - 1) // self.rows_per_page)
        
        if 1 <= new_page <= total_pages:
            self.data_page = new_page
            self.display_data_page()

    def change_rows_per_page(self, event):
        self.rows_per_page = int(self.rows_per_page_var.get())
        self.data_page = 1
        if hasattr(self, 'current_df') and self.current_df is not None:
            self.display_data_page()

    def display_data_page(self):
        # Очищаем таблицу
        for item in self.data_tree.get_children():
            self.data_tree.delete(item)
        
        # Вычисляем начальный и конечный индекс
        start_idx = (self.data_page - 1) * self.rows_per_page
        end_idx = min(start_idx + self.rows_per_page, len(self.current_df))
        
        # Заполняем таблицу данными для текущей страницы
        for i, row in self.current_df.iloc[start_idx:end_idx].iterrows():
            values = [row[col] for col in self.current_df.columns]
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", text=i+1, values=values, tags=(tag,))
        
        # Обновляем информацию о странице
        total_pages = max(1, (len(self.current_df) + self.rows_per_page - 1) // self.rows_per_page)
        self.data_page_label.config(text=f"Страница {self.data_page} из {total_pages}")

    

    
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
        self.stats_notebook.pack(pady=5, padx=10, fill='both', expand=True)
        
        # Вкладка для средних значения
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
        self.corr_tree.tag_configure('evenrow', background='#f0f0f0')
        self.corr_tree.tag_configure('oddrow', background='white')

        self.corr_tree.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(parent, orient="vertical", 
                                 command=self.corr_tree.yview)
        self.corr_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
    
    def get_stats(self):
        if not self.current_user:
            show_error("Ошибка", "Необходимо войти в систему")
            self.show_auth_dialog()
            return
        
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
                self.display_stats(self.mean_frame, stats.get('mean', {}))
                
                # Отображаем медианы
                self.display_stats(self.median_frame, stats.get('median', {}))
                
                # Отображаем корреляции
                self.display_correlations(stats.get('correlation', {}))
                
            else:
                error_msg = response.json().get('error', 'Не удалось получить статистику')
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
        self.corr_tree['columns'] = columns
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
        self.clean_status.pack(pady=5, padx=10, fill='both', expand=True)
    
        # Добавим текстовое поле для отображения подробной статистики
        self.clean_stats_text = scrolledtext.ScrolledText(
            self.clean_frame, width=80, wrap=tk.WORD, 
            font=("Consolas", 10)  # Моноширинный шрифт для лучшего выравниявания
        )
        
        # Для текстового поля настроим выравнивание по центру через теги
        self.clean_stats_text.tag_configure("center", justify='center')
        self.clean_stats_text.pack(pady=5, padx=10, fill='both', expand=True)
        
    
    def clean_data(self):
        if not self.current_user:
            show_error("Ошибка", "Необходимо войти в систему")
            self.show_auth_dialog()
            return
        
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
            
                # Формируем подробное сообщение о результатам очистки
                message = f"Данные успешно очищены. ID нового файла: {result['id']}\n\n"
                message += f"Статистика очистки:\n"
                message += f"- Исходное количество строк: {stats.get('original_count', 0)}\n"
                message += f"- Конечное количество строк: {stats.get('final_count', 0)}\n"
                message += f"- Удалено дубликатов: {stats.get('duplicates_removed', 0)}\n"
                message += f"- Всего заполнено пропущенных значений: {stats.get('total_missing_filled', 0)}\n\n"
            
                # Добавляем информацию по каждому столбцу
                missing_filled = stats.get('missing_filled', {})
                if missing_filled:
                    message += "Заполнено пропущенных значений по столбцам:\n"
                    for col, count in missing_filled.items():
                        if count > 0:
                            message += f"  - {col}: {count}\n"
            
                # Добавляем информацию о оставшихся пропусках
                remaining_missing = stats.get('remaining_missing', {})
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
                                                   font=('Consolas', 10, 'bold'))
                self.clean_stats_text.tag_configure("highlight", 
                                                   foreground="green", 
                                                   font=('Consolas', 10, 'bold'))

                # Применяем теги к определенным частям текста
                self.clean_stats_text.tag_add("header", "1.0", "2.0")  # Первая строка
                self.clean_stats_text.tag_add("header", "3.0", "4.0")  # Заголовок статистики
            
                # Обновляем статус
                self.clean_status.config(
                    text=f"Данные успешно очищены. Создан файл: {result['filename']}"
                )
                self.load_files()    
            
                # Предлагаем посмотреть очищенные данные
                if ask_yesno("Успех", 
                            "Данные успешно очищены. Хотите посмотреть очищенные данные?"):
                    self.view_file_var.set(f"{result['id']}: {result['filename']}")
                    self.notebook.select(self.view_frame)
                    self.load_data()
            else:
                error_text = response.text
                show_error("Ошибка", 
                          f"Ошибка очистки данных: {response.status_code} - {error_text}")
        except Exception as e:
            show_error("Ошибка", f"Не удалось очистить данные: {str(e)}")