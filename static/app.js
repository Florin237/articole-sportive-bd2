const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const state = { articles: [], categories: [], activeArticle: null, searchTimer: null, adminView: false };
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const dateLabel = value => value ? new Date(value).toLocaleDateString("ro-RO", { day:"numeric", month:"short", year:"numeric" }) : "în lucru";
const toast = message => { const box = $("#toast"); box.textContent = message; box.classList.add("show"); clearTimeout(toast.timer); toast.timer = setTimeout(() => box.classList.remove("show"), 2300); };

async function api(url, options = {}) {
  const response = await fetch(url, { headers: { "Content-Type":"application/json", ...(options.headers || {}) }, ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Cererea nu a putut fi procesată.");
  return data;
}

async function refresh() {
  const query = new URLSearchParams();
  if ($("#search").value.trim()) query.set("q", $("#search").value.trim());
  if ($("#category-filter").value) query.set("category", $("#category-filter").value);
  if (state.adminView) query.set("all", "1");
  const [articles, categories, metrics] = await Promise.all([
    api(`/api/articles?${query}`), api("/api/categories"), api("/api/metrics")
  ]);
  state.articles = articles; state.categories = categories;
  renderArticles(); renderCategories(); renderFilters();
  $("#schema-article-count").textContent = `${metrics.articles} rânduri`;
  $("#schema-category-count").textContent = `${metrics.categories} rânduri`;
  $("#schema-comment-count").textContent = `${metrics.comments} rânduri`;
  $("#schema-reaction-count").textContent = `${metrics.reactions} rânduri`;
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
        <div class="card-footer"><div class="card-stats"><span>◌ ${article.comment_count} comentarii</span><span>♡ ${article.reaction_count}</span></div><div class="admin-actions"><button data-view="${article.article_id}">Citește</button>${state.adminView ? `<button data-edit="${article.article_id}">Editează</button><button data-delete="${article.article_id}">Șterge</button>` : ""}</div></div>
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
  $("#category-list").innerHTML = state.categories.map(category => `
    <article class="category-row"><div><h3>${esc(category.name)}</h3><p>${esc(category.description || "Fără descriere")}</p></div><span class="category-count">${category.article_count} articole</span>${state.adminView ? `<div class="admin-actions"><button data-category-edit="${category.category_id}">Editează</button><button data-category-delete="${category.category_id}">Șterge</button></div>` : ""}</article>`).join("");
  $$('[data-category-edit]').forEach(button => button.addEventListener("click", () => editCategory(Number(button.dataset.categoryEdit))));
  $$('[data-category-delete]').forEach(button => button.addEventListener("click", () => deleteCategory(Number(button.dataset.categoryDelete))));
}

function openArticle(id) {
  state.activeArticle = id;
  showArticleDetail();
}

async function showArticleDetail() {
  const data = await api(`/api/articles/${state.activeArticle}`);
  const article = data.article;
  $("#article-detail").innerHTML = `
    <div class="detail-top"><div class="dialog-heading"><div class="eyebrow">${esc(article.category)} · ${article.status === "draft" ? "CIORNĂ" : "ARTICOL PUBLICAT"}</div><button class="icon-button" data-close="detail-dialog" aria-label="Închide">×</button></div><h2>${esc(article.title)}</h2><p>${esc(article.summary)}</p><p style="margin-top:12px;font-size:10px">De ${esc(article.author)} · ${dateLabel(article.published_at || article.created_at)}</p></div>
    <div class="detail-content">${esc(article.content)}</div>
    <div class="detail-actions"><div class="card-stats"><span>♡ ${article.reaction_count} reacții</span><span>◌ ${article.comment_count} comentarii</span></div><button class="button button-quiet" id="react-button">♡ Apreciază</button></div>
    <section class="comment-section"><h3>Discuția articolului</h3><form class="comment-form" id="comment-form"><input name="body" placeholder="Scrie un comentariu..." maxlength="2000" required><button class="button button-dark">Trimite</button></form><div id="comments">${data.comments.map(comment => `<article class="comment-item"><div><strong>${esc(comment.author)}</strong><small> · ${dateLabel(comment.created_at)}</small><p>${esc(comment.body)}</p></div><div class="comment-buttons"><button data-comment-edit="${comment.comment_id}">Editează</button><button data-comment-delete="${comment.comment_id}">Șterge</button></div></article>`).join("") || `<p class="summary">Încă nu există comentarii.</p>`}</div></section>`;
  $$("[data-close='detail-dialog']").forEach(btn => btn.addEventListener("click", () => $("#detail-dialog").close()));
  $("#comment-form").addEventListener("submit", addComment);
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
  const article = state.articles.find(item => item.article_id === id) || (await api(`/api/articles/${id}`)).article;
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
  try { const result = await api(`/api/articles/${state.activeArticle}/reactions`, { method:"POST", body:JSON.stringify({kind:"like"}) }); await refresh(); await showArticleDetail(); toast(result.active ? "Reacție adăugată." : "Reacție retrasă."); }
  catch (error) { toast(error.message); }
}

function switchPage(name, adminMode = state.adminView) {
  state.adminView = adminMode;
  $$(".main-nav .nav-link").forEach(button => button.classList.toggle("active", (button.dataset.page === "admin" && adminMode) || (button.dataset.page === "articles" && name === "articles" && !adminMode && !button.dataset.categoryName)));
  $("#page-articles").classList.toggle("hidden", name !== "articles");
  $("#page-categories").classList.toggle("hidden", name !== "categories");
  $("#page-model").classList.toggle("hidden", name !== "model");
  $("#page-admin").classList.toggle("hidden", name !== "admin");
  $("#new-article").classList.toggle("hidden", !(adminMode && name === "articles"));
  $("#new-category").classList.toggle("hidden", !(adminMode && name === "categories"));
  $("#articles-title").textContent = adminMode ? "Articolele redacției" : "Ultimele articole";
  $("#articles-eyebrow").textContent = adminMode ? "GESTIONARE EDITORIALĂ" : "DIN LUMEA SPORTULUI";
  renderArticles(); renderCategories();
  window.scrollTo({top:0, behavior:"smooth"});
}

document.addEventListener("DOMContentLoaded", async () => {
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
  $$("#page-categories [data-page='admin'], #page-model [data-page='admin']").forEach(button => button.addEventListener("click", () => switchPage("admin", true)));
  $("#page-admin [data-page='articles']").addEventListener("click", () => { $("#category-filter").value = ""; switchPage("articles", false); refresh().catch(error => toast(error.message)); });
  $("#explore-articles").addEventListener("click", () => $("#page-articles").scrollIntoView({behavior:"smooth"}));
  $("#new-article").addEventListener("click", () => showArticleForm());
  $("#new-category").addEventListener("click", () => showCategoryForm());
  $("#article-form").addEventListener("submit", saveArticle);
  $("#category-form").addEventListener("submit", saveCategory);
  $$('[data-close]').forEach(button => button.addEventListener("click", () => $(`#${button.dataset.close}`).close()));
  $("#search").addEventListener("input", () => { clearTimeout(state.searchTimer); state.searchTimer = setTimeout(() => refresh().catch(error => toast(error.message)), 200); });
  $("#category-filter").addEventListener("change", () => refresh().catch(error => toast(error.message)));
  try { await refresh(); }
  catch (error) { $("#article-grid").innerHTML = `<p class="empty-state">${esc(error.message)} Pornește aplicația cu comanda indicată în README.</p>`; }
});

