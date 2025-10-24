#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Программа для расчета расстояния от адресов до центра города
"""

import pandas as pd
import requests
import time
from math import radians, sin, cos, sqrt, atan2
from typing import Dict, Tuple, Optional
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('distances.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Кэш для координат городов и адресов
city_cache: Dict[str, Optional[Tuple[float, float]]] = {}
address_cache: Dict[str, Optional[Tuple[float, float]]] = {}

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Вычисляет расстояние между двумя точками на Земле по формуле гаверсинусов
    
    Args:
        lat1, lon1: координаты первой точки (широта, долгота)
        lat2, lon2: координаты второй точки (широта, долгота)
    
    Returns:
        Расстояние в километрах
    """
    R = 6371  # Радиус Земли в километрах
    
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    
    distance = R * c
    return round(distance, 2)


def get_city_center_coords(city_name: str) -> Optional[Tuple[float, float]]:
    """
    Получает координаты центра города через Overpass API
    
    Args:
        city_name: название города
    
    Returns:
        Кортеж (широта, долгота) или None при ошибке
    """
    if city_name in city_cache:
        return city_cache[city_name]
    
    try:
        # Overpass API запрос
        overpass_url = "http://overpass-api.de/api/interpreter"
        
        # Запрос для поиска центра города
        query = f"""
        [out:json][timeout:25];
        (
          node["place"="city"]["name"="{city_name}"];
          node["place"="town"]["name"="{city_name}"];
        );
        out center 1;
        """
        
        response = requests.post(overpass_url, data={'data': query}, timeout=30)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get('elements'):
            element = data['elements'][0]
            lat = element.get('lat')
            lon = element.get('lon')
            
            if lat and lon:
                coords = (lat, lon)
                city_cache[city_name] = coords
                logger.info(f"Координаты города {city_name}: {coords}")
                time.sleep(1)  # Задержка для соблюдения ограничений API
                return coords
        
        logger.warning(f"Координаты города {city_name} не найдены")
        city_cache[city_name] = None
        return None
        
    except Exception as e:
        logger.error(f"Ошибка при получении координат города {city_name}: {e}")
        city_cache[city_name] = None
        return None


