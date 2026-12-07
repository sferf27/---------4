import os
import time
import sqlite3
import tracemalloc
import duckdb
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

pd.set_option('display.max_columns', None)
pd.set_option('display.width', 1000)

# ЗАДАЧА 1
if os.path.exists('test.db'):
    os.remove('test.db')

conn1 = sqlite3.connect('test.db')
cur1 = conn1.cursor()

with open('SQL.txt', 'r', encoding='utf-8') as f:
    cur1.executescript(f.read())

db_version = cur1.execute('SELECT sqlite_version();').fetchone()[0]

cur1.execute("""
    UPDATE Teacher
    SET Experience = CAST(
        (julianday('now') - julianday(
            substr(Joining_Date, 1, 4) || '-' ||
            printf('%02d', CAST(substr(Joining_Date, 6, instr(substr(Joining_Date, 6), '-') - 1) AS INTEGER)) || '-' ||
            printf('%02d', CAST(substr(Joining_Date, 6 + instr(substr(Joining_Date, 6), '-')) AS INTEGER))
        )) / 365.25 AS INTEGER
    )
""")
conn1.commit()

print(" ЗАДАЧА 1:")
print(f"Версия БД SQLite: {db_version}\n")

print("--- 1.4А Данные по школе ---")
for row in cur1.execute("SELECT School_Id, School_Name, Place_Count FROM School").fetchall():
    print(f"ID школы:: {row[0]}")
    print(f"Название школы: {row[1]}")
    print(f"Количество мест: {row[2]}\n")

print("--- 1.4А Данные по учителю ---")
for row in cur1.execute("SELECT Teacher_Id, Teacher_Name, School_Id, Joining_Date, Speciality, Salary, Experience FROM Teacher").fetchall():
    print(f"ID Учителя: {row[0]}")
    print(f"Имя учителя: {row[1]}")
    print(f"ID школы: {row[2]}")
    print(f"Дата начала работы: {row[3]}")
    print(f"Специализация: {row[4]}")
    print(f"Зарплата: {row[5]}")
    print(f"Опыт работы: {row[6]}\n")

print("--- 1.4Б Сводные данные по учителям и школам ---")
query_1_4b = """
    SELECT t.Teacher_Id, t.Teacher_Name, t.School_Id, s.School_Name,
           t.Joining_Date, t.Speciality, t.Salary, t.Experience
    FROM Teacher t
    JOIN School s ON t.School_Id = s.School_Id
"""
for row in cur1.execute(query_1_4b).fetchall():
    print(f"ID Учителя: {row[0]}")
    print(f"Имя учителя: {row[1]}")
    print(f"ID школы: {row[2]}")
    print(f"Название школы: {row[3]}")
    print(f"Дата начала работы: {row[4]}")
    print(f"Специализация: {row[5]}")
    print(f"Зарплата: {row[6]}")
    print(f"Опыт работы: {row[7]}\n")

conn1.close()


# ЗАДАЧА 2
conn2 = sqlite3.connect('Students.db')
df_students_initial = pd.read_sql("SELECT * FROM Students", conn2)

conn2.execute("DELETE FROM Students WHERE Student_id IN (205, 206, 207)")
conn2.commit()

new_students = pd.DataFrame({
    'Student_id': [205, 206, 207],
    'Student_name': ['Дмитрий', 'Елена', 'Максим'],
    'School_id': [1, 2, 3]
})
new_students.to_sql('Students', conn2, if_exists='append', index=False)

df_cars = pd.DataFrame({
    'Car': ['Toyota Camry', 'BMW X5', 'Kia Rio'],
    'Student_Id': [205, 206, 207]
})
df_cars.to_sql('Cars', conn2, if_exists='replace', index=False)

df_task2 = pd.read_sql("""
    SELECT s.Student_name AS Student_Name, c.Car
    FROM Students s
    JOIN Cars c ON s.Student_id = c.Student_Id
""", conn2)
df_task2.to_excel('task2.xlsx', index=False)
conn2.close()

print("ЗАДАЧА 2:")
print(df_task2)


# ЗАДАЧА 3
if os.path.exists('lab.db'):
    os.remove('lab.db')

engine = create_engine('sqlite:///lab.db')

