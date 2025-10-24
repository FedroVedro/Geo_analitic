#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ОПТИМИЗИРОВАННАЯ программа для расчета расстояния от адресов до центра города
Версия 4.0 - TURBO MODE с многопоточностью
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
        logging.FileHandler('distances_optimized.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Кэш для координат городов и адресов
city_cache: Dict[str, Optional[Tuple[float, float]]] = {}
address_cache: Dict[str, Optional[Tuple[float, float]]] = {}

# Locks для потокобезопасности
city_cache_lock = Lock()
address_cache_lock = Lock()
api_rate_limiter = queue.Queue()

# Инициализация rate limiter (макс 1 запрос в секунду)
for _ in range(1):  # Можно увеличить до 2-3 для более агрессивной работы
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


def clean_address_optimized(address: str) -> list:
    """
    ОПТИМИЗИРОВАННАЯ функция - создает только самые важные варианты адреса
    Сокращено с 15 до 8 вариантов для ускорения
    """
    import re
    
    address = str(address).strip()
    variants = []
    
    # 1. Исходный адрес
    variants.append(address)
    
    # 2. Нормализация
    address_clean = re.sub(r'\s+', ' ', address)
    address_clean = re.sub(r'\s*,\s*', ', ', address_clean)
    if address_clean != address:
        variants.append(address_clean)
    
    # 3. Замена сокращений на полные названия
    address_expanded = address_clean
    for pattern, replacement in [
        (r'\bул\.\s*', 'улица '),
        (r'\bпр-т\s*', 'проспект '),
        (r'\bпр\.\s*', 'проспект '),
    ]:
        address_expanded = re.sub(pattern, replacement, address_expanded, flags=re.IGNORECASE)
    if address_expanded != address_clean:
        variants.append(address_expanded)
    
    # 4. Без корпуса/строения (ВАЖНО!)
    address_no_corp = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?)\s*[А-Яа-яA-Za-z0-9]+', '', address_clean, flags=re.IGNORECASE)
    address_no_corp = re.sub(r'\s+', ' ', address_no_corp).strip().rstrip(',').strip()
    if address_no_corp and address_no_corp not in variants:
        variants.append(address_no_corp)
    
    # 5. Без д/н
    address_no_dn = re.sub(r',?\s*д/н\s*\d*', '', address_clean, flags=re.IGNORECASE)
    address_no_dn = re.sub(r',?\s*с/н\s*\d*', '', address_no_dn, flags=re.IGNORECASE)
    address_no_dn = re.sub(r'\s+', ' ', address_no_dn).strip().rstrip(',').strip()
    if address_no_dn and address_no_dn not in variants:
        variants.append(address_no_dn)
    
    # 6. Минимальный (только улица и номер)
    address_simple = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?|кв\.?|квартира|д/н|с/н)\s*[А-Яа-яA-Za-z0-9]*', '', address_clean, flags=re.IGNORECASE)
    address_simple = re.sub(r'\s+', ' ', address_simple).strip().rstrip(',').strip()
    if address_simple and address_simple not in variants:
        variants.append(address_simple)
    
    # 7. Без буквы в номере (209А -> 209)
    address_no_letter = re.sub(r'(\d+)[А-Яа-яA-Za-z](?![А-Яа-я])', r'\1', address_simple)
    if address_no_letter and address_no_letter not in variants:
        variants.append(address_no_letter)
    
    # Удаляем дубликаты
    seen = set()
    unique_variants = []
    for v in variants:
        v_clean = v.strip()
        if v_clean and v_clean not in seen and len(v_clean) > 3:
            seen.add(v_clean)
            unique_variants.append(v_clean)
    
    return unique_variants[:8]  # Максимум 8 вариантов


def wait_for_rate_limit():
    """Умный rate limiter - динамическая задержка"""
    last_request_time = api_rate_limiter.get()
    current_time = time.time()
    time_since_last = current_time - last_request_time
    
    # Минимальная задержка 0.5 секунды (вместо 1)
    if time_since_last < 0.5:
        time.sleep(0.5 - time_since_last)
    
    api_rate_limiter.put(time.time())


def get_city_center_coords(city_name: str) -> Optional[Tuple[float, float]]:
    """Получает координаты центра города с потокобезопасным кэшем"""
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