def clean_address(address: str) -> list:
    """
    Создает максимальное количество вариантов адреса для поиска
    
    Args:
        address: исходный адрес
    
    Returns:
        Список вариантов адреса от более точного к менее точному
    """
    import re
    
    address = str(address).strip()
    variants = []
    
    # 1. Исходный адрес
    variants.append(address)
    
    # 2. Удаляем лишние пробелы
    address_clean = re.sub(r'\s+', ' ', address)
    address_clean = re.sub(r'\s*,\s*', ', ', address_clean)  # Нормализуем запятые
    if address_clean not in variants:
        variants.append(address_clean)
    
    # 3. Заменяем сокращения на полные названия
    address_expanded = address_clean
    replacements = {
        r'\bул\.\s*': 'улица ',
        r'\bпр-т\s*': 'проспект ',
        r'\bпр\.\s*': 'проспект ',
        r'\bпер\.\s*': 'переулок ',
        r'\bб-р\s*': 'бульвар ',
        r'\bш\.\s*': 'шоссе ',
        r'\bпл\.\s*': 'площадь ',
        r'\bнаб\.\s*': 'набережная ',
        r'\bпр-д\s*': 'проезд ',
        r'\bтер\.\s*': 'территория ',
        r'\bмкр\.\s*': 'микрорайон ',
        r'\bмкр-н\s*': 'микрорайон ',
    }
    for pattern, replacement in replacements.items():
        address_expanded = re.sub(pattern, replacement, address_expanded, flags=re.IGNORECASE)
    if address_expanded not in variants:
        variants.append(address_expanded)
    
    # 4. Вариант без корпуса/строения/литера
    address_no_corp = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?)\s*[А-Яа-яA-Za-z0-9]+', '', address_clean, flags=re.IGNORECASE)
    address_no_corp = re.sub(r'\s+', ' ', address_no_corp).strip().rstrip(',').strip()
    if address_no_corp and address_no_corp not in variants:
        variants.append(address_no_corp)
    
    # 5. Вариант без квартиры
    address_no_apt = re.sub(r',?\s*(кв\.?|квартира)\s*\d+', '', address_clean, flags=re.IGNORECASE)
    address_no_apt = re.sub(r'\s+', ' ', address_no_apt).strip().rstrip(',').strip()
    if address_no_apt and address_no_apt not in variants:
        variants.append(address_no_apt)
    
    # 6. Убираем д/н (дом не определен) и с/н
    address_no_dn = re.sub(r',?\s*д/н\s*\d*', '', address_clean, flags=re.IGNORECASE)
    address_no_dn = re.sub(r',?\s*с/н\s*\d*', '', address_no_dn, flags=re.IGNORECASE)
    address_no_dn = re.sub(r'\s+', ' ', address_no_dn).strip().rstrip(',').strip()
    if address_no_dn and address_no_dn not in variants:
        variants.append(address_no_dn)
    
    # 7. Вариант только улица и номер дома (убираем всё лишнее)
    address_simple = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?|кв\.?|квартира|д/н|с/н)\s*[А-Яа-яA-Za-z0-9]*', '', address_clean, flags=re.IGNORECASE)
    address_simple = re.sub(r'\s+', ' ', address_simple).strip().rstrip(',').strip()
    if address_simple and address_simple not in variants:
        variants.append(address_simple)
    
    # 8. Извлекаем основные компоненты: тип улицы + название + номер дома
    street_match = re.search(r'(ул\.|улица|пр-т|пр\.|проспект|пер\.|переулок|б-р|бульвар|ш\.|шоссе|пл\.|площадь|наб\.|набережная|пр-д|проезд)\s+([А-Яа-яёЁ\s\-0-9]+?),?\s*(?:д\.?\s*)?(\d+[А-Яа-яA-Za-z]?)', address_clean, flags=re.IGNORECASE)
    if street_match:
        street_type = street_match.group(1)
        street_name = street_match.group(2).strip()
        house_num = street_match.group(3)
        
        # Полное название
        full_variant = f"{street_type} {street_name}, {house_num}"
        if full_variant not in variants:
            variants.append(full_variant)
        
        # Только название улицы и номер (без типа)
        short_variant = f"{street_name}, {house_num}"
        if short_variant not in variants:
            variants.append(short_variant)
        
        # С сокращением
        if 'улица' in street_type.lower():
            variants.append(f"ул. {street_name}, {house_num}")
        elif 'проспект' in street_type.lower():
            variants.append(f"пр-т {street_name}, {house_num}")
            variants.append(f"пр. {street_name}, {house_num}")
    
    # 9. Убираем номер дома с буквой (209А -> 209)
    address_no_letter = re.sub(r'(\d+)[А-Яа-яA-Za-z](?![А-Яа-я])', r'\1', address_simple)
    if address_no_letter and address_no_letter not in variants:
        variants.append(address_no_letter)
    
    # 10. Убираем всё кроме улицы и первой цифры дома
    minimal = re.sub(r',?\s*(корп\.?|к\.?|корпус|стр\.?|строение|литер|лит\.?|кв\.?|квартира|д/н|с/н).*$', '', address_clean, flags=re.IGNORECASE)
    minimal = re.sub(r'(\d+)[А-Яа-яA-Za-z,].*$', r'\1', minimal)
    minimal = re.sub(r'\s+', ' ', minimal).strip().rstrip(',').strip()
    if minimal and minimal not in variants:
        variants.append(minimal)
    
    # 11. Убираем запятые полностью
    for var in list(variants):
        no_comma = var.replace(',', '')
        no_comma = re.sub(r'\s+', ' ', no_comma).strip()
        if no_comma and no_comma not in variants:
            variants.append(no_comma)
    
    # Удаляем дубликаты, сохраняя порядок
    seen = set()
    unique_variants = []
    for v in variants:
        v_clean = v.strip()
        if v_clean and v_clean not in seen and len(v_clean) > 3:
            seen.add(v_clean)
            unique_variants.append(v_clean)
    
    return unique_variants[:15]  # Ограничиваем 15 вариантами


