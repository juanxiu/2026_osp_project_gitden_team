/* 관심 담기: 하트를 누르면 서버에 저장하고(user/<아이디>/likes), 같은 상품의 하트를 모두 채우거나 비운다. */
(() => {
  const buttons = Array.from(document.querySelectorAll("[data-like]"));
  const show = (id, liked) => {
    buttons
      .filter((button) => button.dataset.like === id)
      .forEach((button) => {
        button.classList.toggle("is-liked", liked);
        button.setAttribute("aria-pressed", String(liked));
        button.setAttribute("aria-label", liked ? "관심 상품에서 빼기" : "관심 상품에 담기");
      });
  };

  buttons.forEach((button) => {
    if (button.getAttribute("aria-pressed") === "true") button.setAttribute("aria-label", "관심 상품에서 빼기");
    button.addEventListener("click", async () => {
      const id = button.dataset.like;
      const liked = button.getAttribute("aria-pressed") !== "true";
      show(id, liked); // 먼저 바꿔 보여 주고, 실패하면 되돌린다.
      try {
        const response = await fetch(`/item/${encodeURIComponent(id)}/like`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ liked }),
        });
        if (response.status === 401) {
          show(id, !liked);
          window.location.hash = "login-modal"; // 그사이 로그아웃된 경우
          return;
        }
        if (!response.ok) throw new Error(response.status);
        show(id, (await response.json()).liked);
      } catch {
        show(id, !liked);
      }
    });
  });
})();
