DROP DATABASE IF EXISTS pokemon_db;
CREATE DATABASE pokemon_db DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE pokemon_db;

CREATE TABLE app_user (
    user_id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(40) NOT NULL UNIQUE,
    password_hash CHAR(64) NOT NULL,
    role VARCHAR(20) NOT NULL,
    display_name VARCHAR(60) NOT NULL,
    CONSTRAINT ck_app_user_role CHECK (role IN ('user', 'admin'))
) ENGINE=InnoDB;

INSERT INTO app_user (username, password_hash, role, display_name) VALUES
('user', SHA2('user123', 256), 'user', '普通用户'),
('admin', SHA2('admin123', 256), 'admin', '系统管理员');

CREATE TABLE generation (
    generation_id INT PRIMARY KEY,
    name VARCHAR(40) NOT NULL,
    release_year INT NOT NULL,
    CONSTRAINT ck_generation_release_year CHECK (release_year >= 1996)
) ENGINE=InnoDB;

CREATE TABLE region (
    region_id INT PRIMARY KEY,
    name VARCHAR(40) NOT NULL UNIQUE,
    generation_id INT NOT NULL,
    description VARCHAR(200),
    CONSTRAINT fk_region_generation
        FOREIGN KEY (generation_id) REFERENCES generation(generation_id)
) ENGINE=InnoDB;

