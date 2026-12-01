// 회원가입 화면: 아이디 중복확인 + 비밀번호 실시간 안내 + 입력 중 오류 표시 해제
// 진짜 검증은 서버(routes/auth.py의 validate_signup)가 하고, 여기서는 사용자에게 미리 알려주기만 한다.
(() => {
  const form = document.querySelector(".signup-form");
  const checkUrl = form.dataset.checkUrl;

  const idInput = document.getElementById("user-id");
  const idMessage = document.getElementById("id-message");
  const checkButton = document.querySelector(".btn-check");
  const pwInput = document.getElementById("user-pw");
  const pwMessage = document.getElementById("pw-message");
  const confirmInput = document.getElementById("user-pw-confirm");
  const confirmMessage = document.getElementById("pw-confirm-message");

  // 서버의 ID_PATTERN과 같은 규칙
  const ID_PATTERN = /^[A-Za-z0-9_]{4,20}$/;

  // 서버에서 돌아온 화면이고 아이디 오류가 없으면, 서버가 이미 중복까지 확인한 아이디
  let checkedId = form.dataset.idVerified === "true" ? idInput.value : null;

  // ---------- 공통: 입력창과 안내 문구의 상태 바꾸기 ----------
  // state: "error" | "valid" | "default"
  function showMessage(input, message, text, state) {
    input.classList.toggle("input--error", state === "error");
    if (state === "error") {
      input.setAttribute("aria-invalid", "true");
    } else {
      input.removeAttribute("aria-invalid");
    }
    message.classList.toggle("field__helper--error", state === "error");
    message.classList.toggle("field__helper--valid", state === "valid");
    message.textContent = text;
    message.hidden = text === "";
  }

  // ---------- 아이디 중복확인 ----------
  checkButton.addEventListener("click", async () => {
    const id = idInput.value;

    // 형식이 틀리면 서버에 묻지 않고 바로 안내
    if (!ID_PATTERN.test(id)) {
      checkedId = null;
      showMessage(idInput, idMessage, "아이디는 영문·숫자·밑줄 4~20자로 입력해 주세요.", "error");
      return;
    }

    checkButton.disabled = true; // 중복 클릭 방지
    try {
      const response = await fetch(`${checkUrl}?id=${encodeURIComponent(id)}`);
      if (!response.ok) {
        throw new Error("중복확인에 실패했어요. 잠시 후 다시 시도해 주세요.");
      }
      const data = await response.json();
      // 응답을 기다리는 동안 아이디를 고쳤으면 이 결과는 버림
      if (idInput.value !== id) {
        return;
      }
      checkedId = data.available ? id : null;
      showMessage(idInput, idMessage, data.message, data.available ? "valid" : "error");
    } catch (error) {
      checkedId = null;
      showMessage(idInput, idMessage, error.message, "error");
    } finally {
      checkButton.disabled = false;
    }
  });

  // 중복확인 후 아이디를 고치면 확인 상태 초기화 (디자인 기준)
  idInput.addEventListener("input", () => {
    checkedId = null;
    showMessage(idInput, idMessage, idMessage.dataset.default, "default");
  });

  // ---------- 비밀번호 실시간 안내 ----------
  function checkPassword() {
    const length = pwInput.value.length;
    if (length === 0) {
      showMessage(pwInput, pwMessage, "", "default");
    } else if (length < 15 || length > 64) {
      showMessage(pwInput, pwMessage, "비밀번호는 15~64자로 입력해 주세요.", "error");
    } else {
      showMessage(pwInput, pwMessage, "", "default");
    }
  }

  function checkConfirm() {
    if (confirmInput.value === "") {
      showMessage(confirmInput, confirmMessage, "", "default");
    } else if (confirmInput.value !== pwInput.value) {
      showMessage(confirmInput, confirmMessage, "비밀번호가 일치하지 않습니다.", "error");
    } else {
      showMessage(confirmInput, confirmMessage, "비밀번호가 일치합니다.", "valid");
    }
  }

  pwInput.addEventListener("input", () => {
    checkPassword();
    checkConfirm(); // 비밀번호를 고치면 일치 여부도 다시 확인
  });
  confirmInput.addEventListener("input", checkConfirm);

  // ---------- 이메일·전화번호: 고치기 시작하면 서버 오류 표시 해제 ----------
  for (const [inputId, messageId, defaultText] of [
    ["user-email", "email-message", "인증 및 비밀번호 찾기에 사용됩니다"],
    ["user-phone", "phone-message", ""],
  ]) {
    const input = document.getElementById(inputId);
    const message = document.getElementById(messageId);
    input.addEventListener("input", () => showMessage(input, message, defaultText, "default"));
  }

  // ---------- 제출: 중복확인을 안 했으면 막기 ----------
  form.addEventListener("submit", (event) => {
    if (checkedId !== idInput.value) {
      event.preventDefault();
      showMessage(idInput, idMessage, "아이디 중복확인을 해 주세요.", "error");
      idInput.focus();
    }
  });
})();
