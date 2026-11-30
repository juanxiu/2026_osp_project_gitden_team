/* ==========================================================
  깃든마켓 · 상품 상세 · 등록 결과
  - 왼쪽 작은 사진을 누르면 큰 사진과 "n / 전체" 표시를 바꾼다.
  - 주소 끝이 #reviews이면 리뷰 탭을 연다.
  - 판매자가 등록할 때 고른 좌표(lat, lng)에 카카오맵 핀을 다시 찍는다.
    지도 탭은 처음에 숨어 있어서, 탭을 처음 열 때 지도를 만든다.
========================================================== */
(() => {
  /* ---------- 사진 갤러리 ---------- */
  const main = document.querySelector("[data-gallery-main]");
  const counter = document.querySelector("[data-gallery-count]");
  const thumbs = Array.from(document.querySelectorAll("[data-gallery-thumb]"));

  thumbs.forEach((thumb, index) => {
    thumb.addEventListener("click", () => {
      main.src = thumb.dataset.galleryThumb;
      counter.textContent = `${index + 1} / ${thumbs.length}`;
      thumbs.forEach((other) => {
        const active = other === thumb;
        other.classList.toggle("is-active", active);
        if (active) other.setAttribute("aria-current", "true");
        else other.removeAttribute("aria-current");
      });
    });
  });

  /* ---------- #reviews로 들어오면 리뷰 탭 열기 ---------- */
  const reviewTab = document.querySelector("#tab-review"); // 등록 결과 화면에는 탭이 없다.
  const showReviewTab = () => {
    if (reviewTab && window.location.hash === "#reviews") reviewTab.checked = true;
  };
  showReviewTab();
  window.addEventListener("hashchange", showReviewTab);

  /* ---------- 지도 보기 ---------- */
  const mapElement = document.querySelector("[data-detail-map]");
  const mapTab = document.querySelector("#tab-map");
  if (!mapElement || !mapTab) return;

  const fallback = document.querySelector("[data-map-fallback]");
  if (!window.kakao || !window.kakao.maps) {
    mapElement.hidden = true;
    fallback.hidden = false;
    return;
  }

  let map = null;
  let position = null;

  const openMap = () => {
    if (!mapTab.checked) return;
    if (map) {
      // 숨어 있던 동안 크기가 바뀌었을 수 있으니 다시 잰다.
      map.relayout();
      map.setCenter(position);
      return;
    }
    kakao.maps.load(() => {
      position = new kakao.maps.LatLng(Number(mapElement.dataset.lat), Number(mapElement.dataset.lng));
      map = new kakao.maps.Map(mapElement, { center: position, level: 3 });
      new kakao.maps.CustomOverlay({
        map,
        position,
        content: createPin(mapElement.dataset.label || "거래 장소"),
        yAnchor: 1,
      });
    });
  };

  document.querySelectorAll("input[name='detail-tab']").forEach((tab) => {
    tab.addEventListener("change", openMap);
  });
  window.addEventListener("resize", () => {
    if (map && mapTab.checked) {
      map.relayout();
      map.setCenter(position);
    }
  });

  function createPin(label) {
    const element = document.createElement("div");
    element.className = "pg-trade-pin";
    const name = document.createElement("span");
    name.textContent = label;
    element.append(name);
    element.insertAdjacentHTML(
      "beforeend",
      `<svg width="32" height="45" viewBox="0 0 32 45" aria-hidden="true">
        <path d="M16 45C5 29 0 22 0 16a16 16 0 0 1 32 0c0 6-5 13-16 29z" fill="#191919" />
        <circle cx="16" cy="16" r="6" fill="#fff" />
      </svg>`,
    );
    return element;
  }
})();
