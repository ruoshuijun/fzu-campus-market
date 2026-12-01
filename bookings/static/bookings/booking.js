/* 成员三：预订按钮 / 取消 / 双方确认的统一前端逻辑。
 * 只通过 fetch + FormData + CSRF 调用已注册的 POST 入口；按钮禁用仅作体验，
 * 服务端仍会独立校验权限与状态。片段可能在同一页被 include 多次，用全局标记防重复初始化。
 */
(function () {
  "use strict";
  if (window.__fzuBookingScriptLoaded) return;
  window.__fzuBookingScriptLoaded = true;

  var ACTIONS = {
    reserve: { ok: "预订成功，正在刷新…", running: "正在提交预订…", fail: "预订失败" },
    cancel: { ok: "预订已取消，正在刷新…", running: "正在取消…", fail: "取消失败" },
    confirm: { ok: "已记录本次确认，正在刷新…", running: "正在提交确认…", fail: "确认失败" }
  };

  function csrfToken() {
    var input = document.querySelector("input[name=csrfmiddlewaretoken]");
    if (input && input.value) return input.value;
    var matched = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return matched ? decodeURIComponent(matched[1]) : "";
  }

  function feedbackBox(button) {
    var container = button.closest("[data-booking-entry], [data-booking-summary], .item");
    var box = container ? container.querySelector("[data-booking-feedback]") : null;
    if (!box) {
      box = document.createElement("p");
      box.className = "booking-feedback";
      box.setAttribute("data-booking-feedback", "");
      box.setAttribute("role", "status");
      button.insertAdjacentElement("afterend", box);
    }
    box.hidden = false;
    return box;
  }

  function showMessage(box, text, isError) {
    box.textContent = text;
    box.className = "notice booking-feedback";
    box.style.borderLeftColor = isError ? "#b23b3b" : "";
    box.style.color = isError ? "#8f2f2f" : "";
  }

  function parse(response) {
    return response
      .json()
      .catch(function () {
        return {};
      })
      .then(function (body) {
        return { ok: response.ok, status: response.status, body: body || {} };
      });
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-booking-action]");
    if (!button || button.disabled) return;
    event.preventDefault();

    var action = button.getAttribute("data-booking-action");
    var url = button.getAttribute("data-booking-url");
    var copy = ACTIONS[action] || { ok: "操作成功，正在刷新…", running: "正在提交…", fail: "操作失败" };
    if (!url) return;

    var box = feedbackBox(button);
    var body = new FormData();
    if (action === "reserve") {
      body.append("request_key", button.getAttribute("data-request-key") || "");
    }

    button.disabled = true;
    showMessage(box, copy.running, false);

    fetch(url, {
      method: "POST",
      body: body,
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrfToken(), "X-Requested-With": "XMLHttpRequest" }
    })
      .then(parse)
      .then(function (result) {
        if (!result.ok) {
          var error = (result.body && result.body.error) || {};
          showMessage(box, copy.fail + "（HTTP " + result.status + "）：" + (error.message || "请稍后重试"), true);
          button.disabled = false;
          return;
        }
        var data = (result.body && result.body.data) || {};
        var text = copy.ok;
        if (action === "confirm") {
          text = data.status === "COMPLETED" ? "双方已确认，交易完成，正在刷新…" : "已记录你的确认，等待对方确认…";
        }
        if (action === "cancel" && data.status === "CANCELLED") {
          text = "预订已取消，物品恢复可预订，正在刷新…";
        }
        showMessage(box, text, false);
        window.setTimeout(function () {
          window.location.reload();
        }, 700);
      })
      .catch(function () {
        showMessage(box, copy.fail + "：网络异常，请检查后重试。", true);
        button.disabled = false;
      });
  });
})();
