const API = "http://localhost:8000"; // всё идёт только через Gateway

const state = {
  access: localStorage.getItem("access"),
  refresh: localStorage.getItem("refresh"),
  user: null,
  tournamentId: null,
  mode: "sim", // sim | real
};

const $ = (id) => document.getElementById(id);

// Экранирование пользовательского текста перед вставкой в HTML
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

// ---------- уведомления ----------

let toastTimer;
function toast(text, isError = false) {
  const el = $("toast");
  el.textContent = text;
  el.className = isError ? "error" : "";
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 4000);
}

// Обёртка: любую ошибку API показываем уведомлением
const run = (fn) => async (...args) => {
  try {
    await fn(...args);
  } catch (e) {
    toast(e.message, true);
  }
};

// ---------- работа с API ----------

function setTokens(access, refresh) {
  state.access = access;
  state.refresh = refresh;
  if (access) {
    localStorage.setItem("access", access);
    localStorage.setItem("refresh", refresh);
  } else {
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
  }
}

async function tryRefresh() {
  try {
    const res = await fetch(API + "/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: state.refresh }),
    });
    if (!res.ok) throw new Error("refresh failed");
    const data = await res.json();
    setTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    setTokens(null, null);
    state.user = null;
    render();
    return false;
  }
}

const AUTH_PATHS = ["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"];

