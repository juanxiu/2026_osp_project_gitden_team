(() => {
  const link = document.getElementById("catalog-account-link");
  const member = document.getElementById("catalog-member");
  const previewLogin = "templates/login.html";

  // The same catalog also opens as a standalone HTML preview.
  if (location.protocol === "file:") {
    link.href = previewLogin;
    return;
  }

  async function refreshAccount() {
    member.hidden = true;
    member.textContent = "";
    link.textContent = "로그인";
    link.href = "/login";
    try {
      const response = await fetch("api/session", { cache: "no-store" });
      if (response.status === 404) {
        link.href = previewLogin;
        return;
      }
      if (!response.ok) return;
      const { id, href } = await response.json();
      if (id) {
        member.textContent = `${id}님`;
        member.hidden = false;
        link.textContent = "로그아웃";
      }
      link.href = href;
    } catch {
      // The login link still works when the session check cannot finish.
    }
  }

  window.addEventListener("pageshow", refreshAccount);
})();
