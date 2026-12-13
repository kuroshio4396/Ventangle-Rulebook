(function () {
  "use strict";

  function esc(str) {
    return String(str == null ? "" : str).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function highlightInline(text) {
    var s = esc(text);
    s = s.replace(/《([^《》]{1,28})》/g, "<u><em>《$1》</em></u>");
    s = s.replace(/【([^【】]{1,28})】/g, "<em><u>【$1】</u></em>");
    s = s.replace(/「(BS[：:][^「」]{1,18})」/g, "<u>「$1」</u>");
    return s;
  }

  function bookBadgeClass(book) {
    if (book === "CRB") return "vt-qr-badge vt-qr-badge-crb";
    if (book === "EXP2") return "vt-qr-badge vt-qr-badge-exp2";
    if (book === "SMZ") return "vt-qr-badge vt-qr-badge-smz";
    return "vt-qr-badge";
  }

  window.initVentangleQuickRef = function (cfg) {
    var mount = document.getElementById(cfg.mountId || "vtQuickRefApp");
    if (!mount) return;

    var allItems = (cfg.items || []).map(function (item, idx) {
      item._idx = idx;
      item._search = String(item.search || (item.name + " " + (item.summary || "") + " " + (item.detail || ""))).toLowerCase();
      return item;
    });

    var state = {
      keyword: "",
      filters: {}, // key -> Set of checked values
      andFilters: {}, // key -> Set of required values (AND mode)
      ranges: {}, // key -> { min, max }
      sort: cfg.sorts && cfg.sorts.length ? cfg.sorts[0].value : "default",
      pageSize: 100,
      page: 0,
      openIds: Object.create(null),
      filtersVisible: true
    };

    // Initialize default filter states
    (cfg.filters || []).forEach(function (f) {
      if (f.mode === "and") {
        state.andFilters[f.key] = new Set();
      } else {
        state.filters[f.key] = new Set(f.options.map(function (o) { return o.value; }));
      }
    });
    (cfg.ranges || []).forEach(function (r) {
      state.ranges[r.key] = { min: r.minIndex || 0, max: r.options.length - 1 };
    });

    // Build static DOM shell
    mount.innerHTML = "";
    var wrap = document.createElement("div");
    wrap.className = "vt-qr-wrap";

    // Toolbar
    var toolbar = document.createElement("div");
    toolbar.className = "vt-qr-toolbar";

    var searchRow = document.createElement("div");
    searchRow.className = "vt-qr-search-row";

    var input = document.createElement("input");
    input.id = "input";
    input.type = "search";
    input.className = "vt-qr-input";
    input.placeholder = cfg.placeholder || "输入名称、效果、武器或关键词实时筛选……";
    input.autocomplete = "off";

    var toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "vt-qr-btn";
    toggleBtn.textContent = "隐藏筛选";

    var resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "vt-qr-btn";
    resetBtn.textContent = "重置条件";

    var expandAllBtn = document.createElement("button");
    expandAllBtn.type = "button";
    expandAllBtn.className = "vt-qr-btn";
    expandAllBtn.textContent = "展开本页详情";

    searchRow.appendChild(input);
    searchRow.appendChild(toggleBtn);
    searchRow.appendChild(resetBtn);
    if (cfg.hasDetail !== false) searchRow.appendChild(expandAllBtn);

    var statusRow = document.createElement("div");
    statusRow.className = "vt-qr-status-row";

    var countSpan = document.createElement("span");
    countSpan.className = "vt-qr-count";

    var controls = document.createElement("div");
    controls.className = "vt-qr-controls";

    var sortSelect = document.createElement("select");
    sortSelect.className = "vt-qr-select";
    sortSelect.setAttribute("aria-label", "排序方式");
    (cfg.sorts || [{ value: "default", label: "默认顺序" }]).forEach(function (s) {
      var opt = document.createElement("option");
      opt.value = s.value;
      opt.textContent = "排序：" + s.label;
      sortSelect.appendChild(opt);
    });

    var pageSizeSelect = document.createElement("select");
    pageSizeSelect.className = "vt-qr-select";
    pageSizeSelect.setAttribute("aria-label", "每页显示条数");
    [
      { v: 50, l: "50 条/页" },
      { v: 100, l: "100 条/页" },
      { v: 9999, l: "显示全部" }
    ].forEach(function (ps) {
      var opt = document.createElement("option");
      opt.value = String(ps.v);
      opt.textContent = ps.l;
      if (ps.v === state.pageSize) opt.selected = true;
      pageSizeSelect.appendChild(opt);
    });

    var pager = document.createElement("span");
    pager.className = "vt-qr-pager";
    var prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "vt-qr-btn vt-qr-btn-sm";
    prevBtn.textContent = "上一页";
    var pageInfo = document.createElement("span");
    var nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "vt-qr-btn vt-qr-btn-sm";
    nextBtn.textContent = "下一页";
    pager.appendChild(prevBtn);
    pager.appendChild(pageInfo);
    pager.appendChild(nextBtn);

    controls.appendChild(sortSelect);
    controls.appendChild(pageSizeSelect);
    controls.appendChild(pager);

    statusRow.appendChild(countSpan);
    statusRow.appendChild(controls);

    toolbar.appendChild(searchRow);
    toolbar.appendChild(statusRow);

    // Filters box
    var filtersBox = document.createElement("div");
    filtersBox.id = "filterDiv";
    filtersBox.className = "vt-qr-filters";

    var checkboxRefs = {}; // key -> [{ input, labelEl, value }]
    var rangeRefs = {}; // key -> { minSel, maxSel, options }

    (cfg.filters || []).forEach(function (f) {
      var row = document.createElement("div");
      row.className = "vt-qr-filter-row";

      var lbl = document.createElement("span");
      lbl.className = "vt-qr-filter-label";
      lbl.textContent = f.label + "：";
      row.appendChild(lbl);

      var chips = document.createElement("div");
      chips.className = "vt-qr-chips";

      if (f.mode !== "and") {
        var allBtn = document.createElement("button");
        allBtn.type = "button";
        allBtn.className = "vt-qr-btn vt-qr-btn-sm";
        allBtn.textContent = "全选/清空";
        allBtn.addEventListener("click", function () {
          var set = state.filters[f.key];
          var allChecked = set.size === f.options.length;
          set.clear();
          checkboxRefs[f.key].forEach(function (ref) {
            ref.input.checked = !allChecked;
            ref.labelEl.classList.toggle("is-checked", !allChecked);
            if (!allChecked) set.add(ref.value);
          });
          state.page = 0;
          render();
        });
        chips.appendChild(allBtn);
      }

      checkboxRefs[f.key] = [];
      f.options.forEach(function (o) {
        var isAnd = f.mode === "and";
        var checked = !isAnd;
        var chip = document.createElement("label");
        chip.className = "vt-qr-chip" + (checked ? " is-checked" : "");
        var cb = document.createElement("input");
        cb.type = "checkbox";
        cb.value = o.value;
        cb.checked = checked;
        cb.addEventListener("change", function () {
          var targetSet = isAnd ? state.andFilters[f.key] : state.filters[f.key];
          if (cb.checked) targetSet.add(o.value);
          else targetSet.delete(o.value);
          chip.classList.toggle("is-checked", cb.checked);
          state.page = 0;
          render();
        });
        var span = document.createElement("span");
        span.textContent = o.label;
        chip.appendChild(cb);
        chip.appendChild(span);
        chips.appendChild(chip);
        checkboxRefs[f.key].push({ input: cb, labelEl: chip, value: o.value });
      });

      row.appendChild(chips);
      filtersBox.appendChild(row);
    });

    (cfg.ranges || []).forEach(function (r) {
      var row = document.createElement("div");
      row.className = "vt-qr-filter-row";
      var lbl = document.createElement("span");
      lbl.className = "vt-qr-filter-label";
      lbl.textContent = r.label + "：";
      row.appendChild(lbl);

      var box = document.createElement("div");
      box.className = "vt-qr-range";
      var minSel = document.createElement("select");
      minSel.className = "vt-qr-select";
      var maxSel = document.createElement("select");
      maxSel.className = "vt-qr-select";

      r.options.forEach(function (o, i) {
        var o1 = document.createElement("option");
        o1.value = String(i);
        o1.textContent = o.label;
        if (i === 0) o1.selected = true;
        minSel.appendChild(o1);

        var o2 = document.createElement("option");
        o2.value = String(i);
        o2.textContent = o.label;
        if (i === r.options.length - 1) o2.selected = true;
        maxSel.appendChild(o2);
      });

      function onRangeChange(which) {
        var mi = parseInt(minSel.value, 10);
        var ma = parseInt(maxSel.value, 10);
        if (mi > ma) {
          if (which === "min") { ma = mi; maxSel.value = String(ma); }
          else { mi = ma; minSel.value = String(mi); }
        }
        state.ranges[r.key] = { min: mi, max: ma };
        state.page = 0;
        render();
      }
      minSel.addEventListener("change", function () { onRangeChange("min"); });
      maxSel.addEventListener("change", function () { onRangeChange("max"); });

      box.appendChild(minSel);
      var dash = document.createElement("span");
      dash.textContent = "至";
      box.appendChild(dash);
      box.appendChild(maxSel);
      row.appendChild(box);
      filtersBox.appendChild(row);
      rangeRefs[r.key] = { minSel: minSel, maxSel: maxSel, options: r.options };
    });

    // Table container
    var tableWrap = document.createElement("div");
    tableWrap.className = "vt-qr-table-wrap";
    var table = document.createElement("table");
    table.className = "vt-qr-table";
    table.setAttribute("data-table-enhanced", "true");
    var thead = document.createElement("thead");
    var headTr = document.createElement("tr");
    (cfg.columns || []).forEach(function (col) {
      var th = document.createElement("th");
      th.textContent = col.label;
      if (col.width) th.style.width = col.width;
      headTr.appendChild(th);
    });
    thead.appendChild(headTr);
    var tbody = document.createElement("tbody");
    table.appendChild(thead);
    table.appendChild(tbody);
    tableWrap.appendChild(table);

    wrap.appendChild(toolbar);
    wrap.appendChild(filtersBox);
    wrap.appendChild(tableWrap);
    mount.appendChild(wrap);

    function filterItems() {
      var kw = state.keyword.trim().toLowerCase();
      var kwTokens = kw ? kw.split(/\s+/).filter(Boolean) : [];

      return allItems.filter(function (item) {
        if (kwTokens.length) {
          for (var k = 0; k < kwTokens.length; k++) {
            if (item._search.indexOf(kwTokens[k]) === -1) return false;
          }
        }
        // OR checkbox groups
        var fKeys = Object.keys(state.filters);
        for (var i = 0; i < fKeys.length; i++) {
          var fk = fKeys[i];
          var allowed = state.filters[fk];
          if (!allowed.size) return false;
          var vals = Array.isArray(item[fk]) ? item[fk] : [item[fk]];
          var matched = vals.some(function (v) { return allowed.has(String(v)); });
          if (!matched) return false;
        }
        // AND checkbox groups
        var aKeys = Object.keys(state.andFilters);
        for (var j = 0; j < aKeys.length; j++) {
          var ak = aKeys[j];
          var req = state.andFilters[ak];
          if (!req.size) continue;
          var itemVals = Array.isArray(item[ak]) ? item[ak] : [item[ak]];
          var allMatch = true;
          req.forEach(function (rv) {
            if (itemVals.indexOf(rv) === -1) allMatch = false;
          });
          if (!allMatch) return false;
        }
        // Range selectors
        var rKeys = Object.keys(state.ranges);
        for (var r = 0; r < rKeys.length; r++) {
          var rk = rKeys[r];
          var rr = state.ranges[rk];
          var opts = rangeRefs[rk].options;
          var minVal = opts[rr.min].num;
          var maxVal = opts[rr.max].num;
          var numVal = typeof item[rk] === "number" ? item[rk] : 0;
          if (numVal < minVal || numVal > maxVal) return false;
        }
        return true;
      });
    }

    function sortItems(list) {
      var s = state.sort;
      var copy = list.slice();
      if (s === "name") {
        copy.sort(function (a, b) { return String(a.name).localeCompare(String(b.name), "zh-CN"); });
      } else if (s === "num_asc") {
        copy.sort(function (a, b) { return (a.sortNum || 0) - (b.sortNum || 0) || a._idx - b._idx; });
      } else if (s === "num_desc") {
        copy.sort(function (a, b) { return (b.sortNum || 0) - (a.sortNum || 0) || a._idx - b._idx; });
      } else if (s === "hp_desc") {
        copy.sort(function (a, b) { return (b.hpNum || 0) - (a.hpNum || 0) || a._idx - b._idx; });
      } else if (s === "cat") {
        copy.sort(function (a, b) {
          return String(a.sortCat || "").localeCompare(String(b.sortCat || ""), "zh-CN") || a._idx - b._idx;
        });
      }
      return copy;
    }

    function renderDetailRow(item) {
      var tr = document.createElement("tr");
      tr.className = "vt-qr-detail-row";
      var td = document.createElement("td");
      td.colSpan = cfg.columns.length;
      var box = document.createElement("div");
      box.className = "vt-qr-detail-box";
      if (item.cond) {
        box.innerHTML += "<p><strong>取得/使用条件：</strong>" + highlightInline(item.cond) + "</p>";
      }
      if (item.weapons && item.weapons.length) {
        box.innerHTML += "<p><strong>武器：</strong>" + highlightInline(item.weapons.join("；")) + "</p>";
      }
      if (item.abilities && item.abilities.length) {
        box.innerHTML += "<p><strong>能力：</strong>" + highlightInline(item.abilities.join("；")) + "</p>";
      }
      if (item.detail) {
        box.innerHTML += "<p><strong>详情：</strong>" + highlightInline(item.detail) + "</p>";
      }
      if (item.flavor) {
        box.innerHTML += '<p class="vt-qr-detail-flavor">' + esc(item.flavor) + "</p>";
      }
      if (item.href) {
        box.innerHTML += '<a class="vt-qr-detail-link" href="' + esc(item.href) + '">前往原书条目页查看完整上下文 ›</a>';
      }
      td.appendChild(box);
      tr.appendChild(td);
      return tr;
    }

    var currentSlice = [];

    function render() {
      var matched = sortItems(filterItems());
      var total = matched.length;
      var pages = Math.max(1, Math.ceil(total / state.pageSize));
      if (state.page >= pages) state.page = pages - 1;
      var start = state.page * state.pageSize;
      var slice = matched.slice(start, start + state.pageSize);
      currentSlice = slice;

      countSpan.innerHTML = "匹配 <strong>" + total + "</strong> / 共 " + allItems.length + " 项" +
        (cfg.hasDetail !== false ? "（点击任意行展开详情）" : "");
      pageInfo.textContent = (state.page + 1) + " / " + pages;
      prevBtn.disabled = state.page <= 0;
      nextBtn.disabled = state.page >= pages - 1;

      tbody.innerHTML = "";
      if (!slice.length) {
        var emptyTr = document.createElement("tr");
        var emptyTd = document.createElement("td");
        emptyTd.colSpan = cfg.columns.length;
        emptyTd.className = "vt-qr-empty";
        emptyTd.textContent = "没有符合当前筛选条件的条目，请尝试放宽筛选或点击「重置条件」。";
        emptyTr.appendChild(emptyTd);
        tbody.appendChild(emptyTr);
        return;
      }

      var frag = document.createDocumentFragment();
      slice.forEach(function (item) {
        var isOpen = Boolean(state.openIds[item._idx]);
        var tr = document.createElement("tr");
        tr.className = "vt-qr-row" + (isOpen ? " is-open" : "");

        cfg.columns.forEach(function (col, cIdx) {
          var td = document.createElement("td");
          var val = item[col.key];
          if (cIdx === 0) {
            td.className = "vt-qr-name-cell";
            var iconHtml = cfg.hasDetail !== false
              ? '<span class="vt-qr-expand-icon">' + (isOpen ? "▾" : "▸") + "</span>"
              : "";
            if (item.href) {
              td.innerHTML = iconHtml + '<a href="' + esc(item.href) + '">' + esc(val) + "</a>";
              var a = td.querySelector("a");
              if (a) a.addEventListener("click", function (ev) { ev.stopPropagation(); });
            } else {
              td.innerHTML = iconHtml + esc(val);
            }
          } else if (col.type === "book") {
            td.innerHTML = '<span class="' + bookBadgeClass(val) + '">' + esc(val) + "</span>";
          } else if (col.type === "badge") {
            td.innerHTML = val ? '<span class="vt-qr-badge">' + esc(val) + "</span>" : "—";
          } else if (col.type === "rich") {
            td.innerHTML = highlightInline(val || "—");
          } else {
            td.textContent = val != null && val !== "" ? String(val) : "—";
          }
          tr.appendChild(td);
        });

        if (cfg.hasDetail !== false) {
          tr.addEventListener("click", function () {
            if (state.openIds[item._idx]) delete state.openIds[item._idx];
            else state.openIds[item._idx] = true;
            render();
          });
        }

        frag.appendChild(tr);
        if (cfg.hasDetail !== false && isOpen) {
          frag.appendChild(renderDetailRow(item));
        }
      });
      tbody.appendChild(frag);
    }

    // Bind events
    var timer = 0;
    input.addEventListener("input", function () {
      window.clearTimeout(timer);
      timer = window.setTimeout(function () {
        state.keyword = input.value;
        state.page = 0;
        render();
      }, 90);
    });

    toggleBtn.addEventListener("click", function () {
      state.filtersVisible = !state.filtersVisible;
      filtersBox.hidden = !state.filtersVisible;
      toggleBtn.textContent = state.filtersVisible ? "隐藏筛选" : "显示筛选";
    });

    resetBtn.addEventListener("click", function () {
      input.value = "";
      state.keyword = "";
      state.page = 0;
      state.openIds = Object.create(null);
      (cfg.filters || []).forEach(function (f) {
        var isAnd = f.mode === "and";
        var target = isAnd ? state.andFilters[f.key] : state.filters[f.key];
        target.clear();
        checkboxRefs[f.key].forEach(function (ref) {
          ref.input.checked = !isAnd;
          ref.labelEl.classList.toggle("is-checked", !isAnd);
          if (!isAnd) target.add(ref.value);
        });
      });
      (cfg.ranges || []).forEach(function (r) {
        state.ranges[r.key] = { min: 0, max: r.options.length - 1 };
        rangeRefs[r.key].minSel.value = "0";
        rangeRefs[r.key].maxSel.value = String(r.options.length - 1);
      });
      sortSelect.selectedIndex = 0;
      state.sort = sortSelect.value;
      render();
    });

    expandAllBtn.addEventListener("click", function () {
      var anyClosed = currentSlice.some(function (it) { return !state.openIds[it._idx]; });
      currentSlice.forEach(function (it) {
        if (anyClosed) state.openIds[it._idx] = true;
        else delete state.openIds[it._idx];
      });
      expandAllBtn.textContent = anyClosed ? "收起本页详情" : "展开本页详情";
      render();
    });

    sortSelect.addEventListener("change", function () {
      state.sort = sortSelect.value;
      state.page = 0;
      render();
    });

    pageSizeSelect.addEventListener("change", function () {
      state.pageSize = parseInt(pageSizeSelect.value, 10) || 100;
      state.page = 0;
      render();
    });

    prevBtn.addEventListener("click", function () {
      if (state.page > 0) { state.page -= 1; render(); }
    });
    nextBtn.addEventListener("click", function () {
      state.page += 1;
      render();
    });

    render();
  };
})();
