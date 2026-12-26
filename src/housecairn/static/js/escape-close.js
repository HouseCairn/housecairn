// Escape closes the panel that is open and gives the focus back to what opened it (WCAG 2.2,
// 2.1.2 and the usual keyboard pattern of a disclosure that floats or filters): the home
// switcher, the filters, a list of more actions. A `details` that holds a form to fill in is not
// in the list: closing it with a key would hide what was typed. First-party, no library.
(function () {
  "use strict";
  var PANELS = "details.home-switcher, details.filters, details.more-actions, details.to-buy-share";

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || event.defaultPrevented) {
      return;
    }
    var target = event.target;
    var panel = target && target.closest ? target.closest(PANELS) : null;
    if (!panel || !panel.open) {
      return;
    }
    panel.open = false;
    var summary = panel.querySelector("summary");
    if (summary) {
      summary.focus();
    }
    event.preventDefault();
  });
})();
