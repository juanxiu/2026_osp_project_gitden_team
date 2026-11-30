/* ==========================================================
  깃든마켓 · 상품 등록 > 사진 미리보기와 제출 전 확인
  - 고른 사진을 썸네일로 보여 주고, 첫 장에 "대표" 표시를 붙인다.
  - 장수(최대 5장)·형식·용량(장당 5MB)을 서버에 보내기 전에 한 번 더 확인한다.
  - 등록하기를 두 번 눌러 같은 상품이 두 번 올라가지 않게 막는다.
  서버(app.py)도 같은 규칙으로 다시 검사하므로, 이 파일은 빠른 안내용이다.
========================================================== */
(() => {
  const form = document.querySelector("[data-product-form]");
  if (!form) return;

  const input = form.querySelector("#picture");
  const previews = form.querySelector("[data-photo-previews]");
  const addButton = previews.querySelector(".pg-add-photo");
  const count = form.querySelector(".pg-file-count");
  const error = form.querySelector("#picture-error");
  const submit = form.querySelector("button[type='submit']");

  const MAX_FILES = Number(input.dataset.maxFiles) || 5;
  const MAX_BYTES = 5 * 1024 * 1024;
  const TYPES = ["image/png", "image/jpeg", "image/webp"];
  let objectUrls = [];

  input.addEventListener("change", () => {
    const files = Array.from(input.files);
    showError(checkFiles(files));
    renderPreviews(files);
  });

  form.addEventListener("submit", (event) => {
    const message = checkFiles(Array.from(input.files));
    if (message) {
      event.preventDefault();
      showError(message);
      input.focus();
      return;
    }
    submit.disabled = true;
    submit.textContent = "등록하는 중…";
  });

  // 뒤로 가기로 돌아왔을 때 버튼이 잠긴 채로 남지 않게 한다.
  window.addEventListener("pageshow", () => {
    submit.disabled = false;
    submit.textContent = "등록하기";
  });

  function checkFiles(files) {
    if (files.length === 0) return "";
    if (files.length > MAX_FILES) return `사진은 최대 ${MAX_FILES}장까지 올릴 수 있어요.`;
    if (files.some((file) => !TYPES.includes(file.type))) {
      return "사진은 JPG, PNG, WebP 파일만 올릴 수 있어요.";
    }
    if (files.some((file) => file.size > MAX_BYTES)) {
      return "사진은 한 장에 5MB 이하만 올릴 수 있어요.";
    }
    return "";
  }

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

  function showError(message) {
    error.textContent = message;
    error.hidden = !message;
    input.setCustomValidity(message);
  }
})();
