import unittest
import os
import sqlite3
import csv
from database.manager import DBManager

class TestSQLSystem(unittest.TestCase):

    def setUp(self):
        """Подготовка: создание чистой тестовой базы"""
        self.db = DBManager()
        self.test_db_name = "test_base.sqlite"
        self.db.connect(self.test_db_name)

    def tearDown(self):
        """Очистка: закрытие и удаление файла"""
        self.db.close()
        if os.path.exists(self.test_db_name):
            os.remove(self.test_db_name)
        if os.path.exists("test_export.csv"):
            os.remove("test_export.csv")

    # --- МОДУЛЬНЫЕ ТЕСТЫ (Корректная обработка исключений) ---

    def test_syntax_error_handling(self):
        """Тест на обработку ошибок (Граничный случай: неверный синтаксис)"""
        bad_query = "SELEKT * FROM unknown;"
        # Теперь мы проверяем, что выбрасывается исключение, а не возвращается None
        with self.assertRaises(sqlite3.Error):
            self.db.execute_query(bad_query)

    def test_sql_injection_protection(self):
        """Тест защиты от инъекций через валидацию (Граничный случай)"""
        invalid_table_name = "users; DROP TABLE secrets;--"
        # Проверяем внутренний метод валидатора
        with self.assertRaises(ValueError):
            self.db.get_table_scheme(invalid_table_name)

    # --- ИНТЕГРАЦИОННЫЕ ТЕСТЫ (Работа всей системы в связке) ---

    def test_full_cycle_export_import(self):
        """
        Проверка цепочки Создание -> Экспорт -> Импорт.
        """
        # подготовка данных
        self.db.execute_query("CREATE TABLE products (id INTEGER, name TEXT);")
        self.db.execute_query("INSERT INTO products VALUES (1, 'Laptop'), (2, 'Mouse');")
        
        # имитация экспорта (как в App.py)
        headers, rows = self.db.execute_query("SELECT * FROM products")
        with open("test_export.csv", 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)
        
        # подготовка новой таблицы для импорта
        self.db.execute_query("CREATE TABLE products_new (id INTEGER, name TEXT);")
        
        # имитация импорта
        with open("test_export.csv", 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) # пропуск заголовков
            data = list(reader)
            self.db.execute_many("INSERT INTO products_new VALUES (?, ?)", data)
            
        # проверка целостности
        _, final_rows = self.db.execute_query("SELECT * FROM products_new")
        self.assertEqual(len(final_rows), 2)
        self.assertEqual(final_rows[0][1], 'Laptop')

    # --- ТЕСТЫ НА ГРАНИЧНЫЕ СЛУЧАИ ---

    def test_empty_results(self):
        """запрос к пустой таблице"""
        self.db.execute_query("CREATE TABLE empty_tab (id int);")
        headers, rows = self.db.execute_query("SELECT * FROM empty_tab")
        self.assertEqual(len(rows), 0, "Должен вернуться пустой список, а не ошибка")

    def test_foreign_key_violation(self):
        """Граничный случай: нарушение целостности (Foreign Key)"""
        self.db.execute_query("CREATE TABLE parent (id INTEGER PRIMARY KEY);")
        self.db.execute_query("CREATE TABLE child (p_id INTEGER, FOREIGN KEY(p_id) REFERENCES parent(id));")
        
        # Попытка вставить запись в child без родителя должна вызвать ошибку
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute_query("INSERT INTO child VALUES (99);")

if __name__ == '__main__':
    unittest.main()