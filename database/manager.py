import re
import sqlite3

# класс для работы с базой данных SQLite
class DBManager:
    def __init__(self): # здесь хранится активное соединение с базой данных
        self.connection = None
    def connect(self, db_path):
        """
        Установка соединения с SQLite-базой данных.
        Если файл базы отсутствует, SQLite создаст его автоматически.
        db_path - путь к файлу базы
        """
        # isolation_level=None включает режим авто-коммита,
        # но позволяет управлять транзакциями вручную через BEGIN/COMMIT
        self.connection = sqlite3.connect(db_path, isolation_level=None)
        self.connection.execute('PRAGMA foreign_keys = 1')

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def execute_query(self, query, params=()): # выполнение запросов, которые ничего не возвращают
        if not self.connection:
            raise ConnectionError("No connection to database")
        
        cursor = self.connection.cursor()
        try:
            # используем params для безопасной подстановки значений (защита от инъекций в WHERE/VALUES)
            cursor.execute(query, params)
            
            # если есть description, значит это SELECT
            if cursor.description:
                headers = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                return headers, rows
            else:
                rows_affected = cursor.rowcount
                # иначе возвращаем количество затронутых строк
                return f"Executed. Rows affected: {rows_affected}", None
        finally:
            cursor.close()

    def get_tables_list(self):
        """Возвращает список имен таблиц (List[str])."""
        
        query = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        # здесь мы точно знаем, что это SELECT, поэтому распаковываем результат
        headers, rows = self.execute_query(query)
        return [row[0] for row in rows]

    def execute_many(self, query, data):
        """
        Выполняет один запрос для множества строк данных.
        data - список кортежей со значениями.
        Возвращает количество вставленных строк.
        """
        if not self.connection:
            raise ConnectionError("No connection to database")
        
        cursor = self.connection.cursor()
        try:
            cursor.executemany(query, data)
            # при isolation_level=None коммит происходит автоматически
            rows_inserted = cursor.rowcount
            return rows_inserted
        finally:
            cursor.close()

    def get_table_scheme(self, table_name):
        self._validate_table_name(table_name)

        # использует PRAGMA для получения схемы таблицы.
        query = f"PRAGMA table_info({table_name});"

        headers, rows = self.execute_query(query)
        
        if not rows:
            raise ValueError(f"Table '{table_name}' does not exist or is empty.")
            
        return headers, rows
    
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