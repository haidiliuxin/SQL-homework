USE pokemon_db;

-- 1. 单表查询：查询速度大于等于 90 的宝可梦。
SELECT
    species_id,
    pokedex_no,
    chinese_name,
    english_name,
    base_speed
FROM pokemon_species
WHERE base_speed >= 90
ORDER BY base_speed DESC;

-- 2. 多表连接查询：查询每只宝可梦的地区、世代与属性。
SELECT
    p.chinese_name,
    p.english_name,
    r.name AS region_name,
    g.name AS generation_name,
    GROUP_CONCAT(t.type_name ORDER BY pt.slot_no SEPARATOR '/') AS type_names
FROM pokemon_species AS p
JOIN region AS r ON p.region_id = r.region_id
JOIN generation AS g ON p.generation_id = g.generation_id
JOIN pokemon_type AS pt ON p.species_id = pt.species_id
JOIN type AS t ON pt.type_id = t.type_id
GROUP BY p.species_id, p.chinese_name, p.english_name, r.name, g.name
ORDER BY p.pokedex_no;

-- 3. 多表嵌套查询：查询会学习“特殊”分类招式的宝可梦。
SELECT
    p.chinese_name,
    p.english_name
FROM pokemon_species AS p
WHERE p.species_id IN (
    SELECT pm.species_id
    FROM pokemon_move AS pm
    WHERE pm.move_id IN (
        SELECT m.move_id
        FROM move AS m
        WHERE m.damage_class = 'special'
    )
)
ORDER BY p.pokedex_no;

-- 4. EXISTS 查询：查询至少拥有一个隐藏特性的宝可梦。
SELECT
    p.chinese_name,
    p.english_name
FROM pokemon_species AS p
WHERE EXISTS (
    SELECT 1
    FROM pokemon_ability AS pa
    WHERE pa.species_id = p.species_id
      AND pa.is_hidden = TRUE
);

-- 补充 EXISTS 查询：查询存在进化后形态的宝可梦。
SELECT
    p.chinese_name AS from_pokemon,
    p.english_name
FROM pokemon_species AS p
WHERE EXISTS (
    SELECT 1
    FROM evolution_relation AS er
    WHERE er.from_species_id = p.species_id
);

-- 5. 聚合操作查询：按属性统计宝可梦数量与平均种族值总和。
SELECT
    t.type_name,
    COUNT(DISTINCT p.species_id) AS pokemon_count,
    ROUND(AVG(
        p.base_hp + p.base_attack + p.base_defense
        + p.base_sp_attack + p.base_sp_defense + p.base_speed
    ), 2) AS avg_base_total
FROM type AS t
JOIN pokemon_type AS pt ON t.type_id = pt.type_id
JOIN pokemon_species AS p ON pt.species_id = p.species_id
GROUP BY t.type_id, t.type_name
HAVING COUNT(DISTINCT p.species_id) >= 1
ORDER BY avg_base_total DESC;

