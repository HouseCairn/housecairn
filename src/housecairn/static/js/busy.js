// A request in progress says so to a screen reader (`aria-busy`), and a form sent the plain way
// cannot be sent twice (design guide, "Actions in place" and "Forms"). With HTMX, the element
// that asked and the one that will change are busy from the start of the request to its end,
// whatever the answer. A form posted without HTMX turns its submit buttons off once the browser
// has taken the data, and gives them back if the person comes back with the Back button
// (the page is then restored from memory). First-party, no library. Without script nothing
// changes: the browser still sends the form once, and the server answers.
(function () {
  "use strict";

  function busy(element, on) {
    if (!element || !element.setAttribute) {
      return;
    }
    if (on) {
      element.setAttribute("aria-busy", "true");
    } else {
      element.removeAttribute("aria-busy");
    }
  }

  function around(event, on) {
    var detail = event.detail || {};
    busy(detail.elt, on);
    if (detail.target !== detail.elt) {
      busy(detail.target, on);
    }
  }

  document.addEventListener("htmx:beforeRequest", function (event) {
    around(event, true);
  });
  ["htmx:afterRequest", "htmx:sendError", "htmx:timeout", "htmx:responseError"].forEach(function (name) {
    document.addEventListener(name, function (event) {
      around(event, false);
    });
  });

  // A form posted the plain way: busy, and its buttons off, after the data is taken.
  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form || form.tagName !== "FORM" || event.defaultPrevented) {
      return;
    }
    if ((form.getAttribute("method") || "get").toLowerCase() !== "post") {
      return;
    }
    if (form.target && form.target !== "_self") {
      return;
    }
    if (form.getAttributeNames().some(function (name) { return name.indexOf("hx-") === 0; })) {
      return;
    }
    // After the event: a button turned off now would not send its name and value.
    window.setTimeout(function () {
      if (event.defaultPrevented) {
        return;
      }
      busy(form, true);
      form.querySelectorAll("button[type=submit], input[type=submit]").forEach(function (button) {
        button.disabled = true;
        button.setAttribute("data-busy-off", "");
      });
      // An answer that is a download keeps this page: the form is ready again after a while.
      window.setTimeout(ready, 10000);
    }, 0);
  });

  function ready() {
    document.querySelectorAll("[data-busy-off]").forEach(function (button) {
      button.disabled = false;
      button.removeAttribute("data-busy-off");
    });
    document.querySelectorAll("form[aria-busy]").forEach(function (form) {
      busy(form, false);
    });
  }

  // Back to a page kept in memory: the form is as the person left it, ready again.
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) {
      return;
    }
    ready();
  });
})();
