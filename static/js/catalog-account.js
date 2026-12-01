(() => {
  const link = document.querySelector("#catalog-account-link, [data-account-nav]");
  const member = document.getElementById("catalog-member");
  const previewLogin = location.pathname.includes("/templates/") ? "login.html" : "templates/login.html";

  if (location.protocol === "file:") {
    link.href = previewLogin;
    return;
  }

  async function refreshAccount() {
    link.textContent = "로그인";
    link.href = "/login";
    if (member) {
      member.hidden = true;
      member.textContent = "";
    }
    try {
      const response = await fetch("/api/session", { cache: "no-store" });
      if (response.status === 404) {
        link.href = previewLogin;
        return;
      }
      if (!response.ok) return;
      const { id, href } = await response.json();
      if (id) {
        link.textContent = "로그아웃";
        if (member) {
          member.textContent = `${id}님`;
          member.hidden = false;
        }
      }
      link.href = href;
    } catch {
      // The Flask login link remains usable when the session request fails.
    }
  }

  window.addEventListener("pageshow", refreshAccount);
})();
