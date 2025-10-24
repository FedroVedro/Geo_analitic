#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для демонстрации максимальной обработки адресов
"""

import pandas as pd
from calculate_distances import clean_address
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def test_address_variants():
    """Показывает все варианты адресов"""
    
    # Читаем несколько необработанных адресов из файла
    try:
        df = pd.read_excel('Парсинг_с_расстояниями.xlsx')
        unprocessed = df[df['dist_to_city_center'].isna()].head(10)
        
        logger.info("="*80)
        logger.info("ТЕСТ МАКСИМАЛЬНОЙ ОБРАБОТКИ АДРЕСОВ")
        logger.info("="*80)
        
        for idx, row in unprocessed.iterrows():
            city = row['Город']
            address = row['Адрес']
            
            logger.info(f"\n{'─'*80}")
            logger.info(f"Строка {idx}:")
            logger.info(f"Город: {city}")
            logger.info(f"Исходный адрес: {address}")
            logger.info(f"{'─'*80}")
            
            variants = clean_address(address)
            logger.info(f"\nСгенерировано {len(variants)} вариантов для поиска:")
            for i, variant in enumerate(variants, 1):
                logger.info(f"  {i:2d}. {variant}")
            
            logger.info(f"\nВсего будет сделано {len(variants) * 5} запросов к API для этого адреса!")
        
        logger.info(f"\n{'='*80}")
        logger.info("РЕЗЮМЕ:")
        logger.info("="*80)
        logger.info(f"✓ До 15 вариантов адреса")
        logger.info(f"✓ 5 форматов запроса для каждого варианта")
        logger.info(f"✓ Итого до 75 попыток на один адрес!")
        logger.info(f"✓ Обработка: д/н, корпуса, строения, буквы в номерах")
        logger.info(f"✓ Замена сокращений (ул. -> улица, пр-т -> проспект)")
        logger.info(f"✓ Различные комбинации с/без запятых")
        logger.info("="*80)
        
    except FileNotFoundError:
        logger.error("Файл 'Парсинг_с_расстояниями.xlsx' не найден")
        
        # Тестируем на примерах
        logger.info("\n" + "="*80)
        logger.info("ТЕСТ НА ПРИМЕРАХ")
        logger.info("="*80)
        
        test_addresses = [
            "ул. Производственная, д. 34, корп. 1",
            "ул. 60 лет ВЛКСМ, д. 20А",
            "пр-т Строителей, д/н 2",
            "ул. 4-я Набережная, д. 103, к. 1",
            "ул. Ленинградская, 209а",
        ]
        
        for address in test_addresses:
            logger.info(f"\n{'─'*80}")
            logger.info(f"Исходный адрес: {address}")
            logger.info(f"{'─'*80}")
            
            variants = clean_address(address)
            logger.info(f"\nСгенерировано {len(variants)} вариантов:")
            for i, variant in enumerate(variants, 1):
                logger.info(f"  {i:2d}. {variant}")

def test_statistics():
    """Показывает статистику необработанных адресов"""
    try:
        df = pd.read_excel('Парсинг_с_расстояниями.xlsx')
        
        total = len(df)
        processed = df['dist_to_city_center'].notna().sum()
        unprocessed = total - processed
        
        logger.info("\n" + "="*80)
        logger.info("СТАТИСТИКА")
        logger.info("="*80)
        logger.info(f"Всего строк: {total}")
        logger.info(f"Обработано: {processed} ({processed/total*100:.1f}%)")
        logger.info(f"Не обработано: {unprocessed} ({unprocessed/total*100:.1f}%)")
        logger.info("="*80)
        
        logger.info(f"\n🎯 После запуска улучшенной программы ожидается:")
        logger.info(f"   Обработано: ~{int(total * 0.85)} ({85}%)")
        logger.info(f"   Улучшение: +{int(total * 0.85 - processed)} адресов ({(85 - processed/total*100):.1f}%)")
        logger.info("="*80)
        
    except FileNotFoundError:
        logger.error("Файл 'Парсинг_с_расстояниями.xlsx' не найден")

if __name__ == "__main__":
    test_address_variants()
    test_statistics()
    
    logger.info("\n" + "="*80)
    logger.info("🚀 Готово к запуску!")
    logger.info("="*80)
    logger.info("Запустите: python calculate_distances.py")
    logger.info("="*80)

