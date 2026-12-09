// Light/dark theme. Loaded synchronously in <head> (before the stylesheet paints)
// so the stored choice is applied with no flash. CSP forbids inline scripts, hence a file.
//
// State: no stored value = follow the system; "light" / "dark" = pinned override.
// The override lives in <meta name="color-scheme">, which input.css maps to the
// `color-scheme` property. See the comments there.
(function () {
  var KEY = "color-scheme";
  var meta = document.querySelector('meta[name="color-scheme"]');
  var dark = window.matchMedia("(prefers-color-scheme: dark)");

  function stored() {
    try {
      var value = localStorage.getItem(KEY);
      return value === "light" || value === "dark" ? value : null;
    } catch (error) {
      return null; // site data blocked: the toggle still works for this page view
    }
  }

  function apply(value) {
    meta.content = value || "light dark";
  }

  function save(value) {
    try {
      if (value) localStorage.setItem(KEY, value);
      else localStorage.removeItem(KEY);
    } catch (error) {
      /* not persisted; still applied below */
    }
  }

  apply(stored());

  // Flip to the opposite of what is rendered right now. If that equals the system
  // preference, drop the override instead of pinning it (so later OS changes still apply).
  function toggle() {
    var system = dark.matches ? "dark" : "light";
    var rendered = stored() || system;
    var target = rendered === "dark" ? "light" : "dark";
    var override = target === system ? null : target;
    save(override);
    apply(override);
  }

  document.addEventListener("click", function (event) {
    if (event.target.closest && event.target.closest("#themeToggle")) toggle();
  });

  // Keep other open tabs in sync.
  window.addEventListener("storage", function (event) {
    if (event.key === KEY || event.key === null) apply(stored());
  });
})();
