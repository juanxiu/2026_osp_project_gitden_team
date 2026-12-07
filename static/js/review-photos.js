// 리뷰 작성: 사진을 고르면 미리보기를 보여 주고, 여러 번 나눠 골라도 쌓이게 한다. (최대 5장, 장당 5MB)
(function () {
  const input = document.getElementById("photos");
  const preview = document.getElementById("photo-preview");
  const message = document.getElementById("photo-message");
  if (!input || !preview || !window.DataTransfer) return;

  const MAX_FILES = 5;
  const MAX_BYTES = 5 * 1024 * 1024;
  const TYPES = ["image/jpeg", "image/png", "image/webp"];
  const helpText = message ? message.textContent : "";
  let picked = [];

  input.addEventListener("change", () => {
    let error = "";
    for (const file of Array.from(input.files)) {
      if (!TYPES.includes(file.type)) error = "JPG, PNG, WebP 사진만 올릴 수 있어요.";
      else if (file.size > MAX_BYTES) error = "사진은 장당 5MB까지 올릴 수 있어요.";
      else if (picked.length >= MAX_FILES) error = `사진은 최대 ${MAX_FILES}장까지 올릴 수 있어요.`;
      else picked.push(file);
    }
    update(error);
  });

  preview.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove]");
    if (!button) return;
    picked.splice(Number(button.dataset.remove), 1);
    update("");
  });

  function update(error) {
    // 실제로 보낼 파일 목록을 input에 다시 넣는다.
    const transfer = new DataTransfer();
    picked.forEach((file) => transfer.items.add(file));
    input.files = transfer.files;

    preview.querySelectorAll("img").forEach((img) => URL.revokeObjectURL(img.src));
    preview.innerHTML = "";
    picked.forEach((file, index) => {
      const item = document.createElement("li");
      const img = document.createElement("img");
      img.src = URL.createObjectURL(file);
      img.alt = file.name;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.remove = index;
      remove.setAttribute("aria-label", `${file.name} 빼기`);
      remove.textContent = "×";
      item.append(img, remove);
      preview.append(item);
    });

    const count = document.getElementById("photo-count");
    if (count) count.textContent = `${picked.length} / ${MAX_FILES}`;
    if (message) {
      message.textContent = error || helpText;
      message.classList.toggle("error-text", Boolean(error));
      message.classList.toggle("help", !error);
    }
  }
})();
