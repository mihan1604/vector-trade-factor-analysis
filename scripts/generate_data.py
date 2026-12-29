import pandas as pd
import numpy as np
import sqlite3

np.random.seed(42)

# 1. СПРАВОЧНИКИ (универсальный FMCG-дистрибьютор «Вектор-Трейд»)
regions = [
    ("Сибирский Федеральный Округ", "Томская область", 1.2),
    ("Сибирский Федеральный Округ", "Новосибирская область", 1.5),
    ("Сибирский Федеральный Округ", "Алтайский край", 1.1),
    ("Сибирский Федеральный Округ", "Кемеровская область", 1.3),
    ("Уральский Федеральный Округ", "Свердловская область", 1.4),
    ("Уральский Федеральный Округ", "Тюменская область", 1.0),
    ("Центральный Федеральный Округ", "Московская область", 1.8),
]

channels = [
    ("Федеральные сети", 2.2, 0.96, 0.14),
    ("Дистрибьюторы", 1.6, 0.94, 0.08),
    ("HoReCa", 0.7, 1.12, 0.03),
    ("Фирменная розница", 0.9, 1.08, 0.02),
]

clients_pool = {
    "Федеральные сети": ["Сеть Альфа-Маркет", "ООО Продукт-Сити", "ТД Ритейл-Плюс", "ООО Гранд-Маркет"],
    "Дистрибьюторы": ["ООО Опт-Логистик", "ТК Бакалея-Трейд", "ООО Альянс-Снаб", "ИП Соколов А.В."],
    "HoReCa": ["Ресторан Горизонт", "ООО Кофе-Хаус", "Кейтеринг Экспресс", "ООО Парк-Отель"],
    "Фирменная розница": ["Магазин у дома №1", "Магазин у дома №2", "Павильон Центральный"],
}

skus = [
    ("Prd_101_001_Bak", "Масло подсолнечное раф. 1л", "Масла и жиры", "Бакалея", None, 115.0, "ИСТИНА"),
    ("Prd_101_002_Bak", "Крупа гречневая ядрица 900г", "Крупы и злаки", "Бакалея", None, 85.0, "ИСТИНА"),
    ("Prd_102_001_Nap", "Сок яблочный осветленный 1л", "Соки и нектары", "Напитки", "FreshLine", 110.0, "ИСТИНА"),
    ("Prd_102_002_Nap", "Вода минеральная газ. 1.5л", "Вода питьевая", "Напитки", "AquaPure", 45.0, "ИСТИНА"),
    ("Prd_102_003_Nap", "Лимонад Классический 0.5л стекло", "Газированные напитки", "Напитки", "FreshLine", 75.0, "ИСТИНА"),
    ("Prd_103_001_Kon", "Кофе зерновой Арабика 1кг", "Кофе и какао", "Чай и кофе", "AromaRoast", 1150.0, "ИСТИНА"),
    ("Prd_103_002_Kon", "Чай черный листовой 200г", "Чай весовой", "Чай и кофе", "AromaRoast", 240.0, "ИСТИНА"),
    ("Prd_103_003_Kon", "Печенье овсяное с изюмом 400г", "Мучные изделия", "Кондитерские изделия", "SweetBox", 130.0, "ИСТИНА"),
    ("Prd_104_001_Cons", "Горошек зеленый консерв. 400г", "Овощная консервация", "Консервация", "EcoHarvest", 95.0, "ИСТИНА"),
    ("Prd_104_002_Cons", "Томаты в собственном соку 680г", "Овощная консервация", "Консервация", "EcoHarvest", 165.0, "ИСТИНА"),
    ("Prd_105_001_Horeca", "Соус томатный базовый ведро 5кг", "Соусы HoReCa", "Бакалея", None, 480.0, "ИСТИНА"),
    ("Prd_105_002_Horeca", "Сироп Карамель для кофе 1л", "Топпинги и сиропы", "Напитки", "AromaRoast", 390.0, "ИСТИНА"),
    # Позиции вне матрицы и новинка 2026 года
    ("Prd_999_001_Spec", "Сахар-песок фасовка 50кг (некондиция)", "Сырье весовое", "Бакалея", None, 2600.0, "ЛОЖЬ"),
    ("Prd_999_002_Spec", "Набор подарочный Чай+Печенье акция", "Промо-наборы", "Кондитерские изделия", "SweetBox", 310.0, "ЛОЖЬ"),
    ("Prd_999_003_New", "Напиток энергетический Zero 0.45л", "Функциональные напитки", "Напитки", "FreshLine", 125.0, "ИСТИНА"),
]

