/* Lumio website embed. The public site ID is safe to publish; server API keys are not. */
(function () {
  "use strict";
  var script = document.currentScript;
  if (!script) return;
  var siteId = script.getAttribute("data-lumio-site");
  var apiBase = (script.getAttribute("data-lumio-api") || "").replace(/\/$/, "");
  var appOrigin;
  try { appOrigin = new URL(script.src).origin; } catch (_) { return; }
  if (!siteId || !apiBase || !/^[0-9a-f-]{36}$/i.test(siteId)) {
    console.warn("Lumio embed: set data-lumio-site and data-lumio-api.");
    return;
  }
  var mode = script.getAttribute("data-lumio-mode") === "inline" ? "inline" : "floating";
  var container = mode === "inline" && script.getAttribute("data-lumio-container")
    ? document.querySelector(script.getAttribute("data-lumio-container")) : script.parentElement;
  if (!container) return;

  fetch(apiBase + "/public/integrations/" + encodeURIComponent(siteId) + "/bootstrap", {
    method: "GET", mode: "cors", credentials: "omit", cache: "no-store"
  }).then(function (response) {
    if (!response.ok) throw new Error("This website origin is not authorized or the integration is inactive.");
    return response.json();
  }).then(function (bootstrap) {
    var config = bootstrap.website;
    var color = /^#[0-9a-f]{6}$/i.test(config.primary_color) ? config.primary_color : "#35b88b";
    var frame = document.createElement("iframe");
    frame.title = config.name + " chat";
    frame.src = appOrigin + "/embed/" + encodeURIComponent(siteId);
    frame.referrerPolicy = "origin";
    frame.setAttribute("sandbox", "allow-scripts allow-same-origin allow-forms allow-popups");
    frame.style.cssText = "width:100%;height:100%;border:0;background:#fff;display:block;";
    var wrapper = document.createElement("div");
    wrapper.appendChild(frame);
    var launcher = null;
    var open = false;

    function setOpen(next) {
      open = next;
      if (mode === "floating") {
        wrapper.style.display = open ? "block" : "none";
        launcher.setAttribute("aria-expanded", String(open));
        launcher.setAttribute("aria-label", (open ? "Close " : "Open ") + config.name + " chat");
      }
    }
    function initialize() {
      frame.contentWindow.postMessage({ type: "lumio:init", siteId: siteId,
        token: bootstrap.token, apiBase: apiBase, website: config }, appOrigin);
    }
    window.addEventListener("message", function (event) {
      if (event.origin !== appOrigin || event.source !== frame.contentWindow || !event.data) return;
      if (event.data.type === "lumio:ready" && event.data.siteId === siteId) initialize();
      if (event.data.type === "lumio:close" && mode === "floating") setOpen(false);
    });
    frame.addEventListener("load", initialize);

    if (mode === "inline") {
      wrapper.style.cssText = "width:100%;height:620px;min-height:420px;max-height:85vh;overflow:hidden;border:1px solid #dbe7e2;border-radius:18px;box-shadow:0 16px 40px #0c2b211c;";
      container.appendChild(wrapper);
    } else {
      var left = config.position === "bottom-left";
      wrapper.style.cssText = "position:fixed;bottom:88px;" + (left ? "left:20px;" : "right:20px;") +
        "width:min(390px,calc(100vw - 28px));height:min(620px,calc(100dvh - 108px));" +
        "display:none;overflow:hidden;border-radius:18px;box-shadow:0 20px 70px #0c2b2140;z-index:2147483000;background:#fff;";
      launcher = document.createElement("button");
      launcher.type = "button";
      launcher.setAttribute("aria-expanded", "false");
      launcher.setAttribute("aria-label", "Open " + config.name + " chat");
      launcher.style.cssText = "position:fixed;bottom:20px;" + (left ? "left:20px;" : "right:20px;") +
        "z-index:2147483001;display:flex;align-items:center;gap:9px;max-width:calc(100vw - 28px);" +
        "border:0;border-radius:999px;padding:12px 17px;background:" + color + ";color:#fff;" +
        "box-shadow:0 12px 30px #0c2b2140;font:600 14px system-ui,sans-serif;cursor:pointer;";
      if (config.logo_url) {
        var logo = document.createElement("img");
        logo.src = config.logo_url;
        logo.alt = "";
        logo.style.cssText = "width:24px;height:24px;object-fit:contain;border-radius:50%;background:#fff;";
        launcher.appendChild(logo);
      } else {
        var mark = document.createElement("span");
        mark.textContent = "✦";
        mark.setAttribute("aria-hidden", "true");
        launcher.appendChild(mark);
      }
      var label = document.createElement("span");
      label.textContent = config.name;
      launcher.appendChild(label);
      launcher.addEventListener("click", function () { setOpen(!open); });
      (document.body || document.documentElement).appendChild(wrapper);
      (document.body || document.documentElement).appendChild(launcher);
    }
  }).catch(function (error) { console.warn("Lumio embed:", error.message); });
})();