def geocode_address(address: str, city: str) -> Optional[Tuple[float, float]]:
    """
    Преобразует адрес в координаты через Nominatim API с максимальным количеством попыток
    
    Args:
        address: адрес
        city: город
    
    Returns:
        Кортеж (широта, долгота) или None при ошибке
    """
    cache_key = f"{city}, {address}"
    
    if cache_key in address_cache:
        return address_cache[cache_key]
    
    # Получаем варианты адреса
    address_variants = clean_address(address)
    
    total_attempts = 0
    
    for variant_idx, variant in enumerate(address_variants):
        try:
            # Nominatim API
            nominatim_url = "https://nominatim.openstreetmap.org/search"
            
            # Пробуем разные форматы запроса
            queries = [
                f"{variant}, {city}, Россия",
                f"{city}, {variant}, Россия",
                f"{variant}, {city}",
                f"{city}, {variant}",
                f"Россия, {city}, {variant}",
            ]
            
            headers = {
                'User-Agent': 'CityDistanceCalculator/2.0'
            }
            
            for query_idx, query in enumerate(queries):
                total_attempts += 1
                
                try:
                    params = {
                        'q': query,
                        'format': 'json',
                        'limit': 3,  # Увеличиваем лимит результатов
                        'addressdetails': 1,
                        'countrycodes': 'ru'  # Только Россия
                    }
                    
                    response = requests.get(nominatim_url, params=params, headers=headers, timeout=10)
                    response.raise_for_status()
                    
                    data = response.json()
                    
                    if data:
                        # Проверяем первый результат
                        result = data[0]
                        lat = float(result['lat'])
                        lon = float(result['lon'])
                        
                        # Проверяем, что результат относится к нужному городу
                        address_details = result.get('address', {})
                        result_city = address_details.get('city') or address_details.get('town') or address_details.get('municipality')
                        
                        # Если город совпадает или мы не можем его проверить - принимаем результат
                        if not result_city or city.lower() in result_city.lower() or result_city.lower() in city.lower():
                            coords = (lat, lon)
                            address_cache[cache_key] = coords
                            logger.info(f"✓ Найден адрес (вариант {variant_idx+1}/{len(address_variants)}, запрос {query_idx+1}/5): '{variant}' -> {coords}")
                            time.sleep(1)  # Задержка для соблюдения ограничений API
                            return coords
                    
                    time.sleep(0.3)  # Небольшая задержка между запросами
                
                except requests.exceptions.Timeout:
                    logger.debug(f"Timeout для запроса: {query}")
                    time.sleep(0.5)
                    continue
                except Exception as e:
                    logger.debug(f"Ошибка при запросе '{query}': {e}")
                    continue
        
        except Exception as e:
            logger.debug(f"Попытка с вариантом '{variant}' не удалась: {e}")
            continue
    
    logger.warning(f"✗ Координаты адреса '{address}, {city}' не найдены (проверено {len(address_variants)} вариантов, {total_attempts} запросов)")
    address_cache[cache_key] = None
    return None


def calculate_distance_to_center(row: pd.Series) -> Optional[float]:
    """
    Вычисляет расстояние от адреса до центра города
    
    Args:
        row: строка DataFrame с данными
    
    Returns:
        Расстояние в километрах или None при ошибке
    """
    city = row.get('Город')
    address = row.get('Адрес')
    
    if pd.isna(city) or pd.isna(address):
        return None
    
    city = str(city).strip()
    address = str(address).strip()
    
    if not city or not address:
        return None
    
    # Получаем координаты центра города
    city_coords = get_city_center_coords(city)
    if not city_coords:
        return None
    
    # Получаем координаты адреса
    address_coords = geocode_address(address, city)
    if not address_coords:
        return None
    
    # Вычисляем расстояние
    distance = haversine_distance(
        address_coords[0], address_coords[1],
        city_coords[0], city_coords[1]
    )
    
    return distance