np.random.seed(42)
n_emp = 5000
df_employees = pd.DataFrame({
    'id': np.arange(1, n_emp + 1),
    'name': [f'Employee_{i}' for i in range(1, n_emp + 1)],
    'department': np.random.choice(['IT', 'Analytics', 'Sales', 'Marketing', 'HR'], size=n_emp),
    'salary': np.round(np.random.uniform(45000, 220000, size=n_emp), 2),
    'hire_date': (pd.to_datetime('2018-01-01') + pd.to_timedelta(np.random.randint(0, 2500, size=n_emp), unit='D')).strftime('%Y-%m-%d')
})

df_employees.to_sql('employees', con=engine, if_exists='replace', index=False)

df_from_table = pd.read_sql_table('employees', con=engine)
df_from_query = pd.read_sql_query('SELECT * FROM employees WHERE salary > 180000', con=engine)

print("ЗАДАЧА 3:")
print(f"Всего записей через read_sql_table: {len(df_from_table)}")
print("Первые 5 строк из read_sql_query (salary > 180000):")
print(df_from_query.head())


# ЗАДАЧА 4
query_param = text("""
    SELECT id, name, department, salary, hire_date
    FROM employees
    WHERE department = :dept AND salary >= :min_sal
""").bindparams(dept='IT', min_sal=150000)

with engine.connect() as conn:
    df_param_res = pd.read_sql_query(query_param, conn)

# Подход 1: загрузить всю таблицу и отфильтровать в pandas
tracemalloc.start()
t0 = time.perf_counter()
df_all_mem = pd.read_sql_table('employees', con=engine)
df_filtered_pandas = df_all_mem[(df_all_mem['department'] == 'IT') & (df_all_mem['salary'] >= 150000)]
t_pandas_filter = time.perf_counter() - t0
_, peak_mem_pandas = tracemalloc.get_traced_memory()
tracemalloc.stop()

tracemalloc.start()
t0 = time.perf_counter()
with engine.connect() as conn:
    df_filtered_sql = pd.read_sql_query(query_param, conn)
t_sql_filter = time.perf_counter() - t0
_, peak_mem_sql = tracemalloc.get_traced_memory()
tracemalloc.stop()

df_task4_bench = pd.DataFrame([
    {'Подход': 'Загрузить всё -> фильтр в pandas', 'Строк': len(df_filtered_pandas), 'Время (сек)': round(t_pandas_filter, 5), 'Пик памяти (КБ)': round(peak_mem_pandas / 1024, 2)},
    {'Подход': 'Фильтрация в SQL (pushdown)', 'Строк': len(df_filtered_sql), 'Время (сек)': round(t_sql_filter, 5), 'Пик памяти (КБ)': round(peak_mem_sql / 1024, 2)}
])

print("=== ЗАДАЧА 4: Параметризованные запросы и сравнение фильтрации ===")
print(df_task4_bench)


# ЗАДАЧА 5
n_events = 2_000_000
df_events = pd.DataFrame({
    'event_id': np.arange(1, n_events + 1),
    'event_type': np.random.choice(['click', 'view', 'purchase', 'login'], size=n_events),
    'amount': np.round(np.random.uniform(10, 5000, size=n_events), 2)
})
df_events.to_sql('events', con=engine, if_exists='replace', index=False, chunksize=100_000)

tracemalloc.start()
t0 = time.perf_counter()
df_events_full = pd.read_sql('SELECT * FROM events', con=engine)
agg_full = df_events_full.groupby('event_type', as_index=False)['amount'].sum()
t_full_read = time.perf_counter() - t0
_, peak_mem_full = tracemalloc.get_traced_memory()
tracemalloc.stop()
del df_events_full

tracemalloc.start()
t0 = time.perf_counter()
chunk_totals = {}
for chunk in pd.read_sql('SELECT event_type, amount FROM events', con=engine, chunksize=100_000):
    part = chunk.groupby('event_type')['amount'].sum()
    for k, v in part.items():
        chunk_totals[k] = chunk_totals.get(k, 0.0) + v
agg_chunked = pd.DataFrame(list(chunk_totals.items()), columns=['event_type', 'amount']).sort_values('event_type').reset_index(drop=True)
t_chunk_read = time.perf_counter() - t0
_, peak_mem_chunk = tracemalloc.get_traced_memory()
tracemalloc.stop()

