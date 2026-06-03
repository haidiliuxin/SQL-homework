const API = "";

const pages = {
  profiles: "图鉴浏览",
  add: "新增精灵",
  edit: "编辑精灵",
  update: "招式管理",
  delete: "删除档案",
  logs: "操作日志",
};

const statNames = [
  ["HP", "base_hp"],
  ["攻击", "base_attack"],
  ["防御", "base_defense"],
  ["特攻", "base_sp_attack"],
  ["特防", "base_sp_defense"],
  ["速度", "base_speed"],
];

const typeClass = {
  草: "type-grass",
  火: "type-fire",
  水: "type-water",
  电: "type-electric",
  超能力: "type-psychic",
  飞行: "type-flying",
  毒: "type-poison",
  龙: "type-dragon",
  一般: "type-normal",
};

const typeNamesById = {
  1: "草",
  2: "毒",
  3: "火",
  4: "飞行",
  5: "水",
  6: "电",
  7: "超能力",
  8: "一般",
};

const abilityNamesById = {
  1: "茂盛",
  2: "猛火",
  3: "激流",
  4: "静电",
  5: "压迫感",
  6: "避雷针",
};

const learnMethodText = {
  level: "升级学习",
  machine: "机器学习",
  egg: "遗传学习",
  tutor: "教学学习",
};

let moveCache = [];
let currentSessionUser = null;

const pokemonIntro = {
  妙蛙种子: "背上的种子从出生时就一起成长，会吸收阳光储存养分。它喜欢在温暖的地方晒太阳，种子也会逐渐变大。",
  妙蛙草: "背上的花苞为了吸收更多阳光而变得沉重。它会寻找阳光充足的地方停留，为开花积蓄力量。",
  小火龙: "尾巴上的火焰代表生命力。心情高涨时火焰会剧烈燃烧，身体状态不好时火势也会变弱。",
  杰尼龟: "遇到危险时会缩进龟壳保护身体，再用水枪反击。光滑的龟壳可以减少水中的阻力。",
  皮卡丘: "脸颊两侧有储电囊，会在睡觉时慢慢积蓄电力。遇到危险时，它会释放电击保护自己。",
  超梦: "由梦幻的基因经过研究诞生，拥有极强的精神力量。它冷静而强大，常被称为传说级的人工宝可梦。",
  洛奇亚: "拥有足以掀起风暴的翅膀，因此通常栖息在深海中。它被传说为守护海洋的神秘宝可梦。",
  菊草叶: "头上的叶子会散发淡淡香气，可以安抚周围的情绪。它也会用叶子感知温度和湿度。",
};

function introForPokemon(data) {
  if (data.intro) return data.intro;
  return pokemonIntro[data.chinese_name] || `${data.chinese_name} 是来自${data.region_name || "未知地区"}的宝可梦，拥有 ${data.type_names || "未知"} 属性。它的基础能力值总和为 ${baseTotal(data)}，常见特性为 ${data.ability_names || "暂无记录"}。`;
}

function $(selector) {
  return document.querySelector(selector);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function padNo(value) {
  return String(value || 0).padStart(4, "0");
}

function spriteUrl(pokedexNo) {
  return `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${Number(pokedexNo) || 1}.png`;
}

function imageUrlForPokemon(data) {
  return data.image_url || spriteUrl(data.pokedex_no);
}

function typeNamesFromIds(data) {
  return [data.type_id_1, data.type_id_2]
    .map((id) => typeNamesById[id])
    .filter(Boolean)
    .join("/");
}

function typeIdsFromNames(typeNames) {
  const entries = Object.entries(typeNamesById);
  return String(typeNames || "")
    .split("/")
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => {
      const found = entries.find(([, typeName]) => typeName === name);
      return found ? found[0] : "";
    });
}

function abilityNamesFromIds(data) {
  return [data.ability_id_1, data.ability_id_2]
    .map((id) => abilityNamesById[id])
    .filter(Boolean)
    .join("/");
}

function abilityIdsFromNames(abilityNames) {
  const entries = Object.entries(abilityNamesById);
  return String(abilityNames || "")
    .split("/")
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => {
      const found = entries.find(([, abilityName]) => abilityName === name);
      return found ? found[0] : "";
    });
}

function typePills(typeNames) {
  const names = String(typeNames || "未知")
    .split("/")
    .map((item) => item.trim())
    .filter(Boolean);
  return names
    .map((name) => `<span class="type-pill ${typeClass[name] || "type-unknown"}">${escapeHtml(name)}</span>`)
    .join("");
}

function baseTotal(row) {
  return statNames.reduce((total, [, key]) => total + Number(row[key] || 0), 0);
}

