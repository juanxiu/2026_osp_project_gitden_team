(() => {
  const link = document.querySelector("[data-account-nav]");
  let member;
  function refresh() {
    try {
      member = window.GitdenAccounts.current();
    } catch {
      member = null;
    }
    link.textContent = member ? "로그아웃" : "로그인";
    link.setAttribute("aria-label", member ? `${member.id} 로그아웃` : "로그인");
  }

  link.addEventListener("click", () => {
    if (member) window.GitdenAccounts.logout();
  });
  window.addEventListener("pageshow", refresh);
  window.addEventListener("storage", refresh);
  refresh();
})();
