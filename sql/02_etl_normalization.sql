-- 1. СПРАВОЧНИК ТОВАРОВ (dim_products)
DROP TABLE IF EXISTS dim_products;
CREATE TABLE dim_products AS
SELECT DISTINCT
    ID AS sku_id,
    TRIM(SKU) AS sku_name,
    TRIM("1 иерархия") AS hierarchy_1,
    TRIM("Тип продукции") AS product_type,
    COALESCE(TRIM(Бренд), 'Без бренда (весовой)') AS brand,
    CASE WHEN "Есть в матрице" = 'ИСТИНА' THEN 1 ELSE 0 END AS is_core_assortment
FROM stg_sales_fact
WHERE ID IS NOT NULL;

-- 2. СПРАВОЧНИК РЕГИОНОВ (dim_regions)
DROP TABLE IF EXISTS dim_regions;
CREATE TABLE dim_regions AS
SELECT 
    ROW_NUMBER() OVER (ORDER BY ФО, Регион) AS region_id,
    TRIM(ФО) AS federal_district,
    TRIM(Регион) AS region_name
FROM (
    SELECT DISTINCT ФО, Регион 
    FROM stg_sales_fact 
    WHERE Регион IS NOT NULL
);

-- 3. СПРАВОЧНИК КЛИЕНТОВ И КАНАЛОВ (dim_clients)
DROP TABLE IF EXISTS dim_clients;
CREATE TABLE dim_clients AS
SELECT 
    ROW_NUMBER() OVER (ORDER BY Канал, MIN(TRIM(Клиент))) AS client_id,
    MIN(TRIM(Клиент)) AS client_name,
    LOWER(TRIM(Клиент)) AS client_key,
    TRIM(Канал) AS sales_channel
FROM stg_sales_fact
WHERE Клиент IS NOT NULL
GROUP BY LOWER(TRIM(Клиент)), TRIM(Канал);

-- 4. ЧИСТАЯ ТАБЛИЦА ФАКТОВ (fact_sales)
DROP TABLE IF EXISTS fact_sales;
CREATE TABLE fact_sales AS
WITH sku_avg_price AS (
    SELECT ID, AVG("Цена Скидочная") AS avg_p
    FROM stg_sales_fact
    WHERE учет = 'да'
    GROUP BY ID
)
SELECT 
    f.Дата AS sale_date,
    SUBSTR(f.Дата, 1, 7) || '-01' AS sale_month,
    r.region_id,
    c.client_id,
    f.ID AS sku_id,
    f."Объем, кг" AS volume_kg,
    f."Цена Скидочная" AS base_price,
    f."Выручка, руб." AS gross_revenue,
    f."Цена с учетом всех скидок" AS net_price,
    f."Выручка с уч. всех скидок" AS net_revenue,
    CASE WHEN f.Возврат = 'да' THEN 1 ELSE 0 END AS is_return
FROM stg_sales_fact f
JOIN sku_avg_price a ON f.ID = a.ID
LEFT JOIN dim_regions r ON TRIM(f.Регион) = r.region_name AND TRIM(f.ФО) = r.federal_district
LEFT JOIN dim_clients c ON LOWER(TRIM(f.Клиент)) = c.client_key AND TRIM(f.Канал) = c.sales_channel
WHERE f.учет = 'да'
  AND f."Цена Скидочная" <= a.avg_p * 3;

-- 5. ЧИСТАЯ ТАБЛИЦА ПЛАНА (fact_plan)
DROP TABLE IF EXISTS fact_plan;
CREATE TABLE fact_plan AS
SELECT 
    p.Месяц AS plan_month,
    r.region_id,
    TRIM(p.Канал) AS sales_channel,
    p.ID AS sku_id,
    p."План объем, кг" AS plan_volume_kg,
    p."План цена базовая" AS plan_base_price,
    p."План цена с учетом скидок" AS plan_net_price,
    p."План выручка с уч. скидок" AS plan_net_revenue
FROM stg_sales_plan p
LEFT JOIN dim_regions r ON TRIM(p.Регион) = r.region_name AND TRIM(p.ФО) = r.federal_district;

-- 6. ИНДЕКСЫ ДЛЯ БЫСТРЫХ JOIN
CREATE INDEX idx_fact_month_reg_sku ON fact_sales(sale_month, region_id, sku_id);
CREATE INDEX idx_fact_client ON fact_sales(client_id);
CREATE INDEX idx_plan_month_reg_sku ON fact_plan(plan_month, region_id, sku_id);

--Проверка по количеству строк
SELECT 'dim_products' AS tbl, COUNT(*) AS rows FROM dim_products
UNION ALL SELECT 'dim_regions', COUNT(*) FROM dim_regions
UNION ALL SELECT 'dim_clients', COUNT(*) FROM dim_clients
UNION ALL SELECT 'fact_sales', COUNT(*) FROM fact_sales
UNION ALL SELECT 'fact_plan', COUNT(*) FROM fact_plan;

WITH monthly_fact AS (
    SELECT 
        f.sale_month AS month_date,
        f.region_id,
        c.sales_channel,
        f.sku_id,
        ROUND(SUM(f.volume_kg), 2) AS fact_vol,
        ROUND(SUM(f.gross_revenue), 2) AS fact_gross_rev,
        ROUND(SUM(f.net_revenue), 2) AS fact_net_rev,
        -- Средневзвешенная цена = Выручка / Объём (NULLIF защищает от деления на 0, если возвраты перекрыли продажи)
        ROUND(SUM(f.gross_revenue) / NULLIF(SUM(f.volume_kg), 0), 2) AS fact_base_price,
        ROUND(SUM(f.net_revenue) / NULLIF(SUM(f.volume_kg), 0), 2) AS fact_net_price
    FROM fact_sales f
    JOIN dim_clients c ON f.client_id = c.client_id
    GROUP BY f.sale_month, f.region_id, c.sales_channel, f.sku_id
)
SELECT * 
FROM monthly_fact 
LIMIT 20;