seasonality = {
    1: 0.78, 2: 0.85, 3: 0.92, 4: 1.02, 5: 1.22, 6: 1.28,
    7: 1.25, 8: 1.18, 9: 0.98, 10: 0.95, 11: 1.00, 12: 1.32
}

year_macro = {
    2022: (1.00, 1.00),
    2023: (1.07, 1.05),
    2024: (1.16, 1.11),
    2025: (1.25, 1.16),
    2026: (1.35, 1.22),
}

# 2. ГЕНЕРАЦИЯ ПЛАНА ЗА 5 ЛЕТ (2022–2026)
print("Генерируем план продаж «Вектор-Трейд»...")
plan_rows = []
months = pd.date_range("2022-01-01", "2026-12-01", freq="MS")

for dt in months:
    y, m = dt.year, dt.month
    seas = seasonality[m]
    p_mult, v_mult = year_macro[y]

    for fo, reg, reg_mult in regions:
        for ch_name, ch_vol, ch_price, ch_bonus in channels:
            ch_trend = 1.12 if (ch_name == "Федеральные сети" and y >= 2025) else (0.90 if (ch_name == "Дистрибьюторы" and y >= 2025) else 1.0)
            for sku_id, sku_name, h1, p_type, brand, base_p, in_matrix in skus:
                if in_matrix == "ЛОЖЬ":
                    continue
                if sku_id == "Prd_999_003_New" and (y < 2026 or m < 7):
                    continue

                # Напитки и вода имеют усиленный летний пик
                sku_seas = seas * 1.35 if p_type == "Напитки" and m in [5, 6, 7, 8] else seas
                plan_vol = round(5500 * reg_mult * ch_vol * ch_trend * sku_seas * v_mult * np.random.uniform(0.93, 1.07), 1)
                plan_price = round(base_p * ch_price * (1.0 if sku_id == "Prd_999_003_New" else p_mult), 2)
                plan_net_price = round(plan_price * (1 - ch_bonus), 2)

                plan_rows.append({
                    "Месяц": dt.strftime("%Y-%m-01"),
                    "Регион": reg,
                    "ФО": fo,
                    "Канал": ch_name,
                    "ID": sku_id,
                    "SKU": sku_name,
                    "1 иерархия": h1,
                    "Тип продукции": p_type,
                    "Бренд": brand,
                    "План объем, кг": plan_vol,
                    "План цена базовая": plan_price,
                    "План цена с учетом скидок": plan_net_price,
                    "План выручка с уч. скидок": round(plan_vol * plan_net_price, 2)
                })

df_plan = pd.DataFrame(plan_rows)

# 3. БЫСТРАЯ ГЕНЕРАЦИЯ ФАКТА (500 000 СТРОК ЗА 5 ЛЕТ)
print("Генерируем 500 000 строк факта...")
N = 500000
all_dates = pd.date_range("2022-01-01", "2026-12-31", freq="D")
dates_idx = np.random.randint(0, len(all_dates), size=N)
sale_dates = all_dates[dates_idx]

reg_idx = np.random.randint(0, len(regions), size=N)
ch_idx = np.random.randint(0, len(channels), size=N)
sku_idx = np.random.randint(0, len(skus), size=N)

df_fact = pd.DataFrame({
    "Дата": sale_dates.strftime("%Y-%m-%d"),
    "_year": sale_dates.year,
    "_month": sale_dates.month,
    "Регион": [regions[i][1] for i in reg_idx],
    "ФО": [regions[i][0] for i in reg_idx],
    "_reg_mult": [regions[i][2] for i in reg_idx],
    "Канал": [channels[i][0] for i in ch_idx],
    "_ch_vol": [channels[i][1] for i in ch_idx],
    "_ch_price": [channels[i][2] for i in ch_idx],
    "_ch_bonus": [channels[i][3] for i in ch_idx],
    "ID": [skus[i][0] for i in sku_idx],
    "SKU": [skus[i][1] for i in sku_idx],
    "1 иерархия": [skus[i][2] for i in sku_idx],
    "Тип продукции": [skus[i][3] for i in sku_idx],
    "Бренд": [skus[i][4] for i in sku_idx],
    "_base_p": [skus[i][5] for i in sku_idx],
    "Есть в матрице": [skus[i][6] for i in sku_idx],
})

