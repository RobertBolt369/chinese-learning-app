const TOKEN_KEY = "cn_vocab_token";
const PAGE_SIZE = 60;

const state = {
  items: [],
  tags: [],
  tagCounts: {},
  totalAll: 0,
  visibleCount: PAGE_SIZE,
  hidePinyin: false,
  hideMeaning: false,
  authRequired: true,
  token: localStorage.getItem(TOKEN_KEY) || "",
};

const els = {
  authScreen: document.getElementById("auth-screen"),
  loginForm: document.getElementById("login-form"),
  pinInput: document.getElementById("pin-input"),
  loginError: document.getElementById("login-error"),
  app: document.getElementById("app"),
  wordCount: document.getElementById("word-count"),
  categoryTabs: document.getElementById("category-tabs"),
  searchInput: document.getElementById("search-input"),
  tagFilter: document.getElementById("tag-filter"),
  vocabList: document.getElementById("vocab-list"),
  loadMoreWrap: document.getElementById("load-more-wrap"),
  btnLoadMore: document.getElementById("btn-load-more"),
  emptyState: document.getElementById("empty-state"),
  btnAddFab: document.getElementById("btn-add-fab"),
  btnEmptyAdd: document.getElementById("btn-empty-add"),
  btnTogglePinyin: document.getElementById("btn-toggle-pinyin"),
  btnToggleMeaning: document.getElementById("btn-toggle-meaning"),
  btnGrammar: document.getElementById("btn-grammar"),
  btnMethods: document.getElementById("btn-methods"),
  btnSettings: document.getElementById("btn-settings"),
  grammarModal: document.getElementById("grammar-modal"),
  methodsModal: document.getElementById("methods-modal"),
  vocabModal: document.getElementById("vocab-modal"),
  vocabModalTitle: document.getElementById("vocab-modal-title"),
  vocabForm: document.getElementById("vocab-form"),
  vocabId: document.getElementById("vocab-id"),
  fieldHanzi: document.getElementById("field-hanzi"),
  fieldPinyin: document.getElementById("field-pinyin"),
  fieldMeaning: document.getElementById("field-meaning"),
  fieldMeaningEn: document.getElementById("field-meaning-en"),
  fieldTag: document.getElementById("field-tag"),
  fieldExample: document.getElementById("field-example"),
  fieldNote: document.getElementById("field-note"),
  tagSuggestions: document.getElementById("tag-suggestions"),
  btnDeleteVocab: document.getElementById("btn-delete-vocab"),
  settingsModal: document.getElementById("settings-modal"),
  btnExport: document.getElementById("btn-export"),
  importFile: document.getElementById("import-file"),
  pinSection: document.getElementById("pin-section"),
  logoutSection: document.getElementById("logout-section"),
  pinChangeForm: document.getElementById("pin-change-form"),
  newPinInput: document.getElementById("new-pin-input"),
  btnLogout: document.getElementById("btn-logout"),
  toast: document.getElementById("toast"),
};

let toastTimer = null;
function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.add("hidden"), 2500);
}

async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) {
    handleUnauthorized();
    throw new Error(data.error || "Phiên đăng nhập hết hạn");
  }
  if (!res.ok) {
    throw new Error(data.error || "Có lỗi xảy ra");
  }
  return data;
}

function handleUnauthorized() {
  localStorage.removeItem(TOKEN_KEY);
  state.token = "";
  if (state.authRequired) {
    els.app.classList.add("hidden");
    els.authScreen.classList.remove("hidden");
    els.pinInput.focus();
  }
}

async function init() {
  try {
    const health = await fetch("/api/health").then((r) => r.json());
    state.authRequired = Boolean(health.auth_required);
  } catch {
    showToast("Không kết nối được server");
    return;
  }

  if (!state.authRequired) {
    els.pinSection.classList.add("hidden");
    els.logoutSection.classList.add("hidden");
    showApp();
    return;
  }

  if (state.token) {
    showApp();
  } else {
    els.authScreen.classList.remove("hidden");
    els.pinInput.focus();
  }
}

