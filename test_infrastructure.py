#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для проверки поиска инфраструктуры
"""

import pandas as pd
from calculate_distances_full import get_nearest_infrastructure, geocode_address_simple, get_city_center_coords
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def test_infrastructure_search():
    """Тестирует поиск инфраструктуры для одного адреса"""
    
    logger.info("="*60)
    logger.info("ТЕСТ ПОИСКА ИНФРАСТРУКТУРЫ")
    logger.info("="*60)
    
    # Тестовые данные (используйте реальный адрес из вашего файла)
    test_city = "Киров"
    test_address = "ул. Ленина, 25"
    
    logger.info(f"\nТестовый адрес: {test_address}, {test_city}")
    logger.info("-"*60)
    
    # Шаг 1: Получаем центр города
    logger.info("\n1. Получение координат центра города...")
    city_coords = get_city_center_coords(test_city)
    
    if city_coords:
        logger.info(f"   ✓ Центр города: {city_coords}")
    else:
        logger.error(f"   ✗ Центр города не найден!")
        return
    
    # Шаг 2: Геокодируем адрес
    logger.info("\n2. Геокодирование адреса...")
    address_coords = geocode_address_simple(test_address, test_city)
    
    if address_coords:
        logger.info(f"   ✓ Координаты адреса: {address_coords}")
    else:
        logger.error(f"   ✗ Адрес не найден!")
        return
    
    # Шаг 3: Ищем инфраструктуру
    logger.info("\n3. Поиск объектов инфраструктуры (радиус 3 км)...")
    logger.info("   Это может занять 10-20 секунд...")
    
    infrastructure = get_nearest_infrastructure(
        address_coords[0],
        address_coords[1],
        test_city,
        radius=3000
    )
    
    # Результаты
    logger.info("\n" + "="*60)
    logger.info("РЕЗУЛЬТАТЫ")
    logger.info("="*60)
    
    logger.info(f"\nАдрес: {test_address}, {test_city}")
    logger.info(f"Координаты: {address_coords}")
    logger.info("")
    
    results = {
        'Школа': infrastructure['dist_to_school'],
        'Детский сад': infrastructure['dist_to_kindergarten'],
        'Парк': infrastructure['dist_to_park'],
        'Остановка': infrastructure['dist_to_bus_stop'],
        'Супермаркет': infrastructure['dist_to_supermarket']
    }
    
    for obj_type, distance in results.items():
        if distance is not None:
            logger.info(f"✓ {obj_type:15} : {distance:.2f} км")
        else:
            logger.info(f"✗ {obj_type:15} : не найдено в радиусе 3 км")
    
    logger.info("="*60)
    
    # Интерпретация
    logger.info("\nИНТЕРПРЕТАЦИЯ:")
    logger.info("-"*60)
    
    if infrastructure['dist_to_school']:
        if infrastructure['dist_to_school'] < 0.5:
            logger.info("👍 Школа очень близко (< 500 м)")
        elif infrastructure['dist_to_school'] < 1.0:
            logger.info("✓ Школа в пешей доступности (< 1 км)")
        else:
            logger.info("⚠ Школа далековато (> 1 км)")
    
    if infrastructure['dist_to_park']:
        if infrastructure['dist_to_park'] < 0.3:
            logger.info("👍 Парк очень близко (< 300 м)")
        elif infrastructure['dist_to_park'] < 0.7:
            logger.info("✓ Парк рядом (< 700 м)")
        else:
            logger.info("⚠ До парка далеко (> 700 м)")
    
    if infrastructure['dist_to_bus_stop']:
        if infrastructure['dist_to_bus_stop'] < 0.2:
            logger.info("👍 Остановка рядом (< 200 м)")
        elif infrastructure['dist_to_bus_stop'] < 0.5:
            logger.info("✓ Остановка близко (< 500 м)")
        else:
            logger.info("⚠ До остановки далеко (> 500 м)")
    
    logger.info("="*60)

def test_on_real_data():
    """Тестирует на реальных данных из файла"""
    
    logger.info("\n" + "="*60)
    logger.info("ТЕСТ НА РЕАЛЬНЫХ ДАННЫХ")
    logger.info("="*60)
    
    try:
        # Читаем файл
        df = pd.read_excel('Парсинг_с_расстояниями.xlsx', nrows=5)
        
        logger.info(f"\nЗагружено {len(df)} строк для теста")
        logger.info("\nПримеры адресов:")
        
        for idx, row in df.head(3).iterrows():
            logger.info(f"{idx}. {row['Город']} - {row['Адрес']}")
        
        logger.info("\nДля полного теста запустите основную программу:")
        logger.info("  python calculate_distances_full.py")
        
    except FileNotFoundError:
        logger.warning("\nФайл 'Парсинг_с_расстояниями.xlsx' не найден")
        logger.info("Используйте тестовый адрес выше")

if __name__ == "__main__":
    logger.info("\n" + "="*70)
    logger.info("    ТЕСТИРОВАНИЕ МОДУЛЯ ИНФРАСТРУКТУРЫ")
    logger.info("="*70)
    
    # Тест 1: Поиск инфраструктуры
    test_infrastructure_search()
    
    # Тест 2: На реальных данных
    test_on_real_data()
    
    logger.info("\n" + "="*70)
    logger.info("ТЕСТ ЗАВЕРШЕН")
    logger.info("="*70)
    logger.info("""
СЛЕДУЮЩИЕ ШАГИ:

1. Если тест прошел успешно, запустите полную обработку:
   python calculate_distances_full.py

2. Обработка займет много времени (~15-20 часов для 10k строк)
   
3. Рекомендуется сначала обработать небольшую выборку:
   - Измените в скрипте: unprocessed_indices[:100]
   - Это обработает только первые 100 строк (~10 минут)

4. Результат будет сохранен в: Парсинг_с_инфраструктурой.xlsx
    """)
    logger.info("="*70)

