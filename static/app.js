const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const state = { articles: [], categories: [], users: [], roles: [], user: null, activeArticle: null, searchTimer: null, adminView: false, page: "articles" };
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const dateLabel = value => value ? new Date(value).toLocaleDateString("ro-RO", { day:"numeric", month:"short", year:"numeric" }) : "în lucru";
const toast = message => { const box = $("#toast"); box.textContent = message; box.classList.add("show"); clearTimeout(toast.timer); toast.timer = setTimeout(() => box.classList.remove("show"), 2600); };

const role = () => state.user?.role || null;
const isAdmin = () => role() === "administrator";
const isStaff = () => role() === "administrator" || role() === "editor";

async function api(url, options = {}) {
  const response = await fetch(url, { credentials: "same-origin", ...options, headers: { "Content-Type":"application/json", ...(options.headers || {}) } });
  const data = await response.json().catch(() => ({}));
  if (response.status === 401 && state.user && !url.startsWith("/api/auth/")) { state.user = null; renderAuth(); }
  if (!response.ok) throw new Error(data.error || "Cererea nu a putut fi procesată.");
  return data;
}

// ------------------------------------------------------------------ autentificare
function renderAuth() {
  const area = $("#auth-area");
  if (state.user) {
    area.innerHTML = `<span class="user-chip"><i class="online-dot"></i>${esc(state.user.display_name)}<b class="role-badge role-${esc(state.user.role)}">${esc(state.user.role)}</b></span><button class="button button-quiet small-button" id="logout-button">Ieșire</button>`;
    $("#logout-button").addEventListener("click", logout);
  } else {
    area.innerHTML = `<button class="button button-accent small-button" id="login-open">Autentificare</button>`;
    $("#login-open").addEventListener("click", () => openLogin());
  }
  $("#editorial-link").classList.toggle("hidden", !isStaff());
  $$(".admin-only").forEach(el => el.classList.toggle("hidden", !isAdmin()));
  $("#admin-intro").textContent = isAdmin()
    ? "Ești administrator: gestionezi tot conținutul, categoriile și conturile utilizatorilor."
    : "Ești editor: scrii și editezi articolele tale, gestionezi categoriile și moderezi comentariile.";
  // dacă utilizatorul a pierdut drepturile, îl scoatem din zona protejată
  const needsStaff = state.adminView || ["admin", "categories", "model", "users", "reports"].includes(state.page);
  if ((needsStaff && !isStaff()) || (state.page === "users" && !isAdmin())) {
    $("#category-filter").value = "";
    switchPage("articles", false);
  }
}

function openLogin(message = "") {
  showLoginForm(true);
  $("#login-error").textContent = message;
  $("#login-error").classList.toggle("hidden", !message);
  if (!$("#login-dialog").open) $("#login-dialog").showModal();
}

function showLoginForm(login) {
  $("#login-form").classList.toggle("hidden", !login);
  $("#register-form").classList.toggle("hidden", login);
  $("#register-error").classList.add("hidden");
}

async function login(event) {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(event.currentTarget));
  try {
    const data = await api("/api/auth/login", { method:"POST", body:JSON.stringify(body) });
    await afterAuth(data.user, `Bine ai venit, ${data.user.display_name}!`);
  } catch (error) {
    $("#login-error").textContent = error.message; $("#login-error").classList.remove("hidden");
  }
}

async function register(event) {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(event.currentTarget));
  try {
    const data = await api("/api/auth/register", { method:"POST", body:JSON.stringify(body) });
    await afterAuth(data.user, "Contul a fost creat. Ești autentificat ca cititor.");
  } catch (error) {
    $("#register-error").textContent = error.message; $("#register-error").classList.remove("hidden");
  }
}

async function afterAuth(user, message) {
  state.user = user;
  $("#login-form").reset(); $("#register-form").reset();
  $("#login-dialog").close();
  renderAuth();
  await refresh();
  if ($("#detail-dialog").open) await showArticleDetail();
  toast(message);
}

async function logout() {
  try { await api("/api/auth/logout", { method:"POST", body:"{}" }); } catch (error) { /* sesiunea poate fi deja expirată */ }
  state.user = null;
  renderAuth();
  await refresh().catch(error => toast(error.message));
  toast("Te-ai deconectat.");
}

