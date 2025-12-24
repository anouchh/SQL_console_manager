from database.manager import DBManager
from ui.console import display_table, get_input
import csv
import re
import sqlite3

class App:
    def __init__(self):
        self.db = DBManager()
        self.is_running = True
        self.show_help()
    
    def _validate_table_name(self, table_name):
        """Валидация имени таблицы: формат + существование в БД"""
        # базовая валидация формата (только буквы, цифры, подчеркивания)
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', table_name):
            return False
        
        # проверка существования таблицы в БД
        try:
            current_tables = self.db.get_tables_list()
            if table_name not in current_tables:
                return False
        except Exception:
            return False
        
        return True

    def run(self):
        db_path = get_input("Enter database path (default: mydb.sqlite): ") or "mydb.sqlite"
        
        try:
            self.db.connect(db_path)
            print(f"Connected to {db_path}")
        except sqlite3.Error as e:
            print(f"Critical Error: Could not connect to database. {e}")
            return

        while self.is_running:
            query = get_input("\nSQL> ").strip()

            if not query:
                continue

            if query.startswith("\\"):
                self.handle_system_command(query)
            elif query.lower() == "exit":
                self.stop()
                continue
            else:
                self.process_sql(query)

    def process_sql(self, query):
        """Обработка произвольного SQL-запроса"""
        try:
            result = self.db.execute_query(query)

            if isinstance(result, tuple):
                # это SELECT (есть заголовки и строки)
                headers, rows = result
                if rows:
                    display_table(headers, rows)
                else:
                    print("No data returned")
            elif isinstance(result, int):
                # это INSERT/UPDATE/DELETE
                print(f"Executed. Rows affected: {result}")
        
        except (sqlite3.Error, ValueError) as e:
            print(f"SQL Error: {e}")

    def handle_system_command(self, cmd_full):
        parts = cmd_full.split()
        command = parts[0].lower()
        args = parts[1:]

        if command == "\\help":
            App.show_help()
        elif command == "\\tables":
            self.show_tables()
        elif command == "\\export":
            if len(args) != 2:
                print("Usage: \\export <table_name> <filename.csv>")
            else:
                self.export_table(args[0], args[1])
        elif command == "\\import":
            if len(args) != 2:
                print("Usage: \\import <filename.csv> <table_name>")
            else:
                self.import_table(args[0], args[1])
        elif command == "\\schema":
            if len(args) != 1:
                print("Usage: \\schema <table_name>")
            else:
                self.show_scheme(args[0])
        elif command == "\\begin":
            self.process_sql("BEGIN TRANSACTION;")
        elif command == "\\commit":
            self.process_sql("COMMIT;")
        elif command == "\\rollback":
            self.process_sql("ROLLBACK;")
        else:
            print(f"Unknown command: {command}. Type \\help for list.")

    def show_tables(self):
        try:
            tables = self.db.get_tables_list()
            if tables:
                # форматируем для tabulate: список списков
                rows = [[t] for t in tables]
                display_table(["Table Name"], rows)
            else:
                print("No user tables found.")
        except sqlite3.Error as e:
            print(f"Error fetching tables: {e}")

    @staticmethod
    def show_help():
        print("\n--- Help Menu ---")
        print("\\help          - Show this menu")
        print("\\tables        - Show all tables in database")
        print("\\schema <table> - Show table structure (columns, types, PK)")
        print("\\export <table> <file> - Export table data to CSV file")
        print("\\import <file> <table> - Import data from CSV into table")
        print("---------------------------------")
        print("TRANSACTION CONTROL:")
        print("\\begin         - Start a new transaction")
        print("\\commit        - Save changes permanently")
        print("\\rollback      - Undo all changes since BEGIN")
        print("---------------------------------")
        print("exit           - Quit application")
        print("---------------------------------")

    def stop(self):
        self.db.close()
        self.is_running = False

    def export_table(self, table_name, filename):
        # экспортирует данные из таблицы в CSV-файл.

        # валидация
        if not self._validate_table_name(table_name):
            print(f"Error: Table '{table_name}' does not exist or has invalid name.")
            return

        print(f"Attempting to export table {table_name} to {filename}")

        try:
            # получение данных
            query = f"SELECT * FROM {table_name}"
            
            headers, rows = self.db.execute_query(query)

            # запись в CSV
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)
            print(f"Data from '{table_name}' exported to '{filename}'. Total rows: {len(rows)}")

        except (sqlite3.Error, IOError) as e:
            print(f"Export failed: {e}")

    def import_table(self, filename, table_name):
        # импортирует данные из CSV-файла в таблицу.

        if not self._validate_table_name(table_name):
            print(f"Error: Target table '{table_name}' does not exist or invalid name.")
            return

        print(f"Attempting to import from '{filename}' into '{table_name}'")

        try:
            with open(filename, 'r', encoding = 'utf-8') as f:
                reader = csv.reader(f)
                headers = next(reader, None) # читает первую строку (заголовок)

                if not headers:
                    print("Import error: CSV file is empty or lacks headers.")
                    return
                rows_to_insert = list(reader)

                if not rows_to_insert:
                    print("Import warning: CSV file contains headers but no data.")
                    return

                # создаем плейсхолдеры по количеству колонок
                placeholders = ", ".join(["?"] * len(headers))
                columns = ", ".join(headers)

                # INSERT INTO table (col1, col2) VALUES (?, ?)
                query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"

                # выполняем массовую вставку
                count = self.db.execute_many(query, rows_to_insert)

                print(f"Imported {count} rows into '{table_name}'.")

        except IOError as e:
            print(f"Import failed: File I/O error: {e}")
        except sqlite3.Error as e:
            print(f"Import failed: Database error: {e}")

    def show_scheme(self, table_name):
        # для отображения структуры/схемы таблицы

        print(f"Scheme for table: {table_name}")
        result, error = self.db.get_table_scheme(table_name)

        if error:
            print(f"Error fetching scheme: {error}")
            return

        headers, rows = result
        display_headers = ["ID", "Column Name", "Type", "NOT NULL", "Default Value", "PK"]
        display_table(display_headers, rows)