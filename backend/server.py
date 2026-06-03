import json
import hashlib
import hmac
import os
import secrets
import sys
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend_real"
VENDOR_DIR = ROOT / "backend" / "vendor"

if VENDOR_DIR.exists():
    sys.path.insert(0, str(VENDOR_DIR))

try:
    import pymysql
except Exception:  # pragma: no cover
    pymysql = None


DB_CONFIG = {
    "host": os.getenv("POKEMON_DB_HOST", "localhost"),
    "port": int(os.getenv("POKEMON_DB_PORT", "3306")),
    "user": os.getenv("POKEMON_DB_USER", "root"),
    "password": os.getenv("POKEMON_DB_PASSWORD", "123456"),
    "database": os.getenv("POKEMON_DB_NAME", "pokemon_db"),
    "charset": "utf8mb4",
    "autocommit": False,
    "cursorclass": None,
}

SESSIONS = {}


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def get_connection(dict_cursor=False):
    if pymysql is None:
        raise ApiError(500, "缺少 pymysql 驱动，请先执行：python -m pip install pymysql -t backend/vendor")

    config = dict(DB_CONFIG)
    if dict_cursor:
        config["cursorclass"] = pymysql.cursors.DictCursor
    return pymysql.connect(**config)


def fetch_all(sql, params=None):
    with get_connection(dict_cursor=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()


def fetch_one(sql, params=None):
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute_write(sql, params=None):
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params or ())
                affected = cur.rowcount
            conn.commit()
            return affected
        except Exception:
            conn.rollback()
            raise


def call_proc(name, params):
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.callproc(name, params)
                rows = cur.fetchall()
            conn.commit()
            return rows
        except Exception:
            conn.rollback()
            raise