// ------------------------------------------------------------------ articole și categorii
async function refresh() {
  const query = new URLSearchParams();
  if ($("#search").value.trim()) query.set("q", $("#search").value.trim());
  if ($("#category-filter").value) query.set("category", $("#category-filter").value);
  if (state.adminView && isStaff()) query.set("all", "1");
  const [articles, categories, metrics] = await Promise.all([
    api(`/api/articles?${query}`), api("/api/categories"), api("/api/metrics")
  ]);
  state.articles = articles; state.categories = categories;
  renderArticles(); renderCategories(); renderFilters();
  const counts = { article:"articles", category:"categories", comment:"comments", reaction:"reactions", roles:"roles", users:"users", sessions:"sessions", tags:"tags" };
  Object.entries(counts).forEach(([id, key]) => { const el = $(`#schema-${id}-count`); if (el) el.textContent = `${metrics[key]} rânduri`; });
  if (state.page === "users" && isAdmin()) await loadUsers();
}

function renderArticles() {
  const grid = $("#article-grid");
  grid.innerHTML = state.articles.map((article, index) => `
    <article class="article-card">
      <div class="article-art"><span class="sport-label">${esc(article.category)}</span><span class="art-number">0${(index % 6) + 1}</span><span class="status-badge ${article.status === "draft" ? "draft" : ""}">${article.status === "draft" ? "Ciornă" : "Publicat"}</span></div>
      <div class="article-body">
        <div class="article-meta"><span>${esc(article.author)}</span><span>${dateLabel(article.published_at || article.created_at)}</span></div>
        <h3>${esc(article.title)}</h3><p class="summary">${esc(article.summary)}</p>
        <div class="tag-row">${article.tags.map(tag => `<span class="tag">#${esc(tag)}</span>`).join("")}</div>
        <div class="card-footer"><div class="card-stats"><span>◌ ${article.comment_count} comentarii</span><span>♡ ${article.reaction_count}</span></div><div class="admin-actions"><button data-view="${article.article_id}">Citește</button>${state.adminView && article.can_edit ? `<button data-edit="${article.article_id}">Editează</button><button data-delete="${article.article_id}">Șterge</button>` : ""}</div></div>
      </div>
    </article>`).join("");
  $("#empty-articles").classList.toggle("hidden", state.articles.length > 0);
  $$('[data-view]').forEach(button => button.addEventListener("click", () => openArticle(Number(button.dataset.view))));
  $$('[data-edit]').forEach(button => button.addEventListener("click", () => editArticle(Number(button.dataset.edit))));
  $$('[data-delete]').forEach(button => button.addEventListener("click", () => deleteArticle(Number(button.dataset.delete))));
}

function renderFilters() {
  const filter = $("#category-filter"), previous = filter.value;
  filter.innerHTML = `<option value="">Toate categoriile</option>${state.categories.map(c => `<option value="${c.category_id}">${esc(c.name)}</option>`).join("")}`;
  if (state.categories.some(c => String(c.category_id) === previous)) filter.value = previous;
  const select = $("#article-category"), old = select.value;
  select.innerHTML = state.categories.map(c => `<option value="${c.category_id}">${esc(c.name)}</option>`).join("");
  if (state.categories.some(c => String(c.category_id) === old)) select.value = old;
}

function renderCategories() {
  const canManage = state.adminView && isStaff();
  $("#category-list").innerHTML = state.categories.map(category => `
    <article class="category-row"><div><h3>${esc(category.name)}</h3><p>${esc(category.description || "Fără descriere")}</p></div><span class="category-count">${category.article_count} articole</span>${canManage ? `<div class="admin-actions"><button data-category-edit="${category.category_id}">Editează</button><button data-category-delete="${category.category_id}">Șterge</button></div>` : ""}</article>`).join("");
  $$('[data-category-edit]').forEach(button => button.addEventListener("click", () => editCategory(Number(button.dataset.categoryEdit))));
  $$('[data-category-delete]').forEach(button => button.addEventListener("click", () => deleteCategory(Number(button.dataset.categoryDelete))));
}

function openArticle(id) {
  state.activeArticle = id;
  showArticleDetail().catch(error => toast(error.message));
}

async function showArticleDetail() {
  const data = await api(`/api/articles/${state.activeArticle}`);
  const article = data.article;
  const commentBox = state.user
    ? `<form class="comment-form" id="comment-form"><input name="body" placeholder="Scrie un comentariu ca ${esc(state.user.display_name)}..." maxlength="2000" required><button class="button button-dark">Trimite</button></form>`
    : `<div class="login-hint">Autentifică-te ca să comentezi și să reacționezi. <button class="text-button" id="detail-login">Autentificare</button></div>`;
  $("#article-detail").innerHTML = `
    <div class="detail-top"><div class="dialog-heading"><div class="eyebrow">${esc(article.category)} · ${article.status === "draft" ? "CIORNĂ" : "ARTICOL PUBLICAT"}</div><button class="icon-button" data-close="detail-dialog" aria-label="Închide">×</button></div><h2>${esc(article.title)}</h2><p>${esc(article.summary)}</p><p style="margin-top:12px;font-size:10px">De ${esc(article.author)} · ${dateLabel(article.published_at || article.created_at)}</p></div>
    <div class="detail-content">${esc(article.content)}</div>
    <div class="detail-actions"><div class="card-stats"><span>♡ ${article.reaction_count} reacții</span><span>◌ ${article.comment_count} comentarii</span></div><button class="button ${data.reacted ? "button-accent" : "button-quiet"}" id="react-button">${data.reacted ? "♥ Apreciat" : "♡ Apreciază"}</button></div>
    <section class="comment-section"><h3>Discuția articolului</h3>${commentBox}<div id="comments">${data.comments.map(comment => `<article class="comment-item"><div><strong>${esc(comment.author)}</strong><small> · ${dateLabel(comment.created_at)}</small><p>${esc(comment.body)}</p></div><div class="comment-buttons">${comment.can_edit ? `<button data-comment-edit="${comment.comment_id}">Editează</button>` : ""}${comment.can_delete ? `<button data-comment-delete="${comment.comment_id}">${comment.can_edit ? "Șterge" : "Șterge (moderare)"}</button>` : ""}</div></article>`).join("") || `<p class="summary">Încă nu există comentarii.</p>`}</div></section>`;
  $$("[data-close='detail-dialog']").forEach(btn => btn.addEventListener("click", () => $("#detail-dialog").close()));
  $("#comment-form")?.addEventListener("submit", addComment);
  $("#detail-login")?.addEventListener("click", () => openLogin());
  $("#react-button").addEventListener("click", toggleReaction);
  $$('[data-comment-edit]').forEach(btn => btn.addEventListener("click", () => editComment(Number(btn.dataset.commentEdit))));
  $$('[data-comment-delete]').forEach(btn => btn.addEventListener("click", () => deleteComment(Number(btn.dataset.commentDelete))));
  if (!$("#detail-dialog").open) $("#detail-dialog").showModal();
}

function showArticleForm(article = null) {
  if (!state.categories.length) return toast("Adaugă întâi o categorie.");
  const form = $("#article-form"); form.reset(); renderFilters();
  form.elements.article_id.value = article?.article_id || "";
  form.elements.title.value = article?.title || "";
  form.elements.summary.value = article?.summary || "";
  form.elements.content.value = article?.content || "";
  form.elements.status.value = article?.status || "draft";
  form.elements.tags.value = article?.tags?.join(", ") || "";
  if (article) $("#article-category").value = String(article.category_id);
  $("#article-dialog-title").textContent = article ? "Editează articolul" : "Articol nou";
  $("#article-dialog").showModal();
}

async function editArticle(id) {
  // Lista nu mai conține textul complet (etapa 4), așa că formularul îl cere separat.
  const article = (await api(`/api/articles/${id}`)).article;
  showArticleForm(article);
}

async function saveArticle(event) {
  event.preventDefault();
  const form = event.currentTarget, id = form.elements.article_id.value;
  const body = Object.fromEntries(new FormData(form));
  try {
    await api(id ? `/api/articles/${id}` : "/api/articles", { method:id ? "PUT" : "POST", body:JSON.stringify(body) });
    $("#article-dialog").close(); await refresh(); toast(id ? "Articolul a fost actualizat." : "Articolul a fost creat.");
  } catch (error) { toast(error.message); }
}

async function deleteArticle(id) {
  const article = state.articles.find(item => item.article_id === id);
  if (!confirm(`Ștergi articolul „${article?.title || ""}”?`)) return;
  try { await api(`/api/articles/${id}`, { method:"DELETE" }); await refresh(); toast("Articolul a fost șters."); }
  catch (error) { toast(error.message); }
}

function showCategoryForm(category = null) {
  const form = $("#category-form"); form.reset();
  form.elements.category_id.value = category?.category_id || "";
  form.elements.name.value = category?.name || "";
  form.elements.description.value = category?.description || "";
  $("#category-dialog-title").textContent = category ? "Editează categoria" : "Categorie nouă";
  $("#category-dialog").showModal();
}

function editCategory(id) { showCategoryForm(state.categories.find(category => category.category_id === id)); }

async function saveCategory(event) {
  event.preventDefault();
  const form = event.currentTarget, id = form.elements.category_id.value;
  const body = Object.fromEntries(new FormData(form));
  try {
    await api(id ? `/api/categories/${id}` : "/api/categories", { method:id ? "PUT" : "POST", body:JSON.stringify(body) });
    $("#category-dialog").close(); await refresh(); toast(id ? "Categoria a fost actualizată." : "Categoria a fost creată.");
  } catch (error) { toast(error.message); }
}

async function deleteCategory(id) {
  const category = state.categories.find(item => item.category_id === id);
  if (!confirm(`Ștergi categoria „${category?.name || ""}”?`)) return;
  try { await api(`/api/categories/${id}`, { method:"DELETE" }); await refresh(); toast("Categoria a fost ștearsă."); }
  catch (error) { toast(error.message); }
}

async function addComment(event) {
  event.preventDefault();
  const body = new FormData(event.currentTarget).get("body");
  try { await api(`/api/articles/${state.activeArticle}/comments`, { method:"POST", body:JSON.stringify({body}) }); await refresh(); await showArticleDetail(); toast("Comentariul a fost adăugat."); }
  catch (error) { toast(error.message); }
}

async function editComment(id) {
  const current = $(`[data-comment-edit='${id}']`).closest(".comment-item").querySelector("p").textContent;
  const body = prompt("Modifică textul comentariului:", current);
  if (body === null || !body.trim()) return;
  try { await api(`/api/comments/${id}`, { method:"PUT", body:JSON.stringify({body}) }); await refresh(); await showArticleDetail(); toast("Comentariul a fost modificat."); }
  catch (error) { toast(error.message); }
}

async function deleteComment(id) {
  if (!confirm("Ștergi acest comentariu?")) return;
  try { await api(`/api/comments/${id}`, { method:"DELETE" }); await refresh(); await showArticleDetail(); toast("Comentariul a fost șters."); }
  catch (error) { toast(error.message); }
}

async function toggleReaction() {
  if (!state.user) return openLogin("Autentifică-te ca să poți aprecia articolul.");
  try { const result = await api(`/api/articles/${state.activeArticle}/reactions`, { method:"POST", body:JSON.stringify({kind:"like"}) }); await refresh(); await showArticleDetail(); toast(result.active ? "Reacție adăugată." : "Reacție retrasă."); }
  catch (error) { toast(error.message); }
}

// ------------------------------------------------------------------ utilizatori (administrator)
async function loadUsers() {
  const [users, roles] = await Promise.all([api("/api/users"), api("/api/roles")]);
  state.users = users; state.roles = roles;
  $("#users-body").innerHTML = users.map(user => `
    <tr class="${user.is_active ? "" : "inactive"}">
      <td><strong>${esc(user.display_name)}</strong>${user.user_id === state.user.user_id ? ' <small>(tu)</small>' : ""}</td>
      <td>${esc(user.email)}</td>
      <td><b class="role-badge role-${esc(user.role)}">${esc(user.role)}</b></td>
      <td>${user.is_active ? "Activ" : "Dezactivat"}</td>
      <td>${user.article_count} articole · ${user.comment_count} comentarii</td>
      <td class="admin-actions"><button data-user-edit="${user.user_id}">Editează</button>${user.user_id === state.user.user_id ? "" : `<button data-user-delete="${user.user_id}">Șterge</button>`}</td>
    </tr>`).join("");
  $("#user-role").innerHTML = roles.map(r => `<option value="${r.role_id}">${esc(r.name)}</option>`).join("");
  $$('[data-user-edit]').forEach(btn => btn.addEventListener("click", () => showUserForm(state.users.find(u => u.user_id === Number(btn.dataset.userEdit)))));
  $$('[data-user-delete]').forEach(btn => btn.addEventListener("click", () => deleteUser(Number(btn.dataset.userDelete))));
}

function showUserForm(user = null) {
  const form = $("#user-form"); form.reset();
  form.elements.user_id.value = user?.user_id || "";
  form.elements.display_name.value = user?.display_name || "";
  form.elements.email.value = user?.email || "";
  form.elements.role_id.value = String(user?.role_id || state.roles.find(r => r.name === "cititor")?.role_id || "");
  form.elements.is_active.value = user && !user.is_active ? "0" : "1";
  form.elements.password.required = !user;
  $("#user-password-hint").textContent = user ? "lasă gol ca să rămână parola actuală" : "minimum 6 caractere";
  $("#user-dialog-title").textContent = user ? "Editează utilizatorul" : "Utilizator nou";
  $("#user-dialog").showModal();
}

async function saveUser(event) {
  event.preventDefault();
  const form = event.currentTarget, id = form.elements.user_id.value;
  const body = Object.fromEntries(new FormData(form));
  body.is_active = body.is_active === "1";
  try {
    await api(id ? `/api/users/${id}` : "/api/users", { method:id ? "PUT" : "POST", body:JSON.stringify(body) });
    $("#user-dialog").close(); await loadUsers(); await refresh(); toast(id ? "Utilizatorul a fost actualizat." : "Utilizatorul a fost creat.");
  } catch (error) { toast(error.message); }
}

async function deleteUser(id) {
  const user = state.users.find(u => u.user_id === id);
  if (!confirm(`Ștergi contul „${user?.display_name || ""}”?`)) return;
  try { await api(`/api/users/${id}`, { method:"DELETE" }); await loadUsers(); await refresh(); toast("Utilizatorul a fost șters."); }
  catch (error) { toast(error.message); }
}

// ------------------------------------------------------------------ rapoarte (etapa 5)
async function loadReports() {
  const reports = await api("/api/reports");
  $("#report-list").innerHTML = reports.map(report => `
    <article class="report-card ${state.report === report.name ? "active" : ""}">
      <div><h3>${esc(report.title)}</h3><p>${esc(report.description)}</p></div>
      <div class="report-actions"><button class="button button-quiet small-button" data-report="${report.name}">Previzualizează</button>${downloadLinks(report.name)}</div>
    </article>`).join("");
  $$("[data-report]").forEach(button => button.addEventListener("click", () => showReport(button.dataset.report).catch(error => toast(error.message))));
  if (state.report && reports.some(r => r.name === state.report)) await showReport(state.report);
  else $("#report-preview").classList.add("hidden");
}

function downloadLinks(name) {
  return ["csv", "xlsx", "pdf"].map(fmt => `<a class="download-link" href="/api/reports/${name}.${fmt}" download>${fmt === "xlsx" ? "Excel" : fmt.toUpperCase()}</a>`).join("");
}

async function showReport(name) {
  const data = await api(`/api/reports/${name}`);
  state.report = name;
  $$(".report-card").forEach(card => card.classList.toggle("active", !!card.querySelector(`[data-report='${name}']`)));
  const cell = (value, col) => col.type === "dec" && value !== null && value !== "" ? Number(value).toFixed(2).replace(".", ",") : esc(value ?? "");
  const align = col => col.type === "text" ? "" : ' class="num"';
  $("#report-title").textContent = data.title;
  $("#report-meta").textContent = `${data.total_rows} rânduri${data.total_rows > data.rows.length ? ` · se văd primele ${data.rows.length}, fișierele descărcate le conțin pe toate` : ""}`;
  $("#report-downloads").innerHTML = downloadLinks(name);
  $("#report-head").innerHTML = `<tr>${data.columns.map(col => `<th${align(col)}>${esc(col.label)}</th>`).join("")}</tr>`;
  $("#report-body").innerHTML = data.rows.map(row => `<tr>${row.map((value, i) => `<td${align(data.columns[i])}>${cell(value, data.columns[i])}</td>`).join("")}</tr>`).join("")
    || `<tr><td colspan="${data.columns.length}">Nu există date pentru acest raport.</td></tr>`;
  $("#report-foot").innerHTML = data.totals ? `<tr>${data.totals.map((value, i) => `<td${align(data.columns[i])}>${cell(value, data.columns[i])}</td>`).join("")}</tr>` : "";
  $("#report-preview").classList.remove("hidden");
}

// ------------------------------------------------------------------ navigare
function switchPage(name, adminMode = state.adminView) {
  if (adminMode && !isStaff()) { openLogin("Panoul editorial este disponibil doar pentru editori și administratori."); name = "articles"; adminMode = false; }
  if (name === "users" && !isAdmin()) { toast("Doar administratorul poate gestiona utilizatorii."); name = "admin"; }
  state.adminView = adminMode; state.page = name;
  $$(".main-nav .nav-link").forEach(button => button.classList.toggle("active", (button.dataset.page === "admin" && adminMode) || (button.dataset.page === "articles" && name === "articles" && !adminMode && !button.dataset.categoryName)));
  ["articles", "categories", "model", "admin", "users", "reports"].forEach(page => $(`#page-${page}`).classList.toggle("hidden", name !== page));
  $("#new-article").classList.toggle("hidden", !(adminMode && name === "articles"));
  $("#new-category").classList.toggle("hidden", !(adminMode && name === "categories"));
  $("#articles-title").textContent = adminMode ? "Articolele redacției" : "Ultimele articole";
  $("#articles-eyebrow").textContent = adminMode ? (isAdmin() ? "GESTIONARE EDITORIALĂ · TOATE ARTICOLELE" : "GESTIONARE EDITORIALĂ · POȚI EDITA ARTICOLELE TALE") : "DIN LUMEA SPORTULUI";
  renderArticles(); renderCategories();
  if (name === "users") loadUsers().catch(error => toast(error.message));
  if (name === "reports") { $("#report-list").innerHTML = ""; $("#report-preview").classList.add("hidden"); loadReports().catch(error => toast(error.message)); }
  window.scrollTo({top:0, behavior:"smooth"});
}

document.addEventListener("DOMContentLoaded", async () => {
  if (location.protocol === "file:") return;
  $$(".main-nav .nav-link").forEach(button => button.addEventListener("click", () => {
    const page = button.dataset.page;
    if (page === "admin") return switchPage("admin", true);
    state.adminView = false;
    const category = state.categories.find(item => item.name === button.dataset.categoryName);
    $("#category-filter").value = category ? String(category.category_id) : "";
    switchPage("articles", false);
    refresh().catch(error => toast(error.message));
  }));
  $$('[data-admin-page]').forEach(button => button.addEventListener("click", () => {
    switchPage(button.dataset.adminPage, true);
    refresh().catch(error => toast(error.message));
  }));
  $$("#page-categories [data-page='admin'], #page-model [data-page='admin'], #page-users [data-page='admin'], #page-reports [data-page='admin']").forEach(button => button.addEventListener("click", () => switchPage("admin", true)));
  $("#page-admin [data-page='articles']").addEventListener("click", () => { $("#category-filter").value = ""; switchPage("articles", false); refresh().catch(error => toast(error.message)); });
  $("#explore-articles").addEventListener("click", () => $("#page-articles").scrollIntoView({behavior:"smooth"}));
  $("#new-article").addEventListener("click", () => showArticleForm());
  $("#new-category").addEventListener("click", () => showCategoryForm());
  $("#new-user").addEventListener("click", () => showUserForm());
  $("#article-form").addEventListener("submit", saveArticle);
  $("#category-form").addEventListener("submit", saveCategory);
  $("#user-form").addEventListener("submit", saveUser);
  $("#login-form").addEventListener("submit", login);
  $("#register-form").addEventListener("submit", register);
  $("#show-register").addEventListener("click", () => showLoginForm(false));
  $("#show-login").addEventListener("click", () => showLoginForm(true));
  $$("[data-demo]").forEach(button => button.addEventListener("click", () => {
    const [email, password] = button.dataset.demo.split("|");
    $("#login-form").elements.email.value = email; $("#login-form").elements.password.value = password;
  }));
  $$('[data-close]').forEach(button => button.addEventListener("click", () => $(`#${button.dataset.close}`).close()));
  $("#search").addEventListener("input", () => { clearTimeout(state.searchTimer); state.searchTimer = setTimeout(() => refresh().catch(error => toast(error.message)), 200); });
  $("#category-filter").addEventListener("change", () => refresh().catch(error => toast(error.message)));
  try {
    state.user = (await api("/api/auth/me")).user;
    renderAuth();
    await refresh();
  } catch (error) {
    $("#article-grid").innerHTML = `<p class="empty-state">${esc(error.message)} Pornește aplicația cu comanda indicată în README.</p>`;
  }
});