async function api(method, path, body, canRetry = true) {
  const headers = {};
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (state.access) headers["Authorization"] = "Bearer " + state.access;

  let res;
  try {
    res = await fetch(API + path, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new Error("Gateway недоступен");
  }

  // Access-токен протух: обновляем и повторяем запрос один раз
  if (res.status === 401 && canRetry && state.refresh && !AUTH_PATHS.includes(path)) {
    if (await tryRefresh()) return api(method, path, body, false);
    throw new Error("Сессия истекла, войдите снова");
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.error?.message || "Ошибка " + res.status);
  return data;
}

// ---------- вход и выход ----------

async function login(email, password) {
  const t = await api("POST", "/auth/login", { email, password });
  setTokens(t.access_token, t.refresh_token);
  state.user = await api("GET", "/auth/me");
  render();
}

async function logout() {
  try {
    if (state.refresh) await api("POST", "/auth/logout", { refresh_token: state.refresh });
  } catch { /* токен мог уже протухнуть, это не важно */ }
  setTokens(null, null);
  state.user = null;
  render();
}

function render() {
  const logged = !!state.user;
  $("auth").hidden = logged;
  $("app").hidden = !logged;
  $("userbox").hidden = !logged;
  if (logged) {
    $("whoami").textContent = `${state.user.email} (${state.user.role})`;
    run(setMode)("sim");
  }
}

// ---------- экран: список турниров ----------

const STATUS = {
  registration: "регистрация",
  in_progress: "идёт",
  finished: "завершён",
  cancelled: "отменён",
};
const badge = (s) => `<span class="badge ${esc(s)}">${esc(STATUS[s] || s)}</span>`;
const modeName = () => (state.mode === "sim" ? "simulation" : "real");

async function showTournaments() {
  state.tournamentId = null;
  const list = await api("GET", `/tournaments?mode=${modeName()}`);
  // Симуляция: любой пользователь. Реальные турниры: только организатор.
  const canCreate = state.mode === "sim" || state.user.role === "organizer";

  const createForm = canCreate
    ? `<div class="card">
         <h2>Создать турнир</h2>
         <form data-form="create-tournament">
           <input name="name" placeholder="Название" minlength="2" required>
           <select name="team_count">
             <option value="4">4 команды</option>
             <option value="8">8 команд</option>
             <option value="16">16 команд</option>
           </select>
           <select name="best_of">
             <option value="1">BO1</option>
             <option value="3" selected>BO3</option>
           </select>
           <select name="format">
             <option value="single">Одна сетка</option>
             <option value="double">Верхняя и нижняя сетка</option>
           </select>
           <button type="submit">Создать</button>
         </form>
       </div>`
    : `<div class="card"><p>Реальные турниры создаёт организатор.</p></div>`;

  const rows = list
    .map(
      (t) => `<tr>
        <td>${esc(t.name)}</td>
        <td>${badge(t.status)}</td>
        <td>${t.teams.length}/${t.team_count}</td>
        <td>BO${t.best_of}</td>
        <td><button data-act="open-tournament" data-id="${t.id}">Открыть</button></td>
      </tr>`
    )
    .join("");

  $("view").innerHTML = `
    ${createForm}
    <div class="card">
      <h2>Турниры</h2>
      ${list.length
        ? `<table>
             <tr><th>Название</th><th>Статус</th><th>Команды</th><th>Формат</th><th></th></tr>
             ${rows}
           </table>`
        : "<p>Пока нет турниров.</p>"}
    </div>`;
}

// ---------- экран: один турнир ----------

const roundTitle = (r, total) =>
  r === total ? "Финал" : r === total - 1 ? "Полуфинал" : `Раунд ${r}`;

function slotHtml(s, canPlay, t) {
  const row = (name, score, id) =>
    `<div class="team ${s.winner_id && s.winner_id === id ? "win" : ""}">
       <span>${esc(name ?? "—")}</span><b>${score ?? ""}</b>
     </div>`;

  let action = "";
  if (canPlay && !s.match_id && s.team1_id && s.team2_id) {
    if (t.mode === "real") {
      const max = t.best_of === 1 ? 1 : 2;
      action = `<form class="score-form" data-form="slot-result" data-slot="${s.id}">
        <input type="number" name="team1_score" min="0" max="${max}" value="0" required>
        <span>:</span>
        <input type="number" name="team2_score" min="0" max="${max}" value="0" required>
        <button type="submit">Записать</button>
      </form>`;
    } else {
      action = `<button data-act="play-slot" data-slot="${s.id}">Играть</button>`;
    }
  }
  return `<div class="slot">
    ${row(s.team1_name, s.team1_score, s.team1_id)}
    ${row(s.team2_name, s.team2_score, s.team2_id)}
    ${action}
  </div>`;
}

function bracketColumns(slots, canPlay, t, titleFn) {
  const total = Math.max(...slots.map((s) => s.round_number));
  let columns = "";
  for (let r = 1; r <= total; r++) {
    const inRound = slots.filter((s) => s.round_number === r);
    columns += `<div class="round">
      <h3>${titleFn(r, total)}</h3>
      ${inRound.map((s) => slotHtml(s, canPlay, t)).join("")}
    </div>`;
  }
  return `<div class="bracket">${columns}</div>`;
}


async function showTournament(id) {
  const t = await api("GET", `/tournaments/${id}`);
  state.tournamentId = id;
  // Играть и запускать может создатель турнира
  const isOwner = t.organizer_id === state.user.id;
  const isReal = t.mode === "real";

  let html = `
    <p><button class="secondary" data-act="nav-tournaments">← К списку</button></p>
    <div class="card">
      <h2>${esc(t.name)}</h2>
      <p>${badge(t.status)} ${isReal ? "реальные игроки" : "симуляция"} ·
         ${t.format === "double" ? "верхняя и нижняя сетка" : "одна сетка"} ··
         Команды: ${t.teams.length}/${t.team_count}, формат BO${t.best_of}</p>
    </div>`;

  if (t.status === "registration") {
    const mine = await api("GET", `/teams?owner_id=${state.user.id}&mode=${t.mode}`);
    const registered = (x) => t.teams.some((r) => r.team_id === x.id);
    // В реальном турнире одна команда на пользователя, в симуляции любое число
    const alreadyIn = isReal && mine.some(registered);
    const free = mine.filter((x) => x.members.length === 6 && !registered(x));

    html += `<div class="card"><h2>Участники</h2>
      ${t.teams.length ? "<ul>" + t.teams.map((x) => `<li>${esc(x.team_name)}</li>`).join("") + "</ul>" : "<p>Пока никого.</p>"}
    </div>`;

    let regBlock;
    if (alreadyIn) {
      regBlock = "<p>Вы уже зарегистрировали команду в этом турнире.</p>";
    } else if (free.length) {
      regBlock = `<form data-form="register-team">
             <select name="team_id">
               ${free.map((x) => `<option value="${x.id}">${esc(x.name)}</option>`).join("")}
             </select>
             <button type="submit">Зарегистрировать</button>
           </form>`;
    } else {
      regBlock = `<p>Нет подходящих команд (нужна полная ${isReal ? "реальная" : "симуляционная"} команда: 5 игроков и тренер).</p>`;
    }
    html += `<div class="card"><h2>Зарегистрировать свою команду</h2>${regBlock}</div>`;

    if (isOwner) {
      html += `<div class="actions">
        <button data-act="start">Запустить турнир</button>
      </div>`;
    }
   } else {
    const b = await api("GET", `/tournaments/${id}/bracket`);
    const canPlay = isOwner && t.status === "in_progress";
    const isDouble = t.format === "double";
    const part = (name) => b.slots.filter((s) => s.bracket === name);

    if (b.champion_name) {
      html += `<div class="champion">🏆 Чемпион: <b>${esc(b.champion_name)}</b></div>`;
    }
    // «Сыграть раунд» есть только у симуляции; в реальном турнире счёт вводится вручную
    if (canPlay && !isReal) {
      html += `<div class="actions"><button data-act="play-round">${
        isDouble ? "Сыграть все доступные матчи" : "Сыграть раунд"
      }</button></div>`;
    }

    if (isDouble) {
      html += `<div class="card"><h2>Верхняя сетка</h2>${bracketColumns(
        part("upper"), canPlay, t,
        (r, total) => (r === total ? "Финал верхней сетки" : `Раунд ${r}`)
      )}</div>`;
      html += `<div class="card"><h2>Нижняя сетка</h2>${bracketColumns(
        part("lower"), canPlay, t, (r) => `Раунд ${r}`
      )}</div>`;
      html += `<div class="card"><h2>Гранд-финал</h2>${bracketColumns(
        part("grand_final"), canPlay, t, () => "Гранд-финал"
      )}</div>`;
    } else {
      html += `<div class="card"><h2>Сетка</h2>${bracketColumns(
        part("upper"), canPlay, t, roundTitle
      )}</div>`;
    }

    const st = await api("GET", `/tournaments/${id}/standings`);
    html += `<div class="card"><h2>Итоговая таблица</h2>
      <table>
        <tr><th>Место</th><th>Команда</th>${isDouble ? "<th>Матчей</th>" : "<th>Дошла до раунда</th>"}<th>Победы</th><th>Поражения</th></tr>
        ${st.map((r) => `<tr>
          <td>${r.place}</td>
          <td>${esc(r.team_name)}${r.is_champion ? " 🏆" : ""}</td>
          <td>${isDouble ? r.matches_played : r.reached_round}</td><td>${r.wins}</td><td>${r.losses}</td>
        </tr>`).join("")}
      </table>
    </div>`;
  }

  $("view").innerHTML = html;
}

// ---------- экран: мои команды ----------

async function showTeams() {
  state.tournamentId = null;
    const teams = await api("GET", `/teams?owner_id=${state.user.id}&mode=simulation`);

  const cards = teams
    .map((team) => {
      const members = team.members
        .map(
          (m) => `<div class="member">
            <span class="name">${esc(m.nickname)} (${m.role === "coach" ? "тренер" : "игрок"})</span>
            <span class="stats">mech ${m.mechanics} · lane ${m.laning} · tf ${m.teamfight} · sense ${m.game_sense} · team ${m.teamwork}</span>
            <button class="danger" data-act="delete-member" data-team="${team.id}" data-member="${m.id}">Удалить</button>
          </div>`
        )
        .join("");

      const addForm =
        team.members.length < 6
          ? `<form data-form="add-member" data-team="${team.id}">
               <input name="nickname" placeholder="Ник" required>
               <select name="role">
                 <option value="player">игрок</option>
                 <option value="coach">тренер</option>
               </select>
               ${["mechanics", "laning", "teamfight", "game_sense", "teamwork"]
                 .map((s) => `<input class="stat" type="number" name="${s}" min="1" max="100" value="50" title="${s}" required>`)
                 .join("")}
               <button type="submit">Добавить</button>
             </form>`
          : "";

      return `<div class="card">
        <h2>${esc(team.name)} <small>(${team.members.length}/6)</small></h2>
        ${members || "<p>Участников пока нет.</p>"}
        ${addForm}
        <div class="actions">
          <button class="secondary" data-act="power" data-id="${team.id}">Показать силу</button>
          <span id="power-${team.id}"></span>
        </div>
      </div>`;
    })
    .join("");

  $("view").innerHTML = `
    <div class="card">
      <h2>Создать команду</h2>
      <form data-form="create-team">
        <input name="name" placeholder="Название команды" minlength="2" required>
        <button type="submit">Создать</button>
      </form>
    </div>
    ${cards || "<p>У вас пока нет команд.</p>"}`;
}


// ---------- режимы и профиль ----------

function renderNav() {
  const sim = state.mode === "sim";
  $("modes").innerHTML = `
    <button class="${sim ? "" : "secondary"}" data-act="mode-sim">Симуляция</button>
    <button class="${sim ? "secondary" : ""}" data-act="mode-real">Реальные игроки</button>`;
  $("subnav").innerHTML = sim
    ? `<button class="secondary" data-act="nav-tournaments">Турниры</button>
       <button class="secondary" data-act="nav-teams">Мои команды</button>`
    : `<button class="secondary" data-act="nav-profile">Мой профиль</button>
       <button class="secondary" data-act="nav-real-team">Моя команда</button>
       <button class="secondary" data-act="nav-tournaments">Турниры</button>`;
}

async function setMode(mode) {
  state.mode = mode;
  renderNav();
  if (mode === "sim") await showTournaments();
  else await showProfile();
}

function memberRow(m, kickTeamId) {
  const img = m.user_id
    ? `<img class="avatar-sm" src="${API}/auth/users/${m.user_id}/avatar" alt="" onerror="this.style.visibility='hidden'">`
    : "";
  const kick = kickTeamId
    ? `<button class="danger" data-act="kick-member" data-team="${kickTeamId}" data-member="${m.id}">Исключить</button>`
    : "";
  return `<div class="member">
    ${img}
    <span class="name">${esc(m.nickname)} (${m.role === "coach" ? "тренер" : "игрок"})</span>
    <span class="stats"></span>
    ${kick}
  </div>`;
}

async function showProfile() {
  const u = state.user;
  const [teams, invites] = await Promise.all([
    api("GET", `/teams?member_id=${u.id}&mode=real`),
    api("GET", "/invitations/mine"),
  ]);

  const avatar = u.has_avatar
    ? `<img class="avatar" src="${API}/auth/users/${u.id}/avatar?v=${Date.now()}" alt="Фото">`
    : `<div class="avatar placeholder">?</div>`;

  const teamsHtml = teams.length
    ? teams
        .map((t) => {
          const me = t.members.find((m) => m.user_id === u.id);
          const leave = me
            ? `<button class="danger" data-act="leave-team" data-team="${t.id}" data-member="${me.id}">Покинуть команду</button>`
            : "";
          return `<div class="card-inner">
            <h3>${esc(t.name)} <small>(${t.members.length}/6)</small></h3>
            ${t.members.map((m) => memberRow(m, null)).join("")}
            <div class="actions">${leave}</div>
          </div>`;
        })
        .join("")
    : "<p>Вы пока не состоите в команде.</p>";

  const invitesHtml = invites.length
    ? invites
        .map(
          (i) => `<div class="member">
            <span class="name">${esc(i.team_name)}</span>
            <span class="stats">роль: ${i.role === "coach" ? "тренер" : "игрок"}</span>
            <button data-act="accept-invite" data-id="${i.id}">Принять</button>
            <button class="secondary" data-act="decline-invite" data-id="${i.id}">Отклонить</button>
          </div>`
        )
        .join("")
    : "<p>Нет приглашений.</p>";

  $("view").innerHTML = `
    <div class="card profile">
      ${avatar}
      <div>
        <h2>${esc(u.nickname || "Ник не задан")}</h2>
        <p>${esc(u.email)} · ${esc(u.role)}</p>
      </div>
    </div>
    <div class="card">
      <h2>Приглашения</h2>
      ${u.nickname ? "" : "<p>Задайте ник: по нему вас смогут пригласить.</p>"}
      ${invitesHtml}
    </div>
    <div class="card">
      <h2>Моя команда</h2>
      ${teamsHtml}
    </div>
    <div class="card">
      <h2>Ник</h2>
      <form data-form="save-nickname">
        <input name="nickname" value="${esc(u.nickname || "")}"
               placeholder="3-30 символов: латиница, цифры, _ . -"
               pattern="[A-Za-z0-9_.-]{3,30}" required>
        <button type="submit">Сохранить</button>
      </form>
    </div>
    <div class="card">
      <h2>Фото</h2>
      <form data-form="upload-avatar">
        <input type="file" name="file" accept="image/png,image/jpeg" required>
        <button type="submit">Загрузить</button>
      </form>
      <p>JPEG или PNG, до 1 МБ.</p>
    </div>`;
}

async function showRealTeam() {
  const teams = await api("GET", `/teams?owner_id=${state.user.id}&mode=real`);

  if (!teams.length) {
    $("view").innerHTML = `
      <div class="card">
        <h2>Создать команду</h2>
        <p>Вы станете капитаном и сможете приглашать игроков по нику.</p>
        <form data-form="create-real-team">
          <input name="name" placeholder="Название команды" minlength="2" required>
          <button type="submit">Создать</button>
        </form>
      </div>`;
    return;
  }

  let html = "";
  for (const t of teams) {
    const invs = await api("GET", `/teams/${t.id}/invitations`);
    const inviteForm =
      t.members.length < 6
        ? `<form data-form="invite" data-team="${t.id}">
             <input name="nickname" placeholder="Ник игрока" pattern="[A-Za-z0-9_.-]{3,30}" required>
             <select name="role">
               <option value="player">игрок</option>
               <option value="coach">тренер</option>
             </select>
             <button type="submit">Пригласить</button>
           </form>`
        : "<p>Команда укомплектована.</p>";

    html += `<div class="card">
      <h2>${esc(t.name)} <small>(${t.members.length}/6)</small></h2>
      ${t.members.length ? t.members.map((m) => memberRow(m, t.id)).join("") : "<p>Пока никого.</p>"}
      <div class="card-inner">
        <h3>Отправленные приглашения</h3>
        ${invs.length
          ? invs.map((i) => `<div class="member"><span class="name">${esc(i.nickname)}</span><span class="stats">${i.role === "coach" ? "тренер" : "игрок"}, ожидает ответа</span></div>`).join("")
          : "<p>Нет активных приглашений.</p>"}
      </div>
      <div class="card-inner">${inviteForm}</div>
    </div>`;
  }
  $("view").innerHTML = html;
}



// ---------- обработчики кликов ----------

const actions = {
  "nav-tournaments": () => showTournaments(),
  "nav-teams": () => showTeams(),
  "mode-sim": () => setMode("sim"),
  "mode-real": () => setMode("real"),
  "nav-profile": () => showProfile(),
  logout: () => logout(),
  "open-tournament": (d) => showTournament(d.id),

  "nav-real-team": () => showRealTeam(),
  "accept-invite": async (d) => {
    await api("POST", `/invitations/${d.id}/accept`);
    toast("Вы в команде");
    await showProfile();
  },
  "decline-invite": async (d) => {
    await api("POST", `/invitations/${d.id}/decline`);
    await showProfile();
  },
  "kick-member": async (d) => {
    await api("DELETE", `/teams/${d.team}/members/${d.member}`);
    await showRealTeam();
  },
  "leave-team": async (d) => {
    await api("DELETE", `/teams/${d.team}/members/${d.member}`);
    toast("Вы покинули команду");
    await showProfile();
  },

  start: async () => {
    await api("POST", `/tournaments/${state.tournamentId}/start`);
    toast("Турнир запущен");
    await showTournament(state.tournamentId);
  },
  "play-slot": async (d) => {
    await api("POST", `/tournaments/${state.tournamentId}/slots/${d.slot}/play`);
    await showTournament(state.tournamentId);
  },
  "play-round": async () => {
    await api("POST", `/tournaments/${state.tournamentId}/play-round`);
    await showTournament(state.tournamentId);
  },

  "delete-member": async (d) => {
    await api("DELETE", `/teams/${d.team}/members/${d.member}`);
    await showTeams();
  },
  power: async (d) => {
    const p = await api("GET", `/teams/${d.id}/power`);
    $(`power-${d.id}`).textContent = `Сила команды: ${p.team_power}`;
  },
};

document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-act]");
  if (!el || !actions[el.dataset.act]) return;
  run(actions[el.dataset.act])(el.dataset);
});