def password_hash(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def authenticate(username, password):
    user = fetch_one(
        "SELECT user_id, username, password_hash, role, display_name FROM app_user WHERE username = %s",
        (username,),
    )
    if not user or not hmac.compare_digest(user["password_hash"], password_hash(password)):
        raise ApiError(401, "用户名或密码错误")
    return {key: user[key] for key in ("user_id", "username", "role", "display_name")}


def get_profile_rows(keyword="", min_total=None):
    sql = """
        SELECT species_id, pokedex_no, chinese_name, english_name,
               generation_name, region_name, type_names, ability_names, base_total
        FROM v_pokemon_profile
        WHERE 1=1
    """
    params = []
    if keyword:
        sql += """
          AND (
            chinese_name LIKE %s OR english_name LIKE %s OR region_name LIKE %s
            OR generation_name LIKE %s OR type_names LIKE %s OR ability_names LIKE %s
          )
        """
        like = f"%{keyword}%"
        params.extend([like, like, like, like, like, like])
    if min_total is not None:
        sql += " AND base_total >= %s"
        params.append(min_total)
    sql += " ORDER BY pokedex_no"
    return fetch_all(sql, params)


def get_pokemon_detail(species_id):
    sql = """
        SELECT p.*, g.name AS generation_name, r.name AS region_name,
               GROUP_CONCAT(DISTINCT t.type_name ORDER BY pt.slot_no SEPARATOR '/') AS type_names,
               GROUP_CONCAT(DISTINCT a.ability_name ORDER BY a.ability_id SEPARATOR '/') AS ability_names
        FROM pokemon_species AS p
        JOIN generation AS g ON p.generation_id = g.generation_id
        JOIN region AS r ON p.region_id = r.region_id
        LEFT JOIN pokemon_type AS pt ON p.species_id = pt.species_id
        LEFT JOIN type AS t ON pt.type_id = t.type_id
        LEFT JOIN pokemon_ability AS pa ON p.species_id = pa.species_id
        LEFT JOIN ability AS a ON pa.ability_id = a.ability_id
        WHERE p.species_id = %s
        GROUP BY p.species_id, g.name, r.name
    """
    row = fetch_one(sql, (species_id,))
    if not row:
        raise ApiError(404, "未找到该宝可梦")
    row["moves"] = fetch_all(
        """
        SELECT m.move_name, m.damage_class, m.power, m.accuracy, m.pp, m.description,
               pm.learn_method, pm.learn_level
        FROM pokemon_move AS pm
        JOIN move AS m ON pm.move_id = m.move_id
        WHERE pm.species_id = %s
        ORDER BY pm.learn_method, pm.learn_level, m.move_name
        """,
        (species_id,),
    )
    return row


def get_moves():
    return fetch_all(
        """
        SELECT m.move_id, m.move_name, m.type_id, t.type_name,
               m.damage_class, m.power, m.accuracy, m.pp, m.description
        FROM move AS m
        JOIN type AS t ON m.type_id = t.type_id
        ORDER BY m.move_id
        """
    )


def add_pokemon(payload):
    required = [
        "species_id",
        "pokedex_no",
        "chinese_name",
        "english_name",
        "generation_id",
        "region_id",
        "base_hp",
        "base_attack",
        "base_defense",
        "base_sp_attack",
        "base_sp_defense",
        "base_speed",
        "type_id_1",
    ]
    missing = [key for key in required if payload.get(key) in (None, "")]
    if missing:
        raise ApiError(400, f"缺少字段：{', '.join(missing)}")

    type_ids = []
    for key in ("type_id_1", "type_id_2"):
        value = payload.get(key)
        if value not in (None, ""):
            type_id = int(value)
            if type_id not in type_ids:
                type_ids.append(type_id)

    ability_ids = []
    for key in ("ability_id_1", "ability_id_2"):
        value = payload.get(key)
        if value not in (None, ""):
            ability_id = int(value)
            if ability_id not in ability_ids:
                ability_ids.append(ability_id)

    params = (
        payload["species_id"],
        payload["pokedex_no"],
        payload["chinese_name"],
        payload.get("japanese_name"),
        payload["english_name"],
        payload["generation_id"],
        payload["region_id"],
        payload.get("chain_id"),
        payload.get("height_cm"),
        payload.get("weight_kg"),
        payload.get("image_url"),
        payload.get("intro"),
        payload["base_hp"],
        payload["base_attack"],
        payload["base_defense"],
        payload["base_sp_attack"],
        payload["base_sp_defense"],
        payload["base_speed"],
    )
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO pokemon_species (
                        species_id, pokedex_no, chinese_name, japanese_name, english_name,
                        generation_id, region_id, chain_id, height_cm, weight_kg,
                        image_url, intro,
                        base_hp, base_attack, base_defense, base_sp_attack, base_sp_defense, base_speed
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    params,
                )
                for slot_no, type_id in enumerate(type_ids, start=1):
                    cur.execute(
                        """
                        INSERT INTO pokemon_type (species_id, type_id, slot_no)
                        VALUES (%s, %s, %s)
                        """,
                        (payload["species_id"], type_id, slot_no),
                    )
                for index, ability_id in enumerate(ability_ids):
                    cur.execute(
                        """
                        INSERT INTO pokemon_ability (species_id, ability_id, is_hidden)
                        VALUES (%s, %s, %s)
                        """,
                        (payload["species_id"], ability_id, index == 1),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def update_pokemon_profile(species_id, payload):
    if not fetch_one("SELECT species_id FROM pokemon_species WHERE species_id = %s", (species_id,)):
        raise ApiError(404, "未找到要修改的宝可梦")

    required = [
        "pokedex_no",
        "chinese_name",
        "english_name",
        "generation_id",
        "region_id",
        "base_hp",
        "base_attack",
        "base_defense",
        "base_sp_attack",
        "base_sp_defense",
        "base_speed",
        "type_id_1",
    ]
    missing = [key for key in required if payload.get(key) in (None, "")]
    if missing:
        raise ApiError(400, f"缺少字段：{', '.join(missing)}")

    type_ids = []
    for key in ("type_id_1", "type_id_2"):
        value = payload.get(key)
        if value not in (None, ""):
            type_id = int(value)
            if type_id not in type_ids:
                type_ids.append(type_id)

    ability_ids = []
    for key in ("ability_id_1", "ability_id_2"):
        value = payload.get(key)
        if value not in (None, ""):
            ability_id = int(value)
            if ability_id not in ability_ids:
                ability_ids.append(ability_id)

    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE pokemon_species
                    SET pokedex_no = %s,
                        chinese_name = %s,
                        japanese_name = %s,
                        english_name = %s,
                        generation_id = %s,
                        region_id = %s,
                        chain_id = %s,
                        height_cm = %s,
                        weight_kg = %s,
                        image_url = %s,
                        intro = %s,
                        base_hp = %s,
                        base_attack = %s,
                        base_defense = %s,
                        base_sp_attack = %s,
                        base_sp_defense = %s,
                        base_speed = %s
                    WHERE species_id = %s
                    """,
                    (
                        payload["pokedex_no"],
                        payload["chinese_name"],
                        payload.get("japanese_name"),
                        payload["english_name"],
                        payload["generation_id"],
                        payload["region_id"],
                        payload.get("chain_id"),
                        payload.get("height_cm"),
                        payload.get("weight_kg"),
                        payload.get("image_url"),
                        payload.get("intro"),
                        payload["base_hp"],
                        payload["base_attack"],
                        payload["base_defense"],
                        payload["base_sp_attack"],
                        payload["base_sp_defense"],
                        payload["base_speed"],
                        species_id,
                    ),
                )
                cur.execute("DELETE FROM pokemon_type WHERE species_id = %s", (species_id,))
                for slot_no, type_id in enumerate(type_ids, start=1):
                    cur.execute(
                        "INSERT INTO pokemon_type (species_id, type_id, slot_no) VALUES (%s, %s, %s)",
                        (species_id, type_id, slot_no),
                    )
                cur.execute("DELETE FROM pokemon_ability WHERE species_id = %s", (species_id,))
                for index, ability_id in enumerate(ability_ids):
                    cur.execute(
                        "INSERT INTO pokemon_ability (species_id, ability_id, is_hidden) VALUES (%s, %s, %s)",
                        (species_id, ability_id, index == 1),
                    )
                cur.execute(
                    """
                    INSERT INTO operation_log (operation_type, target_table, target_id, message)
                    VALUES ('UPDATE', 'pokemon_species,pokemon_type', %s, %s)
                    """,
                    (species_id, f"Updated Pokemon profile: {payload['chinese_name']} / {payload['english_name']}"),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def update_move(payload):
    params = (
        int(payload.get("move_id", 1)),
        payload.get("new_power"),
        int(payload.get("new_pp", 20)),
        int(payload.get("species_id", 1)),
        payload.get("new_learn_level"),
    )
    call_proc("sp_update_move_learning", params)
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def update_move_profile(move_id, payload):
    if not fetch_one("SELECT move_id FROM move WHERE move_id = %s", (move_id,)):
        raise ApiError(404, "未找到要修改的招式")
    required = ["move_name", "type_id", "damage_class", "pp"]
    missing = [key for key in required if payload.get(key) in (None, "")]
    if missing:
        raise ApiError(400, f"缺少字段：{', '.join(missing)}")
    damage_class = payload.get("damage_class")
    if damage_class not in ("physical", "special", "status"):
        raise ApiError(400, "招式分类只能是 physical、special、status")
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE move
                    SET move_name = %s,
                        type_id = %s,
                        damage_class = %s,
                        power = %s,
                        accuracy = %s,
                        pp = %s,
                        description = %s
                    WHERE move_id = %s
                    """,
                    (
                        payload["move_name"],
                        int(payload["type_id"]),
                        damage_class,
                        payload.get("power"),
                        payload.get("accuracy"),
                        int(payload["pp"]),
                        payload.get("description"),
                        move_id,
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO operation_log (operation_type, target_table, target_id, message)
                    VALUES ('UPDATE', 'move', %s, %s)
                    """,
                    (move_id, f"Updated move: {payload['move_name']}"),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def add_move(payload):
    required = ["move_id", "move_name", "type_id", "damage_class", "pp"]
    missing = [key for key in required if payload.get(key) in (None, "")]
    if missing:
        raise ApiError(400, f"缺少字段：{', '.join(missing)}")

    damage_class = payload.get("damage_class")
    if damage_class not in ("physical", "special", "status"):
        raise ApiError(400, "招式分类只能是 physical、special、status")

    power = payload.get("power")
    accuracy = payload.get("accuracy")
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO move (move_id, move_name, type_id, damage_class, power, accuracy, pp, description)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        int(payload["move_id"]),
                        payload["move_name"],
                        int(payload["type_id"]),
                        damage_class,
                        power,
                        accuracy,
                        int(payload["pp"]),
                        payload.get("description"),
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO operation_log (operation_type, target_table, target_id, message)
                    VALUES ('INSERT', 'move', %s, %s)
                    """,
                    (int(payload["move_id"]), f"Added move: {payload['move_name']}"),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def add_move_learning(payload):
    species_id = int(payload.get("species_id"))
    move_id = int(payload.get("move_id"))
    learn_method = payload.get("learn_method") or "level"
    learn_level = payload.get("learn_level")

    if learn_method not in ("level", "machine", "egg", "tutor"):
        raise ApiError(400, "学习方式只能是 level、machine、egg、tutor")
    if learn_method == "machine":
        learn_level = None
    elif learn_level in (None, ""):
        raise ApiError(400, "非机器学习方式需要填写学习等级")

    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO pokemon_move (species_id, move_id, learn_method, learn_level)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE learn_level = VALUES(learn_level)
                    """,
                    (species_id, move_id, learn_method, learn_level),
                )
                cur.execute(
                    """
                    INSERT INTO operation_log (operation_type, target_table, target_id, message)
                    VALUES ('INSERT', 'pokemon_move', %s, %s)
                    """,
                    (species_id, f"Added move learning: species_id={species_id}, move_id={move_id}, method={learn_method}"),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def delete_move(payload):
    move_id = int(payload.get("move_id"))
    move = fetch_one("SELECT move_name FROM move WHERE move_id = %s", (move_id,))
    if not move:
        raise ApiError(404, "未找到要删除的招式")
    with get_connection(dict_cursor=True) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM pokemon_move WHERE move_id = %s", (move_id,))
                cur.execute("DELETE FROM move WHERE move_id = %s", (move_id,))
                cur.execute(
                    """
                    INSERT INTO operation_log (operation_type, target_table, target_id, message)
                    VALUES ('DELETE', 'move,pokemon_move', %s, %s)
                    """,
                    (move_id, f"Deleted move and learning records: {move['move_name']}"),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def delete_pokemon(payload):
    species_id = int(payload.get("species_id"))
    call_proc("sp_delete_pokemon_with_transaction", (species_id,))
    return fetch_one("SELECT * FROM operation_log ORDER BY log_id DESC LIMIT 1")


def get_logs(limit=20):
    return fetch_all(
        """
        SELECT log_id, operation_type, target_table, target_id, message, created_at
        FROM operation_log
        ORDER BY log_id DESC
        LIMIT %s
        """,
        (limit,),
    )


def json_default(value):
    if hasattr(value, "isoformat"):
        return value.isoformat(sep=" ")
    return str(value)


class Handler(BaseHTTPRequestHandler):
    server_version = "PokemonDatabaseServer/1.0"

    def send_json(self, data, status=200, headers=None):
        body = json.dumps(data, ensure_ascii=False, default=json_default).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def current_user(self):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookie.get("pokemon_session")
        return SESSIONS.get(token.value) if token else None

    def require_user(self):
        user = self.current_user()
        if not user:
            raise ApiError(401, "请先登录")
        return user

    def require_admin(self):
        user = self.require_user()
        if user["role"] != "admin":
            raise ApiError(403, "当前账号只有查询权限")
        return user

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if path == "/api/health":
                try:
                    row = fetch_one("SELECT DATABASE() AS db_name")
                    self.send_json({"ok": True, "database": row["db_name"], "config": safe_config()})
                except Exception as exc:
                    self.send_json({"ok": False, "error": str(exc), "config": safe_config()}, status=503)
            elif path == "/api/auth/me":
                self.send_json({"user": self.require_user()})
            elif path == "/api/profile":
                self.require_user()
                keyword = query.get("q", [""])[0]
                min_total = query.get("min_total", [None])[0]
                self.send_json({"data": get_profile_rows(keyword, int(min_total) if min_total else None)})
            elif path == "/api/pokemon":
                self.require_user()
                keyword = query.get("q", [""])[0]
                self.send_json({"data": get_profile_rows(keyword)})
            elif path == "/api/moves":
                self.require_user()
                self.send_json({"data": get_moves()})
            elif path.startswith("/api/pokemon/"):
                self.require_user()
                species_id = int(path.rsplit("/", 1)[1])
                self.send_json({"data": get_pokemon_detail(species_id)})
            elif path == "/api/logs":
                self.require_admin()
                limit = int(query.get("limit", [20])[0])
                self.send_json({"data": get_logs(limit)})
            else:
                self.serve_static(path)
        except ApiError as exc:
            self.send_json({"error": exc.message}, status=exc.status)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            payload = self.read_json()
            if parsed.path == "/api/auth/login":
                user = authenticate(payload.get("username", ""), payload.get("password", ""))
                token = secrets.token_urlsafe(32)
                SESSIONS[token] = user
                self.send_json(
                    {"message": "登录成功", "user": user},
                    headers={"Set-Cookie": f"pokemon_session={token}; HttpOnly; SameSite=Strict; Path=/"},
                )
            elif parsed.path == "/api/auth/logout":
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                token = cookie.get("pokemon_session")
                if token:
                    SESSIONS.pop(token.value, None)
                self.send_json(
                    {"message": "已退出登录"},
                    headers={"Set-Cookie": "pokemon_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/"},
                )
            elif parsed.path == "/api/pokemon":
                self.require_admin()
                self.send_json({"message": "添加成功，触发器已执行", "log": add_pokemon(payload)}, status=201)
            elif parsed.path == "/api/moves":
                self.require_admin()
                self.send_json({"message": "新招式创建成功", "log": add_move(payload)}, status=201)
            elif parsed.path == "/api/operations/update-move":
                self.require_admin()
                self.send_json({"message": "更新成功，存储过程已执行", "log": update_move(payload)})
            elif parsed.path == "/api/operations/add-move-learning":
                self.require_admin()
                self.send_json({"message": "招式学习记录写入成功", "log": add_move_learning(payload)}, status=201)
            elif parsed.path == "/api/operations/delete-move":
                self.require_admin()
                self.send_json({"message": "招式删除成功，关联学习记录已同步删除", "log": delete_move(payload)})
            elif parsed.path == "/api/operations/delete-pokemon":
                self.require_admin()
                self.send_json({"message": "删除成功，事务存储过程已执行", "log": delete_pokemon(payload)})
            else:
                raise ApiError(404, "接口不存在")
        except ApiError as exc:
            self.send_json({"error": exc.message}, status=exc.status)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def do_PUT(self):
        parsed = urlparse(self.path)
        try:
            payload = self.read_json()
            if parsed.path.startswith("/api/pokemon/"):
                self.require_admin()
                species_id = int(parsed.path.rsplit("/", 1)[1])
                self.send_json({"message": "精灵档案修改成功", "log": update_pokemon_profile(species_id, payload)})
            elif parsed.path.startswith("/api/moves/"):
                self.require_admin()
                move_id = int(parsed.path.rsplit("/", 1)[1])
                self.send_json({"message": "招式资料修改成功", "log": update_move_profile(move_id, payload)})
            else:
                raise ApiError(404, "接口不存在")
        except ApiError as exc:
            self.send_json({"error": exc.message}, status=exc.status)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def serve_static(self, path):
        if path == "/":
            path = "/index.html"
        relative = unquote(path.lstrip("/"))
        target = (FRONTEND_DIR / relative).resolve()
        if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.exists() or target.is_dir():
            raise ApiError(404, "页面不存在")

        content_type = "text/plain; charset=utf-8"
        if target.suffix == ".html":
            content_type = "text/html; charset=utf-8"
        elif target.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif target.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        elif target.suffix in (".png", ".jpg", ".jpeg"):
            content_type = "image/png" if target.suffix == ".png" else "image/jpeg"

        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))


def safe_config():
    return {
        "host": DB_CONFIG["host"],
        "port": DB_CONFIG["port"],
        "user": DB_CONFIG["user"],
        "database": DB_CONFIG["database"],
        "charset": DB_CONFIG["charset"],
    }


def main():
    host = os.getenv("POKEMON_SERVER_HOST", "127.0.0.1")
    port = int(os.getenv("POKEMON_SERVER_PORT", "8080"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Pokemon database server running at http://{host}:{port}/")
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