function statRows(row) {
  return statNames
    .map(([label, key]) => {
      const value = Number(row[key] || 0);
      const width = Math.min(100, Math.max(4, Math.round((value / 160) * 100)));
      return `
        <div class="stat-row">
          <span>${label}</span>
          <div class="bar"><i style="--w:${width}%"></i></div>
          <strong>${value}</strong>
        </div>
      `;
    })
    .join("");
}

function showConsole(data) {
  $("#consoleOutput").textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  const message = typeof data === "string" ? data : (data.message || data.error || "操作完成");
  updateOverview("overviewLast", message);
  showToast(message);
}

function updateOverview(id, value) {
  const target = $(`#${id}`);
  if (target) target.textContent = value;
}

let toastTimer = null;

function showToast(message) {
  const toast = $("#toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

async function request(path, options = {}) {
  const response = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/auth/login") {
      showLogin();
    }
    throw new Error(data.error || "请求失败");
  }
  return data;
}

function showLogin(message = "") {
  $("#loginScreen").classList.remove("hidden");
  $("#loginError").textContent = message;
}

function applySession(user) {
  currentSessionUser = user;
  const isAdmin = user.role === "admin";
  document.body.classList.toggle("readonly", !isAdmin);
  $("#currentUser").textContent = `${user.display_name} · ${isAdmin ? "管理员" : "只读用户"}`;
  $("#loginScreen").classList.add("hidden");
  document.querySelectorAll(".page").forEach((item) => item.classList.remove("active"));
  $("#profiles").classList.add("active");
  document.querySelectorAll(".nav").forEach((item) => {
    item.classList.toggle("active", item.dataset.page === "profiles");
  });
  $("#title").textContent = pages.profiles;
}

async function restoreSession() {
  try {
    const data = await request("/api/auth/me");
    applySession(data.user);
    await loadHealth();
    await loadMoveOptions();
    await loadProfiles();
  } catch {
    showLogin();
  }
}

function bindAuth() {
  $("#loginForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    $("#loginError").textContent = "";
    try {
      const data = await request("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(formToPayload(event.currentTarget)),
      });
      applySession(data.user);
      showToast(data.message);
      await loadHealth();
      await loadMoveOptions();
      await loadProfiles();
    } catch (error) {
      $("#loginError").textContent = error.message;
    }
  });

  $("#logoutBtn").addEventListener("click", async () => {
    try {
      await request("/api/auth/logout", { method: "POST", body: "{}" });
    } catch {
      // The local session is cleared even if the server has already restarted.
    }
    currentSessionUser = null;
    $("#loginForm").reset();
    $("#currentUser").textContent = "未登录";
    document.body.classList.remove("readonly");
    showLogin("已退出登录");
  });
}

function formToPayload(form) {
  const payload = {};
  new FormData(form).forEach((value, key) => {
    if (value === "") {
      payload[key] = null;
    } else if (form.elements[key].type === "number") {
      payload[key] = Number(value);
    } else {
      payload[key] = value;
    }
  });
  return payload;
}

async function loadHealth() {
  const status = $("#dbStatus");
  const config = $("#dbConfig");
  try {
    const data = await request("/api/health");
    status.textContent = data.ok ? "已连接" : "连接失败";
    updateOverview("overviewDb", data.ok ? "已连接" : "连接失败");
    config.textContent = `${data.config.user}@${data.config.host}:${data.config.port}/${data.config.database}`;
    status.classList.toggle("error", !data.ok);
    if (!data.ok) showConsole(data);
  } catch (error) {
    status.textContent = "连接失败";
    updateOverview("overviewDb", "连接失败");
    status.classList.add("error");
    config.textContent = error.message;
    showConsole(error.message);
  }
}

async function loadProfiles() {
  const q = $("#searchInput").value.trim();
  const minTotal = $("#minTotalInput").value.trim();
  const query = new URLSearchParams();
  if (q) query.set("q", q);
  if (minTotal) query.set("min_total", minTotal);
  const data = await request(`/api/profile?${query.toString()}`);
  const rows = $("#profileRows");
  $("#resultCount").textContent = data.data.length;
  updateOverview("overviewPokemon", `${data.data.length} 只`);
  rows.innerHTML =
    data.data
      .map(
        (row) => `
        <article class="dex-card" data-id="${row.species_id}">
          <div class="mini-art">
            <img src="${spriteUrl(row.pokedex_no)}" alt="${escapeHtml(row.chinese_name)}" loading="lazy" />
          </div>
          <div>
            <p>#${padNo(row.pokedex_no)} · ${escapeHtml(row.region_name)}</p>
            <h3>${escapeHtml(row.chinese_name)}</h3>
            <p>${escapeHtml(row.english_name)} · 种族值 ${row.base_total}</p>
            <div class="type-row">${typePills(row.type_names)}</div>
          </div>
        </article>
      `,
      )
      .join("") || '<p class="muted">没有找到匹配的宝可梦。</p>';

  rows.querySelectorAll(".dex-card").forEach((card) => {
    card.addEventListener("click", () => loadDetail(card.dataset.id));
  });

  if (data.data.length) {
    await loadDetail(data.data[0].species_id);
  }
  showConsole({ message: "图鉴视图查询成功", count: data.data.length });
}

