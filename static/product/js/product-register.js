/* ==========================================================
  깃든마켓 · 상품 등록
  - 로그인하지 않았으면 "로그인이 필요해요" 팝업을 띄운다.
    (팀 공통 규칙: 로그인한 아이디는 localStorage의 "id"에 있다. 룰렛·커미션과 같은 방식)
  - 등록하기를 누르면 필수 칸을 검사하고, 비어 있거나 틀린 칸 바로 아래에 오류 문구를 보여 준다.
  - 고른 사진을 썸네일로 보여 주고, 첫 장에 "대표" 표시를 붙인다.
  - 등록하기를 두 번 눌러 같은 상품이 두 번 올라가지 않게 막는다.
  서버(backend/products/product_form.py)도 같은 규칙으로 다시 검사한다.
========================================================== */
(() => {
  const form = document.querySelector("[data-product-form]");
  if (!form) return;

  /* ---------- 로그인 확인 ---------- */
  const loginModal = document.querySelector("[data-login-modal]");
  const userId = localStorage.getItem("id");

  if (!userId) {
    loginModal.classList.add("is-open");
    loginModal.querySelector(".pg-btn--dark").focus();
  } else {
    // 판매자 ID는 로그인한 아이디로 채운다.
    const sellerInput = form.querySelector("#seller_id");
    if (!sellerInput.value || sellerInput.value === sellerInput.defaultValue) sellerInput.value = userId;
  }

  /* ---------- 칸별 검사 규칙 ---------- */
  const input = form.querySelector("#picture");
  const previews = form.querySelector("[data-photo-previews]");
  const addButton = previews.querySelector(".pg-add-photo");
  const count = form.querySelector(".pg-file-count");
  const submit = form.querySelector("button[type='submit']");

  const MAX_FILES = Number(input.dataset.maxFiles) || 5;
  const MAX_BYTES = 5 * 1024 * 1024;
  const TYPES = ["image/png", "image/jpeg", "image/webp"];
  let objectUrls = [];

  const rules = {
    seller_id(value) {
      if (!value) return "판매자 ID를 입력해 주세요.";
      if (!/^[A-Za-z0-9_.]{2,30}$/.test(value)) {
        return "판매자 ID는 영문, 숫자, 밑줄(_), 마침표(.)로 2~30자까지 쓸 수 있어요.";
      }
      return "";
    },
    product_name: (value) => (value ? "" : "제목을 입력해 주세요."),
    price(value) {
      if (!value) return "가격을 입력해 주세요.";
      if (!/^\d+$/.test(value)) return "가격은 0 이상의 숫자로 입력해 주세요.";
      if (Number(value) > 10000000) return "가격은 1,000만 원 이하로 입력해 주세요.";
      return "";
    },
    category: (value) => (value ? "" : "카테고리를 골라 주세요."),
    address: (value) => (value ? "" : "거래 희망 장소를 입력하거나 지도에서 골라 주세요."),
    description: (value) => (value ? "" : "상품 설명을 입력해 주세요."),
    picture: () => checkFiles(Array.from(input.files)),
  };

  function checkFiles(files) {
    if (files.length === 0) return "사진을 1장 이상 올려 주세요.";
    if (files.length > MAX_FILES) return `사진은 최대 ${MAX_FILES}장까지 올릴 수 있어요.`;
    if (files.some((file) => !TYPES.includes(file.type))) {
      return "사진은 JPG, PNG, WebP 파일만 올릴 수 있어요.";
    }
    if (files.some((file) => file.size > MAX_BYTES)) {
      return "사진은 한 장에 5MB 이하만 올릴 수 있어요.";
    }
    return "";
  }

  function validate(name) {
    const field = form.elements[name];
    const message = rules[name](name === "picture" ? "" : field.value.trim());
    showError(name, message);
    return message;
  }

  function showError(name, message) {
    const field = form.elements[name];
    const error = form.querySelector(`#${name}-error`);
    error.textContent = message;
    error.hidden = !message;
    if (message) {
      field.setAttribute("aria-invalid", "true");
      field.setAttribute("aria-describedby", `${name}-error`);
    } else {
      field.removeAttribute("aria-invalid");
    }
  }

  /* ---------- 등록하기 ---------- */
  form.addEventListener("submit", (event) => {
    if (!localStorage.getItem("id")) {
      event.preventDefault();
      loginModal.classList.add("is-open");
      return;
    }

    const invalid = Object.keys(rules).filter((name) => validate(name));
    if (invalid.length) {
      event.preventDefault();
      const first = form.elements[invalid[0]];
      first.scrollIntoView({ behavior: "smooth", block: "center" });
      first.focus({ preventScroll: true });
      return;
    }
    submit.disabled = true;
    submit.textContent = "등록하는 중…";
  });

  // 오류가 난 칸을 고치면 바로 문구를 지운다.
  for (const name of Object.keys(rules)) {
    if (name === "picture") continue;
    const field = form.elements[name];
    const eventName = field.tagName === "SELECT" ? "change" : "input";
    field.addEventListener(eventName, () => {
      if (field.getAttribute("aria-invalid")) validate(name);
    });
  }

  // 뒤로 가기로 돌아왔을 때 버튼이 잠긴 채로 남지 않게 한다.
  window.addEventListener("pageshow", () => {
    submit.disabled = false;
    submit.textContent = "등록하기";
  });

  /* ---------- 사진 미리보기 ---------- */
  input.addEventListener("change", () => {
    const files = Array.from(input.files);
    showError("picture", files.length ? checkFiles(files) : "");
    renderPreviews(files);
  });

  function renderPreviews(files) {
    objectUrls.forEach((url) => URL.revokeObjectURL(url));
    objectUrls = [];
    previews.querySelectorAll(".pg-thumb").forEach((thumb) => thumb.remove());

    files.slice(0, MAX_FILES).forEach((file, index) => {
      const url = URL.createObjectURL(file);
      objectUrls.push(url);

      const thumb = document.createElement("div");
      thumb.className = "pg-thumb";
      const image = document.createElement("img");
      image.src = url;
      image.alt = `선택한 사진 ${index + 1}`;
      thumb.append(image);
      if (index === 0) {
        const badge = document.createElement("span");
        badge.className = "pg-badge-first";
        badge.textContent = "대표";
        thumb.append(badge);
      }
      previews.insertBefore(thumb, addButton);
    });

    count.textContent = `${Math.min(files.length, MAX_FILES)} / ${MAX_FILES}`;
    addButton.hidden = files.length >= MAX_FILES;
  }
})();
