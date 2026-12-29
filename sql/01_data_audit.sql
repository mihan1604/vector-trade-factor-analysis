SELECT 
    MIN(Дата) AS min_date,
    MAX(Дата) AS max_date,
    COUNT(*) AS total_rows,
    SUM(CASE WHEN учет = 'нет' THEN 1 ELSE 0 END) AS unaccounted_rows,
    SUM(CASE WHEN Возврат = 'да' THEN 1 ELSE 0 END) AS return_rows,
    SUM(CASE WHEN "Есть в матрице" = 'ЛОЖЬ' THEN 1 ELSE 0 END) AS off_matrix_rows
FROM stg_sales_fact;
-- 2. Дубли клиентов из-за пробелов и регистра
SELECT 
    COUNT(DISTINCT Клиент) AS raw_clients_cnt,
    COUNT(DISTINCT LOWER(TRIM(Клиент))) AS clean_clients_cnt
FROM stg_sales_fact;
-- 3. Пропуски (NULL) в справочных полях
SELECT 
    SUM(CASE WHEN Бренд IS NULL THEN 1 ELSE 0 END) AS null_brand_rows,
    SUM(CASE WHEN "1 иерархия" IS NULL THEN 1 ELSE 0 END) AS null_hierarchy_rows,
    SUM(CASE WHEN Клиент IS NULL THEN 1 ELSE 0 END) AS null_client_rows
FROM stg_sales_fact;
-- 4. Поиск аномальных выбросов цен (ошибки ввода x10)
SELECT 
    ID,
    SKU,
    ROUND(AVG("Цена Скидочная"), 2) AS avg_price,
    MAX("Цена Скидочная") AS max_price,
    ROUND(MAX("Цена Скидочная") / AVG("Цена Скидочная"), 1) AS max_to_avg_ratio
FROM stg_sales_fact
WHERE учет = 'да'
GROUP BY ID, SKU
HAVING MAX("Цена Скидочная") > AVG("Цена Скидочная") * 3
ORDER BY max_to_avg_ratio DESC;