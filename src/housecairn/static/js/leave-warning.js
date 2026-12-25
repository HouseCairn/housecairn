// Warn before a form that was filled in and not sent is left (design guide, "Forms"). A creation
// form (a task, a room...) filled in and then left by a link, a reload or Back loses everything,
// and the browser says nothing. Two doors, because neither is enough alone: `beforeunload` asks
// on a computer and on Android, but Safari on iOS does not honour it reliably, so a click on a
// link of the page asks too (the browser's own `confirm`, which every browser shows).
//
// A form is watched when it posts and does not save itself (`data-autosave`) or work through
// HTMX (`hx-*`). It counts as changed when a field no longer holds what it held once the page
// was ready; a form that came back with errors counts as changed from the start, as what was
// typed is only there. Sending the form, or a link marked `data-discard` (an explicit Cancel),
// leaves without asking. Nothing is stored in the browser: no draft. First-party, no library.
// Without script nothing changes.
(function () {
  "use strict";
  var script = document.currentScript;
  var message = script ? script.dataset.message : "";
  if (!message) {
    return;
  }

  var NOT_A_FIELD = { submit: 1, button: 1, reset: 1, image: 1 };
  var NOT_TYPED = { csrfmiddlewaretoken: 1, form_token: 1 };
  var CONTROLS = { INPUT: 1, SELECT: 1, TEXTAREA: 1 };
  var watched = [];
  var leaving = false;
  var timer = null;

  function hasHtmx(element) {
    return element.getAttributeNames().some(function (name) {
      return name.indexOf("hx-") === 0;
    });
  }

  function worth(form) {
    if ((form.getAttribute("method") || "get").toLowerCase() !== "post") {
      return false;
    }
    return !form.hasAttribute("data-autosave") && !hasHtmx(form);
  }

  function value(field) {
    if (field.type === "checkbox" || field.type === "radio") {
      return field.checked ? "1" : "0";
    }
    if (field.type === "file") {
      return Array.prototype.map
        .call(field.files || [], function (file) {
          return file.name;
        })
        .join("|");
    }
    if (field.tagName === "SELECT") {
      return Array.prototype.filter
        .call(field.options, function (option) {
          return option.selected;
        })
        .map(function (option) {
          return option.value;
        })
        .join("|");
    }
    return field.value;
  }

  // What the form holds now, as one string: two states are the same when the strings are.
  function state(form) {
    var parts = [];
    Array.prototype.forEach.call(form.elements, function (field) {
      if (!CONTROLS[field.tagName] || !field.name || field.disabled) {
        return;
      }
      if (NOT_A_FIELD[field.type] || NOT_TYPED[field.name]) {
        return;
      }
      parts.push(field.name + "\u0000" + field.type + "\u0000" + value(field));
    });
    return parts.join("\u0001");
  }

  function remember() {
    watched = Array.prototype.filter.call(document.forms, worth).map(function (form) {
      // Refused and shown again: what is in it was typed and is not saved.
      return { form: form, base: form.querySelector("[data-form-errors]") ? null : state(form) };
    });
  }

  function changed() {
    return watched.some(function (entry) {
      return entry.form.isConnected && (entry.base === null || state(entry.form) !== entry.base);
    });
  }

  // The person sent the form, or chose to leave: nothing more to ask for a moment. A form that
  // answers with a download keeps the page, which then asks again.
  function leave() {
    leaving = true;
    window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      leaving = false;
    }, 3000);
  }

  // A link that takes the person away from this page, in this tab.
  function takesAway(link) {
    if (link.hasAttribute("data-discard") || link.hasAttribute("download") || hasHtmx(link)) {
      return false;
    }
    if (link.target && link.target !== "_self") {
      return false;
    }
    var url;
    try {
      url = new URL(link.href, window.location.href);
    } catch (error) {
      return false;
    }
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return false;
    }
    var here = new URL(window.location.href);
    var samePage = url.origin === here.origin && url.pathname === here.pathname && url.search === here.search;
    return !(url.hash && samePage);
  }

  if (document.readyState === "loading") {
    // After the scripts of the page have set the form up (a default they fill in is not a change).
    document.addEventListener("DOMContentLoaded", function () {
      window.setTimeout(remember, 0);
    });
  } else {
    remember();
  }

  document.addEventListener(
    "click",
    function (event) {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return;
      }
      var link = event.target && event.target.closest ? event.target.closest("a[href]") : null;
      if (link && link.hasAttribute("data-discard")) {
        leave(); // an explicit Cancel: the browser's own question is not asked either
        return;
      }
      if (!link || leaving || !takesAway(link) || !changed()) {
        return;
      }
      if (window.confirm(message)) {
        leave();
      } else {
        event.preventDefault();
        event.stopImmediatePropagation();
      }
    },
    true
  );

  // Sent: the form goes away with the page. A form a script refuses to send (`preventDefault`) stays.
  document.addEventListener("submit", function (event) {
    if (!event.defaultPrevented) {
      leave();
    }
  });

  window.addEventListener("beforeunload", function (event) {
    if (leaving || !changed()) {
      return;
    }
    event.preventDefault();
    event.returnValue = "";
  });

  // Back to a page kept by the browser: it is as the person left it, and asks again.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      leaving = false;
    }
  });
})();
