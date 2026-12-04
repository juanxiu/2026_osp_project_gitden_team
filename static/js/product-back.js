/* ==========================================================
  깃든마켓 · 상품 페이지 "돌아가기"
  data-back이 붙은 링크를 누르면 바로 이전 화면으로 돌아간다.
  이전 화면이 깃든마켓 페이지가 아니면(주소를 직접 열었을 때 등) 링크의 원래 주소로 간다.

  주의: 상품 등록의 "나가기 확인" 팝업은 #leave-modal 주소로 열려서 방문 기록이 한 칸씩 쌓인다.
  그래서 주소에 #이 붙어 있으면 history.back() 대신 이전 화면 주소(document.referrer)로 바로 이동한다.
========================================================== */
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-back]");
  if (!link) return;

  let previous = null;
  try {
    const referrer = new URL(document.referrer);
    const here = new URL(window.location.href);
    here.hash = "";
    if (referrer.origin === window.location.origin && referrer.href !== here.href) previous = referrer;
  } catch {
    previous = null;
  }
  if (!previous) return; // 이전 화면을 모르면 링크의 원래 주소로 간다.

  event.preventDefault();
  if (window.location.hash) {
    window.location.href = previous.href;
  } else {
    window.history.back();
  }
});
