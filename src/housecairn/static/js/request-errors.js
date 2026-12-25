// A request in place that fails says so (docs/developer/design-guide.md, "Actions in place").
// HTMX swaps nothing when the network is down, when the server answers 4xx or 5xx, or when the
// session ended: without this script the person sees the row unchanged and believes the action
// went through. The message goes in the live region of the undo banner (`#undo-region`), beside
// the banner of a previous action, so that its Undo stays. It leaves with the next request, or
// when a swap fills the region again. Nothing is queued: the person sends the action again.
// First-party, no library. Without script the forms post as before and the server answers.
(function () {
  "use strict";
  var script = document.currentScript;
  var region = document.getElementById("undo-region");
  if (!script || !region) {
    return;
  }
  var text = script.dataset;
  var loginPath = text.loginPath || "";

  function isWrite(detail) {
    var verb = detail && detail.requestConfig && detail.requestConfig.verb;
    return !!verb && String(verb).toLowerCase() !== "get";
  }

  function clear() {
    region.querySelectorAll("[data-request-error]").forEach(function (message) {
      message.remove();
    });
  }

  function say(message) {
    clear();
    var banner = document.createElement("div");
    banner.className = "undo-banner undo-banner-error";
    banner.setAttribute("role", "alert");
    banner.setAttribute("data-request-error", "");
    var span = document.createElement("span");
    span.textContent = message;
    banner.appendChild(span);
    region.appendChild(banner);
  }

  // The button of the form was turned off while the request ran, and the focus fell on the page:
  // it goes back to it, so that a keyboard or a screen reader can try again at once.
  function giveFocusBack(element) {
    if (!element) {
      return;
    }
    window.setTimeout(function () {
      var active = document.activeElement;
      if (active && active !== document.body) {
        return;
      }
      var target = element.matches("button, input, select, textarea, a") ? element : element.querySelector("button, input[type=submit]");
      if (target && !target.disabled && document.body.contains(target)) {
        target.focus();
      }
    }, 50);
  }

  function failed(event, message) {
    say(message);
    giveFocusBack(event.detail && event.detail.elt);
  }

  // A new request: the old message is stale, and a second try never stacks a second one.
  document.addEventListener("htmx:beforeRequest", clear);

  // The network is down, the server is not reachable, or the connection broke on the way. The
  // request may have reached the server and the answer been lost (Wi-Fi to 4G): a write never
  // says that nothing was saved.
  document.addEventListener("htmx:sendError", function (event) {
    failed(event, isWrite(event.detail) ? text.unreachable : text.failedRead);
  });

  // No answer in time: the server may have done the work. Never say that nothing was saved.
  document.addEventListener("htmx:timeout", function (event) {
    failed(event, isWrite(event.detail) ? text.timeout : text.failedRead);
  });

  // The server answered 4xx or 5xx (HTMX swaps none of them). A refusal (403 of the CSRF check
  // or of a role, 404, 400...) came before the action: nothing was saved. A 5xx can follow a
  // successful write (the action is committed before the row is rendered, and a proxy answers
  // 502 or 504 after the backend did the work): it never says that nothing was saved.
  document.addEventListener("htmx:responseError", function (event) {
    var xhr = event.detail && event.detail.xhr;
    var status = xhr ? xhr.status : 0;
    if (!isWrite(event.detail)) {
      failed(event, text.failedRead);
    } else if (status >= 400 && status < 500) {
      failed(event, text.refused);
    } else {
      failed(event, text.serverError);
    }
  });

  // The session ended: the server redirected the request to the sign-in page, and HTMX would put
  // that whole page in the row. Nothing is swapped; the person is told.
  document.addEventListener("htmx:beforeSwap", function (event) {
    var xhr = event.detail && event.detail.xhr;
    if (!xhr || !xhr.responseURL || !loginPath) {
      return;
    }
    var answered = new URL(xhr.responseURL, window.location.href).pathname;
    var asked = event.detail.pathInfo && event.detail.pathInfo.requestPath ? new URL(event.detail.pathInfo.requestPath, window.location.href).pathname : "";
    if (answered === loginPath && asked !== loginPath) {
      event.detail.shouldSwap = false;
      failed(event, isWrite(event.detail) ? text.session : text.sessionRead);
    }
  });
})();
