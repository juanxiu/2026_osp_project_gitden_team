(() => {
  const signup = document.querySelector(".signup-form");
  const form = signup || document.querySelector(".auth-form");
  const input = form.elements;
  const feedback = form.querySelector("[data-auth-feedback]");
  const submit = form.querySelector('[type="submit"]');
  const root = new URL(signup ? "./" : "../", location.href);
  const params = new URLSearchParams(location.search);
  const loginUrl = new URL("templates/login.html", root);

  if (signup) {
    const idFeedback = document.getElementById("id-feedback");
    form.querySelector(".btn-check").addEventListener("click", () => {
      if (!input.id.reportValidity()) return;
      try {
        idFeedback.textContent = window.GitdenAccounts.hasUser(input.id.value)
          ? "이미 사용 중인 아이디예요." : "사용할 수 있는 아이디예요.";
      } catch (error) {
        idFeedback.textContent = error.message;
      }
    });
    input.id.addEventListener("input", () => { idFeedback.textContent = ""; });
    const checkConfirmation = () => {
      const matches = !input.pw_confirm.value || input.pw.value === input.pw_confirm.value;
      input.pw_confirm.setCustomValidity(matches ? "" : "비밀번호가 일치하지 않아요.");
    };
    input.pw.addEventListener("input", checkConfirmation);
    input.pw_confirm.addEventListener("input", checkConfirmation);
  } else if (params.get("registered") === "1") {
    feedback.textContent = "회원가입이 완료됐어요. 새 계정으로 로그인해 주세요.";
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    feedback.textContent = "";
    feedback.removeAttribute("data-error");
    try {
      if (signup) {
        await window.GitdenAccounts.register({
          id: input.id.value,
          password: input.pw.value,
          email: input.email.value,
          phone: input.phone.value,
        });
        loginUrl.searchParams.set("registered", "1");
        location.replace(loginUrl);
      } else {
        const { id, showSignupGift } = await window.GitdenAccounts.login(input.id.value, input.pw.value);
        const catalog = new URL("product_list.html", root);
        if (showSignupGift) {
          try {
            sessionStorage.setItem("gitden:signup-gift", id);
            catalog.hash = "signup-gift";
          } catch {
            // The catalog is still available if the browser blocks the one-time notice.
          }
        }
        location.replace(catalog);
      }
    } catch (error) {
      feedback.setAttribute("data-error", "");
      feedback.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
})();
