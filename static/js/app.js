(() => {
  "use strict";

  const state = {
    settings: null,
    stats: null,
    posts: [],
    explorations: [],
    milestones: [],
    filters: {
      category: "全部",
      status: "published",
      q: "",
      expStatus: "all",
      expCat: "全部",
    },
    activePost: null,
    selectedCoverTheme: "sage",
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || "請求失敗，請稍後再試");
    }
    return data;
  }

  // ==================== Modal Helpers ====================
  function openModal(id) {
    const el = $(id);
    el.classList.remove("hidden");
    el.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
  }

  function closeModal(id) {
    const el = $(id);
    el.classList.add("hidden");
    el.setAttribute("aria-hidden", "true");
    if ($$(".modal-backdrop:not(.hidden)").length === 0) {
      document.body.style.overflow = "";
    }
  }

  function wireModalClose(backdropId, closeBtnIds) {
    const backdrop = $(backdropId);
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) closeModal(backdropId);
    });
    closeBtnIds.forEach((btnId) => {
      const btn = $(btnId);
      if (btn) btn.addEventListener("click", () => closeModal(backdropId));
    });
  }

  // ==================== Render Settings ====================
  function applyThemePreset(preset) {
    const valid = ["journal", "court", "sky", "berry"].includes(preset) ? preset : "journal";
    if (valid === "journal") {
      document.body.removeAttribute("data-theme");
    } else {
      document.body.setAttribute("data-theme", valid);
    }
  }

  function renderSettings() {
    const s = state.settings;
    if (!s) return;
    document.title = `${s.site_title} · ${s.subtitle || "國三 × 國二校園生活與多元探索"}`;
    $("#navSiteTitle").textContent = s.site_title;
    $("#navIssueTag").textContent = s.issue_tag || "VOLLEYBALL · 國三 × 國二";
    $("#navAvatarStamp").textContent = s.avatar_text || s.author_name.slice(0, 1);
    $("#heroAvatarSeal").textContent = s.avatar_text || s.author_name.slice(0, 1);
    $("#heroSubtitle").textContent = s.subtitle;
    const rawHero = s.hero_title || "在球場上全力起跳，\n也在生活裡寫下閃亮的成長。";
    $("#heroTitle").innerHTML = escapeHtml(rawHero).replace(/\n/g, "<br />");
    $("#heroBio").textContent = s.author_bio;
    $("#heroAuthorName").textContent = s.author_name;
    $("#heroAuthorRole").textContent = s.author_role;
    $("#footerBrand").textContent = `${s.site_title} · ${s.author_name}`;
    applyThemePreset(s.theme_preset || "journal");
  }

  // ==================== Render Habit Stats & Heatmap ====================
  function renderStats() {
    const st = state.stats;
    if (!st) return;

    const pill = $("#todayStatusPill");
    if (st.logged_today) {
      pill.textContent = "今日已打卡 ✓";
      pill.classList.remove("pending");
    } else {
      pill.textContent = "今日待打卡";
      pill.classList.add("pending");
    }

    $("#statCurrentStreak").textContent = st.current_streak;
    $("#statLongestStreak").textContent = `歷史最長紀錄 ${st.longest_streak} 天 · 累積活躍 ${st.active_days} 天`;

    const pct = Math.min(100, Math.round((st.week_days_logged / Math.max(1, st.weekly_goal)) * 100));
    $("#statWeeklyText").textContent = `${st.week_days_logged} / ${st.weekly_goal} 天`;
    $("#statWeeklyBar").style.width = `${pct}%`;

    $("#statTotalPosts").textContent = st.total_posts;
    $("#statTotalWords").textContent = st.total_words.toLocaleString("zh-TW");
    $("#draftSwitchBtn").textContent = `草稿箱 (${st.draft_count})`;

    renderHeatmap(st.heatmap);
    renderRecentLogs(st.recent_logs);

    // Sync default date on detailed check-in form
    const dateInput = $("#checkinDate");
    if (dateInput && !dateInput.value) {
      dateInput.value = st.today;
    }
  }

  function renderHeatmap(cells) {
    const grid = $("#heatmapGrid");
    const monthsEl = $("#heatmapMonths");
    grid.innerHTML = "";
    monthsEl.innerHTML = "";

    const totalCols = Math.ceil(cells.length / 7);
    const monthLabels = new Array(totalCols).fill("");
    let lastMonth = -1;

    cells.forEach((cell, idx) => {
      const col = Math.floor(idx / 7);
      if (cell.month !== lastMonth && (cell.day <= 7 || idx === 0)) {
        monthLabels[col] = `${cell.month}月`;
        lastMonth = cell.month;
      }

      const div = document.createElement("div");
      div.className = `hm-cell lv-${cell.level}${cell.is_today ? " is-today" : ""}`;
      div.dataset.date = cell.date;
      div.dataset.words = cell.words;
      div.dataset.notes = cell.notes || "";
      div.dataset.count = cell.count;
      div.setAttribute("role", "gridcell");
      div.setAttribute("aria-label", `${cell.date} 輸出 ${cell.words} 字`);

      div.addEventListener("mouseenter", (e) => showHeatmapTooltip(e, cell));
      div.addEventListener("mousemove", (e) => positionTooltip(e));
      div.addEventListener("mouseleave", hideHeatmapTooltip);
      div.addEventListener("click", () => {
        $("#detailedCheckinForm").classList.remove("hidden");
        $("#checkinDate").value = cell.date;
        $("#checkinNote").focus();
      });

      grid.appendChild(div);
    });

    monthLabels.forEach((lbl) => {
      const span = document.createElement("span");
      span.textContent = lbl;
      monthsEl.appendChild(span);
    });

    const activeInWindow = cells.filter((c) => c.words > 0).length;
    const wordsInWindow = cells.reduce((acc, c) => acc + c.words, 0);
    $("#heatmapSummaryText").textContent =
      `近 20 週共有 ${activeInWindow} 天留下輸出痕跡，累積 ${wordsInWindow.toLocaleString("zh-TW")} 字`;
  }

  function showHeatmapTooltip(e, cell) {
    const tt = $("#heatmapTooltip");
    const statusLine = cell.words > 0
      ? `輸出 <strong>${cell.words.toLocaleString("zh-TW")} 字</strong>（${cell.count} 筆紀錄）`
      : "這天尚未記錄輸出 · 點擊可補記";
    const noteLine = cell.notes ? `<div style="margin-top:4px;opacity:0.86">${escapeHtml(cell.notes)}</div>` : "";
    tt.innerHTML = `<div class="tt-date">${escapeHtml(cell.date)}${cell.is_today ? " · 今天" : ""}</div><div>${statusLine}</div>${noteLine}`;
    tt.classList.remove("hidden");
    positionTooltip(e);
  }

  function positionTooltip(e) {
    const tt = $("#heatmapTooltip");
    const pad = 14;
    let x = e.clientX + pad;
    let y = e.clientY - tt.offsetHeight - 10;
    if (x + tt.offsetWidth > window.innerWidth - 12) {
      x = e.clientX - tt.offsetWidth - pad;
    }
    if (y < 10) {
      y = e.clientY + pad;
    }
    tt.style.left = `${x}px`;
    tt.style.top = `${y}px`;
  }

  function hideHeatmapTooltip() {
    $("#heatmapTooltip").classList.add("hidden");
  }

  function renderRecentLogs(logs) {
    const list = $("#recentLogsList");
    if (!logs || logs.length === 0) {
      list.innerHTML = `<li class="mono-muted" style="padding:16px 0;text-align:center;">還沒有輸出紀錄，寫下第一句靈感吧！</li>`;
      return;
    }
    list.innerHTML = logs
      .map((log) => {
        const badgeText = log.entry_type === "post" ? "文章發布" : "每日打卡";
        const noteHtml = log.post_id
          ? `<button class="log-note-link" data-open-post="${log.post_id}">${escapeHtml(log.note)}</button>`
          : `<p class="log-note">${escapeHtml(log.note)}</p>`;
        const editBtn = log.entry_type === "checkin"
          ? `<button class="log-del-btn" data-edit-log="${log.id}" title="編輯此打卡紀錄">✏️</button>`
          : "";
        const delBtn = log.entry_type === "checkin"
          ? `<button class="log-del-btn" data-del-log="${log.id}" title="刪除此打卡紀錄">✕</button>`
          : "";
        return `
          <li class="log-item">
            <div>
              <div class="log-meta">
                <span class="log-date">${escapeHtml(log.log_date)}</span>
                <span class="log-badge ${log.entry_type}">${badgeText}</span>
                <span class="log-date">${log.word_count} 字</span>
              </div>
              ${noteHtml}
            </div>
            <div class="log-actions">${editBtn}${delBtn}</div>
          </li>
        `;
      })
      .join("");

    list.querySelectorAll("[data-open-post]").forEach((btn) => {
      btn.addEventListener("click", () => openReader(Number(btn.dataset.openPost)));
    });
    list.querySelectorAll("[data-edit-log]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const log = logs.find((l) => l.id === Number(btn.dataset.editLog));
        if (!log) return;
        $("#checkinEditId").value = log.id;
        $("#checkinDate").value = log.log_date;
        $("#checkinWords").value = log.word_count;
        $("#checkinNote").value = log.note;
        $("#saveDetailedCheckinBtn").textContent = "更新打卡紀錄";
        $("#detailedCheckinForm").classList.remove("hidden");
        $("#checkinNote").focus();
      });
    });
    list.querySelectorAll("[data-del-log]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("確定要刪除這筆打卡紀錄嗎？")) return;
        try {
          const data = await apiFetch(`/api/checkins/${btn.dataset.delLog}`, { method: "DELETE" });
          state.stats = data.stats;
          renderStats();
          showToast("已刪除打卡紀錄");
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  // ==================== Render Articles ====================
  function renderArticles() {
    const container = $("#articlesContainer");
    const { category, status, q } = state.filters;
    const query = q.trim().toLowerCase();

    const filtered = state.posts.filter((p) => {
      if (p.status !== status) return false;
      if (category !== "全部" && p.category !== category) return false;
      if (query) {
        const hay = `${p.title} ${p.excerpt} ${(p.tags || []).join(" ")} ${p.category}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    if (filtered.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <p style="font-size:1.05rem;margin:0 0 10px;">這裡目前還沒有符合條件的文章 ✍️</p>
          <p style="margin:0 0 16px;font-size:0.88rem;">不妨寫下今天的校園片段或剛讀完的一段靈感！</p>
          <button class="btn btn-primary btn-sm" id="emptyWriteBtn">寫一篇新札記</button>
        </div>
      `;
      const btn = $("#emptyWriteBtn");
      if (btn) btn.addEventListener("click", () => openComposer(null));
      return;
    }

    container.innerHTML = filtered
      .map((p, idx) => {
        const isLead = idx === 0 && p.is_featured && status === "published" && !query;
        const hasImg = Boolean(p.cover_image);
        const coverClass = `article-cover cover-${escapeHtml(p.cover_theme || "sage")}${hasImg ? " has-image" : ""}`;
        const imgTag = hasImg ? `<img src="${escapeHtml(p.cover_image)}" alt="${escapeHtml(p.title)}" loading="lazy" />` : "";
        const tagsHtml = (p.tags || [])
          .slice(0, 4)
          .map((t) => `<span class="tag-chip"># ${escapeHtml(t)}</span>`)
          .join("");

        return `
          <article class="article-card${isLead ? " is-featured" : ""}" data-post-id="${p.id}">
            <div class="${coverClass}">
              ${imgTag}
              <div class="cover-top-row">
                <span class="cover-cat-pill">${escapeHtml(p.category)}</span>
                <span class="cover-mood">${escapeHtml(p.mood)}</span>
              </div>
              <div class="cover-bottom-stamp">${escapeHtml(p.date_display)} · ${p.word_count} 字</div>
            </div>
            <div class="article-body">
              <div class="article-meta">
                ${p.is_featured ? `<span class="featured-star">★ 精選</span><span>·</span>` : ""}
                ${p.status === "draft" ? `<span class="draft-badge">草稿</span><span>·</span>` : ""}
                <span>約 ${p.reading_time} 分鐘閱讀</span>
              </div>
              <h3 class="article-title">${escapeHtml(p.title)}</h3>
              <p class="article-excerpt">${escapeHtml(p.excerpt)}</p>
              <div class="article-card-footer">
                <div class="article-tags">${tagsHtml}</div>
                <button class="card-quick-edit" data-quick-edit-post="${p.id}" title="快速編輯這篇文章">✏️ 編輯</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    container.querySelectorAll(".article-card").forEach((card) => {
      card.addEventListener("click", () => openReader(Number(card.dataset.postId)));
    });
    container.querySelectorAll("[data-quick-edit-post]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const post = state.posts.find((x) => x.id === Number(btn.dataset.quickEditPost));
        if (post) openComposer(post);
      });
    });
  }

  // ==================== Article Reader ====================
  async function openReader(postId) {
    try {
      const data = await apiFetch(`/api/posts/${postId}`);
      const p = data.post;
      state.activePost = p;

      $("#readerTopMeta").textContent = `${p.category} · ${p.date_display} · ${p.word_count} 字`;
      const banner = $("#readerCoverBanner");
      banner.className = `reader-cover cover-${p.cover_theme || "sage"}`;
      banner.innerHTML = p.cover_image ? `<img src="${escapeHtml(p.cover_image)}" alt="${escapeHtml(p.title)}" />` : "";

      $("#readerMetaRow").innerHTML = `
        <span class="cover-cat-pill" style="background:var(--sage-soft);color:var(--sage);">${escapeHtml(p.category)}</span>
        <span>${escapeHtml(p.mood)}</span>
        <span>·</span>
        <span>${escapeHtml(p.date_display)}</span>
        <span>·</span>
        <span>${p.word_count} 字 · 約 ${p.reading_time} 分鐘閱讀</span>
        ${p.status === "draft" ? `<span class="draft-badge">草稿</span>` : ""}
      `;
      $("#readerTitle").textContent = p.title;
      $("#readerExcerpt").textContent = p.excerpt;
      $("#readerTags").innerHTML = (p.tags || [])
        .map((t) => `<span class="tag-chip"># ${escapeHtml(t)}</span>`)
        .join("");
      $("#readerContent").innerHTML = p.content_html;

      openModal("#readerModal");
    } catch (err) {
      showToast(err.message);
    }
  }

  // ==================== Markdown Composer ====================
  let previewTimer = null;
  function scheduleMarkdownPreview() {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(updateMarkdownPreview, 180);
  }

  async function updateMarkdownPreview() {
    const text = $("#postContentInput").value;
    if (!text.trim()) {
      $("#mdPreview").innerHTML = `<p class="preview-placeholder">右側會即時預覽 Markdown 排版效果…</p>`;
      $("#composerWordBadge").textContent = "0 字 · 約 1 分鐘閱讀";
      return;
    }
    try {
      const data = await apiFetch("/api/render-markdown", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content_md: text }),
      });
      $("#mdPreview").innerHTML = data.html;
      $("#composerWordBadge").textContent = `${data.word_count} 字 · 約 ${data.reading_time} 分鐘閱讀`;
    } catch {
      // Ignore transient preview errors
    }
  }

  function selectCoverSwatch(theme) {
    state.selectedCoverTheme = theme || "sage";
    $$("#themeSwatches .swatch").forEach((sw) => {
      sw.classList.toggle("active", sw.dataset.theme === state.selectedCoverTheme);
    });
  }

  function openComposer(post = null) {
    $("#composerForm").reset();
    $("#postIdInput").value = post ? post.id : "";
    $("#composerHeading").textContent = post ? "編輯札記文章" : "撰寫新札記";
    $("#postTitleInput").value = post ? post.title : "";
    $("#postCategoryInput").value = post ? post.category : "排球日常";
    $("#postMoodInput").value = post ? post.mood : "🏐 熱血";
    $("#postTagsInput").value = post ? (post.tags || []).join(", ") : "";
    $("#postExcerptInput").value = post ? post.excerpt : "";
    $("#postContentInput").value = post ? post.content_md : "";
    $("#postFeaturedInput").checked = Boolean(post && post.is_featured);
    $("#postCoverImageInput").value = post ? (post.cover_image || "") : "";
    $("#uploadStatusText").textContent = post && post.cover_image ? "已設定封面圖" : "";
    selectCoverSwatch(post ? post.cover_theme : "sage");

    openModal("#composerModal");
    updateMarkdownPreview();
    setTimeout(() => $("#postTitleInput").focus(), 60);
  }

  async function submitPost(status) {
    const postId = $("#postIdInput").value;
    const payload = {
      title: $("#postTitleInput").value.trim(),
      category: $("#postCategoryInput").value,
      mood: $("#postMoodInput").value,
      tags: $("#postTagsInput").value,
      excerpt: $("#postExcerptInput").value.trim(),
      content_md: $("#postContentInput").value.trim(),
      cover_theme: state.selectedCoverTheme,
      cover_image: $("#postCoverImageInput").value.trim(),
      is_featured: $("#postFeaturedInput").checked,
      status,
    };

    if (!payload.title || !payload.content_md) {
      showToast("請先填寫文章標題與正文內容");
      return;
    }

    try {
      const url = postId ? `/api/posts/${postId}` : "/api/posts";
      const method = postId ? "PUT" : "POST";
      const data = await apiFetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const saved = data.post;
      const idx = state.posts.findIndex((x) => x.id === saved.id);
      if (idx >= 0) {
        state.posts[idx] = saved;
      } else {
        state.posts.unshift(saved);
      }
      state.stats = data.stats;

      renderStats();
      renderArticles();
      closeModal("#composerModal");
      showToast(status === "draft" ? "已存入草稿箱" : "🎉 文章已發布並完成今日寫作打卡！");
    } catch (err) {
      showToast(err.message);
    }
  }

  // ==================== Render Explorations ====================
  const STATUS_LABELS = {
    planned: "靈感清單",
    in_progress: "進行中",
    completed: "已完成 ✓",
  };
  const NEXT_STATUS = {
    planned: "in_progress",
    in_progress: "completed",
    completed: "planned",
  };

  function renderExplorations() {
    const total = state.explorations.length;
    const done = state.explorations.filter((e) => e.status === "completed").length;
    const pct = total > 0 ? Math.round((done / total) * 100) : 0;

    $("#expDoneCount").textContent = done;
    $("#expTotalCount").textContent = total;
    $("#expPctBadge").textContent = `${pct}%`;
    $("#expOverallBar").style.width = `${pct}%`;
    $("#statExplorationsDone").textContent = `${done}/${total}`;

    const { expStatus, expCat } = state.filters;
    const list = state.explorations.filter((e) => {
      if (expStatus !== "all" && e.status !== expStatus) return false;
      if (expCat !== "全部" && e.category !== expCat) return false;
      return true;
    });

    const grid = $("#explorationsGrid");
    if (list.length === 0) {
      grid.innerHTML = `<div class="empty-state">這個分類目前還沒有探索項目，點擊右上角「新增探索目標」展開新冒險吧！</div>`;
      return;
    }

    grid.innerHTML = list
      .map((item) => {
        const reflectionBtn = item.reflection_post_id
          ? `<button class="exp-link-post" data-open-post="${item.reflection_post_id}">📖 閱讀心得《${escapeHtml(item.reflection_post_title || "相關文章")}》</button>`
          : `<span class="mono-muted">${item.completed_at ? `完成於 ${escapeHtml(item.completed_at)}` : "點擊狀態膠囊可快速切換"}</span>`;

        return `
          <div class="exp-card status-${escapeHtml(item.status)}" data-exp-id="${item.id}">
            <div class="exp-top">
              <div class="exp-badges">
                <span class="exp-cat-tag">${escapeHtml(item.category)}</span>
                <span class="exp-term">${escapeHtml(item.target_term)}</span>
              </div>
              <button class="status-cycle-btn ${escapeHtml(item.status)}" data-cycle-exp="${item.id}" title="點擊切換狀態">
                ${STATUS_LABELS[item.status] || item.status}
              </button>
            </div>
            <h3 class="exp-title">${escapeHtml(item.title)}</h3>
            <p class="exp-desc">${escapeHtml(item.description || "還沒有補充細節，隨時可以編輯紀錄行動想法。")}</p>
            <div class="exp-progress-row">
              <input type="range" class="exp-slider" min="0" max="100" step="5" value="${item.progress}" data-slider-exp="${item.id}" aria-label="完成進度" />
              <span class="exp-pct-text" data-pct-exp="${item.id}">${item.progress}%</span>
            </div>
            <div class="exp-footer">
              ${reflectionBtn}
              <div class="exp-card-actions">
                <button class="btn btn-ghost btn-sm" data-edit-exp="${item.id}">編輯</button>
                <button class="btn btn-danger-ghost btn-sm" data-del-exp="${item.id}">刪除</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-open-post]").forEach((btn) => {
      btn.addEventListener("click", () => openReader(Number(btn.dataset.openPost)));
    });

    grid.querySelectorAll("[data-cycle-exp]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.cycleExp);
        const item = state.explorations.find((x) => x.id === id);
        if (!item) return;
        const nextStatus = NEXT_STATUS[item.status] || "in_progress";
        const nextProgress = nextStatus === "completed" ? 100 : nextStatus === "in_progress" ? Math.max(25, item.progress === 100 ? 50 : item.progress) : 0;
        await updateExploration(id, { status: nextStatus, progress: nextProgress });
      });
    });

    grid.querySelectorAll("[data-slider-exp]").forEach((slider) => {
      const id = Number(slider.dataset.sliderExp);
      const pctEl = grid.querySelector(`[data-pct-exp="${id}"]`);
      slider.addEventListener("input", () => {
        if (pctEl) pctEl.textContent = `${slider.value}%`;
      });
      slider.addEventListener("change", async () => {
        const val = Number(slider.value);
        const status = val === 100 ? "completed" : val > 0 ? "in_progress" : "planned";
        await updateExploration(id, { progress: val, status });
      });
    });

    grid.querySelectorAll("[data-edit-exp]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = state.explorations.find((x) => x.id === Number(btn.dataset.editExp));
        if (item) openExplorationModal(item);
      });
    });

    grid.querySelectorAll("[data-del-exp]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("確定要刪除這個探索目標嗎？")) return;
        const id = Number(btn.dataset.delExp);
        try {
          await apiFetch(`/api/explorations/${id}`, { method: "DELETE" });
          state.explorations = state.explorations.filter((x) => x.id !== id);
          renderExplorations();
          showToast("已移除探索目標");
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  async function updateExploration(id, patch) {
    try {
      const data = await apiFetch(`/api/explorations/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      const idx = state.explorations.findIndex((x) => x.id === id);
      if (idx >= 0) state.explorations[idx] = data.exploration;
      renderExplorations();
      if (data.exploration.status === "completed") {
        showToast("🎉 太棒了！又完成一項多元探索！");
      }
    } catch (err) {
      showToast(err.message);
    }
  }

  function openExplorationModal(item = null) {
    $("#explorationForm").reset();
    $("#expIdInput").value = item ? item.id : "";
    $("#expModalHeading").textContent = item ? "編輯探索目標" : "新增多元探索目標";
    $("#expTitleInput").value = item ? item.title : "";
    $("#expCategoryInput").value = item ? item.category : "排球突破";
    $("#expTermInput").value = item ? item.target_term : "本學期";
    $("#expStatusInput").value = item ? item.status : "planned";
    const prog = item ? item.progress : 0;
    $("#expProgressInput").value = prog;
    $("#expProgressVal").textContent = `${prog}%`;
    $("#expDescInput").value = item ? item.description : "";

    const postSelect = $("#expReflectionPostInput");
    postSelect.innerHTML = `<option value="">不連結文章</option>` +
      state.posts
        .map((p) => `<option value="${p.id}">${escapeHtml(p.title)}</option>`)
        .join("");
    postSelect.value = item && item.reflection_post_id ? String(item.reflection_post_id) : "";

    openModal("#explorationModal");
  }

  // ==================== Render Growth Timeline ====================
  function openMilestoneModal(ms = null) {
    $("#milestoneForm").reset();
    $("#msIdInput").value = ms ? ms.id : "";
    $("#msModalHeading").textContent = ms ? "編輯成長里程碑" : "記錄新的成長里程碑";
    $("#saveMilestoneBtn").textContent = ms ? "更新里程碑" : "加入時間軸";
    const now = new Date();
    const defaultDate = `${now.getFullYear()}.${String(now.getMonth() + 1).padStart(2, "0")}`;
    $("#msDateInput").value = ms ? ms.date_label : defaultDate;
    $("#msIconInput").value = ms ? (ms.icon || "🏐") : "🏐";
    $("#msTitleInput").value = ms ? ms.title : "";
    $("#msTagInput").value = ms ? ms.tag : "排球突破";
    $("#msDescInput").value = ms ? ms.description : "";
    openModal("#milestoneModal");
  }

  function renderMilestones() {
    const list = $("#timelineList");
    if (!state.milestones.length) {
      list.innerHTML = `<div class="empty-state">記錄下排球隊與國中生活的第一個成長里程碑吧！</div>`;
      return;
    }

    list.innerHTML = state.milestones
      .map(
        (m) => `
        <div class="timeline-item">
          <div class="timeline-dot" aria-hidden="true">${escapeHtml(m.icon || "🏐")}</div>
          <div class="timeline-head">
            <div class="timeline-meta">
              <span class="timeline-date">${escapeHtml(m.date_label)}</span>
              <span class="timeline-tag">${escapeHtml(m.tag)}</span>
            </div>
            <div class="log-actions">
              <button class="btn btn-ghost btn-sm" data-edit-ms="${m.id}">✏️ 編輯</button>
              <button class="log-del-btn" data-del-ms="${m.id}" title="刪除此里程碑">✕</button>
            </div>
          </div>
          <h3 class="timeline-title">${escapeHtml(m.title)}</h3>
          <p class="timeline-desc">${escapeHtml(m.description)}</p>
        </div>
      `
      )
      .join("");

    list.querySelectorAll("[data-edit-ms]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ms = state.milestones.find((m) => m.id === Number(btn.dataset.editMs));
        if (ms) openMilestoneModal(ms);
      });
    });

    list.querySelectorAll("[data-del-ms]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm("確定要刪除這個成長里程碑嗎？")) return;
        const id = Number(btn.dataset.delMs);
        try {
          await apiFetch(`/api/milestones/${id}`, { method: "DELETE" });
          state.milestones = state.milestones.filter((m) => m.id !== id);
          renderMilestones();
          showToast("已刪除里程碑");
        } catch (err) {
          showToast(err.message);
        }
      });
    });
  }

  // ==================== Event Bindings ====================
  function bindEvents() {
    // Modal close handlers
    wireModalClose("#readerModal", ["#closeReaderBtn"]);
    wireModalClose("#composerModal", ["#closeComposerBtn"]);
    wireModalClose("#explorationModal", ["#closeExplorationModalBtn", "#cancelExplorationBtn"]);
    wireModalClose("#milestoneModal", ["#closeMilestoneModalBtn", "#cancelMilestoneBtn"]);
    wireModalClose("#settingsModal", ["#closeSettingsModalBtn", "#cancelSettingsBtn"]);

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        ["#readerModal", "#composerModal", "#explorationModal", "#milestoneModal", "#settingsModal"].forEach((id) => {
          if (!$(id).classList.contains("hidden")) closeModal(id);
        });
      }
    });

    // Open composer buttons
    ["#openComposerBtn", "#heroWriteBtn", "#sectionWriteBtn"].forEach((sel) => {
      $(sel).addEventListener("click", () => openComposer(null));
    });

    // Reader edit & delete
    $("#readerEditBtn").addEventListener("click", () => {
      if (!state.activePost) return;
      const target = state.activePost;
      closeModal("#readerModal");
      openComposer(target);
    });

    $("#readerDeleteBtn").addEventListener("click", async () => {
      if (!state.activePost) return;
      if (!confirm(`確定要刪除《${state.activePost.title}》嗎？此動作無法復原。`)) return;
      try {
        const data = await apiFetch(`/api/posts/${state.activePost.id}`, { method: "DELETE" });
        state.posts = state.posts.filter((p) => p.id !== state.activePost.id);
        state.stats = data.stats;
        state.activePost = null;
        closeModal("#readerModal");
        renderStats();
        renderArticles();
        showToast("文章已刪除");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Quick daily check-in form
    $("#quickCheckinForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = $("#quickCheckinInput");
      const note = input.value.trim();
      if (!note) return;
      try {
        const data = await apiFetch("/api/checkins", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ note }),
        });
        input.value = "";
        state.stats = data.stats;
        renderStats();
        showToast("🔥 打卡成功！今天的輸出已經記錄在熱力圖上了");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Detailed check-in toggle & submit (supports create and edit)
    function resetDetailedCheckinForm() {
      $("#checkinEditId").value = "";
      $("#checkinNote").value = "";
      $("#checkinWords").value = "";
      if (state.stats) $("#checkinDate").value = state.stats.today;
      $("#saveDetailedCheckinBtn").textContent = "儲存打卡紀錄";
    }

    $("#toggleDetailedCheckinBtn").addEventListener("click", () => {
      const form = $("#detailedCheckinForm");
      if (form.classList.contains("hidden")) {
        resetDetailedCheckinForm();
        form.classList.remove("hidden");
      } else {
        form.classList.add("hidden");
      }
    });
    $("#cancelDetailedCheckinBtn").addEventListener("click", () => {
      resetDetailedCheckinForm();
      $("#detailedCheckinForm").classList.add("hidden");
    });
    $("#detailedCheckinForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const editId = $("#checkinEditId").value;
      const payload = {
        log_date: $("#checkinDate").value,
        word_count: $("#checkinWords").value,
        note: $("#checkinNote").value.trim(),
      };
      try {
        const url = editId ? `/api/checkins/${editId}` : "/api/checkins";
        const method = editId ? "PUT" : "POST";
        const data = await apiFetch(url, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        resetDetailedCheckinForm();
        $("#detailedCheckinForm").classList.add("hidden");
        state.stats = data.stats;
        renderStats();
        showToast(editId ? "✓ 已更新打卡紀錄" : "✓ 已儲存打卡紀錄並更新熱力圖");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Article filters
    $$("#categoryFilterPills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        $$("#categoryFilterPills .pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        state.filters.category = pill.dataset.category;
        renderArticles();
      });
    });

    $$(".status-switch .switch-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$(".status-switch .switch-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.filters.status = btn.dataset.status;
        renderArticles();
      });
    });

    $("#articleSearchInput").addEventListener("input", (e) => {
      state.filters.q = e.target.value;
      renderArticles();
    });

    // Composer tools & swatches
    $$("#themeSwatches .swatch").forEach((sw) => {
      sw.addEventListener("click", () => selectCoverSwatch(sw.dataset.theme));
    });

    $("#coverFileInput").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const fd = new FormData();
      fd.append("file", file);
      $("#uploadStatusText").textContent = "上傳中…";
      try {
        const data = await apiFetch("/api/upload", { method: "POST", body: fd });
        $("#postCoverImageInput").value = data.url;
        $("#uploadStatusText").textContent = "✓ 封面已上傳";
        showToast("封面圖片上傳成功");
      } catch (err) {
        $("#uploadStatusText").textContent = "";
        showToast(err.message);
      }
    });

    $$(".md-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ta = $("#postContentInput");
        const snippet = btn.dataset.md.replace(/\\n/g, "\n");
        const start = ta.selectionStart;
        const end = ta.selectionEnd;
        ta.value = ta.value.slice(0, start) + snippet + ta.value.slice(end);
        ta.focus();
        ta.selectionStart = ta.selectionEnd = start + snippet.length;
        scheduleMarkdownPreview();
      });
    });

    $$(".md-view-tabs .tab-mini").forEach((tab) => {
      tab.addEventListener("click", () => {
        $$(".md-view-tabs .tab-mini").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        const panes = $("#mdPanes");
        panes.classList.remove("view-split", "view-write", "view-preview");
        panes.classList.add(`view-${tab.dataset.editorView}`);
      });
    });

    $("#postContentInput").addEventListener("input", scheduleMarkdownPreview);

    $("#composerForm").addEventListener("submit", (e) => {
      e.preventDefault();
      submitPost("published");
    });
    $("#saveDraftBtn").addEventListener("click", () => submitPost("draft"));

    // Exploration filters & modal
    $$("#expStatusPills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        $$("#expStatusPills .pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        state.filters.expStatus = pill.dataset.expStatus;
        renderExplorations();
      });
    });

    $$("#expCategoryPills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        $$("#expCategoryPills .pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        state.filters.expCat = pill.dataset.expCat;
        renderExplorations();
      });
    });

    $("#openExplorationModalBtn").addEventListener("click", () => openExplorationModal(null));
    $("#expProgressInput").addEventListener("input", (e) => {
      $("#expProgressVal").textContent = `${e.target.value}%`;
    });
    $("#expStatusInput").addEventListener("change", (e) => {
      if (e.target.value === "completed") {
        $("#expProgressInput").value = 100;
        $("#expProgressVal").textContent = "100%";
      }
    });

    $("#explorationForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = $("#expIdInput").value;
      const payload = {
        title: $("#expTitleInput").value.trim(),
        category: $("#expCategoryInput").value,
        target_term: $("#expTermInput").value.trim() || "本學期",
        status: $("#expStatusInput").value,
        progress: Number($("#expProgressInput").value),
        description: $("#expDescInput").value.trim(),
        reflection_post_id: $("#expReflectionPostInput").value ? Number($("#expReflectionPostInput").value) : null,
      };
      try {
        const url = id ? `/api/explorations/${id}` : "/api/explorations";
        const method = id ? "PUT" : "POST";
        const data = await apiFetch(url, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (id) {
          const idx = state.explorations.findIndex((x) => x.id === Number(id));
          if (idx >= 0) state.explorations[idx] = data.exploration;
        } else {
          state.explorations.unshift(data.exploration);
        }
        renderExplorations();
        closeModal("#explorationModal");
        showToast(id ? "已更新探索目標" : "🧭 已加入多元探索清單！");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Milestone modal (create & edit)
    $("#openMilestoneModalBtn").addEventListener("click", () => openMilestoneModal(null));

    $("#milestoneForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = $("#msIdInput").value;
      const payload = {
        date_label: $("#msDateInput").value.trim(),
        icon: $("#msIconInput").value,
        title: $("#msTitleInput").value.trim(),
        tag: $("#msTagInput").value.trim() || "成長里程碑",
        description: $("#msDescInput").value.trim(),
      };
      try {
        const url = id ? `/api/milestones/${id}` : "/api/milestones";
        const method = id ? "PUT" : "POST";
        const data = await apiFetch(url, {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (id) {
          const idx = state.milestones.findIndex((m) => m.id === Number(id));
          if (idx >= 0) state.milestones[idx] = data.milestone;
        } else {
          state.milestones.unshift(data.milestone);
        }
        renderMilestones();
        closeModal("#milestoneModal");
        showToast(id ? "✓ 里程碑已更新！" : "🏐 已記錄新的成長里程碑！");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Personalization & Theme settings modal
    function selectPresetCard(preset) {
      $("#setThemePreset").value = preset;
      $$("#themePresetGrid .preset-card").forEach((card) => {
        card.classList.toggle("active", card.dataset.preset === preset);
      });
      applyThemePreset(preset);
    }

    function openSettingsModal() {
      const s = state.settings;
      if (!s) return;
      $("#setSiteTitle").value = s.site_title;
      $("#setAvatarText").value = s.avatar_text;
      $("#setIssueTag").value = s.issue_tag || "VOLLEYBALL · 國三 × 國二";
      $("#setHeroTitle").value = s.hero_title || "在球場上全力起跳，\n也在生活裡寫下閃亮的成長。";
      $("#setSubtitle").value = s.subtitle;
      $("#setAuthorName").value = s.author_name;
      $("#setWeeklyGoal").value = s.weekly_goal;
      $("#setAuthorRole").value = s.author_role;
      $("#setAuthorBio").value = s.author_bio;
      selectPresetCard(s.theme_preset || "journal");
      openModal("#settingsModal");
    }

    ["#openSettingsBtn", "#heroEditProfileBtn"].forEach((sel) => {
      const el = $(sel);
      if (el) el.addEventListener("click", openSettingsModal);
    });

    $$("#themePresetGrid .preset-card").forEach((card) => {
      card.addEventListener("click", () => selectPresetCard(card.dataset.preset));
    });

    // Restore saved theme if modal closed without saving
    ["#closeSettingsModalBtn", "#cancelSettingsBtn"].forEach((sel) => {
      $(sel).addEventListener("click", () => {
        if (state.settings) applyThemePreset(state.settings.theme_preset || "journal");
      });
    });

    $("#settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        site_title: $("#setSiteTitle").value.trim(),
        avatar_text: $("#setAvatarText").value.trim(),
        issue_tag: $("#setIssueTag").value.trim(),
        hero_title: $("#setHeroTitle").value.trim(),
        subtitle: $("#setSubtitle").value.trim(),
        author_name: $("#setAuthorName").value.trim(),
        weekly_goal: Number($("#setWeeklyGoal").value),
        author_role: $("#setAuthorRole").value.trim(),
        author_bio: $("#setAuthorBio").value.trim(),
        theme_preset: $("#setThemePreset").value,
      };
      try {
        const data = await apiFetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        state.settings = data.settings;
        state.stats = data.stats;
        renderSettings();
        renderStats();
        closeModal("#settingsModal");
        showToast("✓ 首頁文字與主題外觀已儲存！");
      } catch (err) {
        showToast(err.message);
      }
    });

    // Active nav highlight on scroll
    const sections = ["overview", "habit", "articles", "explorations", "timeline"];
    window.addEventListener(
      "scroll",
      () => {
        const y = window.scrollY + 120;
        let current = "overview";
        for (const id of sections) {
          const el = document.getElementById(id);
          if (el && el.offsetTop <= y) current = id;
        }
        $$(".main-nav .nav-link").forEach((a) => {
          a.classList.toggle("active", a.dataset.section === current);
        });
      },
      { passive: true }
    );
  }

  // ==================== Bootstrap ====================
  async function init() {
    bindEvents();
    try {
      const data = await apiFetch("/api/bootstrap");
      state.settings = data.settings;
      state.stats = data.stats;
      state.posts = data.posts;
      state.explorations = data.explorations;
      state.milestones = data.milestones;

      renderSettings();
      renderStats();
      renderArticles();
      renderExplorations();
      renderMilestones();
    } catch (err) {
      showToast("載入資料失敗：" + err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