t0 = time.perf_counter()
agg_sql = pd.read_sql('SELECT event_type, SUM(amount) AS amount FROM events GROUP BY event_type ORDER BY event_type', con=engine)
t_sql_agg = time.perf_counter() - t0

print(" ЗАДАЧА 5:")
print(f"Чтение целиком: время = {t_full_read:.3f} сек, пик памяти = {peak_mem_full / (1024**2):.2f} МБ")
print(f"Chunking (100k): время = {t_chunk_read:.3f} сек, пик памяти = {peak_mem_chunk / (1024**2):.2f} МБ")
print(f"SQL GROUP BY:    время = {t_sql_agg:.3f} сек")
print("\nСравнение результатов агрегации (Chunking vs SQL):")
print(agg_chunked.merge(agg_sql, on='event_type', suffixes=('_chunk', '_sql')))


# ЗАДАЧА 6
n_bulk = 200_000
df_bulk = pd.DataFrame({
    'id': np.arange(1, n_bulk + 1),
    'category': np.random.choice(['A', 'B', 'C', 'D'], size=n_bulk),
    'value': np.round(np.random.uniform(1, 1000, size=n_bulk), 2)
})

t0 = time.perf_counter()
df_bulk.to_sql('bulk_default', con=engine, if_exists='replace', index=False)
t_default = time.perf_counter() - t0

t0 = time.perf_counter()
df_bulk.to_sql('bulk_multi', con=engine, if_exists='replace', index=False, method='multi', chunksize=300)
t_multi = time.perf_counter() - t0

t0 = time.perf_counter()
raw_conn = sqlite3.connect('lab.db')
raw_cur = raw_conn.cursor()
raw_cur.execute("DROP TABLE IF EXISTS bulk_native")
raw_cur.execute("CREATE TABLE bulk_native (id INTEGER, category TEXT, value REAL)")
raw_cur.executemany("INSERT INTO bulk_native VALUES (?, ?, ?)", df_bulk.itertuples(index=False, name=None))
raw_conn.commit()
raw_conn.close()
t_native = time.perf_counter() - t0

t0 = time.perf_counter()
df_bulk.to_sql('bulk_mode_test', con=engine, if_exists='replace', index=False)
t_replace = time.perf_counter() - t0

t0 = time.perf_counter()
df_bulk.to_sql('bulk_mode_test', con=engine, if_exists='append', index=False)
t_append = time.perf_counter() - t0

df_task6_bench = pd.DataFrame([
    {'Метод записи (200k строк)': 'to_sql (по умолчанию)', 'Время (сек)': round(t_default, 4)},
    {'Метод записи (200k строк)': "to_sql (method='multi', chunksize=300)", 'Время (сек)': round(t_multi, 4)},
    {'Метод записи (200k строк)': 'sqlite3 executemany (нативный)', 'Время (сек)': round(t_native, 4)},
    {'Метод записи (200k строк)': "if_exists='replace'", 'Время (сек)': round(t_replace, 4)},
    {'Метод записи (200k строк)': "if_exists='append'", 'Время (сек)': round(t_append, 4)}
])

print(" ЗАДАЧА 6:")
print(df_task6_bench)


# ЗАДАЧА 7
conn7 = sqlite3.connect('lab.db')
cur7 = conn7.cursor()

cur7.execute("DROP TABLE IF EXISTS orders_no_idx")
cur7.execute("""
    CREATE TABLE orders_no_idx (
        order_id INTEGER PRIMARY KEY,
        customer_city TEXT NOT NULL,
        amount REAL NOT NULL,
        is_paid INTEGER NOT NULL
    )
""")

cur7.execute("DROP TABLE IF EXISTS orders_with_idx")
cur7.execute("""
    CREATE TABLE orders_with_idx (
        order_id INTEGER PRIMARY KEY,
        customer_city TEXT NOT NULL,
        amount REAL NOT NULL,
        is_paid INTEGER NOT NULL
    )
""")
cur7.execute("CREATE INDEX idx_customer_city ON orders_with_idx(customer_city)")

