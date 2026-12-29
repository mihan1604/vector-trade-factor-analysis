import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

# 1. ПОДКЛЮЧЕНИЕ К БАЗЕ И ВЫГРУЗКА ГОТОВОЙ ВИТРИНЫ
conn = sqlite3.connect("vector_trade_5y.db")

query_2026 = """
SELECT 
    federal_district AS "Федеральный округ",
    region_name AS "Регион",
    sales_channel AS "Канал сбыта",
    product_type AS "Тип продукции",
    sku_name AS "SKU",
    is_core_assortment AS "В матрице",
    ROUND(SUM(plan_vol) / 1000, 2) AS "План, т",
    ROUND(SUM(fact_vol) / 1000, 2) AS "Факт, т",
    ROUND(SUM(plan_net_rev) / 1e6, 2) AS "План выручка, млн",
    ROUND(SUM(fact_net_rev) / 1e6, 2) AS "Факт выручка, млн",
    ROUND(SUM(total_rev_diff) / 1e6, 2) AS "Отклонение всего, млн",
    ROUND(SUM(volume_impact) / 1e6, 2) AS "Фактор объема, млн",
    ROUND(SUM(base_price_impact) / 1e6, 2) AS "Фактор цены, млн",
    ROUND(SUM(discount_impact) / 1e6, 2) AS "Фактор скидок, млн"
FROM mart_factor_analysis
WHERE year_num = '2026'
GROUP BY federal_district, region_name, sales_channel, product_type, sku_name, is_core_assortment;
"""
df_2026 = pd.read_sql(query_2026, conn)

# Выгрузка 25 найденных аномалий цен (ошибка ввода x10) для отдельного листа в Excel
query_anomalies = """
WITH sku_avg AS (
    SELECT ID, AVG("Цена Скидочная") AS avg_p
    FROM stg_sales_fact WHERE учет = 'да' GROUP BY ID
)
SELECT 
    f.Дата, f.Регион, f.Канал, f.Клиент, f.ID, f.SKU,
    f."Объем, кг", f."Цена Скидочная" AS "Ошибочная цена",
    ROUND(a.avg_p, 2) AS "Средняя цена по SKU",
    f."Выручка с уч. всех скидок" AS "Искаженная выручка"
FROM stg_sales_fact f
JOIN sku_avg a ON f.ID = a.ID
WHERE f.учет = 'да' AND f."Цена Скидочная" > a.avg_p * 3
ORDER BY f.Дата DESC;
"""
df_anomalies = pd.read_sql(query_anomalies, conn)
conn.close()

# 2. ПОСТРОЕНИЕ WATERFALL-ГРАФИКА («ВОДОПАД») ПО ХОЛДИНГУ ЗА 2026 ГОД
plan_rev = df_2026["План выручка, млн"].sum()
vol_imp = df_2026["Фактор объема, млн"].sum()
price_imp = df_2026["Фактор цены, млн"].sum()
disc_imp = df_2026["Фактор скидок, млн"].sum()
fact_rev = df_2026["Факт выручка, млн"].sum()

labels = ["План\nвыручки", "Фактор\nобъема", "Фактор\nбаз. цены", "Фактор\nскидок", "Факт\nвыручки"]
values = [plan_rev, vol_imp, price_imp, disc_imp, fact_rev]
bottoms = [0, plan_rev + min(0, vol_imp), plan_rev + vol_imp + min(0, price_imp), plan_rev + vol_imp + price_imp + min(0, disc_imp), 0]
heights = [plan_rev, abs(vol_imp), abs(price_imp), abs(disc_imp), fact_rev]
colors = ["#2b5c8f", "#d9534f" if vol_imp < 0 else "#5cb85c", "#5cb85c" if price_imp >= 0 else "#d9534f", "#d9534f" if disc_imp < 0 else "#5cb85c", "#1f4e78"]

plt.figure(figsize=(10, 6), dpi=150)
bars = plt.bar(labels, heights, bottom=bottoms, color=colors, width=0.55, edgecolor="black", linewidth=0.7)

# Подписи значений на столбцах
y_positions = [plan_rev / 2, bottoms[1] + heights[1] / 2, bottoms[2] + heights[2] / 2, bottoms[3] + heights[3] / 2, fact_rev / 2]
for i, (val, y_pos) in enumerate(zip(values, y_positions)):
    prefix = "+" if (i in [1, 2, 3] and val > 0) else ""
    text_color = "white" if i in [0, 4] or heights[i] > 1500 else "black"
    offset = 0 if text_color == "white" else heights[i] / 2 + 750
    plt.text(i, y_pos + offset, f"{prefix}{val:,.0f}\nмлн ₽", ha="center", va="center", fontweight="bold", fontsize=10, color=text_color)

plt.title("Факторный анализ чистой выручки «Вектор-Трейд» за 2026 год (млн руб.)", fontsize=13, fontweight="bold", pad=15)
plt.ylabel("Чистая выручка, млн руб.", fontsize=11)
plt.ylim(0, max(plan_rev, fact_rev) * 1.25)
plt.grid(axis="y", linestyle="--", alpha=0.5)
plt.tight_layout()
plt.savefig("waterfall_chart.png")
print("График waterfall_chart.png сохранен!")

# 3. ГЕНЕРАЦИЯ КОМПАКТНОГО EXCEL-ОТЧЕТА ДЛЯ РУКОВОДСТВА
summary_fo = df_2026.groupby("Федеральный округ", as_index=False)[
    ["План, т", "Факт, т", "План выручка, млн", "Факт выручка, млн", "Отклонение всего, млн", "Фактор объема, млн", "Фактор цены, млн", "Фактор скидок, млн"]
].sum()

with pd.ExcelWriter("executive_report_2026.xlsx", engine="openpyxl") as writer:
    summary_fo.to_excel(writer, sheet_name="1_Сводка_по_ФО", index=False)
    df_2026.to_excel(writer, sheet_name="2_Детализация_SKU", index=False)
    df_anomalies.to_excel(writer, sheet_name="3_Ошибки_ввода_цен", index=False)

print("Готово! Сформирован компактный отчет executive_report_2026.xlsx")