CREATE TABLE evolution_chain (
    chain_id INT PRIMARY KEY,
    chain_name VARCHAR(80) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE pokemon_species (
    species_id INT PRIMARY KEY,
    pokedex_no INT NOT NULL UNIQUE,
    chinese_name VARCHAR(40) NOT NULL,
    japanese_name VARCHAR(60),
    english_name VARCHAR(60) NOT NULL UNIQUE,
    generation_id INT NOT NULL,
    region_id INT NOT NULL,
    chain_id INT,
    height_cm INT,
    weight_kg DECIMAL(6,2),
    image_url VARCHAR(500),
    intro TEXT,
    base_hp INT NOT NULL,
    base_attack INT NOT NULL,
    base_defense INT NOT NULL,
    base_sp_attack INT NOT NULL,
    base_sp_defense INT NOT NULL,
    base_speed INT NOT NULL,
    CONSTRAINT fk_species_generation
        FOREIGN KEY (generation_id) REFERENCES generation(generation_id),
    CONSTRAINT fk_species_region
        FOREIGN KEY (region_id) REFERENCES region(region_id),
    CONSTRAINT fk_species_chain
        FOREIGN KEY (chain_id) REFERENCES evolution_chain(chain_id),
    CONSTRAINT ck_species_height CHECK (height_cm IS NULL OR height_cm > 0),
    CONSTRAINT ck_species_weight CHECK (weight_kg IS NULL OR weight_kg > 0),
    CONSTRAINT ck_species_stats CHECK (
        base_hp > 0 AND base_attack > 0 AND base_defense > 0
        AND base_sp_attack > 0 AND base_sp_defense > 0 AND base_speed > 0
    )
) ENGINE=InnoDB;

CREATE TABLE regular_pokemon (
    species_id INT PRIMARY KEY,
    hatch_steps INT,
    growth_rate VARCHAR(30),
    CONSTRAINT fk_regular_species
        FOREIGN KEY (species_id) REFERENCES pokemon_species(species_id)
        ON DELETE CASCADE,
    CONSTRAINT ck_regular_hatch_steps CHECK (hatch_steps IS NULL OR hatch_steps > 0)
) ENGINE=InnoDB;

CREATE TABLE legendary_pokemon (
    species_id INT PRIMARY KEY,
    legend_category VARCHAR(40) NOT NULL,
    myth_source VARCHAR(120),
    CONSTRAINT fk_legendary_species
        FOREIGN KEY (species_id) REFERENCES pokemon_species(species_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE type (
    type_id INT PRIMARY KEY,
    type_name VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE ability (
    ability_id INT PRIMARY KEY,
    ability_name VARCHAR(40) NOT NULL UNIQUE,
    effect_text TEXT
) ENGINE=InnoDB;

CREATE TABLE move (
    move_id INT PRIMARY KEY,
    move_name VARCHAR(40) NOT NULL UNIQUE,
    type_id INT NOT NULL,
    damage_class VARCHAR(20) NOT NULL,
    power INT,
    accuracy INT,
    pp INT NOT NULL,
    description VARCHAR(200),
    CONSTRAINT fk_move_type
        FOREIGN KEY (type_id) REFERENCES type(type_id),
    CONSTRAINT ck_move_damage_class CHECK (damage_class IN ('physical', 'special', 'status')),
    CONSTRAINT ck_move_power CHECK (power IS NULL OR power >= 0),
    CONSTRAINT ck_move_accuracy CHECK (accuracy IS NULL OR accuracy BETWEEN 1 AND 100),
    CONSTRAINT ck_move_pp CHECK (pp > 0)
) ENGINE=InnoDB;

CREATE TABLE pokemon_type (
    species_id INT NOT NULL,
    type_id INT NOT NULL,
    slot_no TINYINT NOT NULL,
    PRIMARY KEY (species_id, type_id),
    UNIQUE (species_id, slot_no),
    CONSTRAINT fk_pokemon_type_species
        FOREIGN KEY (species_id) REFERENCES pokemon_species(species_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_pokemon_type_type
        FOREIGN KEY (type_id) REFERENCES type(type_id),
    CONSTRAINT ck_pokemon_type_slot CHECK (slot_no IN (1, 2))
) ENGINE=InnoDB;

CREATE TABLE pokemon_ability (
    species_id INT NOT NULL,
    ability_id INT NOT NULL,
    is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (species_id, ability_id),
    CONSTRAINT fk_pokemon_ability_species
        FOREIGN KEY (species_id) REFERENCES pokemon_species(species_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_pokemon_ability_ability
        FOREIGN KEY (ability_id) REFERENCES ability(ability_id)
) ENGINE=InnoDB;

CREATE TABLE pokemon_move (
    species_id INT NOT NULL,
    move_id INT NOT NULL,
    learn_method VARCHAR(20) NOT NULL,
    learn_level INT,
    PRIMARY KEY (species_id, move_id, learn_method),
    CONSTRAINT fk_pokemon_move_species
        FOREIGN KEY (species_id) REFERENCES pokemon_species(species_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_pokemon_move_move
        FOREIGN KEY (move_id) REFERENCES move(move_id),
    CONSTRAINT ck_pokemon_move_method CHECK (learn_method IN ('level', 'machine', 'egg', 'tutor')),
    CONSTRAINT ck_pokemon_move_level CHECK (learn_level IS NULL OR learn_level >= 1)
) ENGINE=InnoDB;

CREATE TABLE evolution_relation (
    from_species_id INT NOT NULL,
    to_species_id INT NOT NULL,
    condition_text VARCHAR(100) NOT NULL,
    PRIMARY KEY (from_species_id, to_species_id),
    CONSTRAINT fk_evolution_from
        FOREIGN KEY (from_species_id) REFERENCES pokemon_species(species_id),
    CONSTRAINT fk_evolution_to
        FOREIGN KEY (to_species_id) REFERENCES pokemon_species(species_id),
    CONSTRAINT ck_evolution_not_self CHECK (from_species_id <> to_species_id)
) ENGINE=InnoDB;

INSERT INTO generation (generation_id, name, release_year) VALUES
(1, '第一世代', 1996),
(2, '第二世代', 1999),
(3, '第三世代', 2002),
(4, '第四世代', 2006);

INSERT INTO region (region_id, name, generation_id, description) VALUES
(1, '关都', 1, '第一世代主要地区'),
(2, '城都', 2, '第二世代主要地区'),
(3, '丰缘', 3, '第三世代主要地区'),
(4, '神奥', 4, '第四世代主要地区');

INSERT INTO evolution_chain (chain_id, chain_name) VALUES
(1, '妙蛙种子进化链'),
(2, '小火龙进化链'),
(3, '杰尼龟进化链'),
(4, '皮卡丘进化链'),
(5, '传说宝可梦单体链');

INSERT INTO type (type_id, type_name) VALUES
(1, '草'),
(2, '毒'),
(3, '火'),
(4, '飞行'),
(5, '水'),
(6, '电'),
(7, '超能力'),
(8, '一般');

INSERT INTO ability (ability_id, ability_name, effect_text) VALUES
(1, '茂盛', '体力降低时草属性招式威力提高'),
(2, '猛火', '体力降低时火属性招式威力提高'),
(3, '激流', '体力降低时水属性招式威力提高'),
(4, '静电', '受到接触攻击时可能使对手麻痹'),
(5, '压迫感', '使对手使用招式时消耗更多 PP'),
(6, '避雷针', '吸引电属性招式并提高自身特攻');

INSERT INTO move (move_id, move_name, type_id, damage_class, power, accuracy, pp, description) VALUES
(1, '藤鞭', 1, 'physical', 45, 100, 25, '用如同鞭子般细长的藤蔓抽打对手进行攻击。'),
(2, '喷射火焰', 3, 'special', 90, 100, 15, '向对手发射炽热火焰进行攻击，有时会让对手陷入灼伤状态。'),
(3, '水枪', 5, 'special', 40, 100, 25, '猛烈地喷射水流攻击对手。'),
(4, '十万伏特', 6, 'special', 90, 100, 15, '用强力电击攻击对手，有时会让对手陷入麻痹状态。'),
(5, '精神强念', 7, 'special', 90, 100, 10, '向对手发送强大的念力进行攻击，有时会降低对手的特防。'),
(6, '飞翔', 4, 'physical', 90, 95, 15, '第一回合飞上天空，第二回合攻击对手。');

INSERT INTO pokemon_species (
    species_id, pokedex_no, chinese_name, japanese_name, english_name,
    generation_id, region_id, chain_id, height_cm, weight_kg,
    image_url, intro,
    base_hp, base_attack, base_defense, base_sp_attack, base_sp_defense, base_speed
) VALUES
(1, 1, '妙蛙种子', 'Fushigidane', 'Bulbasaur', 1, 1, 1, 70, 6.90, NULL, '背上的种子从出生时就一起成长，会吸收阳光储存养分。它喜欢在温暖的地方晒太阳，种子也会逐渐变大。', 45, 49, 49, 65, 65, 45),
(2, 2, '妙蛙草', 'Fushigisou', 'Ivysaur', 1, 1, 1, 100, 13.00, NULL, '背上的花苞为了吸收更多阳光而变得沉重。它会寻找阳光充足的地方停留，为开花积蓄力量。', 60, 62, 63, 80, 80, 60),
(3, 4, '小火龙', 'Hitokage', 'Charmander', 1, 1, 2, 60, 8.50, NULL, '尾巴上的火焰代表生命力。心情高涨时火焰会剧烈燃烧，身体状态不好时火势也会变弱。', 39, 52, 43, 60, 50, 65),
(4, 7, '杰尼龟', 'Zenigame', 'Squirtle', 1, 1, 3, 50, 9.00, NULL, '遇到危险时会缩进龟壳保护身体，再用水枪反击。光滑的龟壳可以减少水中的阻力。', 44, 48, 65, 50, 64, 43),
(5, 25, '皮卡丘', 'Pikachu', 'Pikachu', 1, 1, 4, 40, 6.00, NULL, '脸颊两侧有储电囊，会在睡觉时慢慢积蓄电力。遇到危险时，它会释放电击保护自己。', 35, 55, 40, 50, 50, 90),
(6, 150, '超梦', 'Mewtwo', 'Mewtwo', 1, 1, 5, 200, 122.00, NULL, '由梦幻的基因经过研究诞生，拥有极强的精神力量。它冷静而强大，常被称为传说级的人工宝可梦。', 106, 110, 90, 154, 90, 130),
(7, 249, '洛奇亚', 'Lugia', 'Lugia', 2, 2, 5, 520, 216.00, NULL, '拥有足以掀起风暴的翅膀，因此通常栖息在深海中。它被传说为守护海洋的神秘宝可梦。', 106, 90, 130, 90, 154, 110);

INSERT INTO regular_pokemon (species_id, hatch_steps, growth_rate) VALUES
(1, 5120, '中慢'),
(2, 5120, '中慢'),
(3, 5120, '中慢'),
(4, 5120, '中慢'),
(5, 2560, '中');

INSERT INTO legendary_pokemon (species_id, legend_category, myth_source) VALUES
(6, '传说的宝可梦', '基因工程与未知生命研究传说'),
(7, '传说的宝可梦', '海之神话与漩涡列岛传说');

INSERT INTO pokemon_type (species_id, type_id, slot_no) VALUES
(1, 1, 1), (1, 2, 2),
(2, 1, 1), (2, 2, 2),
(3, 3, 1),
(4, 5, 1),
(5, 6, 1),
(6, 7, 1),
(7, 7, 1), (7, 4, 2);

INSERT INTO pokemon_ability (species_id, ability_id, is_hidden) VALUES
(1, 1, FALSE),
(2, 1, FALSE),
(3, 2, FALSE),
(4, 3, FALSE),
(5, 4, FALSE),
(5, 6, TRUE),
(6, 5, FALSE),
(7, 5, FALSE);

INSERT INTO pokemon_move (species_id, move_id, learn_method, learn_level) VALUES
(1, 1, 'level', 9),
(2, 1, 'level', 9),
(3, 2, 'level', 37),
(4, 3, 'level', 7),
(5, 4, 'machine', NULL),
(6, 5, 'level', 88),
(7, 5, 'level', 44),
(7, 6, 'machine', NULL);

INSERT INTO evolution_relation (from_species_id, to_species_id, condition_text) VALUES
(1, 2, '等级达到 16 级');