async function showApp() {
  els.authScreen.classList.add("hidden");
  els.app.classList.remove("hidden");
  await loadVocab();
}

async function loadVocab() {
  const q = els.searchInput.value.trim();
  const tag = els.tagFilter.value;
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (tag) params.set("tag", tag);

  try {
    const data = await apiFetch(`/api/vocab?${params.toString()}`);
    state.items = data.items || [];
    state.tags = data.tags || [];
    state.tagCounts = data.tag_counts || {};
    state.totalAll = data.total_all ?? state.items.length;
    state.visibleCount = PAGE_SIZE;
    renderTags();
    renderCategoryTabs();
    renderList();
  } catch (err) {
    showToast(err.message);
  }
}

function renderCategoryTabs() {
  if (!els.categoryTabs) return;
  const activeTag = els.tagFilter.value;
  els.categoryTabs.innerHTML = "";

  const makeTab = (label, value, count) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cat-tab" + (activeTag === value ? " active" : "");
    btn.textContent = count !== undefined ? `${label} (${count})` : label;
    btn.addEventListener("click", () => {
      els.tagFilter.value = value;
      loadVocab();
    });
    return btn;
  };

  els.categoryTabs.appendChild(makeTab("Tất cả", "", state.totalAll));
  ["HSK 1", "HSK 2", "HSK 3", "HSK 4"].forEach((t) => {
    if (state.tags.includes(t)) {
      els.categoryTabs.appendChild(makeTab(t, t, state.tagCounts[t]));
    }
  });
}

function renderTags() {
  const current = els.tagFilter.value;
  els.tagFilter.innerHTML = '<option value="">Tất cả chuyên ngành</option>';
  els.tagSuggestions.innerHTML = "";

  const specializedTags = state.tags.filter((t) => !t.startsWith("HSK "));
  const hskTags = state.tags.filter((t) => t.startsWith("HSK "));

  if (specializedTags.length > 0) {
    const grpSpec = document.createElement("optgroup");
    grpSpec.label = "Tiếng Trung chuyên ngành";
    specializedTags.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t;
      opt.textContent = `${t} (${state.tagCounts[t] ?? 0})`;
      grpSpec.appendChild(opt);
    });
    els.tagFilter.appendChild(grpSpec);
  }

  if (hskTags.length > 0) {
    const grpHsk = document.createElement("optgroup");
    grpHsk.label = "Cấp độ HSK";
    hskTags.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t;
      opt.textContent = `${t} (${state.tagCounts[t] ?? 0})`;
      grpHsk.appendChild(opt);
    });
    els.tagFilter.appendChild(grpHsk);
  }

  state.tags.forEach((t) => {
    const sugg = document.createElement("option");
    sugg.value = t;
    els.tagSuggestions.appendChild(sugg);
  });

  if (state.tags.includes(current)) {
    els.tagFilter.value = current;
  }
}

function speakChinese(text) {
  if (!("speechSynthesis" in window)) {
    showToast("Trình duyệt không hỗ trợ phát âm");
    return;
  }
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "zh-CN";
  utter.rate = 0.9;
  window.speechSynthesis.speak(utter);
}

