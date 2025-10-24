#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для проверки null значений в результатах
"""

import pandas as pd
import sys

def check_nulls_in_file(filename):
    """Проверяет null значения в файле"""
    
    print("="*70)
    print(f"ПРОВЕРКА NULL ЗНАЧЕНИЙ: {filename}")
    print("="*70)
    
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(filename, encoding='utf-8')
        else:
            df = pd.read_excel(filename)
        
        print(f"\nЗагружено {len(df)} строк\n")
        
        columns_to_check = [
            'dist_to_city_center',
            'dist_to_school',
            'dist_to_kindergarten',
            'dist_to_park',
            'dist_to_bus_stop',
            'dist_to_supermarket'
        ]
        
        total_nulls = 0
        null_report = []
        
        print("Проверка колонок:")
        print("-"*70)
        
        for col in columns_to_check:
            if col in df.columns:
                null_count = df[col].isna().sum()
                percent = (null_count / len(df)) * 100
                
                status = "[✓]" if null_count == 0 else "[✗]"
                
                print(f"{status} {col:25} : {null_count:5} null ({percent:5.1f}%)")
                
                total_nulls += null_count
                if null_count > 0:
                    null_report.append((col, null_count, percent))
            else:
                print(f"[?] {col:25} : колонка не найдена")
        
        print("-"*70)
        print(f"\nИТОГО NULL: {total_nulls}")
        
        if total_nulls == 0:
            print("\n[✓] ОТЛИЧНО! Все поля заполнены, null значений нет!")
        else:
            print(f"\n[✗] ВНИМАНИЕ! Найдено {total_nulls} null значений")
            print("\nДетали:")
            for col, count, percent in null_report:
                print(f"  - {col}: {count} строк ({percent:.1f}%)")
            
            print("\nРекомендации:")
            print("  1. Запустите: python calculate_distances_complete.py")
            print("  2. Эта версия гарантирует заполнение ВСЕХ полей")
        
        # Статистика по заполненным значениям
        if total_nulls < len(df) * len(columns_to_check):
            print("\n" + "="*70)
            print("СТАТИСТИКА ПО ЗАПОЛНЕННЫМ ЗНАЧЕНИЯМ")
            print("="*70)
            
            for col in columns_to_check:
                if col in df.columns and df[col].notna().sum() > 0:
                    values = df[col].dropna()
                    print(f"\n{col}:")
                    print(f"  Заполнено: {len(values)} ({len(values)/len(df)*100:.1f}%)")
                    print(f"  Мин: {values.min():.2f} км")
                    print(f"  Макс: {values.max():.2f} км")
                    print(f"  Среднее: {values.mean():.2f} км")
                    print(f"  Медиана: {values.median():.2f} км")
        
        print("="*70)
        
        return total_nulls
        
    except FileNotFoundError:
        print(f"\n[✗] Файл не найден: {filename}")
        print("\nСначала запустите одну из программ:")
        print("  - python calculate_distances_optimized.py")
        print("  - python calculate_distances_full.py")
        print("  - python calculate_distances_complete.py")
        return -1
    except Exception as e:
        print(f"\n[✗] Ошибка: {e}")
        return -1


def compare_files():
    """Сравнивает null значения в разных файлах"""
    
    files = [
        'Парсинг_с_расстояниями.xlsx',
        'Парсинг_с_инфраструктурой.xlsx',
        'Парсинг_полный_без_null.xlsx'
    ]
    
    print("\n" + "="*70)
    print("СРАВНЕНИЕ ФАЙЛОВ")
    print("="*70)
    
    results = []
    
    for filename in files:
        try:
            if filename.endswith('.csv'):
                df = pd.read_csv(filename, encoding='utf-8')
            else:
                df = pd.read_excel(filename)
            
            columns_to_check = [
                'dist_to_city_center',
                'dist_to_school',
                'dist_to_kindergarten',
                'dist_to_park',
                'dist_to_bus_stop',
                'dist_to_supermarket'
            ]
            
            total_cells = len(df) * len([c for c in columns_to_check if c in df.columns])
            total_nulls = sum(df[col].isna().sum() for col in columns_to_check if col in df.columns)
            filled_percent = ((total_cells - total_nulls) / total_cells * 100) if total_cells > 0 else 0
            
            results.append((filename, total_cells, total_nulls, filled_percent))
            
        except:
            continue
    
    if results:
        print(f"\n{'Файл':40} | {'Ячеек':10} | {'Null':10} | {'Заполнено':10}")
        print("-"*70)
        for filename, cells, nulls, percent in results:
            print(f"{filename:40} | {cells:10} | {nulls:10} | {percent:9.1f}%")
        print("="*70)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        filename = sys.argv[1]
        null_count = check_nulls_in_file(filename)
        sys.exit(0 if null_count == 0 else 1)
    else:
        print("""
ИСПОЛЬЗОВАНИЕ:

1. Проверить конкретный файл:
   python check_nulls.py Парсинг_с_расстояниями.xlsx

2. Проверить все файлы:
   python check_nulls.py
        """)
        
        # Пробуем найти и проверить файлы
        import os
        
        files_to_check = [
            'Парсинг_с_расстояниями.xlsx',
            'Парсинг_с_инфраструктурой.xlsx',
            'Парсинг_полный_без_null.xlsx'
        ]
        
        found = False
        for f in files_to_check:
            if os.path.exists(f):
                check_nulls_in_file(f)
                found = True
                print()
        
        if not found:
            print("\n[✗] Файлы результатов не найдены")
            print("\nЗапустите одну из программ сначала:")
            print("  - python calculate_distances_optimized.py (быстро)")
            print("  - python calculate_distances_full.py (с инфраструктурой)")
            print("  - python calculate_distances_complete.py (без null)")
        else:
            compare_files()

