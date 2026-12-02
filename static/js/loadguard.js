// Classic (non-module) script loaded in <head> right after the app module. If the app
// cannot start (a script file failed to load, for example the proxy answered 429 to part
// of the module burst, or the network dropped), the page would stay empty. This reloads
// once, and if that fails too, says so with a Reload button instead of a blank page.
(function () {
  var KEY = "bucketeer.reloaded";
  var shown = false;
  function started() {
    var app = document.getElementById("app");
    return !!(app && app.firstChild);
  }
  function tried() {
    try { return sessionStorage.getItem(KEY) === "1"; } catch (e) { return true; }
  }
  function fail() {
    if (shown || started()) return;
    shown = true;
    if (!tried()) {
      try { sessionStorage.setItem(KEY, "1"); } catch (e) { /* no storage: show the message */ }
      if (tried()) {
        setTimeout(function () { location.reload(); }, 1500 + Math.random() * 1500);
        return;
      }
    }
    var box = document.createElement("div");
    box.className = "load-fail";
    box.setAttribute("role", "alert");
    var title = document.createElement("h1");
    title.textContent = "Bucketeer could not load";
    var text = document.createElement("p");
    text.textContent = "Some files did not arrive. Wait a few seconds, then reload the page.";
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "load-fail-btn";
    btn.textContent = "Reload";
    btn.addEventListener("click", function () { location.reload(); });
    box.append(title, text, btn);
    (document.getElementById("app") || document.body).append(box);
  }
  var mod = document.querySelector('script[type="module"]');
  if (mod) mod.addEventListener("error", fail);
  window.addEventListener("load", function () {
    setTimeout(function () {
      if (started()) {
        try { sessionStorage.removeItem(KEY); } catch (e) { /* nothing to clear */ }
      } else {
        fail();
      }
    }, 5000);
  });
})();
