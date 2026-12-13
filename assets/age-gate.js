(function () {
  "use strict";

  var STORAGE_KEY = "ventangle.ageVerified.v1";
  var VERIFIED_VAL = "adult_18_confirmed";
  var OVERLAY_ID = "vtAgeGateOverlay";
  var LOCK_CLASS = "vt-age-locked";

  function isTopWindow() {
    try {
      return window.top === window;
    } catch (e) {
      return true;
    }
  }

  function isVerified() {
    try {
      if (window.localStorage && window.localStorage.getItem(STORAGE_KEY) === VERIFIED_VAL) {
        return true;
      }
    } catch (e) {}
    try {
      if (window.sessionStorage && window.sessionStorage.getItem(STORAGE_KEY) === VERIFIED_VAL) {
        return true;
      }
    } catch (e) {}
    return false;
  }

  function setVerified() {
    try {
      if (window.localStorage) window.localStorage.setItem(STORAGE_KEY, VERIFIED_VAL);
    } catch (e) {}
    try {
      if (window.sessionStorage) window.sessionStorage.setItem(STORAGE_KEY, VERIFIED_VAL);
    } catch (e) {}
  }

  function clearVerified() {
    try {
      if (window.localStorage) window.localStorage.removeItem(STORAGE_KEY);
    } catch (e) {}
    try {
      if (window.sessionStorage) window.sessionStorage.removeItem(STORAGE_KEY);
    } catch (e) {}
  }

  function ensureStylesheet() {
    if (document.getElementById("vtAgeGateCss")) return;
    var scripts = document.getElementsByTagName("script");
    var base = "assets/";
    for (var i = 0; i < scripts.length; i++) {
      var src = scripts[i].src || "";
      if (src.indexOf("age-gate.js") !== -1 || src.indexOf("webhelp-prepaint.js") !== -1) {
        base = src.replace(/[^\/?#]*(?:[?#].*)?$/, "");
        break;
      }
    }
    var link = document.createElement("link");
    link.id = "vtAgeGateCss";
    link.rel = "stylesheet";
    link.href = base + "age-gate.css";
    (document.head || document.documentElement).appendChild(link);
  }

  function unlock() {
    document.documentElement.classList.remove(LOCK_CLASS);
    var lockStyle = document.getElementById("vtAgeGateLockStyle");
    if (lockStyle && lockStyle.parentNode) lockStyle.parentNode.removeChild(lockStyle);
    var overlay = document.getElementById(OVERLAY_ID);
    if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
  }

  function renderMainCard(card) {
    card.innerHTML =
      '<div class="vt-age-header">' +
        '<span class="vt-age-badge" aria-hidden="true">18+</span>' +
        '<div class="vt-age-titles">' +
          '<h1 class="vt-age-title" id="vtAgeGateTitle">成年人内容访问确认（R18 准入）</h1>' +
          '<p class="vt-age-subtitle">堕天特区 Ventangle 规则书 · 非盈利跑团同好交流站点</p>' +
        '</div>' +
      '</div>' +
      '<p class="vt-age-lead">' +
        '本网站收录的《堕天特区 Ventangle》为近未来暗黑赛博奇幻题材的桌面角色扮演游戏（TRPG）规则资料，内含成人向世界观设定与跑团共识指引，<strong>仅限年满 18 周岁（或达到所在司法管辖区法定成年年龄）的成年用户阅览</strong>。' +
      '</p>' +
      '<div class="vt-age-notice" role="note">' +
        '<p class="vt-age-notice-title">免责声明与合法合规告知</p>' +
        '<ul>' +
          '<li><strong>非盈利交流</strong>：本网站为非盈利性质站点，仅供跑团同好学习与交流使用，不收取任何费用。</li>' +
          '<li><strong>尊重版权</strong>：原规则书及汉化权益归原作者、出版方及汉化组所有，本站不侵犯版权；如有异议请联系删除。</li>' +
          '<li><strong>合法合规</strong>：本站仅展示虚构 TRPG 规则文本，<strong>不提供任何非法 R18 相关内容、色情媒介或违法服务</strong>。</li>' +
        '</ul>' +
      '</div>' +
      '<label class="vt-age-check" id="vtAgeCheckLabel">' +
        '<input type="checkbox" id="vtAgeConfirmCheck">' +
        '<span>我已完整阅读上述免责声明，并郑重确认本人已年满 18 周岁（或达到当地法定成年年龄），自愿阅览本规则书内容。</span>' +
      '</label>' +
      '<p class="vt-age-error" id="vtAgeError" role="alert" aria-live="polite"></p>' +
      '<div class="vt-age-actions">' +
        '<button type="button" class="vt-age-btn vt-age-btn-secondary" id="vtAgeDeclineBtn">未满 18 周岁，退出离开</button>' +
        '<button type="button" class="vt-age-btn vt-age-btn-primary" id="vtAgeEnterBtn">我已满 18 周岁，确认进入</button>' +
      '</div>';

    var checkLabel = card.querySelector("#vtAgeCheckLabel");
    var checkInput = card.querySelector("#vtAgeConfirmCheck");
    var errorEl = card.querySelector("#vtAgeError");
    var enterBtn = card.querySelector("#vtAgeEnterBtn");
    var declineBtn = card.querySelector("#vtAgeDeclineBtn");

    checkInput.addEventListener("change", function () {
      if (checkInput.checked) {
        checkLabel.classList.remove("is-error");
        errorEl.textContent = "";
      }
    });

    enterBtn.addEventListener("click", function () {
      if (!checkInput.checked) {
        checkLabel.classList.add("is-error");
        errorEl.textContent = "请先勾选上方的成年人与免责声明确认框，再点击进入。";
        checkInput.focus();
        return;
      }
      setVerified();
      unlock();
    });

    declineBtn.addEventListener("click", function () {
      clearVerified();
      renderDeclinedCard(card);
    });
  }

  function renderDeclinedCard(card) {
    card.innerHTML =
      '<div class="vt-age-declined">' +
        '<div style="margin-bottom:12px;"><span class="vt-age-badge">18+ 访问受限</span></div>' +
        '<h3>本站仅面向成年用户开放</h3>' +
        '<p>您未确认年满 18 周岁，本网站内容已保持锁定状态。感谢您的理解与配合，请关闭当前标签页或返回上一页。</p>' +
        '<div class="vt-age-actions" style="justify-content:center;">' +
          '<button type="button" class="vt-age-btn vt-age-btn-secondary" id="vtAgeBackBtn">返回上一页</button>' +
          '<button type="button" class="vt-age-btn vt-age-btn-primary" id="vtAgeRetryBtn">误点？重新进行成年人确认</button>' +
        '</div>' +
      '</div>';

    var backBtn = card.querySelector("#vtAgeBackBtn");
    var retryBtn = card.querySelector("#vtAgeRetryBtn");
    backBtn.addEventListener("click", function () {
      if (window.history.length > 1) {
        window.history.back();
      } else {
        window.location.href = "about:blank";
      }
    });
    retryBtn.addEventListener("click", function () {
      renderMainCard(card);
    });
  }

  function openGate() {
    if (!isTopWindow()) return;
    ensureStylesheet();
    document.documentElement.classList.add(LOCK_CLASS);
    var existing = document.getElementById(OVERLAY_ID);
    if (existing) {
      var existingCard = existing.querySelector(".vt-age-card");
      if (existingCard) renderMainCard(existingCard);
      return;
    }

    var mount = function () {
      if (!document.body) return;
      if (document.getElementById(OVERLAY_ID)) return;
      var overlay = document.createElement("div");
      overlay.id = OVERLAY_ID;
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      overlay.setAttribute("aria-labelledby", "vtAgeGateTitle");

      var card = document.createElement("div");
      card.className = "vt-age-card";
      renderMainCard(card);
      overlay.appendChild(card);
      document.body.appendChild(overlay);
    };

    if (document.body) {
      mount();
    } else {
      document.addEventListener("DOMContentLoaded", mount, { once: true });
    }
  }

  function bindResetButton() {
    var btn = document.getElementById("menuResetAgeGate");
    if (!btn || btn.getAttribute("data-bound") === "1") return;
    btn.setAttribute("data-bound", "1");
    btn.addEventListener("click", function () {
      var moreMenu = document.getElementById("moreMenu");
      if (moreMenu) moreMenu.hidden = true;
      clearVerified();
      openGate();
    });
  }

  window.VentangleAgeGate = {
    isVerified: isVerified,
    open: openGate,
    reset: function () {
      clearVerified();
      openGate();
    }
  };

  if (isTopWindow()) {
    if (!isVerified()) {
      openGate();
    } else {
      unlock();
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", bindResetButton, { once: true });
    } else {
      bindResetButton();
    }
  }
})();
