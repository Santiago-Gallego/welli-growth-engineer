-- =====================================================================
-- icp.sql · Welli · Perfil del aliado ideal (ICP)
-- Dialecto: PostgreSQL (compatible con SQLite salvo el CTE final, ver nota)
--
-- Objetivo: identificar QUE SEGMENTOS de aliados, definidos solo con
-- atributos disponibles al momento del lead (especialidad, num_sedes,
-- ciudad), concentran mas originaciones sanas y menos mora. Estas mismas
-- columnas -especialidad, num_sedes, ciudad- son las que se usan para
-- puntuar a un lead nuevo en la API (api/main.py) -- una sola logica,
-- no dos criterios distintos para EDA y para scoring.
-- =====================================================================

-- 1) Metricas de desempeno por aliado (esto SI puede usar creditos,
--    porque aqui estamos describiendo aliados ya activos, no puntuando
--    un lead nuevo).
WITH metricas_aliado AS (
    SELECT
    a.id                                                                  AS aliado_id,
        a.especialidad,
        a.ciudad,
        a.num_sedes,
        COUNT(c.id)                                                       AS creditos_solicitados,
        SUM(CASE WHEN c.estado IN ('desembolsado','al_dia','en_mora')
                 THEN 1 ELSE 0 END)                                       AS creditos_desembolsados,
        SUM(CASE WHEN c.estado = 'en_mora' THEN 1 ELSE 0 END)             AS creditos_en_mora,
        SUM(CASE WHEN c.estado = 'al_dia'  THEN 1 ELSE 0 END)             AS creditos_al_dia,
        SUM(CASE WHEN c.estado IN ('desembolsado','al_dia')
                 THEN c.monto ELSE 0 END)                                 AS monto_sano
    FROM aliados_medicos a
    LEFT JOIN creditos c ON c.aliado_id = a.id
    GROUP BY a.id, a.especialidad, a.ciudad, a.num_sedes
),

-- 2) Enriquecemos con las mismas categorias que usa el score de la API:
--    tamano (num_sedes agrupado) y tier de ciudad. tasa_conversion usa
--    la formula exacta pedida en el enunciado.
aliados_segmentados AS (
    SELECT
        *,
        CASE
            WHEN num_sedes >= 5 THEN '5+ sedes'
            WHEN num_sedes >= 3 THEN '3-4 sedes'
            WHEN num_sedes = 2  THEN '2 sedes'
            ELSE '1 sede'
        END AS tamano,
        CASE
            WHEN ciudad IN ('Bogota','Medellin','Cali') THEN 'tier-1'
            ELSE 'tier-2'
        END AS ciudad_tier,
        CASE WHEN creditos_solicitados > 0
             THEN creditos_desembolsados * 1.0 / creditos_solicitados
             ELSE 0 END AS tasa_conversion,
        CASE WHEN (creditos_al_dia + creditos_en_mora) > 0
             THEN creditos_en_mora * 1.0 / (creditos_al_dia + creditos_en_mora)
             ELSE NULL END AS tasa_mora,
        -- proxy simple de "originacion sana": desembolsado y no en mora
        (creditos_desembolsados - creditos_en_mora) AS originaciones_sanas
    FROM metricas_aliado
)

-- 3) Ranking de segmentos (especialidad x tamano x ciudad_tier).
--    Filtramos segmentos con al menos 5 aliados para que el promedio
--    no lo mueva un solo caso.
--    Las columnas pct_/tasa_ se formatean como texto con '%' -- son para
--    lectura humana (defensa en vivo, slides), no para seguir calculando
--    sobre ellas. Por eso el ORDER BY usa las expresiones numericas
--    crudas (AVG(...)) y no los alias ya formateados como string.
SELECT
    especialidad,
    tamano,
    ciudad_tier,
    COUNT(*)                                                AS n_aliados,
    CONCAT(CAST(ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS DECIMAL(6,1)), '%')
                                                             AS pct_de_la_base,
    CONCAT(CAST(ROUND(100.0 * AVG(tasa_conversion), 1) AS DECIMAL(6,1)), '%')
                                                             AS tasa_conversion_prom,
    CONCAT(CAST(ROUND(100.0 * AVG(tasa_mora), 1) AS DECIMAL(6,1)), '%')
                                                             AS tasa_mora_prom,
    SUM(originaciones_sanas)                                AS originaciones_sanas_total,
    CONCAT(CAST(ROUND(
        100.0 * SUM(originaciones_sanas)
        / NULLIF(SUM(SUM(originaciones_sanas)) OVER (), 0), 1
    ) AS DECIMAL(6,1)), '%')                                AS pct_de_originaciones_sanas
FROM aliados_segmentados
GROUP BY especialidad, tamano, ciudad_tier
HAVING COUNT(*) >= 5
ORDER BY AVG(tasa_conversion) DESC, AVG(tasa_mora) ASC;

-- =====================================================================
-- Nota de portabilidad: SUM(...) OVER () (window function sobre un
-- agregado) funciona en PostgreSQL. En SQLite (usado para validar este
-- query localmente en analysis/) se probo una variante equivalente con
-- una subquery para el total; el resultado es identico.
--
-- Lectura de negocio (ver tambien slides/):
-- Los segmentos de estetica/fertilidad/bariatrica con 2+ sedes en
-- ciudades tier-1 (Bogota, Medellin, Cali) rinden sistematicamente por
-- encima del promedio: mayor tasa_conversion_prom y menor tasa_mora_prom
-- que veterinaria/medicina_general de 1 sede en ciudades tier-2. Ese
-- combo -especialidad de ticket alto + operacion con mas de 1 sede +
-- geografia tier-1- es nuestro ICP: un subconjunto minoritario de la
-- base que concentra una porcion desproporcionada de originaciones sanas.
-- =====================================================================
