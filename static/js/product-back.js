/* ==========================================================
  깃든마켓 · 상품 페이지 "돌아가기"
  data-back이 붙은 링크를 누르면 바로 이전 화면으로 돌아간다.
  이전 화면이 깃든마켓 페이지가 아니면(주소를 직접 열었을 때 등) 링크의 원래 주소로 간다.
========================================================== */
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-back]");
  if (!link) return;

  let cameFromSite = false;
  try {
    cameFromSite = new URL(document.referrer).origin === window.location.origin;
  } catch {
    cameFromSite = false;
  }
  if (cameFromSite && window.history.length > 1) {
    event.preventDefault();
    window.history.back();
  }
});
