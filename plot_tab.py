import tkinter as tk
from tkinter import ttk, filedialog
from api_client import get_stats_api, get_plot_api, get_plots_api
from error_handling import show_error, show_info
from PIL import Image, ImageTk
import tempfile

class PlotTab:
    def __init__(self, notebook, load_files_callback):
        self.notebook = notebook
        self.load_files = load_files_callback
        self.frame = ttk.Frame(notebook)
        self.init_ui()
    
    def init_ui(self):
        # Построение графиков
        ttk.Label(self.frame, text="Выберите файл для построения графиков:").pack(pady=5)
        
        self.plot_file_var = tk.StringVar()
        self.plot_file_combo = ttk.Combobox(self.frame, textvariable=self.plot_file_var, state="readonly")
        self.plot_file_combo.pack(pady=5)
        self.plot_file_combo.bind("<<ComboboxSelected>>", self.on_plot_file_selected)
        
        # Фрейм для выбора столбцов
        columns_frame = ttk.Frame(self.frame)
        columns_frame.pack(pady=5, fill="x")
        
        ttk.Label(columns_frame, text="Доступные столбцы:").pack(side="left")
        ttk.Label(columns_frame, text="Выбранные столбцы:").pack(side="right")
        
        # Фреймы для списков столбцов
        lists_frame = ttk.Frame(self.frame)
        lists_frame.pack(pady=5, fill="both", expand=True)
        
        # Список доступных столбцов
        available_frame = ttk.Frame(lists_frame)
        available_frame.pack(side="left", fill="both", expand=True, padx=5)
        
        ttk.Label(available_frame, text="Доступные").pack()
        self.available_columns = tk.Listbox(available_frame, selectmode=tk.MULTIPLE, height=10, justify=tk.CENTER)

        # Настраиваем чередование цветов для списка
        self.available_columns.configure(bg="white")
        self.available_columns.pack(fill="both", expand=True)


        
        
        # Кнопки для перемещения столбцов
        buttons_frame = ttk.Frame(lists_frame)
        buttons_frame.pack(side="left", fill="y", padx=5)
        
        ttk.Button(buttons_frame, text=">", command=self.add_columns).pack(pady=5)
        ttk.Button(buttons_frame, text="<", command=self.remove_columns).pack(pady=5)
        ttk.Button(buttons_frame, text=">>", command=self.add_all_columns).pack(pady=5)
        ttk.Button(buttons_frame, text="<<", command=self.remove_all_columns).pack(pady=5)
        
        # Список выбранных столбцов
        selected_frame = ttk.Frame(lists_frame)
        selected_frame.pack(side="right", fill="both", expand=True, padx=5)
        
        ttk.Label(selected_frame, text="Выбранные").pack()
        self.selected_columns = tk.Listbox(selected_frame, selectmode=tk.MULTIPLE, height=10, justify=tk.CENTER)

        # Настраиваем чередование цветов для списка
        self.selected_columns.configure(bg="white")
        self.selected_columns.pack(fill="both", expand=True)

   
        # Выбор типа графика
        ttk.Label(self.frame, text="Выберите тип графика:").pack(pady=5)
        self.plot_type_var = tk.StringVar(value="Гистограмма")
        plot_types = [
            "Гистограмма", "Ящик с усами", "Точечная диаграмма", 
            "Линейный график", "Зона заполнения", "Круговая диаграмма",
            "Столбчатая диаграмма", "Горизонтальная столбчатая", 
            "График плотности", "Скрипичная диаграмма", "Тепловая карта",
            "Стекированная диаграмма", "Hexbin"
        ]
        self.plot_type_combo = ttk.Combobox(self.frame, textvariable=self.plot_type_var, 
                                           values=plot_types, state="readonly")
        self.plot_type_combo.pack(pady=5)
        
        # Количество графиков в ряду
        ttk.Label(self.frame, text="Количество графиков в ряду:").pack(pady=5)
        self.plots_per_row_var = tk.StringVar(value="2")
        plots_per_row_options = ["1", "2", "3", "4"]
        self.plots_per_row_combo = ttk.Combobox(self.frame, textvariable=self.plots_per_row_var, 
                                               values=plots_per_row_options, state="readonly", width=10)
        self.plots_per_row_combo.pack(pady=5)
        
        # Кнопки построения
        buttons_frame = ttk.Frame(self.frame)
        buttons_frame.pack(pady=5)
        
        ttk.Button(buttons_frame, text="Построить один график", command=self.generate_single_plot).pack(side="left", padx=5)
        ttk.Button(buttons_frame, text="Построить несколько графиков", command=self.generate_multiple_plots).pack(side="left", padx=5)
        ttk.Button(buttons_frame, text="Экспорт всех графиков", command=self.export_all_plots).pack(side="left", padx=5)
        
        # Область для отображения графиков
        self.plots_frame = ttk.Frame(self.frame)
        self.plots_frame.pack(pady=5, fill="both", expand=True)
        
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
    
    def update_file_options(self, file_options):
        """Обновление списка файлов в комбо-боксе"""
        self.plot_file_combo["values"] = file_options
        if file_options:
            self.plot_file_combo.current(0)
    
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


    # Добавим метод для обновления цветов в списках
    def update_listbox_colors(self, listbox, items):
        """Обновление цветов элементов в Listbox с чередованием"""
        listbox.delete(0, tk.END)
        for i, item in enumerate(items):
            listbox.insert(tk.END, item)
            listbox.itemconfig(i, bg="#f0f0f0" if i % 2 == 0 else "white")


    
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


        # Обновляем списки столбцов с чередованием цветов
                self.update_listbox_colors(self.available_columns, columns)
                self.selected_columns.delete(0, tk.END)


                
                # Обновляем списки столбцов
               # self.available_columns.delete(0, tk.END)
               # self.selected_columns.delete(0, tk.END)
                
                #for column in columns:
                #    self.available_columns.insert(tk.END, column)
                    
        except Exception as e:
            show_error("Ошибка", f"Не удалось загручить столбцы: {str(e)}")
    
    def generate_single_plot(self):
        """Построение одного графика"""
        selected_columns = self.selected_columns.curselection()
        if not selected_columns:
            show_error("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
            return
        
        column = self.selected_columns.get(selected_columns[0])
        self.generate_plot(column)
    
    def generate_multiple_plots(self):
        """Построение нескольких графиков"""
        selected_columns = self.selected_columns.curselection()
        if not selected_columns:
            show_error("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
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
        
        # Создаем прогресс-бар
        progress = ttk.Progressbar(self.plots_frame, mode="indeterminate")
        progress.pack(fill="x", pady=5)
        progress.start()
        
        try:
            # Делаем запросы для каждого выбранного столбца
            row, col = 0, 0
            for i, column_index in enumerate(selected_columns):
                column = self.selected_columns.get(column_index)
                
                try:
                    response = get_plot_api(file_id, column, plot_type)
                    if response.status_code == 200:
                        # Сохраняем изображение во временный файл
                        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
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
                        ttk.Label(plot_frame, text=column, font=("Arial", 10, "bold")).pack()
                        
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
                        show_error("Ошибка", f"Не удалось построить график для столбца {column}")
                
                except Exception as e:
                    show_error("Ошибка", f"Ошибка при построении графика для {column}: {str(e)}")
            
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
            show_error("Ошибка", "Пожалуйста, выберите хотя бы один столбец")
            return
        
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        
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
        filename = selected_file.split(":")[1].strip()
        
        try:
            response = get_plots_api(file_id, selected_columns, plot_type)
            
            if response.status_code == 200:
                # Сохраняем ZIP-архив
                zip_path = filedialog.asksaveasfilename(
                    defaultextension=".zip",
                    filetypes=[("ZIP files", "*.zip")],
                    initialfile=f"графики_{filename}_{plot_type}.zip"
                )
                
                if zip_path:
                    with open(zip_path, "wb") as f:
                        f.write(response.content)
                    
                    show_info("Успех", f"Графики успешно экспортированы в {zip_path}")
            else:
                show_error("Ошибка", response.json().get("error", "Не удалось экспортировать графики"))
        
        except Exception as e:
            show_error("Ошибка", f"Не удалось экспортировать графики: {str(e)}")
    
    def generate_plot(self, column):
        """Построение графика для одного столбца (вспомогательная функция)"""
        selected_file = self.plot_file_var.get()
        plot_type_ru = self.plot_type_var.get()
        
        # Преобразуем русское название типа графика в английское
        plot_type_map = {
            "Гистограмма": "histogram",
            "Ящик с усами": "boxplot",
            "Точечная диаграмma": "scatter",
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
            response = get_plot_api(file_id, column, plot_type)
            if response.status_code == 200:
                # Очищаем область графиков
                for widget in self.plots_scrollable_frame.winfo_children():
                    widget.destroy()
                
                # Сохраняем изображение во временный файл
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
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
                show_error("Ошибка", response.json().get("error", "Не удалось построить график"))
        except Exception as e:
            show_error("Ошибка", f"Не удалось построить график: {str(e)}")