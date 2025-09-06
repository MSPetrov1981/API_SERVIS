import tkinter as tk
from gui_app import AnalyticsApp
import os


def run_gui():
    root = tk.Tk()
    app = AnalyticsApp(root)
    root.mainloop()


if __name__ == "__main__":
    # Создаем временную папку для графиков
    if not os.path.exists("tmp"):
        os.makedirs("tmp")
    
    run_gui()