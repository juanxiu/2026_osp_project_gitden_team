(() => {
  const form = document.querySelector(".request-form");
  const request = document.querySelector("#request-text");
  const images = form.elements.namedItem("ref_images");
  const imageError = form.querySelector(".request-error");
  const confirmation = document.querySelector("#commission-confirmation");
  const preview = form.querySelector(".upload-preview");
  const MAX_IMAGES = 3;

  const productId = new URLSearchParams(location.search).get("product") ?? "linen"; 
  /* 커미션 안 받는 작품이면 상품 상세로 돌려보내기 */
  if (window.currentProduct?.commission === false) {
    alert("이 작품은 커미션을 받지 않아요.");
    location.replace(document.querySelector("[data-product-link]").href);
    return;
  }

  /* 로그인 확인 */
  const loginDialog = document.querySelector("#login-required");
  function goToLogin() {
    const here = location.pathname.split("/").pop() + location.search; 
    location.href = `templates/login.html?next=${encodeURIComponent("../" + here)}`;
  }
  loginDialog.addEventListener("close", goToLogin);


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
      image.alt = file.name;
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
    if (selectedFiles.length > MAX_IMAGES) {
      imageError.textContent = `사진을 ${selectedFiles.length - MAX_IMAGES}장 지워야 요청할 수 있어요.`;
      imageError.style.fontWeight = "700";
      imageError.scrollIntoView({ behavior: "smooth", block: "center" }); 
      return;
    }

    /* 로그인 여부 확인 */
    const userId = localStorage.getItem("id");
    if (!userId || !CommissionDB.getUser(userId)) { 
      loginDialog.showModal();
      return; 
    }

    /* 요청 저장 성공 시에만 팝업 열기 */
    const data = {
      productId: currentProduct.id,
      sellerId: currentProduct.seller,
      message,
      images: selectedFiles.map(({ name, size, type }) => ({ name, size, type })),
    };

    if (!CommissionDB.insertCommission(userId, data)) {
      imageError.textContent = "요청사항을 저장하지 못했어요. 다시 시도해 주세요.";
      imageError.style.fontWeight = "700";
      return;
    }

    confirmation.querySelector(".commission-request-preview").textContent = message;
    form.reset(); 
    selectedFiles = []; 
    updateImages();
    confirmation.showModal();
  });
})();
