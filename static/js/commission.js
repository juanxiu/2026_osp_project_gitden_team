(() => {
  const form = document.querySelector(".request-form");
  const request = document.querySelector("#request-text");
  const images = form.elements.namedItem("ref_images");
  const imageError = form.querySelector("[data-image-error]");
  const confirmation = document.querySelector("#commission-confirmation");
  const preview = form.querySelector(".upload-preview");
  const MAX_IMAGES = 3;

  /* 로그인 확인 */
  const loginDialog = document.querySelector("#login-required");
  const isLoggedIn = form.dataset.loggedIn === "true";   // 템플릿에서 session['id'] 여부를 넣어 줌
  function goToLogin() {
    location.href = form.dataset.loginUrl;   // 로그인 화면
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
    if (!isLoggedIn) {
      loginDialog.showModal();
      return;
    }

    /* 검사를 통과 -> 서버에 제출 (사진도 같이) */
    form.submit();
  });
  /* 저장 후 ?done=1 로 돌아오면 완료 팝업 */
  if (confirmation.dataset.completed === "true") {
    confirmation.showModal();
    history.replaceState(null, "", location.pathname); // 주소에서 ?done=1 지우기
  }
})();
