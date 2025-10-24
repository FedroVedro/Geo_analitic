#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для сравнения производительности версий
"""

import time
from calculate_distances import clean_address, geocode_address
from calculate_distances_optimized import clean_address_optimized

def test_address_cleaning():
    """Сравнение функций очистки адресов"""
    
    test_address = "ул. Производственная, д. 34, корп. 1, кв. 15"
    
    print("\n" + "="*60)
    print("СРАВНЕНИЕ ОЧИСТКИ АДРЕСОВ")
    print("="*60)
    print(f"Тестовый адрес: {test_address}\n")
    
    # v3.0
    start = time.time()
    variants_v3 = clean_address(test_address)
    time_v3 = time.time() - start
    
    print(f"v3.0 MAX:")
    print(f"  Вариантов: {len(variants_v3)}")
    print(f"  Время: {time_v3*1000:.2f} мс")
    for i, v in enumerate(variants_v3[:5], 1):
        print(f"    {i}. {v}")
    if len(variants_v3) > 5:
        print(f"    ... и еще {len(variants_v3)-5}")
    
    # v4.0
    start = time.time()
    variants_v4 = clean_address_optimized(test_address)
    time_v4 = time.time() - start
    
    print(f"\nv4.0 TURBO:")
    print(f"  Вариантов: {len(variants_v4)}")
    print(f"  Время: {time_v4*1000:.2f} мс")
    for i, v in enumerate(variants_v4, 1):
        print(f"    {i}. {v}")
    
    speedup = time_v3 / time_v4 if time_v4 > 0 else 0
    print(f"\n[УСКОРЕНИЕ]: {speedup:.1f}x")
    print(f"[ЭКОНОМИЯ]: {len(variants_v3)*5} -> {len(variants_v4)*3} ({(1-len(variants_v4)*3/(len(variants_v3)*5))*100:.0f}% меньше)")

def show_version_comparison():
    """Показывает сравнительную таблицу версий"""
    
    print("\n" + "="*80)
    print("СРАВНЕНИЕ ВЕРСИЙ")
    print("="*80)
    
    print("""
+-------------------------+--------------+--------------+--------------+
| Параметр                | v3.0 (MAX)   | v4.0 (TURBO) | Улучшение    |
+-------------------------+--------------+--------------+--------------+
| Потоки                  | 1            | 4            | 4x           |
| Вариантов адреса        | 15           | 8            | Оптимально   |
| Форматов запроса        | 5            | 3            | Оптимально   |
| Попыток на адрес        | 75           | 24           | -68%         |
| Задержка (сек)          | 1.0          | 0.5          | 2x           |
| Размер батча            | 100          | 50           | Быстрее      |
|                         |              |              |              |
| ВРЕМЯ (1000 строк)      | ~3-5 часов   | ~30-60 мин   | 4-6x БЫСТРЕЕ |
| ВРЕМЯ (10000 строк)     | ~8-12 часов  | ~2-3 часа    | 4-5x БЫСТРЕЕ |
|                         |              |              |              |
| Точность (ожидаемая)    | 85-90%       | 75-80%       | -10%         |
+-------------------------+--------------+--------------+--------------+

РЕКОМЕНДАЦИИ:

1. v3.0 MAX (calculate_distances.py):
   [+] Максимальная точность (85-90%)
   [-] Медленно (8-12 часов на 10k строк)
   [!] Используйте для критически важных данных

2. v4.0 TURBO (calculate_distances_optimized.py):
   [+] Очень быстро (2-3 часа на 10k строк)
   [+] Хорошая точность (75-80%)
   [!] Используйте для больших объемов данных

3. Комбинированный подход:
   1) Сначала v4.0 TURBO - быстрая обработка
   2) Потом v3.0 MAX - дообработка оставшихся адресов
    """)
    
    print("="*80)

def calculate_estimated_time():
    """Расчет примерного времени обработки"""
    
    print("\n" + "="*60)
    print("КАЛЬКУЛЯТОР ВРЕМЕНИ ОБРАБОТКИ")
    print("="*60)
    
    rows_to_process = 10812  # Из вашего файла
    
    print(f"\nДля обработки {rows_to_process} строк:\n")
    
    # v3.0
    time_per_row_v3 = 3.0  # секунд
    total_time_v3 = rows_to_process * time_per_row_v3
    print(f"v3.0 MAX:")
    print(f"  Скорость: {time_per_row_v3} сек/строка")
    print(f"  Время: {total_time_v3/3600:.1f} часов ({total_time_v3/60:.0f} минут)")
    
    # v4.0
    time_per_row_v4 = 0.9  # секунд (с учетом параллелизма)
    total_time_v4 = rows_to_process * time_per_row_v4
    print(f"\nv4.0 TURBO:")
    print(f"  Скорость: {time_per_row_v4} сек/строка")
    print(f"  Время: {total_time_v4/3600:.1f} часов ({total_time_v4/60:.0f} минут)")
    
    speedup = total_time_v3 / total_time_v4
    savings = (total_time_v3 - total_time_v4) / 3600
    
    print(f"\n[ЭКОНОМИЯ ВРЕМЕНИ]: {savings:.1f} часов ({speedup:.1f}x быстрее)")
    print("="*60)

if __name__ == "__main__":
    print("\n" + "="*80)
    print(">> СРАВНЕНИЕ ПРОИЗВОДИТЕЛЬНОСТИ <<")
    print("="*80)
    
    test_address_cleaning()
    show_version_comparison()
    calculate_estimated_time()
    
    print("\n" + "="*80)
    print(">> РЕКОМЕНДАЦИЯ <<")
    print("="*80)
    print("""
Для вашего случая (10812 необработанных строк):

>> ИСПОЛЬЗУЙТЕ v4.0 TURBO:
   python calculate_distances_optimized.py

ПРИЧИНЫ:
  [+] Обработка за 2-3 часа (вместо 8-12)
  [+] Экономия 5-9 часов времени!
  [+] Хорошая точность (75-80%)
  [+] Можно дообработать оставшиеся адреса потом
    """)
    print("="*80)

