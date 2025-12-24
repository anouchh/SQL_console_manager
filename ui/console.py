from tabulate import tabulate

def display_table(headers, rows): # форматирование таблицы
    str_rows = [[str(cell) if cell is not None else "" for cell in row] for row in rows]
    table = tabulate(str_rows, headers, tablefmt = "grid")
    print(table)

def get_input(prompt):
    return input(prompt)