n_ord = 300_000
cities_list = ['Moscow', 'Kazan', 'Novosibirsk', 'Sochi', 'Perm', 'Tomsk', 'Omsk', 'Ufa', 'Samara', 'Tula']
rows_ord = list(zip(
    range(1, n_ord + 1),
    np.random.choice(cities_list, size=n_ord),
    np.round(np.random.uniform(500, 50000, size=n_ord), 2),
    np.random.choice([0, 1], size=n_ord)
))

cur7.executemany("INSERT INTO orders_no_idx VALUES (?, ?, ?, ?)", rows_ord)
cur7.executemany("INSERT INTO orders_with_idx VALUES (?, ?, ?, ?)", rows_ord)
conn7.commit()

t0 = time.perf_counter()
res_no_idx = pd.read_sql("SELECT * FROM orders_no_idx WHERE customer_city = 'Tomsk' AND amount > 40000", conn7)
t_no_idx = time.perf_counter() - t0

t0 = time.perf_counter()
res_with_idx = pd.read_sql("SELECT * FROM orders_with_idx WHERE customer_city = 'Tomsk' AND amount > 40000", conn7)
t_with_idx = time.perf_counter() - t0
conn7.close()

print("ЗАДАЧА 7:")
print(f"SELECT без индекса: {t_no_idx:.5f} сек (найдено {len(res_no_idx)} строк)")
print(f"SELECT с индексом:  {t_with_idx:.5f} сек (найдено {len(res_with_idx)} строк)")


# ЗАДАЧА 8
df_bulk.to_parquet('bulk_200k.parquet', index=False)

t0 = time.perf_counter()
con_duck = duckdb.connect()
df_duck_res = con_duck.execute("""
    SELECT category, COUNT(*) AS cnt, ROUND(AVG(value), 2) AS avg_val, ROUND(SUM(value), 2) AS sum_val
    FROM 'bulk_200k.parquet'
    GROUP BY category
    ORDER BY category
""").df()
con_duck.close()
t_duckdb = time.perf_counter() - t0

t0 = time.perf_counter()
df_tmp = pd.read_parquet('bulk_200k.parquet')
df_tmp.to_sql('temp_duck_cmp', con=engine, if_exists='replace', index=False)
df_sqlite_chain = pd.read_sql("""
    SELECT category, COUNT(*) AS cnt, ROUND(AVG(value), 2) AS avg_val, ROUND(SUM(value), 2) AS sum_val
    FROM temp_duck_cmp
    GROUP BY category
    ORDER BY category
""", con=engine)
t_chain = time.perf_counter() - t0

print(" ЗАДАЧА 8:")
print(f"DuckDB напрямую по Parquet:       {t_duckdb:.5f} сек")
print(f"Цепочка pandas -> SQLite -> pandas: {t_chain:.5f} сек")
print("\nРезультат аналитического запроса DuckDB:")
print(df_duck_res)


# ЗАДАЧА 9
extract_query = text("""
    SELECT id, name, department, salary, hire_date
    FROM employees
    WHERE salary >= :min_salary
""").bindparams(min_salary=80000)

with engine.connect() as conn:
    df_etl = pd.read_sql_query(extract_query, conn)

df_etl['salary_category'] = pd.cut(
    df_etl['salary'],
    bins=[0, 120000, 180000, float('inf')],
    labels=['Middle', 'Senior', 'Lead'],
    right=False
).astype(str)

df_etl['hire_date'] = pd.to_datetime(df_etl['hire_date'])
df_etl['tenure_years'] = ((pd.Timestamp.now() - df_etl['hire_date']).dt.days / 365.25).round(1)

df_etl.to_sql('employees_enriched', con=engine, if_exists='replace', index=False)

df_etl_summary = pd.read_sql("""
    SELECT department, salary_category,
           COUNT(*) AS emp_count,
           ROUND(AVG(salary), 2) AS avg_salary,
           ROUND(AVG(tenure_years), 1) AS avg_tenure
    FROM employees_enriched
    GROUP BY department, salary_category
    ORDER BY department, avg_salary DESC
""", con=engine)

print("ЗАДАЧА 9: ")
print("Итоговая агрегация по отделам и категориям зарплат:")
print(df_etl_summary)