// ---------- обработчики форм ----------

const forms = {

  "create-real-team": async (f) => {
    await api("POST", "/teams", { name: f.name, mode: "real" });
    await showRealTeam();
  },
  invite: async (f, form) => {
    await api("POST", `/teams/${form.dataset.team}/invitations`, {
      nickname: f.nickname,
      role: f.role,
    });
    toast("Приглашение отправлено");
    await showRealTeam();
  },

  login: async (f) => {
    await login(f.email, f.password);
  },
    "save-nickname": async (f) => {
    state.user = await api("PUT", "/auth/me/profile", { nickname: f.nickname });
    toast("Ник сохранён");
    await showProfile();
  },
  "upload-avatar": async (f, form) => {
    const file = form.elements.file.files[0];
    if (!file) throw new Error("Выберите файл");
    const fd = new FormData();
    fd.append("file", file);
    state.user = await api("PUT", "/auth/me/avatar", fd);
    toast("Фото загружено");
    await showProfile();
  },



  register: async (f) => {
    const body = { email: f.email, password: f.password };
    if (f.organizer_code) body.organizer_code = f.organizer_code;
    await api("POST", "/auth/register", body);
    await login(f.email, f.password);
    toast("Регистрация прошла успешно");
  },
    "create-tournament": async (f) => {
    const t = await api("POST", "/tournaments", {
      name: f.name,
      team_count: Number(f.team_count),
      best_of: Number(f.best_of),
      format: f.format,
      mode: modeName(),
    });
    await showTournament(t.id);
  },
  "slot-result": async (f, form) => {
    await api(
      "POST",
      `/tournaments/${state.tournamentId}/slots/${form.dataset.slot}/result`,
      { team1_score: Number(f.team1_score), team2_score: Number(f.team2_score) }
    );
    await showTournament(state.tournamentId);
  },
  "register-team": async (f) => {
    await api("POST", `/tournaments/${state.tournamentId}/teams`, { team_id: f.team_id });
    toast("Команда зарегистрирована");
    await showTournament(state.tournamentId);
  },
  "create-team": async (f) => {
    await api("POST", "/teams", { name: f.name });
    await showTeams();
  },
  "add-member": async (f, form) => {
    await api("POST", `/teams/${form.dataset.team}/members`, {
      nickname: f.nickname,
      role: f.role,
      mechanics: Number(f.mechanics),
      laning: Number(f.laning),
      teamfight: Number(f.teamfight),
      game_sense: Number(f.game_sense),
      teamwork: Number(f.teamwork),
    });
    await showTeams();
  },
};

document.addEventListener("submit", (e) => {
  const form = e.target;
  const handler = forms[form.dataset.form];
  if (!handler) return;
  e.preventDefault();
  run(handler)(Object.fromEntries(new FormData(form)), form);
});

// ---------- старт ----------

(async function init() {
  if (state.access) {
    try {
      state.user = await api("GET", "/auth/me");
    } catch {
      setTokens(null, null);
    }
  }
  render();
})();