async function loadDetail(id) {
  const { data } = await request(`/api/pokemon/${id}`);
  document.querySelectorAll(".dex-card").forEach((card) => {
    card.classList.toggle("active", card.dataset.id === String(id));
  });
  const total = baseTotal(data);
  $("#detailPanel").classList.remove("empty");
  $("#detailPanel").innerHTML = `
    <div class="detail-screen">
      <section class="hero-zone">
        <div class="dex-no">${padNo(data.pokedex_no)}</div>
        <h3>${escapeHtml(data.chinese_name)}</h3>
        <p>${escapeHtml(data.english_name)} / ${escapeHtml(data.japanese_name)}</p>
        <div class="sprite-shell">
          <img src="${imageUrlForPokemon(data)}" alt="${escapeHtml(data.chinese_name)}" />
        </div>
        <div class="type-row">${typePills(data.type_names)}</div>
      </section>

      <section class="facts-panel">
        <div class="fact"><span>世代</span><strong>${escapeHtml(data.generation_name)}</strong></div>
        <div class="fact"><span>地区</span><strong>${escapeHtml(data.region_name)}</strong></div>
        <div class="fact"><span>身高</span><strong>${data.height_cm || "-"} cm</strong></div>
        <div class="fact"><span>体重</span><strong>${data.weight_kg || "-"} kg</strong></div>
        <div class="fact"><span>特性</span><strong>${escapeHtml(data.ability_names || "暂无")}</strong></div>
        <div class="fact"><span>种族值</span><strong>${total}</strong></div>
      </section>

      <section class="desc-panel">
        <h3>精灵简介</h3>
        <p>${escapeHtml(introForPokemon(data))}</p>
      </section>

      <section class="stats-panel">
        <h3>能力</h3>
        ${statRows(data)}
      </section>

      <section class="moves-panel">
        <h3>可学习招式</h3>
        <div class="moves">
          ${
            (data.moves || [])
              .map(
                (move) => `
                <div class="move">
                  <strong>${escapeHtml(move.move_name)}</strong><br />
                  <span>${escapeHtml(move.damage_class)} / 威力 ${move.power ?? "-"} / 命中 ${move.accuracy ?? "-"} / PP ${move.pp}</span><br />
                  <span>学习方式：${learnMethodText[move.learn_method] || escapeHtml(move.learn_method)} ${move.learn_level ? `Lv.${move.learn_level}` : "无等级要求"}</span>
                  <p>${escapeHtml(move.description || "暂无招式说明。")}</p>
                </div>
              `,
              )
              .join("") || '<p class="muted">暂无招式数据。</p>'
          }
        </div>
      </section>
    </div>
  `;
}

async function loadLogs() {
  const data = await request("/api/logs?limit=30");
  $("#logRows").innerHTML = data.data
    .map(
      (row) => `
      <tr>
        <td>${row.log_id}</td>
        <td>${escapeHtml(row.operation_type)}</td>
        <td>${escapeHtml(row.target_table)}</td>
        <td>${row.target_id ?? ""}</td>
        <td>${escapeHtml(row.message)}</td>
        <td>${escapeHtml(row.created_at)}</td>
      </tr>
    `,
    )
    .join("");
}

function moveOption(move) {
  return `<option value="${move.move_id}">${escapeHtml(move.move_name)} - move_id ${move.move_id} / ${escapeHtml(move.type_name || "")}</option>`;
}

async function loadMoveOptions(selectedMoveId = null) {
  const data = await request("/api/moves");
  moveCache = data.data;
  updateOverview("overviewMoves", `${moveCache.length} 个`);
  document.querySelectorAll(".move-select").forEach((select) => {
    const current = selectedMoveId || select.value;
    select.innerHTML = moveCache.map(moveOption).join("");
    if (current) select.value = String(current);
  });
  fillMoveEditForm($("#editMoveSelect")?.value || moveCache[0]?.move_id);
}

