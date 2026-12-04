/* ==========================================================
  깃든마켓 · 상품 등록
  - 등록하기를 누르면 필수 칸을 검사하고, 비어 있거나 틀린 칸 바로 아래에 오류 문구를 보여 준다.
  - 사진은 여러 번 나눠 골라도 쌓인다. (파일 칸은 원래 새로 고르면 앞의 것을 바꿔치기한다)
    썸네일로 보여 주고, 첫 장에 "대표" 표시, 장마다 지우기(×) 버튼을 붙인다.
  - 등록하기를 두 번 눌러 같은 상품이 두 번 올라가지 않게 막는다.
  서버(backend/products/product_form.py)도 같은 규칙으로 다시 검사한다.
========================================================== */
(() => {
  const form = document.querySelector("[data-product-form]");
  if (!form) return;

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
  let selected = []; // 지금까지 고른 사진 (최대 MAX_FILES장)

  const rules = {
    product_name: (value) => (value ? "" : "제목을 입력해 주세요."),
    price(value) {
      if (!value) return "가격을 입력해 주세요.";
      if (!/^\d+$/.test(value)) return "가격은 0 이상의 숫자로 입력해 주세요.";
      if (Number(value) > 10000000) return "가격은 1,000만 원 이하로 입력해 주세요.";
      return "";
    },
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
    // 로그인하지 않았으면 서버에 보내지 않고 로그인 필요 팝업을 다시 띄운다.
    if (form.dataset.needLogin === "true") {
      event.preventDefault();
      document.querySelector("[data-login-modal]").classList.add("is-open");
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

  /* ---------- 사진 고르기 · 미리보기 ---------- */
  input.addEventListener("change", () => {
    const sameFile = (a, b) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
    const added = Array.from(input.files).filter((file) => !selected.some((old) => sameFile(old, file)));
    const merged = selected.concat(added);

    let message = checkFiles(merged.slice(0, MAX_FILES));
    if (merged.length > MAX_FILES) message = `사진은 최대 ${MAX_FILES}장까지 올릴 수 있어요.`;
    // 형식·용량이 맞지 않는 사진은 빼고, 맞는 사진만 최대 장수까지 남긴다.
    selected = merged.filter((file) => TYPES.includes(file.type) && file.size <= MAX_BYTES).slice(0, MAX_FILES);

    syncInput();
    showError("picture", message);
  });

  function removeAt(index) {
    selected.splice(index, 1);
    syncInput();
    showError("picture", "");
  }

  // 쌓아 둔 사진 목록을 실제 파일 칸에 다시 넣어야 폼과 함께 서버로 간다.
  function syncInput() {
    const transfer = new DataTransfer();
    selected.forEach((file) => transfer.items.add(file));
    input.files = transfer.files;
    renderPreviews();
  }

  function renderPreviews() {
    objectUrls.forEach((url) => URL.revokeObjectURL(url));
    objectUrls = [];
    previews.querySelectorAll(".pg-thumb").forEach((thumb) => thumb.remove());

    selected.forEach((file, index) => {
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
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "pg-thumb-remove";
      remove.setAttribute("aria-label", `사진 ${index + 1} 지우기`);
      remove.textContent = "×";
      remove.addEventListener("click", () => removeAt(index));
      thumb.append(remove);
      previews.insertBefore(thumb, addButton);
    });

    count.textContent = `${selected.length} / ${MAX_FILES}`;
    addButton.hidden = selected.length >= MAX_FILES;
  }
})();