mask_drop_new = (df_fact["ID"] == "Prd_999_003_New") & ((df_fact["_year"] < 2026) | (np.random.rand(N) > 0.05))
df_fact = df_fact[~mask_drop_new].reset_index(drop=True)
M = len(df_fact)

clients = [np.random.choice(clients_pool[ch]) for ch in df_fact["Канал"]]
dirty_r = np.random.rand(M)
clients = [
    ("  " + c.lower() + " ") if r < 0.05 else (c.upper() if r < 0.10 else c)
    for c, r in zip(clients, dirty_r)
]
df_fact["Клиент"] = clients

seas_arr = df_fact["_month"].map(seasonality).values
p_macro = df_fact["_year"].map(lambda y: year_macro[y][0]).values
v_macro = df_fact["_year"].map(lambda y: year_macro[y][1]).values

# Сюжет 2026 года в СФО: перегрев цен и падение физического объема
sfo_2026 = (df_fact["_year"] == 2026) & (df_fact["ФО"] == "Сибирский Федеральный Округ")
price_shock = np.where(sfo_2026, 1.10, 1.0)
vol_shock = np.where(sfo_2026, 0.82, 1.0)
off_matrix_disc = np.where(df_fact["Есть в матрице"] == "ЛОЖЬ", 0.65, 1.0)

vol = np.round(
    np.random.uniform(75, 380, size=M) * df_fact["_reg_mult"].values * df_fact["_ch_vol"].values * seas_arr * v_macro * vol_shock,
    3
)
price_disc = np.round(
    df_fact["_base_p"].values * df_fact["_ch_price"].values * p_macro * price_shock * off_matrix_disc * np.random.uniform(0.97, 1.03, size=M),
    2
)
actual_bonus = np.clip(df_fact["_ch_bonus"].values + np.random.uniform(-0.02, 0.04, size=M), 0, 0.45)
price_net = np.round(price_disc * (1 - actual_bonus), 2)

is_return_flag = np.random.rand(M) < 0.035
vol = np.where(is_return_flag, -np.abs(vol), vol)
df_fact["Возврат"] = np.where(is_return_flag, "да", "нет")
df_fact["учет"] = np.where(np.random.rand(M) < 0.05, "нет", "да")

df_fact["Объем, кг"] = vol
df_fact["Цена Скидочная"] = price_disc
df_fact["Выручка, руб."] = np.round(vol * price_disc, 2)
df_fact["Цена с учетом всех скидок"] = price_net
df_fact["Выручка с уч. всех скидок"] = np.round(vol * price_net, 2)

# 25 явных аномалий (ошибка ввода цены x10)
anom_idx = np.random.choice(df_fact.index, size=25, replace=False)
for col in ["Цена Скидочная", "Цена с учетом всех скидок", "Выручка, руб.", "Выручка с уч. всех скидок"]:
    df_fact.loc[anom_idx, col] *= 10

final_cols = [
    "Дата", "Регион", "ФО", "SKU", "1 иерархия", "ID", "Объем, кг",
    "Цена Скидочная", "Выручка, руб.", "Возврат", "Канал", "Клиент",
    "Цена с учетом всех скидок", "Выручка с уч. всех скидок", "Бренд",
    "Тип продукции", "учет", "Есть в матрице"
]
df_fact = df_fact[final_cols]

# 4. ЗАПИСЬ В БАЗУ SQLITE
print("Записываем таблицы в базу данных vector_trade_5y.db...")
with sqlite3.connect("vector_trade_5y.db") as conn:
    df_plan.to_sql("stg_sales_plan", conn, if_exists="replace", index=False)
    df_fact.to_sql("stg_sales_fact", conn, if_exists="replace", index=False)

print(f"Готово! База vector_trade_5y.db создана. Факт: {len(df_fact)} строк, План: {len(df_plan)} строк.")
