/* Small progressive enhancements. The site works without this file. */
(function () {
  "use strict";
  var root = document.documentElement;

  /* Theme: follow the system, unless the visitor picks one. */
  var themeToggle = document.querySelector("[data-theme-toggle]");
  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var current = root.dataset.theme ||
        (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      var next = current === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try { localStorage.setItem("theme", next); } catch (e) { /* private mode */ }
    });
  }

  /* CV: print or save as PDF. */
  var printButton = document.querySelector("[data-print]");
  if (printButton) printButton.addEventListener("click", function () { window.print(); });

  /* BibTeX: copy to clipboard. */
  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-copy]");
    if (!button) return;
    var code = button.parentElement.querySelector("code");
    if (!code) return;
    var done = function () {
      button.textContent = "Copied";
      window.setTimeout(function () { button.textContent = "Copy"; }, 2000);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code.textContent).then(done, function () { selectText(code); });
    } else {
      selectText(code);
    }
  });

  function selectText(node) {
    var range = document.createRange();
    range.selectNodeContents(node);
    var selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  /* Publications: filter by type, year and free text. */
  var list = document.querySelector("[data-publications]");
  if (!list) return;

  var items = Array.prototype.slice.call(list.querySelectorAll(".pub"));
  var groups = Array.prototype.slice.call(list.querySelectorAll("[data-year-group]"));
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip[data-type]"));
  var yearButtons = Array.prototype.slice.call(document.querySelectorAll(".plot__btn[data-year]"));
  var search = document.getElementById("q");
  var status = document.querySelector("[data-status]");
  var empty = list.querySelector("[data-empty]");
  var total = items.length;
  var state = { type: "", year: "", q: "" };

  function fold(text) {
    return text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ł/g, "l");
  }

  function apply(updateUrl) {
    var words = fold(state.q).split(/\s+/).filter(Boolean);
    var shown = 0;
    items.forEach(function (item) {
      var ok = (!state.type || item.dataset.type === state.type) &&
               (!state.year || item.dataset.year === state.year) &&
               words.every(function (word) { return item.dataset.search.indexOf(word) !== -1; });
      item.hidden = !ok;
      if (ok) shown += 1;
    });
    groups.forEach(function (group) {
      group.hidden = !group.querySelector(".pub:not([hidden])");
    });
    chips.forEach(function (chip) {
      chip.setAttribute("aria-pressed", String(chip.dataset.type === state.type));
    });
    yearButtons.forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.dataset.year === state.year));
    });
    empty.hidden = shown !== 0;
    status.textContent = shown === total
      ? "Showing all " + total + " publications."
      : "Showing " + shown + " of " + total + " publications" + (state.year ? " from " + state.year : "") + ".";

    if (updateUrl && window.history && history.replaceState) {
      var params = new URLSearchParams();
      if (state.type) params.set("type", state.type);
      if (state.year) params.set("year", state.year);
      if (state.q) params.set("q", state.q);
      var query = params.toString();
      history.replaceState(null, "", window.location.pathname + (query ? "?" + query : "") + window.location.hash);
    }
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () { state.type = chip.dataset.type; apply(true); });
  });
  yearButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      state.year = state.year === button.dataset.year ? "" : button.dataset.year;
      apply(true);
    });
  });
  if (search) search.addEventListener("input", function () { state.q = search.value.trim(); apply(true); });
  list.addEventListener("click", function (event) {
    if (!event.target.closest("[data-reset]")) return;
    state = { type: "", year: "", q: "" };
    if (search) search.value = "";
    apply(true);
    if (search) search.focus();
  });

  /* Restore filters from a shared link such as ?type=journal&year=2025. */
  var initial = new URLSearchParams(window.location.search);
  var wantedType = initial.get("type") || "";
  var wantedYear = initial.get("year") || "";
  if (chips.some(function (chip) { return chip.dataset.type === wantedType; })) state.type = wantedType;
  if (yearButtons.some(function (button) { return button.dataset.year === wantedYear; })) state.year = wantedYear;
  state.q = (initial.get("q") || "").slice(0, 80);
  if (search) search.value = state.q;
  if (state.type || state.year || state.q) apply(false);
})();
