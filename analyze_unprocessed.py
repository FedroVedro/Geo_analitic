#!/usr/bin/env python
# -*- coding: utf-8 -*-
import pandas as pd

df = pd.read_excel('Парсинг_с_расстояниями.xlsx')
unprocessed = df[df['dist_to_city_center'].isna()].head(30)

print('Примеры необработанных адресов:')
print('='*80)
for idx, row in unprocessed.iterrows():
    print(f'{idx}. Город: {row["Город"]}')
    print(f'   Адрес: {row["Адрес"]}')
    print()

