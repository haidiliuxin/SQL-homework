USE pokemon_db;

-- ============================================================
-- 数据库工程作业补充脚本
-- 目的：满足“事务删除、触发器添加、存储过程更新、视图查询”四类操作要求。
-- 执行顺序：先执行 schema.sql，再执行本脚本。
-- ============================================================

DROP TABLE IF EXISTS operation_log;
CREATE TABLE operation_log (
    log_id INT PRIMARY KEY AUTO_INCREMENT,
    operation_type VARCHAR(30) NOT NULL,
    target_table VARCHAR(60) NOT NULL,
    target_id INT,
    message VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ============================================================
-- 1. 触发器控制下的添加操作
-- 功能：添加宝可梦时自动检查基础能力值是否合法，并写入操作日志。
-- ============================================================

DROP TRIGGER IF EXISTS trg_pokemon_species_before_insert;
DELIMITER //
CREATE TRIGGER trg_pokemon_species_before_insert
BEFORE INSERT ON pokemon_species
FOR EACH ROW
BEGIN
    IF NEW.base_hp <= 0
       OR NEW.base_attack <= 0
       OR NEW.base_defense <= 0
       OR NEW.base_sp_attack <= 0
       OR NEW.base_sp_defense <= 0
       OR NEW.base_speed <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Base stats must be positive when adding a Pokemon.';
    END IF;

    IF NEW.height_cm IS NOT NULL AND NEW.height_cm <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Height must be positive.';
    END IF;

    IF NEW.weight_kg IS NOT NULL AND NEW.weight_kg <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Weight must be positive.';
    END IF;
END//
DELIMITER ;

DROP TRIGGER IF EXISTS trg_pokemon_species_after_insert;
DELIMITER //
CREATE TRIGGER trg_pokemon_species_after_insert
AFTER INSERT ON pokemon_species
FOR EACH ROW
BEGIN
    INSERT INTO operation_log (operation_type, target_table, target_id, message)
    VALUES (
        'INSERT',
        'pokemon_species',
        NEW.species_id,
        CONCAT('Added Pokemon: ', NEW.chinese_name, ' / ', NEW.english_name)
    );
END//
DELIMITER ;

-- 触发器控制添加操作示例：
-- INSERT INTO pokemon_species (
--     species_id, pokedex_no, chinese_name, japanese_name, english_name,
--     generation_id, region_id, chain_id, height_cm, weight_kg,
--     base_hp, base_attack, base_defense, base_sp_attack, base_sp_defense, base_speed
-- ) VALUES (
--     8, 152, '菊草叶', 'Chikorita', 'Chikorita',
--     2, 2, NULL, 90, 6.40,
--     45, 49, 65, 49, 65, 45
-- );
-- SELECT * FROM operation_log WHERE target_table = 'pokemon_species';

-- ============================================================
-- 2. 存储过程控制下的更新操作
-- 功能：更新招式基础信息，同时更新宝可梦学习该招式的等级。
-- 涉及表：move、pokemon_move。
-- ============================================================

DROP PROCEDURE IF EXISTS sp_update_move_learning;
DELIMITER //
CREATE PROCEDURE sp_update_move_learning (
    IN p_move_id INT,
    IN p_new_power INT,
    IN p_new_pp INT,
    IN p_species_id INT,
    IN p_new_learn_level INT
)
BEGIN
    IF p_new_power IS NOT NULL AND p_new_power < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Move power cannot be negative.';
    END IF;

    IF p_new_pp <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Move PP must be positive.';
    END IF;

    IF p_new_learn_level IS NOT NULL AND p_new_learn_level < 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Learn level must be positive.';
    END IF;

    UPDATE move
    SET power = p_new_power,
        pp = p_new_pp
    WHERE move_id = p_move_id;

    UPDATE pokemon_move
    SET learn_level = p_new_learn_level
    WHERE move_id = p_move_id
      AND species_id = p_species_id
      AND learn_method = 'level';

    INSERT INTO operation_log (operation_type, target_table, target_id, message)
    VALUES (
        'UPDATE',
        'move,pokemon_move',
        p_move_id,
        CONCAT('Updated move and learn level. species_id=', p_species_id)
    );
END//
DELIMITER ;

-- 存储过程更新示例：
-- CALL sp_update_move_learning(1, 50, 20, 1, 10);

-- ============================================================
-- 3. 含有视图的查询操作
-- 功能：整合宝可梦、世代、地区、属性和特性信息，便于前端查询。
-- ============================================================

DROP VIEW IF EXISTS v_pokemon_profile;
CREATE VIEW v_pokemon_profile AS
SELECT
    p.species_id,
    p.pokedex_no,
    p.chinese_name,
    p.english_name,
    g.name AS generation_name,
    r.name AS region_name,
    GROUP_CONCAT(DISTINCT t.type_name ORDER BY pt.slot_no SEPARATOR '/') AS type_names,
    GROUP_CONCAT(DISTINCT a.ability_name ORDER BY a.ability_id SEPARATOR '/') AS ability_names,
    p.base_hp + p.base_attack + p.base_defense
        + p.base_sp_attack + p.base_sp_defense + p.base_speed AS base_total
FROM pokemon_species AS p
JOIN generation AS g ON p.generation_id = g.generation_id
JOIN region AS r ON p.region_id = r.region_id
LEFT JOIN pokemon_type AS pt ON p.species_id = pt.species_id
LEFT JOIN type AS t ON pt.type_id = t.type_id
LEFT JOIN pokemon_ability AS pa ON p.species_id = pa.species_id
LEFT JOIN ability AS a ON pa.ability_id = a.ability_id
GROUP BY
    p.species_id, p.pokedex_no, p.chinese_name, p.english_name,
    g.name, r.name,
    p.base_hp, p.base_attack, p.base_defense,
    p.base_sp_attack, p.base_sp_defense, p.base_speed;

-- 视图查询示例：
-- SELECT * FROM v_pokemon_profile WHERE base_total >= 300 ORDER BY base_total DESC;

-- ============================================================
-- 4. 含有事务应用的删除操作
-- 功能：删除指定宝可梦及其关联记录。该操作涉及多张表，使用事务保证一致性。
-- ============================================================

DROP PROCEDURE IF EXISTS sp_delete_pokemon_with_transaction;
DELIMITER //
CREATE PROCEDURE sp_delete_pokemon_with_transaction (
    IN p_species_id INT
)
BEGIN
    DECLARE v_name VARCHAR(40);
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT chinese_name INTO v_name
    FROM pokemon_species
    WHERE species_id = p_species_id
    FOR UPDATE;

    DELETE FROM evolution_relation
    WHERE from_species_id = p_species_id
       OR to_species_id = p_species_id;

    DELETE FROM pokemon_move
    WHERE species_id = p_species_id;

    DELETE FROM pokemon_ability
    WHERE species_id = p_species_id;

    DELETE FROM pokemon_type
    WHERE species_id = p_species_id;

    DELETE FROM regular_pokemon
    WHERE species_id = p_species_id;

    DELETE FROM legendary_pokemon
    WHERE species_id = p_species_id;

    DELETE FROM pokemon_species
    WHERE species_id = p_species_id;

    INSERT INTO operation_log (operation_type, target_table, target_id, message)
    VALUES (
        'DELETE',
        'pokemon_species and related tables',
        p_species_id,
        CONCAT('Deleted Pokemon with transaction: ', COALESCE(v_name, 'unknown'))
    );

    COMMIT;
END//
DELIMITER ;

-- 事务删除示例：
-- CALL sp_delete_pokemon_with_transaction(8);

