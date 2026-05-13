import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json
import os
from datetime import date, datetime, timedelta
from enum import Enum

DATA_FILE = "tasks.json"

class TaskType(Enum):
    TIMELESS = "Бессрочная"
    DEADLINE = "С дедлайном"
    REPEATING = "Повторяющаяся"

class RepeatType(Enum):
    DAILY = "Ежедневно"
    WEEKLY = "Раз в неделю"
    MONTHLY = "Раз в месяц"
    WEEKDAYS = "По дням недели"

def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None

def is_active_repeating(task, today):
    """Проверяет, активна ли повторяющаяся задача на сегодня."""
    if task.get("repeat_type") == RepeatType.DAILY.value:
        return True
    if task.get("repeat_type") == RepeatType.WEEKLY.value:
        start = parse_date(task.get("start_date"))
        if start is None:
            return False
        delta = (today - start).days
        return delta >= 0 and delta % 7 == 0
    if task.get("repeat_type") == RepeatType.MONTHLY.value:
        start = parse_date(task.get("start_date"))
        if start is None:
            return False
        if today < start:
            return False
        if today.day == start.day:
            return True
        return False
    if task.get("repeat_type") == RepeatType.WEEKDAYS.value:
        weekdays = task.get("weekdays", [])
        return today.weekday() in weekdays
    return False

class TaskApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Стек-планёр / Remember Checker")
        self.root.geometry("900x700")
        self.tasks = []
        self.load_tasks()
        self.build_ui()
        self.refresh_view()
        # автообновление в полночь (если нужно)
        self.schedule_midnight_refresh()

    # ---------- загрузка/сохранение ----------
    def load_tasks(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                self.tasks = json.load(f)
        else:
            self.tasks = []

    def save_tasks(self):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self.tasks, f, ensure_ascii=False, indent=2)

    # ---------- построение интерфейса ----------
    def build_ui(self):
        # панель кнопок
        toolbar = ttk.Frame(self.root)
        toolbar.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        ttk.Button(toolbar, text="Добавить задачу", command=self.add_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Добавить подзадачу", command=self.add_subtask).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Удалить", command=self.delete_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Редактировать", command=self.edit_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="Обновить", command=self.refresh_view).pack(side=tk.LEFT, padx=2)

        # дерево задач
        columns = ("status", "title", "deadline", "type")
        self.tree = ttk.Treeview(self.root, columns=columns, show="tree headings", selectmode="browse")
        self.tree.heading("status", text="✓")
        self.tree.heading("title", text="Задача")
        self.tree.heading("deadline", text="Дедлайн")
        self.tree.heading("type", text="Тип")

        self.tree.column("status", width=30, anchor="center")
        self.tree.column("title", width=400)
        self.tree.column("deadline", width=120, anchor="center")
        self.tree.column("type", width=120, anchor="center")

        self.tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # клик по чекбоксу
        self.tree.bind("<ButtonRelease-1>", self.on_tree_click)

        # контекстное меню (ПКМ)
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="Отметить выполненным", command=self.toggle_done)
        self.context_menu.add_command(label="Редактировать", command=self.edit_task)
        self.context_menu.add_command(label="Добавить подзадачу", command=self.add_subtask)
        self.context_menu.add_command(label="Удалить", command=self.delete_selected)
        self.tree.bind("<Button-3>", self.show_context_menu)

    # ---------- логика отображения ----------
    def get_visible_tasks(self):
        today = date.today()
        visible = []
        for task in self.tasks:
            t_type = task.get("type", TaskType.TIMELESS.value)
            if t_type == TaskType.TIMELESS.value:
                visible.append(task)
            elif t_type == TaskType.DEADLINE.value:
                deadline = parse_date(task.get("deadline"))
                if deadline and deadline <= today:
                    visible.append(task)
            elif t_type == TaskType.REPEATING.value:
                if is_active_repeating(task, today):
                    visible.append(task)
        return visible

    def reset_repeating_if_needed(self, today=None):
        """Сбрасывает done у повторяющихся задач, если наступил новый день повтора."""
        if today is None:
            today = date.today()

        def process_task(task):
            if task.get("type") == TaskType.REPEATING.value:
                if is_active_repeating(task, today):
                    last = parse_date(task.get("last_completed_date"))
                    # Сброс, если последнее выполнение было не сегодня (или никогда)
                    if last is None or last < today:
                        task["done"] = False
                        task.pop("last_completed_date", None)  # очищаем дату
                else:
                    # В неактивный день не трогаем, задача не отображается всё равно
                    pass
            # рекурсивно обрабатываем подзадачи (обычно они не повторяющиеся, но на всякий случай)
            for sub in task.get("subtasks", []):
                process_task(sub)

        for task in self.tasks:
            process_task(task)
    
    def refresh_view(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        self.reset_repeating_if_needed()
        
        visible = self.get_visible_tasks()
        # сортируем: сначала просроченные дедлайны, потом остальные
        today = date.today()
        def sort_key(t):
            if t.get("type") == TaskType.DEADLINE.value:
                dl = parse_date(t.get("deadline"))
                if dl:
                    return (0, dl)  # дедлайны выше
            return (1, today)
        visible.sort(key=sort_key)

        for task in visible:
            self._insert_task("", task)

    

    def _insert_task(self, parent_iid, task):
        status = "✓" if task.get("done", False) else "☐"
        title = task.get("title", "")
        deadline_str = task.get("deadline", "") or "—"
        t_type = task.get("type", TaskType.TIMELESS.value)

        # если просрочено, красим
        tags = []
        if t_type == TaskType.DEADLINE.value:
            dl = parse_date(task.get("deadline"))
            if dl and dl < date.today():
                tags.append("overdue")
        if task.get("done", False):
            tags.append("done")

        iid = self.tree.insert(parent_iid, tk.END, text="", values=(status, title, deadline_str, t_type), tags=tags)
        # сохраняем id задачи в iid (можно хранить в отдельном словаре)
        self.tree.item(iid, tags=tags)
        # связь iid -> task
        if not hasattr(self, '_task_map'):
            self._task_map = {}
        self._task_map[iid] = task

        for subtask in task.get("subtasks", []):
            self._insert_task(iid, subtask)

        # раскрываем по умолчанию
        self.tree.item(iid, open=True)

        # теги для раскраски
        self.tree.tag_configure("overdue", foreground="red")
        self.tree.tag_configure("done", foreground="gray")

    # ---------- получение задачи по выделению ----------
    def get_selected_task(self):
        sel = self.tree.selection()
        if not sel:
            return None, None
        iid = sel[0]
        task = self._task_map.get(iid)
        return iid, task

    # ---------- чекбокс (отметка выполнения) ----------
    def on_tree_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        column = self.tree.identify_column(event.x)
        if column != "#1":  # колонка status
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        task = self._task_map.get(iid)
        if task:
            task["done"] = not task.get("done", False)
            if task["done"] and task.get("type" == TaskType.REPEATING.value):
                task["last_completed_date"] = date.today().isoformat()
            elif not task["done"] and task.get("type") == TaskType.REPEATING.value:
                task.pop("last_completed_date", None)
            self.save_tasks()
            self.refresh_view()

    # ---------- контекстное меню ----------
    def show_context_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.tree.selection_set(iid)
            self.context_menu.post(event.x_root, event.y_root)

    # ---------- действия ----------
    def toggle_done(self):
        _, task = self.get_selected_task()
        if task:
            task["done"] = not task.get("done", False)
            if task["done"] and task.get("type") == TaskType.REPEATING.value:
                task.pop("last_completed_date, None")
            self.save_tasks()
            self.refresh_view()

    def add_task(self):
        dialog = TaskDialog(self.root, "Новая задача", task=None)
        if dialog.result:
            self.tasks.append(dialog.result)
            self.save_tasks()
            self.refresh_view()

    def add_subtask(self):
        parent_iid, parent_task = self.get_selected_task()
        if not parent_task:
            messagebox.showwarning("Нет выбора", "Выберите задачу, к которой добавить подзадачу")
            return
        dialog = TaskDialog(self.root, "Новая подзадача", task=None, is_subtask=True, parent_title=parent_task.get("title"))
        if dialog.result:
            if "subtasks" not in parent_task:
                parent_task["subtasks"] = []
            parent_task["subtasks"].append(dialog.result)
            self.save_tasks()
            self.refresh_view()

    def delete_selected(self):
        iid, task = self.get_selected_task()
        if not task:
            return
        if not messagebox.askyesno("Удалить", f"Удалить задачу «{task.get('title')}»?"):
            return
        # нужно найти родительский список и удалить
        parent_iid = self.tree.parent(iid)
        if parent_iid:
            parent_task = self._task_map.get(parent_iid)
            if parent_task and "subtasks" in parent_task:
                parent_task["subtasks"].remove(task)
        else:
            if task in self.tasks:
                self.tasks.remove(task)
        self.save_tasks()
        self.refresh_view()

    def edit_task(self):
        iid, task = self.get_selected_task()
        if not task:
            return
        is_subtask = self.tree.parent(iid) != ""
        dialog = TaskDialog(self.root, "Редактирование", task=task, is_subtask=is_subtask)
        if dialog.result:
            task.update(dialog.result)
            self.save_tasks()
            self.refresh_view()

    # ---------- автообновление ----------
    def schedule_midnight_refresh(self):
        """Обновляет вид в полночь (для повторяющихся задач)."""
        self.refresh_view()
        # запланировать через 1 минуту проверку, дешевый способ
        self.root.after(60000, self.schedule_midnight_refresh)


# ---------- диалог создания/редактирования задачи ----------
class TaskDialog(tk.Toplevel):
    def __init__(self, parent, title, task=None, is_subtask=False, parent_title=""):
        super().__init__(parent)
        self.title(title)
        self.result = None
        self.is_subtask = is_subtask

        self.transient(parent)
        self.grab_set()

        frame = ttk.Frame(self, padding=10)
        frame.pack()

        # заголовок
        ttk.Label(frame, text="Название:").grid(row=0, column=0, sticky="w", pady=2)
        self.title_var = tk.StringVar(value=task.get("title", "") if task else "")
        ttk.Entry(frame, textvariable=self.title_var, width=50).grid(row=0, column=1, pady=2)

        # для подзадач тип не выбираем — наследуется от родителя
        if not is_subtask:
            ttk.Label(frame, text="Тип задачи:").grid(row=1, column=0, sticky="w", pady=2)
            self.type_var = tk.StringVar(value=task.get("type", TaskType.TIMELESS.value) if task else TaskType.TIMELESS.value)
            type_combo = ttk.Combobox(frame, textvariable=self.type_var, values=[e.value for e in TaskType], state="readonly", width=40)
            type_combo.grid(row=1, column=1, pady=2)
            type_combo.bind("<<ComboboxSelected>>", self.on_type_change)
        else:
            self.type_var = tk.StringVar(value=None)  # None = наследуется

        # дедлайн (только для типа "С дедлайном")
        self.deadline_frame = ttk.Frame(frame)
        self.deadline_frame.grid(row=2, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(self.deadline_frame, text="Дедлайн (ГГГГ-ММ-ДД):").pack(side=tk.LEFT)
        self.deadline_var = tk.StringVar(value=task.get("deadline", "") if task else "")
        self.deadline_entry = ttk.Entry(self.deadline_frame, textvariable=self.deadline_var, width=15)
        self.deadline_entry.pack(side=tk.LEFT, padx=5)

        # параметры повторения
        self.repeat_frame = ttk.Frame(frame)
        self.repeat_frame.grid(row=3, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(self.repeat_frame, text="Повтор:").pack(side=tk.LEFT)
        self.repeat_type_var = tk.StringVar(value=task.get("repeat_type", RepeatType.DAILY.value) if task else RepeatType.DAILY.value)
        values = [e.value for e in RepeatType]
        self.repeat_combo = ttk.Combobox(self.repeat_frame, textvariable=self.repeat_type_var, values=values, state="readonly", width=18)
        self.repeat_combo.pack(side=tk.LEFT, padx=5)
        self.repeat_combo.bind("<<ComboboxSelected>>", self.on_repeat_change)

        # день начала для повторяющихся
        self.start_date_frame = ttk.Frame(frame)
        self.start_date_frame.grid(row=4, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(self.start_date_frame, text="Дата начала (ГГГГ-ММ-ДД):").pack(side=tk.LEFT)
        self.start_date_var = tk.StringVar(value=task.get("start_date", "") if task else "")
        ttk.Entry(self.start_date_frame, textvariable=self.start_date_var, width=15).pack(side=tk.LEFT, padx=5)

        # дни недели
        self.weekdays_frame = ttk.Frame(frame)
        self.weekdays_frame.grid(row=5, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(self.weekdays_frame, text="Дни недели:").pack(side=tk.LEFT)
        self.weekday_vars = {}
        days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        saved_days = task.get("weekdays", []) if task else []
        for i, d in enumerate(days):
            var = tk.BooleanVar(value=(i in saved_days))
            self.weekday_vars[i] = var
            ttk.Checkbutton(self.weekdays_frame, text=d, variable=var).pack(side=tk.LEFT)

        # начальное состояние полей
        if not is_subtask:
            self.on_type_change()
        else:
            self.deadline_frame.pack_forget()
            self.repeat_frame.pack_forget()
            self.start_date_frame.pack_forget()
            self.weekdays_frame.pack_forget()

        # кнопки OK/Cancel
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="OK", command=self.on_ok).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Отмена", command=self.destroy).pack(side=tk.LEFT, padx=5)

        self.wait_window()

    def on_type_change(self, event=None):
        t = self.type_var.get()
        if t == TaskType.DEADLINE.value:
            self.deadline_frame.grid()
        else:
            self.deadline_frame.grid_remove()
        if t == TaskType.REPEATING.value:
            self.repeat_frame.grid()
            self.start_date_frame.grid()
            self.on_repeat_change()
        else:
            self.repeat_frame.grid_remove()
            self.start_date_frame.grid_remove()
            self.weekdays_frame.grid_remove()

    def on_repeat_change(self, event=None):
        if self.repeat_type_var.get() == RepeatType.WEEKDAYS.value:
            self.weekdays_frame.grid()
        else:
            self.weekdays_frame.grid_remove()

    def on_ok(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Пусто", "Название не может быть пустым")
            return
        data = {"title": title, "done": False}
        if not self.is_subtask:
            data["type"] = self.type_var.get()
            if data["type"] == TaskType.DEADLINE.value:
                data["deadline"] = self.deadline_var.get().strip()
            else:
                data["deadline"] = ""
            if data["type"] == TaskType.REPEATING.value:
                data["repeat_type"] = self.repeat_type_var.get()
                data["start_date"] = self.start_date_var.get().strip()
                if data["repeat_type"] == RepeatType.WEEKDAYS.value:
                    data["weekdays"] = [i for i, v in self.weekday_vars.items() if v.get()]
                else:
                    data.pop("weekdays", None)
            else:
                data.pop("repeat_type", None)
                data.pop("start_date", None)
                data.pop("weekdays", None)
        # для подзадач тип не сохраняется, наследуется из контекста
        self.result = data
        self.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = TaskApp(root)
    root.mainloop()