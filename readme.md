# Remember Checker

A simple yet powerful personal task manager with support for **timeless**, **deadline-driven**, and **repeating** tasks. Built with Python and Tkinter, it stores all data locally in a JSON file.

## Features

- **Three task types**
  - *Timeless* – no expiration, always visible.
  - *With deadline* – shown until the deadline passes; overdue tasks highlighted in red.
  - *Repeating* – daily, weekly, monthly, or on chosen weekdays; auto‑resets every active day.
- **Subtasks** – break down complex tasks into smaller steps.
- **Quick status toggle** – click the checkbox column to mark a task as done/undone.
- **Context menu** – right‑click to mark, edit, add subtask, or delete.
- **Persistent storage** – all tasks and their states are saved to `tasks.json`.
- **Auto‑refresh at midnight** – repeating tasks automatically become active and unchecked.
- **Clean native UI** – built entirely with `tkinter` and `ttk`, no external GUI dependencies.

## Installation

1. Make sure you have **Python 3.7+** installed.
2. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/remember-checker.git
   cd remember-checker
3. (Optional) Create and activate a virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows
```

4. Run the application:
```bash
python tasker.py
```