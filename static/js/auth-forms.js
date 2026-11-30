(() => {
  const signup = document.querySelector(".signup-form");
  const form = signup || document.querySelector(".auth-form");
  const input = form.elements;
  const feedback = form.querySelector("[data-auth-feedback]");
  const submit = form.querySelector('[type="submit"]');
  const root = new URL(signup ? "./" : "../", location.href);
  const params = new URLSearchParams(location.search);
  const loginUrl = new URL("templates/login.html", root);
  const signupUrl = new URL("signup.html", root);
  const returnPages = [
    "product_list.html", "commission_request.html", "review_list.html", "review_list_2.html",
    "review_write.html", "review_detail.html", "templates/roulette.html", "templates/character.html",
    "templates/product_detail.html", "templates/product_register.html", "templates/product_result.html",
  ];

  // Links from templates can use paths like roulette.html or ../commission_request.html.
  const rawNext = (params.get("next") || "").replace(/^\.\//, "");
  const path = rawNext.split(/[?#]/, 1)[0];
  const page = returnPages.find((entry) =>
    path === entry || path === `../${entry}` || `templates/${path}` === entry
  );
  const next = page && page + rawNext.slice(path.length);
  if (next) {
    loginUrl.searchParams.set("next", next);
    signupUrl.searchParams.set("next", next);
  }
  document.querySelector(".signup-switch a, .switch-link").href = signup ? loginUrl : signupUrl;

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
    feedback.textContent = "회원가입이 완료됐어요. 룰렛 뽑기권 3장을 받았어요.";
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
        await window.GitdenAccounts.login(input.id.value, input.pw.value);
        location.replace(new URL(next || "product_list.html", root));
      }
    } catch (error) {
      feedback.setAttribute("data-error", "");
      feedback.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
})();