function renderList() {
  els.wordCount.textContent = `${state.items.length} từ`;
  els.vocabList.innerHTML = "";

  if (state.items.length === 0) {
    els.emptyState.classList.remove("hidden");
    els.loadMoreWrap.classList.add("hidden");
    return;
  }
  els.emptyState.classList.add("hidden");

  const visibleItems = state.items.slice(0, state.visibleCount);
  if (state.items.length > state.visibleCount) {
    els.loadMoreWrap.classList.remove("hidden");
    els.btnLoadMore.textContent = `Xem thêm (${state.items.length - state.visibleCount} từ còn lại)`;
  } else {
    els.loadMoreWrap.classList.add("hidden");
  }

  visibleItems.forEach((item) => {
    const card = document.createElement("article");
    card.className = "vocab-card";

    const top = document.createElement("div");
    top.className = "vocab-top";

    const main = document.createElement("div");
    main.className = "vocab-main";

    const hanziRow = document.createElement("div");
    hanziRow.className = "hanzi-row";

    const hanziEl = document.createElement("span");
    hanziEl.className = "hanzi";
    hanziEl.textContent = item.hanzi;

    const pinyinEl = document.createElement("span");
    pinyinEl.className = "pinyin" + (state.hidePinyin ? " masked" : "");
    pinyinEl.textContent = item.pinyin;
    pinyinEl.title = "Bấm để hiện tạm";
    pinyinEl.addEventListener("click", () => pinyinEl.classList.toggle("masked"));

    hanziRow.append(hanziEl, pinyinEl);

    const meaningEl = document.createElement("div");
    meaningEl.className = "meaning" + (state.hideMeaning ? " masked" : "");
    meaningEl.textContent = item.meaning;
    meaningEl.title = "Bấm để hiện tạm";
    meaningEl.addEventListener("click", () => meaningEl.classList.toggle("masked"));

    main.append(hanziRow, meaningEl);

    if (item.meaning_en) {
      const meaningEnEl = document.createElement("div");
      meaningEnEl.className = "meaning-en" + (state.hideMeaning ? " masked" : "");
      meaningEnEl.textContent = `EN: ${item.meaning_en}`;
      meaningEnEl.title = "Bấm để hiện tạm";
      meaningEnEl.addEventListener("click", () => meaningEnEl.classList.toggle("masked"));
      main.appendChild(meaningEnEl);
    }

    const controls = document.createElement("div");
    controls.className = "card-controls";

    const speakBtn = document.createElement("button");
    speakBtn.className = "mini-btn";
    speakBtn.type = "button";
    speakBtn.textContent = "🔊";
    speakBtn.title = "Phát âm";
    speakBtn.addEventListener("click", () => speakChinese(item.hanzi));

    const editBtn = document.createElement("button");
    editBtn.className = "mini-btn";
    editBtn.type = "button";
    editBtn.textContent = "Sửa";
    editBtn.addEventListener("click", () => openEditModal(item));

    controls.append(speakBtn, editBtn);
    top.append(main, controls);
    card.appendChild(top);

    if (item.example || item.note || item.tag) {
      const extra = document.createElement("div");
      extra.className = "vocab-extra";

      if (item.example) {
        const ex = document.createElement("div");
        ex.className = "vocab-example";
        ex.textContent = `Ví dụ: ${item.example}`;
        extra.appendChild(ex);
      }
      if (item.note) {
        const nt = document.createElement("div");
        nt.textContent = `💡 Ghi nhớ: ${item.note}`;
        extra.appendChild(nt);
      }
      if (item.tag) {
        const tagEl = document.createElement("span");
        tagEl.className = "tag-pill";
        tagEl.textContent = item.tag;
        extra.appendChild(tagEl);
      }
      card.appendChild(extra);
    }

    els.vocabList.appendChild(card);
  });
}

function openAddModal() {
  els.vocabModalTitle.textContent = "Thêm từ vựng mới";
  els.vocabId.value = "";
  els.vocabForm.reset();
  els.btnDeleteVocab.classList.add("hidden");
  els.vocabModal.classList.remove("hidden");
  els.fieldHanzi.focus();
}

function openEditModal(item) {
  els.vocabModalTitle.textContent = "Sửa từ vựng";
  els.vocabId.value = item.id;
  els.fieldHanzi.value = item.hanzi;
  els.fieldPinyin.value = item.pinyin;
  els.fieldMeaning.value = item.meaning;
  els.fieldMeaningEn.value = item.meaning_en || "";
  els.fieldTag.value = item.tag || "";
  els.fieldExample.value = item.example || "";
  els.fieldNote.value = item.note || "";
  els.btnDeleteVocab.classList.remove("hidden");
  els.vocabModal.classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

// Event Listeners
els.loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  els.loginError.classList.add("hidden");
  try {
    const data = await apiFetch("/api/login", {
      method: "POST",
      body: JSON.stringify({ pin: els.pinInput.value }),
    });
    state.token = data.token;
    localStorage.setItem(TOKEN_KEY, state.token);
    els.pinInput.value = "";
    await showApp();
  } catch (err) {
    els.loginError.textContent = err.message;
    els.loginError.classList.remove("hidden");
  }
});

