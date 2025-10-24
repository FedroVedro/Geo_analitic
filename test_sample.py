#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для проверки работы на первых 5 строках
"""

import pandas as pd
from calculate_distances import calculate_distance_to_center
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_sample():
    """Тестирует работу на первых 5 строках"""
    
    # Читаем первые 5 строк
    try:
        df = pd.read_csv("Парсинг - Sheet1.csv", encoding='utf-8', nrows=5)
    except:
        df = pd.read_excel("Парсинг.xlsx", nrows=5)
    
    logger.info(f"Загружено {len(df)} строк для тестирования")
    logger.info(f"Столбцы: {df.columns.tolist()}")
    
    # Проверяем наличие нужных столбцов
    if 'Город' in df.columns and 'Адрес' in df.columns:
        logger.info("\nПримеры данных:")
        for idx, row in df.iterrows():
            logger.info(f"Строка {idx}: Город='{row['Город']}', Адрес='{row['Адрес']}'")
        
        # Пробуем вычислить расстояние для первой строки
        logger.info("\n--- Тестирование расчета расстояния ---")
        distance = calculate_distance_to_center(df.iloc[0])
        logger.info(f"Результат: {distance} км")
    else:
        logger.error("Столбцы 'Город' и 'Адрес' не найдены!")

if __name__ == "__main__":
    test_sample()

