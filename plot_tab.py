import tkinter as tk
from tkinter import ttk
from api_client import get_stats_api, get_plot_api
from error_handling import show_error
from PIL import Image, ImageTk
import tempfile


class PlotTab:
    def __init__(self, notebook, load_files_callback):
        self.notebook = notebook
        self.load_files = load_files_callback
        self.frame = ttk.Frame(notebook)
        self.current_images = {}  # Для хранения текущих изображений и их увеличенных версий
        self.zoom_levels = {}  # Для хранения текущих уровней масштабирования
        self.canvas_image_ids = {}  # Для хранения идентификаторов изображений на Canvas
        
        # Словарь с требованиями к данным для каждого типа графика
        self.plot_requirements = {
            "Гистограмма": {"needs_x": False, "needs_y": True, "numeric_only": True},
            "Ящик с усами": {"needs_x": False, "needs_y": True, "numeric_only": True},
            "Точечная диаграмма": {"needs_x": True, "needs_y": True, "numeric_only": True},
            "Линейный график": {"needs_x": True, "needs_y": True, "numeric_only": True},
            "Зона заполнения": {"needs_x": True, "needs_y": True, "numeric_only": True},
            "Круговая диаграмма": {"needs_x": False, "needs_y": True, "numeric_only": False},
            "Столбчатая диаграмма": {"needs_x": True, "needs_y": True, "numeric_only": False},
            "Горизонтальная столбчатая": {"needs_x": True, "needs_y": True, "numeric_only": False},
            "График плотности": {"needs_x": False, "needs_y": True, "numeric_only": True},
            "Скрипичная диаграмма": {"needs_x": False, "needs_y": True, "numeric_only": True},
            "Тепловая карта": {"needs_x": False, "needs_y": False, "numeric_only": True},
            "Стекированная диаграмма": {"needs_x": True, "needs_y": False, "numeric_only": False},
            "Hexbin": {"needs_x": True, "needs_y": True, "numeric_only": True}
        }
        
        self.init_ui()
    
    def init_ui(self):
        # Построение графиков
        ttk.Label(self.frame, text="Выберите файл для построения графиков:").pack(pady=5)
        
        self.plot_file_var = tk.StringVar()
        self.plot_file_combo = ttk.Combobox(self.frame, textvariable=self.plot_file_var, 
                                           state="readonly")
        self.plot_file_combo.pack(pady=5)
        self.plot_file_combo.bind("<<ComboboxSelected>>", self.on_plot_file_selected)
        
        # Фрейм для выбора осей
        axes_frame = ttk.Frame(self.frame)
        axes_frame.pack(pady=5, fill="x")
        
        # Выбор оси X
        ttk.Label(axes_frame, text="Ось X:").grid(row=0, column=0, padx=5, sticky="w")
        self.x_axis_var = tk.StringVar()
        self.x_axis_combo = ttk.Combobox(axes_frame, textvariable=self.x_axis_var, 
                                        state="readonly", width=20)
        self.x_axis_combo.grid(row=0, column=1, padx=5)
        
        # Выбор оси Y
        ttk.Label(axes_frame, text="Ось Y:").grid(row=0, column=2, padx=5, sticky="w")
        self.y_axis_var = tk.StringVar()
        self.y_axis_combo = ttk.Combobox(axes_frame, textvariable=self.y_axis_var, 
                                        state="readonly", width=20)
        self.y_axis_combo.grid(row=0, column=3, padx=5)
        
        # Выбор типа графика
        ttk.Label(self.frame, text="Выберите тип графика:").pack(pady=5)
        self.plot_type_var = tk.StringVar(value="Гистограмма")
        plot_types = list(self.plot_requirements.keys())
        self.plot_type_combo = ttk.Combobox(self.frame, textvariable=self.plot_type_var, 
                                           values=plot_types, state="readonly")
        self.plot_type_combo.pack(pady=5)
        self.plot_type_combo.bind("<<ComboboxSelected>>", self.on_plot_type_selected)
        
        # Информация о требованиях к данным
        self.requirements_label = ttk.Label(self.frame, 
                                           text="Для гистограммы требуется 1 числовой столбец для оси Y", 
                                           foreground="blue", wraplength=400)
        self.requirements_label.pack(pady=5)
        
        # Кнопки построения
        buttons_frame = ttk.Frame(self.frame)
        buttons_frame.pack(pady=5)
        
        ttk.Button(buttons_frame, text="Построить график", 
                  command=self.generate_single_plot).pack(side="left", padx=5)
        
        # Область для отображения графиков
        self.plots_frame = ttk.Frame(self.frame)
        self.plots_frame.pack(pady=10, fill="both", expand=True)

        # Увеличиваем минимальные размеры области графиков
        self.plots_frame.config(width=1200, height=900)   
        
        # Полоса прокрутки для области графиков
        self.plots_canvas = tk.Canvas(self.plots_frame, width=1200, height=900)
        self.plots_v_scrollbar = ttk.Scrollbar(self.plots_frame, orient="vertical", 
                                              command=self.plots_canvas.yview)
        self.plots_h_scrollbar = ttk.Scrollbar(self.plots_frame, orient="horizontal", 
                                              command=self.plots_canvas.xview)
        self.plots_scrollable_frame = ttk.Frame(self.plots_canvas)
        
        self.plots_scrollable_frame.bind(
            "<Configure>",
            lambda e: self.plots_canvas.configure(scrollregion=self.plots_canvas.bbox("all"))
        )
        
        self.plots_canvas.create_window((0, 0), window=self.plots_scrollable_frame, anchor="nw")
        self.plots_canvas.configure(yscrollcommand=self.plots_v_scrollbar.set, 
                                   xscrollcommand=self.plots_h_scrollbar.set)
        
        self.plots_canvas.pack(side="left", fill="both", expand=True)
        self.plots_v_scrollbar.pack(side="right", fill="y")
        self.plots_h_scrollbar.pack(side="bottom", fill="x")
        
        # Инициализируем подсказку для текущего типа графика
        self.on_plot_type_selected(None)
    
    def on_plot_type_selected(self, event):
        """Обновление интерфейса при изменении типа графика"""
        plot_type = self.plot_type_var.get()
        requirements = self.plot_requirements.get(plot_type, {})
        
        # Обновляем текст с требованиями
        needs_x = requirements.get("needs_x", False)
        needs_y = requirements.get("needs_y", False)
        numeric_only = requirements.get("numeric_only", False)
        
        req_text = f"Для {plot_type.lower()} требуется: "
        if needs_x and needs_y:
            req_text += "столбец для оси X и столбец для оси Y"
        elif needs_x:
            req_text += "столбец для оси X"
        elif needs_y:
            req_text += "столбец для оси Y"
        else:
            req_text += "нет необходимости в выборе осей"
            
        if numeric_only:
            req_text += " (только числовые данные)"
            
        self.requirements_label.config(text=req_text)
        
        # Активируем/деактивируем комбо-боксы в зависимости от требований
        if needs_x:
            self.x_axis_combo.config(state="readonly")
        else:
            self.x_axis_combo.config(state="disabled")
            self.x_axis_var.set("")
            
        if needs_y:
            self.y_axis_combo.config(state="readonly")
        else:
            self.y_axis_combo.config(state="disabled")
            self.y_axis_var.set("")
    
    def update_file_options(self, file_options):
        """Обновление списка файлов в комбо-боксе"""
        self.plot_file_combo["values"] = file_options
        if file_options:
            self.plot_file_combo.current(0)
    
    def on_plot_file_selected(self, event):
        selected = self.plot_file_var.get()
        if not selected:
            return
        
        file_id = selected.split(":")[0]
        
        # Загружаем статистику для получения списка колонок
        try:
            response = get_stats_api(file_id)
            if response.status_code == 200:
                stats = response.json()
                columns = list(stats.get("mean", {}).keys())
                
                # Обновляем списки столбцов
                self.x_axis_combo["values"] = columns
                self.y_axis_combo["values"] = columns
                
        except Exception as e:
            show_error("Ошибка", f"Не удалось загрузить столбцы: {str(e)}")
    
    def validate_plot_requirements(self):
        """Проверка соответствия выбранных осей требованиям графика"""
        plot_type = self.plot_type_var.get()
        requirements = self.plot_requirements.get(plot_type, {})
        
        needs_x = requirements.get("needs_x", False)
        needs_y = requirements.get("needs_y", False)
        
        x_column = self.x_axis_var.get()
        y_column = self.y_axis_var.get()
        
        if needs_x and not x_column:
            show_error("Ошибка", f"Для {plot_type} необходимо выбрать столбец для оси X")
            return False
        
        if needs_y and not y_column:
            show_error("Ошибка", f"Для {plot_type} необходимо выбрать столбец для оси Y")
            return False
            
        return True
    
    def zoom_image(self, event, img_canvas, original_img, zoom_factor):
        """Увеличение/уменьшение изображения по клику мыши с изменением на 10%"""
        if img_canvas not in self.zoom_levels:
            self.zoom_levels[img_canvas] = 1.0  # Инициализация уровня масштабирования
        
        current_zoom = self.zoom_levels[img_canvas]
        
        if event.num == 1:  # Левая кнопка мыши - увеличение на 10%
            new_zoom = current_zoom * 1.1
        elif event.num == 3:  # Правая кнопка мыши - уменьшение на 10%
            new_zoom = current_zoom * 0.9
        else:
            return
        
        # Ограничиваем масштабирование
        new_zoom = max(0.5, min(3.0, new_zoom))
        self.zoom_levels[img_canvas] = new_zoom
        
        # Получаем текущий размер изображения
        width, height = original_img.size
        
        # Масштабируем изображение
        new_width = int(width * new_zoom)
        new_height = int(height * new_zoom)
        
        try:
            zoomed_img = original_img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        except AttributeError:
            # Для старых версий Pillow
            zoomed_img = original_img.resize((new_width, new_height), Image.LANCZOS)
        
        # Обновляем изображение на Canvas
        photo = ImageTk.PhotoImage(zoomed_img)
        
        # Обновляем изображение на Canvas с помощью itemconfig
        img_canvas.itemconfig(self.canvas_image_ids[img_canvas], image=photo)
        img_canvas.image = photo  # Сохраняем ссылку, чтобы избежать сборки мусора
        
        # Сохраняем увеличенное изображение
        self.current_images[img_canvas] = zoomed_img
        
        # Обновляем область прокрутки Canvas
        img_canvas.configure(scrollregion=img_canvas.bbox("all"))
    
    def generate_single_plot(self):
        """Построение одного графика"""
        if not self.validate_plot_requirements():
            return
        
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        x_column = self.x_axis_var.get()
        y_column = self.y_axis_var.get()
        
        # Преобразуем русское название типа графика в английское
        plot_type_map = {
            "Гистограмма": "histogram",
            "Ящик с усами": "boxplot",
            "Точечная диаграмма": "scatter",
            "Линейный график": "line",
            "Зона заполнения": "area",
            "Круговая диаграмма": "pie",
            "Столбчатая диаграмма": "bar",
            "Горизонтальная столбчатая": "barh",
            "График плотности": "density",
            "Скрипичная диаграмма": "violin",
            "Тепловая карта": "heatmap",
            "Стекированная диаграмма": "stacked",
            "Hexbin": "hexbin"
        }
        plot_type = plot_type_map.get(plot_type_ru, "histogram")
        
        if not selected_file:
            show_error("Ошибка", "Пожалуйста, выберите файл")
            return
        
        file_id = selected_file.split(":")[0]
        
        try:
            # Очищаем область графиков
            for widget in self.plots_scrollable_frame.winfo_children():
                widget.destroy()
            
            # Очищаем словари с изображениями и уровнями масштабирования
            self.current_images = {}
            self.zoom_levels = {}
            self.canvas_image_ids = {}
            
            # Создаем прогресс-бар
            progress = ttk.Progressbar(self.plots_frame, mode="indeterminate")
            progress.pack(fill="x", pady=5)
            progress.start()
            
            try:
                # Получаем график с сервера
                response = get_plot_api(file_id, x_column, y_column, plot_type)
                
                if response.status_code == 200:
                    # Проверяем, что ответ содержит данные
                    if not response.content:
                        show_error("Ошибка", "Сервер вернул пустой ответ")
                        return
                    
                    # Проверяем, является ли ответ изображением
                    if response.headers.get('Content-Type', '').startswith('image/'):
                        # Сохраняем изображение во временный файл
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
                            tmp.write(response.content)
                            tmp_path = tmp.name
                        
                        # Загружаем изображение
                        original_img = Image.open(tmp_path)
                        
                        # Создаем уменьшенную версию для отображения
                        display_img = original_img.copy()
                        
                        # Используем совместимый метод изменения размера
                        try:
                            display_img.thumbnail((1000, 600), Image.Resampling.LANCZOS)
                        except AttributeError:
                            # Для старых версий Pillow
                            display_img.thumbnail((1000, 600), Image.LANCZOS)
                        
                        # Отображаем изображение
                        photo = ImageTk.PhotoImage(display_img)
                        
                        # Создаем заголовок
                        title = f"{plot_type_ru}"
                        if x_column:
                            title += f": X={x_column}"
                        if y_column:
                            title += f", Y={y_column}"
                        
                        title_label = ttk.Label(self.plots_scrollable_frame, 
                                               text=title, 
                                               font=("Arial", 12, "bold"))
                        title_label.pack(pady=10)
                        
                        # Создаем фрейм для изображения с полосами прокрутки
                        img_frame = ttk.Frame(self.plots_scrollable_frame, 
                                             width=1000, height=800)
                        img_frame.pack(fill="both", expand=True, pady=10)
                        
                        # Создаем Canvas для изображения с полосами прокрутки
                        img_canvas = tk.Canvas(img_frame, width=1000, height=600)
                        img_v_scrollbar = ttk.Scrollbar(img_frame, orient="vertical", 
                                                       command=img_canvas.yview)
                        img_h_scrollbar = ttk.Scrollbar(img_frame, orient="horizontal", 
                                                       command=img_canvas.xview)
                        
                        img_canvas.configure(yscrollcommand=img_v_scrollbar.set, 
                                           xscrollcommand=img_h_scrollbar.set)
                        
                        # Размещаем элементы
                        img_canvas.grid(row=0, column=0, sticky="nsew")
                        img_v_scrollbar.grid(row=0, column=1, sticky="ns")
                        img_h_scrollbar.grid(row=1, column=0, sticky="ew")
                        
                        img_frame.grid_rowconfigure(0, weight=1)
                        img_frame.grid_columnconfigure(0, weight=1)
                        
                        # Добавляем изображение на Canvas
                        image_id = img_canvas.create_image(0, 0, anchor="nw", image=photo)
                        img_canvas.image = photo  # сохраняем ссылку
                        
                        # Сохраняем идентификатор изображения на Canvas
                        self.canvas_image_ids[img_canvas] = image_id
                        
                        # Устанавливаем область прокрутки
                        img_canvas.configure(scrollregion=img_canvas.bbox("all"))
                        
                        # Сохраняем оригинальное изображение для масштабирования
                        self.current_images[img_canvas] = original_img
                        self.zoom_levels[img_canvas] = 1.0  # Начальный уровень масштабирования
                        
                        # Добавляем обработчики событий для масштабирования
                        img_canvas.bind("<Button-1>", 
                                       lambda e: self.zoom_image(e, img_canvas, original_img, 1.1))
                        img_canvas.bind("<Button-3>", 
                                       lambda e: self.zoom_image(e, img_canvas, original_img, 0.9))
                        
                        # Добавляем подсказку
                        tooltip = ttk.Label(self.plots_scrollable_frame, 
                                           text="ЛКМ - увеличить на 10%, ПКМ - уменьшить на 10%",
                                           foreground="gray", font=("Arial", 9))
                        tooltip.pack(pady=5)
                        
                        # Обновляем область прокрутки
                        self.plots_canvas.configure(scrollregion=self.plots_canvas.bbox("all"))
                    else:
                        # Пытаемся прочитать JSON с ошибкой
                        try:
                            error_data = response.json()
                            error_msg = error_data.get('error', 'Неизвестная ошибка сервера')
                        except:
                            error_msg = response.text[:200]  # Берем первые 200 символов текста ответа
                        show_error("Ошибка", f"Сервер вернул не изображение: {error_msg}")
                else:
                    # Пытаемся прочитать JSON с ошибкой
                    try:
                        error_data = response.json()
                        error_msg = error_data.get('error', 'Неизвестная ошибка сервера')
                    except:
                        error_msg = response.text[:200]  # Берем первые 200 символов текста ответа
                    show_error("Ошибка", f"Ошибка сервера (код {response.status_code}): {error_msg}")
            
            except Exception as e:
                show_error("Ошибка", f"Не удалось построить график: {str(e)}")
            
            finally:
                # Останавливаем и скрываем прогресс-бар
                progress.stop()
                progress.destroy()
                
        except Exception as e:
            show_error("Ошибка", f"Не удалось построить график: {str(e)}")