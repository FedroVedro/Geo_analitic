#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ПОЛНАЯ версия с расчетом расстояний до объектов инфраструктуры
Версия 5.0 - FULL MODE
"""

import pandas as pd
import requests
import time
from math import radians, sin, cos, sqrt, atan2
from typing import Dict, Tuple, Optional, List
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import queue

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('distances_full.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Кэши
city_cache: Dict[str, Optional[Tuple[float, float]]] = {}
address_cache: Dict[str, Optional[Tuple[float, float]]] = {}
infrastructure_cache: Dict[str, Dict] = {}

# Locks
city_cache_lock = Lock()
address_cache_lock = Lock()
infrastructure_cache_lock = Lock()
api_rate_limiter = queue.Queue()

for _ in range(1):
    api_rate_limiter.put(time.time())


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Вычисляет расстояние между двумя точками на Земле"""
    R = 6371
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    return round(R * c, 2)


def wait_for_rate_limit():
    """Rate limiter"""
    last_request_time = api_rate_limiter.get()
    current_time = time.time()
    time_since_last = current_time - last_request_time
    
    if time_since_last < 0.5:
        time.sleep(0.5 - time_since_last)
    
    api_rate_limiter.put(time.time())


def get_city_center_coords(city_name: str) -> Optional[Tuple[float, float]]:
    """Получает координаты центра города"""
    with city_cache_lock:
        if city_name in city_cache:
            return city_cache[city_name]
    
    try:
        overpass_url = "http://overpass-api.de/api/interpreter"
        query = f"""
        [out:json][timeout:15];
        (
          node["place"="city"]["name"="{city_name}"];
          node["place"="town"]["name"="{city_name}"];
        );
        out center 1;
        """
        
        response = requests.post(overpass_url, data={'data': query}, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if data.get('elements'):
            element = data['elements'][0]
            lat = element.get('lat')
            lon = element.get('lon')
            
            if lat and lon:
                coords = (lat, lon)
                with city_cache_lock:
                    city_cache[city_name] = coords
                logger.info(f"✓ Центр города {city_name}: {coords}")
                time.sleep(0.5)
                return coords
        
        with city_cache_lock:
            city_cache[city_name] = None
        return None
        
    except Exception as e:
        logger.error(f"Ошибка получения координат города {city_name}: {e}")
        with city_cache_lock:
            city_cache[city_name] = None
        return None


def geocode_address_simple(address: str, city: str) -> Optional[Tuple[float, float]]:
    """Упрощенное геокодирование (быстрая версия)"""
    import re
    
    cache_key = f"{city}, {address}"
    
    with address_cache_lock:
        if cache_key in address_cache:
            return address_cache[cache_key]
    
    # Создаем несколько вариантов адреса
    variants = [address]
    
    # Без корпуса
    address_no_corp = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?)\s*[А-Яа-яA-Za-z0-9]+', '', address, flags=re.IGNORECASE)
    address_no_corp = re.sub(r'\s+', ' ', address_no_corp).strip().rstrip(',').strip()
    if address_no_corp and address_no_corp != address:
        variants.append(address_no_corp)
    
    # Минимальный
    address_simple = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|кв\.?|квартира|д/н|с/н)\s*[А-Яа-яA-Za-z0-9]*', '', address, flags=re.IGNORECASE)
    address_simple = re.sub(r'\s+', ' ', address_simple).strip().rstrip(',').strip()
    if address_simple and address_simple not in variants:
        variants.append(address_simple)
    
    for variant in variants[:3]:  # Максимум 3 варианта
        try:
            wait_for_rate_limit()
            
            nominatim_url = "https://nominatim.openstreetmap.org/search"
            params = {
                'q': f"{variant}, {city}, Россия",
                'format': 'json',
                'limit': 1,
                'addressdetails': 0,
                'countrycodes': 'ru'
            }
            
            headers = {'User-Agent': 'CityDistanceCalculator/5.0-Full'}
            
            response = requests.get(nominatim_url, params=params, headers=headers, timeout=8)
            response.raise_for_status()
            data = response.json()
            
            if data:
                lat = float(data[0]['lat'])
                lon = float(data[0]['lon'])
                coords = (lat, lon)
                
                with address_cache_lock:
                    address_cache[cache_key] = coords
                
                return coords
            
        except Exception as e:
            continue
    
    with address_cache_lock:
        address_cache[cache_key] = None
    
    return None


