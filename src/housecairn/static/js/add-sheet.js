// The "+" of the navigation opens the sheet of what can be added as a dialog (docs/adr/0104).
// Without this script, or where <dialog> is missing, the "+" is an ordinary link to the page
// that holds the same entries. First-party, no library.
(function () {
  "use strict";
  var dialog = document.getElementById("add-sheet");
  var opener = document.querySelector("[data-add-sheet]");
  if (!dialog || !opener || typeof dialog.showModal !== "function") {
    return;
  }

  opener.addEventListener("click", function (event) {
    // A click with a modifier key, or a middle click, keeps its usual meaning: open the page.
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button > 0) {
      return;
    }
    event.preventDefault();
    dialog.showModal();
  });

  dialog.querySelector("[data-add-sheet-close]").addEventListener("click", function () {
    dialog.close();
  });

  // A tap on the dimmed page, outside the sheet, closes it; Escape does by itself.
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      dialog.close();
    }
  });

  // The sheet is closed when the page is shown again from the history.
  window.addEventListener("pageshow", function () {
    if (dialog.open) {
      dialog.close();
    }
  });
})();
