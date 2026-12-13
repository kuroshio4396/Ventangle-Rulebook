(function () {
  "use strict";

  var root = document.documentElement;
  var script = document.currentScript;
  var kind = script ? script.getAttribute("data-webhelp-kind") || "" : "";
  var setting = "light";
  var fontSize = 16;
  var uiFontSize = 14;

  function needsLegacyRuntime() {
    return !window.Promise || !window.Object || !Object.keys || !window.Array ||
      !Array.prototype.forEach || !Array.prototype.find || !Array.from ||
      !window.String || !String.prototype.trim || !window.Element ||
      !Element.prototype.closest || !Element.prototype.remove ||
      !window.NodeList || !NodeList.prototype.forEach ||
      !("classList" in root);
  }

  function loadLegacyRuntime() {
    var current = script;
    var scripts;
    var source;
    if (!current) {
      scripts = document.getElementsByTagName("script");
      current = scripts[scripts.length - 1];
    }
    source = current && current.src ? current.src.replace(/[^\\/?#]*(?:[?#].*)?$/, "webhelp-legacy.js") : "assets/webhelp-legacy.js";
    if (document.write) {
      document.write("<script src=\"" + source.replace(/\"/g, "&quot;") + "\"><\/script>");
    }
  }

  if (needsLegacyRuntime()) loadLegacyRuntime();

  try {
    var storedTheme = window.localStorage.getItem("ventangle.webhelp.theme");
    if (/^(light|dark|system)$/.test(storedTheme || "")) setting = storedTheme;
    var storedFontSize = parseInt(window.localStorage.getItem("ventangle.webhelp.fontSize"), 10);
    if (storedFontSize >= 14 && storedFontSize <= 48) fontSize = storedFontSize;
    var storedUiFontSize = parseInt(window.localStorage.getItem("ventangle.webhelp.uiFontSize"), 10);
    if (storedUiFontSize >= 12 && storedUiFontSize <= 24) uiFontSize = storedUiFontSize;
  } catch (error) {}

  var resolved = setting;
  if (setting === "system") {
    try {
      resolved = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    } catch (error) {
      resolved = "light";
    }
  }

  if (kind !== "shell" && window.parent !== window) {
    try {
      var parentTheme = window.parent.document.documentElement.getAttribute("data-resolved-theme");
      if (/^(light|dark)$/.test(parentTheme || "")) resolved = parentTheme;
    } catch (error) {}
  }

  root.style.setProperty("--webhelp-font-size", fontSize + "px");
  root.style.setProperty("--webhelp-ui-font-size", uiFontSize + "px");
  if (kind === "shell") {
    root.setAttribute("data-theme", setting);
    root.setAttribute("data-resolved-theme", resolved);
  } else {
    root.setAttribute("data-webhelp-theme", resolved);
    if (kind === "nav" || kind === "search") root.setAttribute("data-search-theme", resolved);
    if (kind === "topic" && (" " + root.className + " ").indexOf(" webhelp-topic-document ") === -1) {
      root.className += (root.className ? " " : "") + "webhelp-topic-document";
    }
  }

  // Top-level R18 adult verification prepaint lock (prevents FOUC on shell & direct topic pages)
  try {
    if (window.top === window && kind !== "nav" && kind !== "search") {
      var ageOk = false;
      try {
        ageOk = window.localStorage.getItem("ventangle.ageVerified.v1") === "adult_18_confirmed";
      } catch (e) {}
      if (!ageOk) {
        try {
          ageOk = window.sessionStorage.getItem("ventangle.ageVerified.v1") === "adult_18_confirmed";
        } catch (e) {}
      }
      if (!ageOk) {
        root.classList.add("vt-age-locked");
        var lockStyle = document.createElement("style");
        lockStyle.id = "vtAgeGateLockStyle";
        lockStyle.textContent =
          "html.vt-age-locked,html.vt-age-locked body{overflow:hidden!important;height:100%!important;}" +
          "html.vt-age-locked body>*:not(#vtAgeGateOverlay){visibility:hidden!important;pointer-events:none!important;user-select:none!important;}";
        (document.head || root).appendChild(lockStyle);
      }
      var assetBase = script && script.src ? script.src.replace(/[^\/?#]*(?:[?#].*)?$/, "") : "assets/";
      if (!document.getElementById("vtAgeGateCss")) {
        var gateCss = document.createElement("link");
        gateCss.id = "vtAgeGateCss";
        gateCss.rel = "stylesheet";
        gateCss.href = assetBase + "age-gate.css";
        (document.head || root).appendChild(gateCss);
      }
      if (!document.getElementById("vtAgeGateScript")) {
        var gateJs = document.createElement("script");
        gateJs.id = "vtAgeGateScript";
        gateJs.src = assetBase + "age-gate.js";
        gateJs.defer = true;
        (document.head || root).appendChild(gateJs);
      }
    }
  } catch (e) {}
})();