function fillMoveEditForm(moveId) {
  const form = $("#updateForm");
  if (!form || !moveId) return;
  const move = moveCache.find((item) => String(item.move_id) === String(moveId));
  if (!move) return;
  fillForm(form, {
    move_id: move.move_id,
    move_name: move.move_name,
    type_id: move.type_id,
    damage_class: move.damage_class,
    power: move.power,
    accuracy: move.accuracy,
    pp: move.pp,
    description: move.description,
    species_id: "",
    new_learn_level: "",
  });
}

function renderInsertPreview() {
  renderPokemonFormPreview("#addForm", "#insertPreview", "触发器校验");
}

function renderEditPreview() {
  renderPokemonFormPreview("#editForm", "#editPreview", "更新已有档案");
}

function renderPokemonFormPreview(formSelector, previewSelector, modeText) {
  const form = $(formSelector);
  if (!form) return;
  const data = formToPayload(form);
  const total = baseTotal(data);
  const previewTypes = typeNamesFromIds(data);
  const previewAbilities = abilityNamesFromIds(data);
  const previewIntro = data.intro || introForPokemon({ ...data, type_names: previewTypes, region_name: `地区ID ${data.region_id || "-"}` });
  $(previewSelector).innerHTML = `
    <div class="preview-card">
      <div class="dex-no">#${padNo(data.pokedex_no)}</div>
      <h3>${escapeHtml(data.chinese_name || "未命名")}</h3>
      <p>${escapeHtml(data.english_name || "New Pokemon")} · species_id ${data.species_id || "-"}</p>
      <div class="type-row">${typePills(previewTypes)}</div>
      <div class="sprite-shell">
        <img src="${imageUrlForPokemon(data)}" alt="${escapeHtml(data.chinese_name || "preview")}" />
      </div>
      <p class="preview-intro">${escapeHtml(previewIntro)}</p>
      <div class="preview-facts">
        <div class="preview-fact"><span>世代ID</span><strong>${data.generation_id || "-"}</strong></div>
        <div class="preview-fact"><span>地区ID</span><strong>${data.region_id || "-"}</strong></div>
        <div class="preview-fact"><span>身高</span><strong>${data.height_cm || "-"} cm</strong></div>
        <div class="preview-fact"><span>体重</span><strong>${data.weight_kg || "-"} kg</strong></div>
        <div class="preview-fact"><span>种族值</span><strong>${total}</strong></div>
        <div class="preview-fact"><span>特性</span><strong>${escapeHtml(previewAbilities || "暂未设置")}</strong></div>
        <div class="preview-fact"><span>写入方式</span><strong>${escapeHtml(modeText)}</strong></div>
      </div>
      <section class="preview-stats">
        ${statRows(data)}
      </section>
    </div>
  `;
}

function bindNavigation() {
  $("#menuToggle").addEventListener("click", () => {
    $("#navMenu").classList.toggle("open");
  });

  document.querySelectorAll(".nav").forEach((button) => {
    button.addEventListener("click", () => {
      const page = button.dataset.page;
      document.querySelectorAll(".nav").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".page").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      $(`#${page}`).classList.add("active");
      $("#title").textContent = pages[page];
      if (page === "logs") loadLogs().catch((error) => showConsole(error.message));
      if (page === "add") renderInsertPreview();
      if (page === "edit") loadEditOptions().catch((error) => showConsole(error.message));
      if (page === "update") loadMoveOptions().catch((error) => showConsole(error.message));
      if (window.innerWidth < 900) $("#navMenu").classList.remove("open");
    });
  });
}

function bindOperationTabs() {
  document.querySelectorAll(".op-tab").forEach((button) => {
    button.addEventListener("click", () => {
      const panelId = button.dataset.opPanel;
      document.querySelectorAll(".op-tab").forEach((item) => item.classList.remove("active"));
      document.querySelectorAll(".operation-panel").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      $(`#${panelId}`).classList.add("active");
    });
  });
}

function fillForm(form, data) {
  Object.entries(data).forEach(([key, value]) => {
    if (form.elements[key]) form.elements[key].value = value ?? "";
  });
}

async function loadEditOptions() {
  const select = $("#editSpeciesSelect");
  const data = await request("/api/pokemon");
  select.innerHTML = data.data
    .map((row) => `<option value="${row.species_id}">${escapeHtml(row.chinese_name)} - species_id ${row.species_id} / 全国编号 ${padNo(row.pokedex_no)}</option>`)
    .join("");
  if (data.data.length) {
    await loadEditDetail(select.value || data.data[0].species_id);
  }
}