def geocode_address_optimized(address: str, city: str) -> Optional[Tuple[float, float]]:
    """
    ОПТИМИЗИРОВАННАЯ функция геокодирования
    - Меньше вариантов (8 вместо 15)
    - Меньше форматов запроса (3 вместо 5)
    - Умная остановка при первом хорошем результате
    """
    cache_key = f"{city}, {address}"
    
    with address_cache_lock:
        if cache_key in address_cache:
            return address_cache[cache_key]
    
    address_variants = clean_address_optimized(address)
    
    # Только 3 формата запроса (вместо 5)
    query_formats = [
        lambda v, c: f"{v}, {c}, Россия",
        lambda v, c: f"{c}, {v}",
        lambda v, c: f"{v}, {c}",
    ]
    
    for variant_idx, variant in enumerate(address_variants):
        for query_idx, query_format in enumerate(query_formats):
            try:
                wait_for_rate_limit()  # Rate limiting
                
                query = query_format(variant, city)
                
                nominatim_url = "https://nominatim.openstreetmap.org/search"
                params = {
                    'q': query,
                    'format': 'json',
                    'limit': 1,  # Только 1 результат (вместо 3)
                    'addressdetails': 0,  # Отключаем детали для ускорения
                    'countrycodes': 'ru'
                }
                
                headers = {'User-Agent': 'CityDistanceCalculator/4.0-Turbo'}
                
                response = requests.get(nominatim_url, params=params, headers=headers, timeout=8)
                response.raise_for_status()
                data = response.json()
                
                if data:
                    lat = float(data[0]['lat'])
                    lon = float(data[0]['lon'])
                    coords = (lat, lon)
                    
                    with address_cache_lock:
                        address_cache[cache_key] = coords
                    
                    logger.debug(f"✓ Найден (вариант {variant_idx+1}/{len(address_variants)}): '{variant}'")
                    return coords
                
            except Exception as e:
                logger.debug(f"Попытка неудачна: {e}")
                continue
    
    with address_cache_lock:
        address_cache[cache_key] = None
    
    logger.warning(f"✗ Не найден: '{address}, {city}' (проверено {len(address_variants)} вариантов)")
    return None


def process_single_row(row_data: Tuple[int, pd.Series]) -> Tuple[int, Optional[float]]:
    """Обработка одной строки (для параллельного выполнения)"""
    idx, row = row_data
    
    try:
        city = row.get('Город')
        address = row.get('Адрес')
        
        if pd.isna(city) or pd.isna(address):
            return (idx, None)
        
        city = str(city).strip()
        address = str(address).strip()
        
        if not city or not address:
            return (idx, None)
        
        # Получаем координаты центра города
        city_coords = get_city_center_coords(city)
        if not city_coords:
            return (idx, None)
        
        # Геокодируем адрес
        address_coords = geocode_address_optimized(address, city)
        if not address_coords:
            return (idx, None)
        
        # Вычисляем расстояние
        distance = haversine_distance(
            address_coords[0], address_coords[1],
            city_coords[0], city_coords[1]
        )
        
        return (idx, distance)
        
    except Exception as e:
        logger.error(f"Ошибка при обработке строки {idx}: {e}")
        return (idx, None)


def process_file_optimized(input_file: str, output_file: str, batch_size: int = 50, max_workers: int = 4):
    """
    ОПТИМИЗИРОВАННАЯ обработка файла с многопоточностью
    
    Args:
        input_file: входной файл
        output_file: выходной файл
        batch_size: размер батча для сохранения
        max_workers: количество параллельных потоков (рекомендуется 3-5)
    """
    import os
    
    logger.info(f"🚀 TURBO MODE: обработка с {max_workers} потоками")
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
    
    if 'dist_to_city_center' not in df.columns:
        df['dist_to_city_center'] = None
    
    # Находим необработанные строки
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
        
        # Подготавливаем данные для параллельной обработки
        batch_data = [(idx, df.iloc[idx]) for idx in batch_indices]
        
        # Параллельное выполнение
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_single_row, row_data): row_data[0] 
                      for row_data in batch_data}
            
            for future in as_completed(futures):
                idx, distance = future.result()
                df.at[idx, 'dist_to_city_center'] = distance
                processed_count += 1
                
                if distance is not None:
                    logger.info(f"  ✓ Строка {idx}: {distance:.2f} км")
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
    logger.info(f"ИТОГОВАЯ СТАТИСТИКА (TURBO MODE)")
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
        from config import INPUT_FILE, OUTPUT_FILE, BATCH_SIZE
        MAX_WORKERS = 4  # Количество параллельных потоков
    except ImportError:
        INPUT_FILE = "Парсинг - Sheet1.csv"
        OUTPUT_FILE = "Парсинг_с_расстояниями.xlsx"
        BATCH_SIZE = 50  # Увеличенный размер батча
        MAX_WORKERS = 4
    
    logger.info("="*60)
    logger.info("🚀 TURBO MODE - ОПТИМИЗИРОВАННАЯ ВЕРСИЯ 4.0")
    logger.info("="*60)
    logger.info(f"⚡ Многопоточность: {MAX_WORKERS} потоков")
    logger.info(f"⚡ Умная обработка адресов: до 8 вариантов × 3 формата = 24 попытки")
    logger.info(f"⚡ Динамический rate limiting")
    logger.info(f"⚡ Размер батча: {BATCH_SIZE}")
    logger.info("="*60)
    
    try:
        process_file_optimized(INPUT_FILE, OUTPUT_FILE, BATCH_SIZE, MAX_WORKERS)
    except KeyboardInterrupt:
        logger.info("\n⚠ Обработка прервана пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}", exc_info=True)

