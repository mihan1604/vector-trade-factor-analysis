DROP TABLE IF EXISTS mart_factor_analysis;

CREATE TABLE mart_factor_analysis AS
WITH monthly_fact AS (
    SELECT 
        f.sale_month AS month_date,
        f.region_id,
        c.sales_channel,
        f.sku_id,
        ROUND(SUM(f.volume_kg), 2) AS fact_vol,
        ROUND(SUM(f.gross_revenue), 2) AS fact_gross_rev,
        ROUND(SUM(f.net_revenue), 2) AS fact_net_rev,
        ROUND(SUM(f.gross_revenue) / NULLIF(SUM(f.volume_kg), 0), 2) AS fact_base_price,
        ROUND(SUM(f.net_revenue) / NULLIF(SUM(f.volume_kg), 0), 2) AS fact_net_price
    FROM fact_sales f
    JOIN dim_clients c ON f.client_id = c.client_id
    GROUP BY f.sale_month, f.region_id, c.sales_channel, f.sku_id
),
all_keys AS (
    SELECT plan_month AS month_date, region_id, sales_channel, sku_id FROM fact_plan
    UNION
    SELECT month_date, region_id, sales_channel, sku_id FROM monthly_fact
),
plan_fact_joined AS (
    SELECT 
        k.month_date,
        SUBSTR(k.month_date, 1, 4) AS year_num,
        k.region_id,
        k.sales_channel,
        k.sku_id,
        COALESCE(p.plan_volume_kg, 0) AS plan_vol,
        COALESCE(p.plan_base_price, 0) AS plan_base_price,
        COALESCE(p.plan_net_price, 0) AS plan_net_price,
        COALESCE(p.plan_net_revenue, 0) AS plan_net_rev,
        COALESCE(f.fact_vol, 0) AS fact_vol,
        COALESCE(f.fact_base_price, p.plan_base_price, 0) AS fact_base_price,
        COALESCE(f.fact_net_price, p.plan_net_price, 0) AS fact_net_price,
        COALESCE(f.fact_net_rev, 0) AS fact_net_rev
    FROM all_keys k
    LEFT JOIN fact_plan p 
        ON k.month_date = p.plan_month 
        AND k.region_id = p.region_id 
        AND k.sales_channel = p.sales_channel 
        AND k.sku_id = p.sku_id
    LEFT JOIN monthly_fact f 
        ON k.month_date = f.month_date 
        AND k.region_id = f.region_id 
        AND k.sales_channel = f.sales_channel 
        AND k.sku_id = f.sku_id
),
factors_calc AS (
    SELECT 
        pf.*,
        r.federal_district,
        r.region_name,
        pr.sku_name,
        pr.hierarchy_1,
        pr.product_type,
        pr.brand,
        pr.is_core_assortment,
        -- Общее отклонение чистой выручки (Факт - План)
        ROUND(pf.fact_net_rev - pf.plan_net_rev, 2) AS total_rev_diff,
        -- 1. Фактор объема: (Q_факт - Q_план) * P_план_нетто
        ROUND((pf.fact_vol - pf.plan_vol) * pf.plan_net_price, 2) AS volume_impact,
        -- 2. Фактор базовой цены: (P_факт_база - P_план_база) * Q_факт
        ROUND((pf.fact_base_price - pf.plan_base_price) * pf.fact_vol, 2) AS base_price_impact,
        -- 3. Фактор изменения скидки/бонусов: ((P_факт_нетто - P_факт_база) - (P_план_нетто - P_план_база)) * Q_факт
        ROUND(((pf.fact_net_price - pf.fact_base_price) - (pf.plan_net_price - pf.plan_base_price)) * pf.fact_vol, 2) AS discount_impact
    FROM plan_fact_joined pf
    LEFT JOIN dim_regions r ON pf.region_id = r.region_id
    LEFT JOIN dim_products pr ON pf.sku_id = pr.sku_id
)
SELECT 
    *,
    -- Оконная функция: сравнение объема и выручки с тем же месяцем прошлого года (YoY)
    LAG(fact_vol, 12) OVER (PARTITION BY region_id, sales_channel, sku_id ORDER BY month_date) AS prev_year_vol,
    LAG(fact_net_rev, 12) OVER (PARTITION BY region_id, sales_channel, sku_id ORDER BY month_date) AS prev_year_net_rev
FROM factors_calc;

-- Контрольная проверка нашей главной детективной гипотезы по 2026 году в разрезе ФО:
SELECT 
    federal_district,
    ROUND(SUM(plan_vol) / 1000, 1) AS plan_tons,
    ROUND(SUM(fact_vol) / 1000, 1) AS fact_tons,
    ROUND((SUM(fact_vol) - SUM(plan_vol)) / SUM(plan_vol) * 100, 1) AS vol_diff_pct,
    ROUND(SUM(plan_net_rev) / 1e6, 2) AS plan_mln_rub,
    ROUND(SUM(fact_net_rev) / 1e6, 2) AS fact_mln_rub,
    ROUND(SUM(volume_impact) / 1e6, 2) AS vol_impact_mln,
    ROUND(SUM(base_price_impact) / 1e6, 2) AS price_impact_mln,
    ROUND(SUM(discount_impact) / 1e6, 2) AS discount_impact_mln
FROM mart_factor_analysis
WHERE year_num = '2026'
GROUP BY federal_district;