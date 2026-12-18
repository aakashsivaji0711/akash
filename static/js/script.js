function toggleTheme() {
  const dark = document.body.classList.toggle("dark");
  localStorage.setItem("sgp-theme", dark ? "dark" : "light");
}
(function () {
  try {
    if (localStorage.getItem("sgp-theme") === "dark") document.body.classList.add("dark");
  } catch (e) {}
})();
