(() => {
  const banner = document.querySelector(".signup-gift");
  const arrivedFromLogin = location.hash === "#signup-gift";
  if (arrivedFromLogin) {
    history.replaceState(history.state, "", location.pathname + location.search);
  }

  try {
    const memberId = sessionStorage.getItem("gitden:signup-gift");
    sessionStorage.removeItem("gitden:signup-gift");
    if (!arrivedFromLogin || !memberId || window.GitdenAccounts.current()?.id !== memberId) return;
  } catch {
    return;
  }

  banner.hidden = false;
  window.addEventListener("pagehide", () => { banner.hidden = true; });
  window.addEventListener("storage", event => {
    if (event.key === "id" || event.key === null) banner.hidden = true;
  });
})();
