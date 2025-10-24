#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для проверки улучшенной обработки адресов
"""

import pandas as pd
from calculate_distances import clean_address, geocode_address, get_city_center_coords
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_address_cleaning():
    """Тестирует функцию очистки адресов"""
    logger.info("\n" + "="*60)
    logger.info("ТЕСТ: Очистка адресов")
    logger.info("="*60)
    
    test_addresses = [
        "ул. Ленина, 25, корп. 2, кв. 15",
        "Ленинский проспект, 42, стр. 1",
        "ул. Пушкина, 10к1",
        "проспект Мира, 5, литер А",
    ]
    
    for addr in test_addresses:
        variants = clean_address(addr)
        logger.info(f"\nИсходный адрес: {addr}")
        logger.info(f"Варианты для поиска ({len(variants)}):")
        for i, variant in enumerate(variants, 1):
            logger.info(f"  {i}. {variant}")

def test_geocoding():
    """Тестирует геокодирование с улучшенной обработкой"""
    logger.info("\n" + "="*60)
    logger.info("ТЕСТ: Геокодирование адресов")
    logger.info("="*60)
    
    test_cases = [
        ("Киров", "ул. Анжелия Михеева, 5"),
        ("Москва", "Ленинский проспект, 42, корп. 1"),
        ("Санкт-Петербург", "Невский проспект, 28"),
    ]
    
    for city, address in test_cases:
        logger.info(f"\n--- Тест: {city}, {address} ---")
        
        # Получаем координаты города
        city_coords = get_city_center_coords(city)
        if city_coords:
            logger.info(f"✓ Центр города {city}: {city_coords}")
        else:
            logger.warning(f"✗ Центр города {city} не найден")
        
        # Геокодируем адрес
        addr_coords = geocode_address(address, city)
        if addr_coords:
            logger.info(f"✓ Адрес найден: {addr_coords}")
        else:
            logger.warning(f"✗ Адрес не найден")

def test_unprocessed_rows():
    """Проверяет, сколько строк осталось необработанными"""
    logger.info("\n" + "="*60)
    logger.info("ТЕСТ: Проверка необработанных строк")
    logger.info("="*60)
    
    try:
        # Пытаемся прочитать файл с результатами
        df = pd.read_excel('Парсинг_с_расстояниями.xlsx')
        
        total = len(df)
        processed = df['dist_to_city_center'].notna().sum()
        unprocessed = total - processed
        
        logger.info(f"\nВсего строк: {total}")
        logger.info(f"Обработано: {processed} ({processed/total*100:.1f}%)")
        logger.info(f"Не обработано: {unprocessed} ({unprocessed/total*100:.1f}%)")
        
        if unprocessed > 0:
            logger.info(f"\nПримеры необработанных адресов (первые 5):")
            unprocessed_df = df[df['dist_to_city_center'].isna()].head(5)
            for idx, row in unprocessed_df.iterrows():
                logger.info(f"  {idx}. {row['Город']} - {row['Адрес']}")
        
    except FileNotFoundError:
        logger.warning("Файл 'Парсинг_с_расстояниями.xlsx' не найден. Запустите сначала основную программу.")

if __name__ == "__main__":
    logger.info("\n" + "="*60)
    logger.info("ТЕСТИРОВАНИЕ УЛУЧШЕННОЙ ВЕРСИИ")
    logger.info("="*60)
    
    # Тест 1: Очистка адресов
    test_address_cleaning()
    
    # Тест 2: Геокодирование (закомментируйте, если не хотите делать запросы к API)
    # test_geocoding()
    
    # Тест 3: Проверка необработанных строк
    test_unprocessed_rows()
    
    logger.info("\n" + "="*60)
    logger.info("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    logger.info("="*60)

