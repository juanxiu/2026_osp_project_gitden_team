(() => {
  const form = document.querySelector(".request-form");
  const request = document.querySelector("#request-text");
  const images = form.elements.namedItem("ref_images");
  const imageError = form.querySelector(".request-error");
  const confirmation = document.querySelector("#commission-confirmation");
  const preview = form.querySelector(".upload-preview");
  const MAX_IMAGES = 3;

  let selectedFiles = [];
  function updateImages() {
    const dataTransfer = new DataTransfer();
    selectedFiles.forEach((file) => dataTransfer.items.add(file));
    images.files = dataTransfer.files;

    imageError.textContent = selectedFiles.length > MAX_IMAGES ? `참고 이미지는 최대 ${MAX_IMAGES}장까지 선택해 주세요.` : "";
    imageError.style.fontWeight = "";
    showImagePreview();
  }

  function showImagePreview() {
    preview.replaceChildren(); 
    selectedFiles.forEach((file, index) => {
      const item = document.createElement("li");
      const image = document.createElement("img");
      image.src = URL.createObjectURL(file);
      image.alt = file.name;-
      image.addEventListener("load", () => URL.revokeObjectURL(image.src));

      const removeButton = document.createElement("button");
      removeButton.type = "button";
      removeButton.className = "upload-preview-remove";
      removeButton.textContent = "×";
      removeButton.setAttribute("aria-label", `${file.name} 삭제`);
      removeButton.addEventListener("click", () => {
        selectedFiles.splice(index, 1); 
        updateImages();
      });

      item.append(image, removeButton);
      preview.append(item);
    });
  }

  request.addEventListener("input", () => request.setCustomValidity(""));
  images.addEventListener("change", () => {
    selectedFiles = [...selectedFiles, ...images.files];
    updateImages();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const message = request.value.trim();
    if (!message) {
      request.setCustomValidity("요청사항을 입력해 주세요.");
      request.reportValidity();
      return;
    }
    if (imageError.textContent) {
      imageError.textContent = `사진을 ${selectedFiles.length - MAX_IMAGES}장 지워야 요청할 수 있어요.`;
      imageError.style.fontWeight = "700";
      imageError.scrollIntoView({ behavior: "smooth", block: "center" }); 
      return;
    }

    confirmation.querySelector(".commission-request-preview").textContent = message;
    confirmation.showModal();
  });

  confirmation.addEventListener("close", () => {
    form.reset(); 
    selectedFiles = []; 
    updateImages(); 
  });
})();
