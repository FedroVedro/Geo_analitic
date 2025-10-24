#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для просмотра статистики обработанных данных
"""

import pandas as pd
import sys

def view_stats(filename="Парсинг_с_расстояниями.csv"):
    """Показывает статистику по обработанному файлу"""
    
    try:
        # Читаем файл
        if filename.endswith('.csv'):
            df = pd.read_csv(filename, encoding='utf-8')
        else:
            df = pd.read_excel(filename)
        
        print(f"\n{'='*60}")
        print(f"СТАТИСТИКА ОБРАБОТКИ: {filename}")
        print(f"{'='*60}\n")
        
        total = len(df)
        print(f"Всего строк: {total}")
        
        if 'dist_to_city_center' in df.columns:
            processed = df['dist_to_city_center'].notna().sum()
            unprocessed = total - processed
            
            print(f"Обработано: {processed} ({processed/total*100:.1f}%)")
            print(f"Не обработано: {unprocessed} ({unprocessed/total*100:.1f}%)")
            
            if processed > 0:
                print(f"\n{'─'*60}")
                print("РАССТОЯНИЯ:")
                print(f"{'─'*60}")
                distances = df['dist_to_city_center'].dropna()
                print(f"Минимальное: {distances.min():.2f} км")
                print(f"Максимальное: {distances.max():.2f} км")
                print(f"Среднее: {distances.mean():.2f} км")
                print(f"Медиана: {distances.median():.2f} км")
                
                print(f"\n{'─'*60}")
                print("ТОП-5 САМЫХ ДАЛЬНИХ АДРЕСОВ:")
                print(f"{'─'*60}")
                top_5 = df.nlargest(5, 'dist_to_city_center')[['Город', 'Адрес', 'dist_to_city_center']]
                for idx, row in top_5.iterrows():
                    print(f"\n{row['Город']}")
                    print(f"  Адрес: {row['Адрес']}")
                    print(f"  Расстояние: {row['dist_to_city_center']:.2f} км")
                
                print(f"\n{'─'*60}")
                print("ТОП-5 САМЫХ БЛИЗКИХ АДРЕСОВ:")
                print(f"{'─'*60}")
                top_5_closest = df.nsmallest(5, 'dist_to_city_center')[['Город', 'Адрес', 'dist_to_city_center']]
                for idx, row in top_5_closest.iterrows():
                    print(f"\n{row['Город']}")
                    print(f"  Адрес: {row['Адрес']}")
                    print(f"  Расстояние: {row['dist_to_city_center']:.2f} км")
        else:
            print("⚠ Колонка 'dist_to_city_center' не найдена!")
        
        print(f"\n{'='*60}\n")
        
    except FileNotFoundError:
        print(f"❌ Файл {filename} не найден!")
        print("Сначала запустите программу: python calculate_distances.py")
    except Exception as e:
        print(f"❌ Ошибка при чтении файла: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        view_stats(sys.argv[1])
    else:
        view_stats()