let searchDebounce = null;
els.searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(loadVocab, 200);
});

els.tagFilter.addEventListener("change", loadVocab);

els.btnTogglePinyin.addEventListener("click", () => {
  state.hidePinyin = !state.hidePinyin;
  els.btnTogglePinyin.classList.toggle("active", state.hidePinyin);
  renderList();
});

els.btnToggleMeaning.addEventListener("click", () => {
  state.hideMeaning = !state.hideMeaning;
  els.btnToggleMeaning.classList.toggle("active", state.hideMeaning);
  renderList();
});

els.btnAddFab.addEventListener("click", openAddModal);
els.btnEmptyAdd.addEventListener("click", openAddModal);
els.btnLoadMore.addEventListener("click", () => {
  state.visibleCount += PAGE_SIZE;
  renderList();
});

els.btnGrammar.addEventListener("click", () => {
  els.grammarModal.classList.remove("hidden");
});

els.btnMethods.addEventListener("click", () => {
  els.methodsModal.classList.remove("hidden");
});

els.btnSettings.addEventListener("click", () => {
  els.settingsModal.classList.remove("hidden");
});

document.querySelectorAll("[data-close]").forEach((el) => {
  el.addEventListener("click", () => closeModal(el.getAttribute("data-close")));
});

els.vocabForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = els.vocabId.value;
  const payload = {
    hanzi: els.fieldHanzi.value.trim(),
    pinyin: els.fieldPinyin.value.trim(),
    meaning: els.fieldMeaning.value.trim(),
    meaning_en: els.fieldMeaningEn.value.trim(),
    tag: els.fieldTag.value.trim(),
    example: els.fieldExample.value.trim(),
    note: els.fieldNote.value.trim(),
  };

  try {
    if (id) {
      await apiFetch(`/api/vocab/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Đã cập nhật từ vựng");
    } else {
      await apiFetch("/api/vocab", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Đã thêm từ mới");
    }
    closeModal("vocab-modal");
    await loadVocab();
  } catch (err) {
    showToast(err.message);
  }
});

els.btnDeleteVocab.addEventListener("click", async () => {
  const id = els.vocabId.value;
  if (!id || !confirm("Bạn chắc chắn muốn xóa từ này?")) return;
  try {
    await apiFetch(`/api/vocab/${id}`, { method: "DELETE" });
    closeModal("vocab-modal");
    showToast("Đã xóa từ vựng");
    await loadVocab();
  } catch (err) {
    showToast(err.message);
  }
});

els.btnExport.addEventListener("click", async () => {
  try {
    const data = await apiFetch("/api/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `chinese-vocab-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast("Đã xuất file sao lưu");
  } catch (err) {
    showToast(err.message);
  }
});

els.importFile.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const res = await apiFetch("/api/import", {
      method: "POST",
      body: JSON.stringify(parsed),
    });
    showToast(`Đã nhập ${res.imported} từ vựng`);
    closeModal("settings-modal");
    await loadVocab();
  } catch (err) {
    showToast("File JSON không hợp lệ");
  } finally {
    e.target.value = "";
  }
});

els.pinChangeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const data = await apiFetch("/api/settings/pin", {
      method: "POST",
      body: JSON.stringify({ new_pin: els.newPinInput.value }),
    });
    state.token = data.token;
    localStorage.setItem(TOKEN_KEY, state.token);
    els.newPinInput.value = "";
    showToast("Đã đổi mã PIN");
  } catch (err) {
    showToast(err.message);
  }
});

els.btnLogout.addEventListener("click", () => {
  closeModal("settings-modal");
  handleUnauthorized();
});

init();