def get_nearest_infrastructure(lat: float, lon: float, city: str, radius: int = 3000) -> Dict[str, Optional[float]]:
    """
    Получает расстояния до ближайших объектов инфраструктуры через Overpass API
    
    Args:
        lat, lon: координаты адреса
        city: название города
        radius: радиус поиска в метрах (по умолчанию 3 км)
    
    Returns:
        Словарь с расстояниями до объектов
    """
    cache_key = f"{lat:.6f},{lon:.6f}"
    
    with infrastructure_cache_lock:
        if cache_key in infrastructure_cache:
            return infrastructure_cache[cache_key]
    
    result = {
        'dist_to_school': None,
        'dist_to_kindergarten': None,
        'dist_to_park': None,
        'dist_to_bus_stop': None,
        'dist_to_supermarket': None
    }
    
    try:
        # Комбинированный запрос к Overpass API
        overpass_url = "http://overpass-api.de/api/interpreter"
        
        query = f"""
        [out:json][timeout:25];
        (
          // Школы
          node["amenity"="school"](around:{radius},{lat},{lon});
          way["amenity"="school"](around:{radius},{lat},{lon});
          
          // Детские сады
          node["amenity"="kindergarten"](around:{radius},{lat},{lon});
          way["amenity"="kindergarten"](around:{radius},{lat},{lon});
          
          // Парки
          node["leisure"="park"](around:{radius},{lat},{lon});
          way["leisure"="park"](around:{radius},{lat},{lon});
          node["leisure"="garden"](around:{radius},{lat},{lon});
          way["leisure"="garden"](around:{radius},{lat},{lon});
          
          // Остановки транспорта
          node["highway"="bus_stop"](around:{radius},{lat},{lon});
          node["public_transport"="stop_position"](around:{radius},{lat},{lon});
          node["public_transport"="platform"](around:{radius},{lat},{lon});
          
          // Супермаркеты
          node["shop"="supermarket"](around:{radius},{lat},{lon});
          way["shop"="supermarket"](around:{radius},{lat},{lon});
          node["shop"="mall"](around:{radius},{lat},{lon});
          way["shop"="mall"](around:{radius},{lat},{lon});
        );
        out center;
        """
        
        response = requests.post(overpass_url, data={'data': query}, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if not data.get('elements'):
            logger.warning(f"Нет данных инфраструктуры для координат {lat}, {lon}")
            with infrastructure_cache_lock:
                infrastructure_cache[cache_key] = result
            return result
        
        # Разбираем результаты по типам
        schools = []
        kindergartens = []
        parks = []
        bus_stops = []
        supermarkets = []
        
        for element in data['elements']:
            tags = element.get('tags', {})
            
            # Получаем координаты объекта
            if element['type'] == 'node':
                obj_lat = element['lat']
                obj_lon = element['lon']
            elif 'center' in element:
                obj_lat = element['center']['lat']
                obj_lon = element['center']['lon']
            else:
                continue
            
            # Вычисляем расстояние
            distance = haversine_distance(lat, lon, obj_lat, obj_lon)
            
            # Классифицируем объект
            if tags.get('amenity') == 'school':
                schools.append(distance)
            elif tags.get('amenity') == 'kindergarten':
                kindergartens.append(distance)
            elif tags.get('leisure') in ['park', 'garden']:
                parks.append(distance)
            elif tags.get('highway') == 'bus_stop' or tags.get('public_transport') in ['stop_position', 'platform']:
                bus_stops.append(distance)
            elif tags.get('shop') in ['supermarket', 'mall']:
                supermarkets.append(distance)
        
        # Находим ближайшие объекты
        if schools:
            result['dist_to_school'] = min(schools)
        if kindergartens:
            result['dist_to_kindergarten'] = min(kindergartens)
        if parks:
            result['dist_to_park'] = min(parks)
        if bus_stops:
            result['dist_to_bus_stop'] = min(bus_stops)
        if supermarkets:
            result['dist_to_supermarket'] = min(supermarkets)
        
        logger.info(f"  Инфраструктура: школа={result['dist_to_school']}, садик={result['dist_to_kindergarten']}, "
                   f"парк={result['dist_to_park']}, остановка={result['dist_to_bus_stop']}, магазин={result['dist_to_supermarket']}")
        
        # Кэшируем результат
        with infrastructure_cache_lock:
            infrastructure_cache[cache_key] = result
        
        time.sleep(1)  # Задержка после Overpass запроса
        
        return result
        
    except Exception as e:
        logger.error(f"Ошибка получения инфраструктуры: {e}")
        with infrastructure_cache_lock:
            infrastructure_cache[cache_key] = result
        return result


def process_single_row_full(row_data: Tuple[int, pd.Series]) -> Tuple[int, Dict]:
    """Обработка одной строки с получением всех данных"""
    idx, row = row_data
    
    result = {
        'dist_to_city_center': None,
        'dist_to_school': None,
        'dist_to_kindergarten': None,
        'dist_to_park': None,
        'dist_to_bus_stop': None,
        'dist_to_supermarket': None
    }
    
    try:
        city = row.get('Город')
        address = row.get('Адрес')
        
        if pd.isna(city) or pd.isna(address):
            return (idx, result)
        
        city = str(city).strip()
        address = str(address).strip()
        
        if not city or not address:
            return (idx, result)
        
        # Получаем координаты центра города
        city_coords = get_city_center_coords(city)
        if not city_coords:
            return (idx, result)
        
        # Геокодируем адрес
        address_coords = geocode_address_simple(address, city)
        if not address_coords:
            return (idx, result)
        
        # Вычисляем расстояние до центра
        result['dist_to_city_center'] = haversine_distance(
            address_coords[0], address_coords[1],
            city_coords[0], city_coords[1]
        )
        
        # Получаем инфраструктуру
        infrastructure = get_nearest_infrastructure(address_coords[0], address_coords[1], city)
        result.update(infrastructure)
        
        return (idx, result)
        
    except Exception as e:
        logger.error(f"Ошибка при обработке строки {idx}: {e}")
        return (idx, result)


def process_file_full(input_file: str, output_file: str, batch_size: int = 20, max_workers: int = 2):
    """
    Полная обработка файла с инфраструктурой
    
    ВАЖНО: max_workers=2 для безопасности (много запросов к Overpass API)
    """
    import os
    
    logger.info(f"🏗️ FULL MODE: обработка с инфраструктурой ({max_workers} потоков)")
    logger.info(f"Чтение файла {input_file}...")
    
    # Читаем файл
    if os.path.exists(output_file):
        logger.info(f"Найден существующий файл {output_file}, продолжаем обработку...")
        if output_file.endswith('.csv'):
            df = pd.read_csv(output_file, encoding='utf-8')
        else:
            df = pd.read_excel(output_file)
    else:
        if input_file.endswith('.csv'):
            df = pd.read_csv(input_file, encoding='utf-8')
        else:
            df = pd.read_excel(input_file)
    
    logger.info(f"Загружено {len(df)} строк")
    
    # Создаем колонки если их нет
    for col in ['dist_to_city_center', 'dist_to_school', 'dist_to_kindergarten', 
                'dist_to_park', 'dist_to_bus_stop', 'dist_to_supermarket']:
        if col not in df.columns:
            df[col] = None
    
    # Находим необработанные строки (где нет dist_to_city_center)
    unprocessed_mask = df['dist_to_city_center'].isna()
    unprocessed_indices = df[unprocessed_mask].index.tolist()
    
    total = len(df)
    unprocessed_count = len(unprocessed_indices)
    already_processed = total - unprocessed_count
    
    logger.info(f"Уже обработано: {already_processed}/{total} ({already_processed/total*100:.1f}%)")
    logger.info(f"Осталось обработать: {unprocessed_count} строк")
    
    if unprocessed_count == 0:
        logger.info("Все строки уже обработаны!")
        return
    
    # Параллельная обработка
    start_time = time.time()
    processed_count = 0
    
    # Обрабатываем батчами
    for batch_start in range(0, unprocessed_count, batch_size):
        batch_end = min(batch_start + batch_size, unprocessed_count)
        batch_indices = unprocessed_indices[batch_start:batch_end]
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Обработка батча {batch_start//batch_size + 1} (строки {batch_start+1}-{batch_end})")
        logger.info(f"{'='*60}")
        
        # Подготавливаем данные
        batch_data = [(idx, df.iloc[idx]) for idx in batch_indices]
        
        # Параллельное выполнение
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_single_row_full, row_data): row_data[0] 
                      for row_data in batch_data}
            
            for future in as_completed(futures):
                idx, distances = future.result()
                
                # Обновляем все колонки
                for col, value in distances.items():
                    df.at[idx, col] = value
                
                processed_count += 1
                
                if distances['dist_to_city_center'] is not None:
                    logger.info(f"  ✓ Строка {idx}: центр={distances['dist_to_city_center']:.2f}км, "
                               f"школа={distances['dist_to_school']}, садик={distances['dist_to_kindergarten']}, "
                               f"парк={distances['dist_to_park']}, остановка={distances['dist_to_bus_stop']}, "
                               f"магазин={distances['dist_to_supermarket']}")
                else:
                    logger.debug(f"  ✗ Строка {idx}: не найдено")
        
        # Сохранение батча
        logger.info(f"Сохранение батча...")
        if output_file.endswith('.csv'):
            df.to_csv(output_file, index=False, encoding='utf-8-sig')
        else:
            df.to_excel(output_file, index=False)
        
        current_processed = df['dist_to_city_center'].notna().sum()
        elapsed = time.time() - start_time
        avg_time_per_row = elapsed / processed_count if processed_count > 0 else 0
        remaining_rows = unprocessed_count - processed_count
        estimated_remaining = avg_time_per_row * remaining_rows
        
        logger.info(f"✓ Батч сохранен. Обработано: {current_processed}/{total} ({current_processed/total*100:.1f}%)")
        logger.info(f"⏱ Время: {elapsed/60:.1f} мин, осталось ~{estimated_remaining/60:.1f} мин")
        logger.info(f"🚀 Скорость: {avg_time_per_row:.1f} сек/строка")
    
    # Финальное сохранение
    logger.info(f"\nСохранение финальных результатов...")
    if output_file.endswith('.csv'):
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
    else:
        df.to_excel(output_file, index=False)
    
    # Статистика
    processed = df['dist_to_city_center'].notna().sum()
    not_processed = total - processed
    total_time = time.time() - start_time
    
    logger.info(f"\n{'='*60}")
    logger.info(f"ИТОГОВАЯ СТАТИСТИКА (FULL MODE)")
    logger.info(f"{'='*60}")
    logger.info(f"Всего строк: {total}")
    logger.info(f"Обработано: {processed} ({processed/total*100:.1f}%)")
    logger.info(f"Не обработано: {not_processed} ({not_processed/total*100:.1f}%)")
    logger.info(f"Время выполнения: {total_time/60:.1f} минут ({total_time/3600:.1f} часов)")
    logger.info(f"Средняя скорость: {total_time/unprocessed_count:.1f} сек/строка")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    # Импорт конфигурации
    try:
        from config import INPUT_FILE, OUTPUT_FILE
        BATCH_SIZE = 20  # Меньше для FULL MODE
        MAX_WORKERS = 2  # Меньше потоков из-за Overpass API
    except ImportError:
        INPUT_FILE = "Парсинг - Sheet1.csv"
        OUTPUT_FILE = "Парсинг_с_инфраструктурой.xlsx"
        BATCH_SIZE = 20
        MAX_WORKERS = 2
    
    logger.info("="*60)
    logger.info("🏗️ FULL MODE - С ИНФРАСТРУКТУРОЙ v5.0")
    logger.info("="*60)
    logger.info(f"⚡ Потоков: {MAX_WORKERS}")
    logger.info(f"⚡ Размер батча: {BATCH_SIZE}")
    logger.info(f"🏗️ Расчет: центр + школа + садик + парк + остановка + магазин")
    logger.info("="*60)
    
    try:
        process_file_full(INPUT_FILE, OUTPUT_FILE, BATCH_SIZE, MAX_WORKERS)
    except KeyboardInterrupt:
        logger.info("\n⚠ Обработка прервана пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=True)

