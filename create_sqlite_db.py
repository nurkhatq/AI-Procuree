# -*- coding: utf-8 -*-
"""
Создание SQLite базы данных с таблицами из CSV файлов
Совместима с импортом в PostgreSQL позже
"""
import os
import pandas as pd
import sqlite3
from pathlib import Path
import sys

# UTF-8 для Windows консоли
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_NAME = 'goszakup_fraud_db.sqlite'
SCHEMA_NAME = 'pre_data'

def sanitize_column_name(col_name):
    """Очищает имя столбца для SQL"""
    col_name = col_name.strip()
    col_name = col_name.replace(' ', '_').replace('.', '_').replace('-', '_')
    col_name = col_name.lower()
    col_name = ''.join(c if c.isalnum() or c == '_' else '' for c in col_name)
    return col_name

def load_csv_to_sqlite(conn, csv_path, table_name):
    """Загружает CSV файл в SQLite таблицу"""
    try:
        print(f"  Загрузка: {os.path.basename(csv_path):45}", end=' ')
        
        # Читаем CSV
        df = pd.read_csv(csv_path, encoding='utf-8', on_bad_lines='skip')
        
        # Очищаем имена столбцов
        df.columns = [sanitize_column_name(col) for col in df.columns]
        
        # Очищаем данные: преобразуем NaN в NULL
        df = df.where(pd.notna(df), None)
        
        # Загружаем в БД
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        print(f"✓ {len(df):>10,} строк")
        return len(df)
    except Exception as e:
        print(f"✗ Ошибка: {str(e)[:50]}")
        return 0

def main():
    print("="*90)
    print("СОЗДАНИЕ SQLITE БАЗЫ ДАННЫХ ДЛЯ GOSZAKUP FRAUD DETECTION")
    print("="*90)
    
    # Удаляем старую БД если существует
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
        print(f"Удалена старая БД: {DB_NAME}\n")
    
    # Создаем подключение
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    total_rows = 0
    tables_count = 0
    
    # Загружаем данные из папки data
    print("="*90)
    print("ПАПКА: data/ (основные таблицы)")
    print("="*90)
    data_dir = 'd:/Хакатон задачи/goszakup.gov.kz/data'
    for csv_file in sorted(os.listdir(data_dir)):
        if csv_file.endswith('.csv'):
            csv_path = os.path.join(data_dir, csv_file)
            table_name = csv_file.replace('.csv', '')
            rows = load_csv_to_sqlite(conn, csv_path, table_name)
            total_rows += rows
            tables_count += 1
    
    # Загружаем данные из папки data_full
    print("\n" + "="*90)
    print("ПАПКА: data_full/ (справочные таблицы и полные данные)")
    print("="*90)
    data_full_dir = 'd:/Хакатон задачи/goszakup.gov.kz/data_full'
    for csv_file in sorted(os.listdir(data_full_dir)):
        if csv_file.endswith('.csv'):
            csv_path = os.path.join(data_full_dir, csv_file)
            table_name = csv_file.replace('.csv', '')
            rows = load_csv_to_sqlite(conn, csv_path, table_name)
            total_rows += rows
            tables_count += 1
    
    conn.commit()
    
    # Выводим список таблиц
    print("\n" + "="*90)
    print("ТАБЛИЦЫ В БАЗЕ ДАННЫХ")
    print("="*90)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cursor.fetchall()
    for i, table in enumerate(tables, 1):
        cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
        row_count = cursor.fetchone()[0]
        cursor.execute(f"PRAGMA table_info({table[0]})")
        col_count = len(cursor.fetchall())
        print(f"{i:2}. {table[0]:40} — {row_count:>10,} строк, {col_count:>3} столбцов")
    
    # Выводим итоги
    print("\n" + "="*90)
    print("ИТОГОВЫЙ РЕЗУЛЬТАТ")
    print("="*90)
    print(f"Файл БД:         {DB_NAME}")
    print(f"Размер БД:       {os.path.getsize(DB_NAME) / 1024 / 1024:.1f} МБ")
    print(f"Таблиц создано:  {tables_count}")
    print(f"Всего строк:     {total_rows:,}")
    print("="*90)
    
    cursor.close()
    conn.close()
    
    print("\n✅ БАЗА ДАННЫХ УСПЕШНО СОЗДАНА!\n")
    print(f"📁 Файл БД находится в: {os.path.abspath(DB_NAME)}")
    print(f"\n🔌 Для подключения используйте:")
    print(f"   Database: {DB_NAME}")
    print(f"   Connection type: SQLite")
    print(f"\n💡 Совет: Если нужна PostgreSQL (для pgAdmin),")
    print(f"   запустите в PowerShell для установки PostgreSQL:")
    print(f"   choco install postgresql --install-arguments='--superpassword=postgres'")

if __name__ == '__main__':
    main()