def process_file(input_file: str, output_file: str, start_row: int = 0, batch_size: int = 100):
    """
    Обрабатывает файл и добавляет колонку с расстояниями
    Обрабатывает только строки без значения в dist_to_city_center
    
    Args:
        input_file: путь к входному файлу
        output_file: путь к выходному файлу
        start_row: строка, с которой начать обработку (для возобновления)
        batch_size: размер батча для сохранения промежуточных результатов
    """
    import os
    
    logger.info(f"Чтение файла {input_file}...")
    
    # Проверяем, есть ли уже выходной файл с частичной обработкой
    if os.path.exists(output_file) and start_row == 0:
        logger.info(f"Найден существующий выходной файл {output_file}, продолжаем обработку...")
        if output_file.endswith('.csv'):
            df = pd.read_csv(output_file, encoding='utf-8')
        elif output_file.endswith('.xlsx'):
            df = pd.read_excel(output_file)
        else:
            raise ValueError("Поддерживаются только файлы .csv и .xlsx")
    else:
        # Читаем входной файл
        if input_file.endswith('.csv'):
            df = pd.read_csv(input_file, encoding='utf-8')
        elif input_file.endswith('.xlsx'):
            df = pd.read_excel(input_file)
        else:
            raise ValueError("Поддерживаются только файлы .csv и .xlsx")
    
    logger.info(f"Загружено {len(df)} строк")
    
    # Создаем колонку, если её нет
    if 'dist_to_city_center' not in df.columns:
        df['dist_to_city_center'] = None
    
    # Находим строки без значения в dist_to_city_center
    unprocessed_mask = df['dist_to_city_center'].isna()
    unprocessed_indices = df[unprocessed_mask].index.tolist()
    
    total = len(df)
    unprocessed_count = len(unprocessed_indices)
    already_processed = total - unprocessed_count
    
    logger.info(f"Уже обработано: {already_processed}/{total} строк ({already_processed/total*100:.1f}%)")
    logger.info(f"Осталось обработать: {unprocessed_count} строк ({unprocessed_count/total*100:.1f}%)")
    
    if unprocessed_count == 0:
        logger.info("Все строки уже обработаны!")
        return
    
    # Обрабатываем только необработанные строки
    processed_in_session = 0
    for idx in unprocessed_indices:
        if idx < start_row:
            continue
            
        processed_in_session += 1
        
        if processed_in_session % 10 == 0 or processed_in_session == 1:
            progress = already_processed + processed_in_session
            logger.info(f"Обработка строки {idx} ({processed_in_session}/{unprocessed_count} новых, всего {progress}/{total} = {progress/total*100:.1f}%)")
        
        try:
            distance = calculate_distance_to_center(df.iloc[idx])
            df.at[idx, 'dist_to_city_center'] = distance
            
            if distance is not None:
                logger.info(f"  → Строка {idx}: {distance:.2f} км")
            else:
                logger.warning(f"  → Строка {idx}: не удалось вычислить расстояние")
                
        except Exception as e:
            logger.error(f"Ошибка при обработке строки {idx}: {e}")
            df.at[idx, 'dist_to_city_center'] = None
        
        # Периодическое сохранение
        if processed_in_session % batch_size == 0:
            logger.info(f"Сохранение промежуточных результатов...")
            if output_file.endswith('.csv'):
                df.to_csv(output_file, index=False, encoding='utf-8-sig')
            else:
                df.to_excel(output_file, index=False)
            
            current_processed = df['dist_to_city_center'].notna().sum()
            logger.info(f"✓ Промежуточные результаты сохранены. Обработано: {current_processed}/{total} ({current_processed/total*100:.1f}%)")
    
    # Финальное сохранение
    logger.info(f"Сохранение финальных результатов в {output_file}...")
    if output_file.endswith('.csv'):
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
    else:
        df.to_excel(output_file, index=False)
    
    logger.info("Обработка завершена!")
    
    # Статистика
    processed = df['dist_to_city_center'].notna().sum()
    not_processed = total - processed
    logger.info(f"\n{'='*60}")
    logger.info(f"ИТОГОВАЯ СТАТИСТИКА:")
    logger.info(f"{'='*60}")
    logger.info(f"Всего строк: {total}")
    logger.info(f"Обработано: {processed} ({processed/total*100:.1f}%)")
    logger.info(f"Не обработано: {not_processed} ({not_processed/total*100:.1f}%)")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    # Импорт конфигурации
    try:
        from config import INPUT_FILE, OUTPUT_FILE, START_ROW, BATCH_SIZE
    except ImportError:
        # Параметры по умолчанию
        INPUT_FILE = "Парсинг - Sheet1.csv"
        OUTPUT_FILE = "Парсинг_с_расстояниями.csv"
        START_ROW = 0
        BATCH_SIZE = 100
    
    # Запуск обработки
    try:
        process_file(INPUT_FILE, OUTPUT_FILE, START_ROW, BATCH_SIZE)
    except KeyboardInterrupt:
        logger.info("Обработка прервана пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)