async function loadEditDetail(id) {
  const { data } = await request(`/api/pokemon/${id}`);
  const form = $("#editForm");
  const [typeId1 = "", typeId2 = ""] = typeIdsFromNames(data.type_names);
  const [abilityId1 = "", abilityId2 = ""] = abilityIdsFromNames(data.ability_names);
  fillForm(form, {
    ...data,
    type_id_1: typeId1,
    type_id_2: typeId2,
    ability_id_1: abilityId1,
    ability_id_2: abilityId2,
    intro: introForPokemon(data),
    image_url: data.image_url || "",
  });
  renderEditPreview();
  showConsole({ message: "已读取精灵档案", species_id: data.species_id, name: data.chinese_name });
}

function bindForms() {
  $("#searchBtn").addEventListener("click", () => loadProfiles().catch((error) => showConsole(error.message)));
  $("#searchInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") loadProfiles().catch((error) => showConsole(error.message));
  });
  $("#minTotalInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") loadProfiles().catch((error) => showConsole(error.message));
  });
  $("#refreshBtn").addEventListener("click", () => {
    loadHealth();
    loadProfiles().catch((error) => showConsole(error.message));
  });

  $("#addForm").addEventListener("input", renderInsertPreview);
  $("#addForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = await request("/api/pokemon", {
        method: "POST",
        body: JSON.stringify(formToPayload(event.currentTarget)),
      });
      showConsole(data);
      await loadProfiles();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#addMoveForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const payload = formToPayload(event.currentTarget);
      const data = await request("/api/moves", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showConsole(data);
      await loadMoveOptions(payload.move_id);
      await loadLogs();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#learnMethodSelect").addEventListener("change", (event) => {
    const isMachine = event.currentTarget.value === "machine";
    $("#learnLevelInput").disabled = isMachine;
    $("#learnLevelInput").value = isMachine ? "" : ($("#learnLevelInput").value || "10");
  });
  $("#editMoveSelect").addEventListener("change", (event) => fillMoveEditForm(event.currentTarget.value));
  $("#addMoveLearningForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const data = await request("/api/operations/add-move-learning", {
        method: "POST",
        body: JSON.stringify(formToPayload(event.currentTarget)),
      });
      showConsole(data);
      await loadProfiles();
      await loadMoveOptions(formToPayload(event.currentTarget).move_id);
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#editSpeciesSelect").addEventListener("change", (event) => {
    loadEditDetail(event.currentTarget.value).catch((error) => showConsole(error.message));
  });
  $("#loadEditBtn").addEventListener("click", () => {
    loadEditDetail($("#editSpeciesSelect").value).catch((error) => showConsole(error.message));
  });
  $("#editForm").addEventListener("input", renderEditPreview);
  $("#editForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const payload = formToPayload(event.currentTarget);
      const data = await request(`/api/pokemon/${payload.species_id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showConsole(data);
      await loadProfiles();
      await loadEditOptions();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#updateForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const payload = formToPayload(event.currentTarget);
      const data = await request(`/api/moves/${payload.move_id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      if (payload.species_id && payload.new_learn_level) {
        await request("/api/operations/update-move", {
          method: "POST",
          body: JSON.stringify({
            move_id: payload.move_id,
            new_power: payload.power,
            new_pp: payload.pp,
            species_id: payload.species_id,
            new_learn_level: payload.new_learn_level,
          }),
        });
      }
      showConsole(data);
      await loadMoveOptions(payload.move_id);
      await loadLogs();
      await loadProfiles();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#deleteMoveForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = formToPayload(event.currentTarget);
    const move = moveCache.find((item) => String(item.move_id) === String(payload.move_id));
    if (!confirm(`确认删除招式「${move?.move_name || payload.move_id}」？所有精灵学习该招式的记录也会删除。`)) return;
    try {
      const data = await request("/api/operations/delete-move", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showConsole(data);
      await loadMoveOptions();
      await loadProfiles();
      await loadLogs();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#deleteForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!confirm("确认执行事务删除？该操作会删除宝可梦及关联记录。")) return;
    try {
      const data = await request("/api/operations/delete-pokemon", {
        method: "POST",
        body: JSON.stringify(formToPayload(event.currentTarget)),
      });
      showConsole(data);
      await loadProfiles();
      await loadLogs();
    } catch (error) {
      showConsole(error.message);
    }
  });

  $("#clearConsole").addEventListener("click", () => showConsole("等待操作。"));
}

function init() {
  bindAuth();
  bindNavigation();
  bindOperationTabs();
  bindForms();
  renderInsertPreview();
  renderEditPreview();
  restoreSession();
}

init();
