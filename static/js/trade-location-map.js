/* ==========================================================
  깃든마켓 · 상품 등록 > 지도에서 거래 희망 장소 선택하기
  - 카카오맵을 띄우고, 지도를 누르면 그 자리에 핀을 찍는다.
  - 핀의 좌표를 주소로 바꿔 "거래 희망 장소" 칸에 채우고,
    위도·경도는 숨은 입력칸(lat, lng)에 담아 폼과 함께 보낸다.
  - 캠퍼스 밖은 거래 장소로 받지 않는다.
========================================================== */
(() => {
  const panel = document.querySelector("[data-trade-map]");
  if (!panel) return;

  const mapBox = panel.querySelector(".pg-register-map");
  const mapElement = panel.querySelector("#trade-map");
  const hint = panel.querySelector(".pg-map-hint");
  const note = panel.querySelector(".pg-map-note");
  const zoomIn = panel.querySelector("[data-zoom='in']");
  const zoomOut = panel.querySelector("[data-zoom='out']");
  const selected = panel.querySelector(".pg-selected");
  const selectedTitle = selected.querySelector("strong");
  const selectedText = selected.querySelector("span");

  const addressInput = document.querySelector("#address");
  const latInput = document.querySelector("#lat");
  const lngInput = document.querySelector("#lng");

  const DEFAULT_NOTE = note.textContent;
  // 이화여대 ECC 근처. 지도를 처음 열었을 때의 중심
  const CAMPUS_CENTER = { lat: 37.56225, lng: 126.94685 };
  // 캠퍼스를 감싸는 사각형(남서쪽, 북동쪽 꼭짓점). 대략적인 범위
  const CAMPUS_SW = { lat: 37.5597, lng: 126.9428 };
  const CAMPUS_NE = { lat: 37.5682, lng: 126.9515 };

  /* ---------- SDK가 없을 때: 그림 지도를 그대로 두고 직접 입력 안내 ---------- */
  if (!window.kakao || !window.kakao.maps) {
    showMapUnavailable();
    return;
  }
  // autoload=false로 불러왔으므로 load()가 끝난 뒤에 지도를 만든다.
  kakao.maps.load(initMap);

  function initMap() {
    mapBox.classList.add("is-map-ready");
    const center = new kakao.maps.LatLng(CAMPUS_CENTER.lat, CAMPUS_CENTER.lng);
    const map = new kakao.maps.Map(mapElement, { center, level: 3 });
    const campus = new kakao.maps.LatLngBounds(
      new kakao.maps.LatLng(CAMPUS_SW.lat, CAMPUS_SW.lng),
      new kakao.maps.LatLng(CAMPUS_NE.lat, CAMPUS_NE.lng),
    );
    const geocoder = new kakao.maps.services.Geocoder();
    const pin = new kakao.maps.CustomOverlay({
      content: createPinElement(),
      yAnchor: 1, // 핀 아래 끝이 클릭한 지점에 오도록
    });

    // 확대·축소 버튼: level이 작을수록 가까이 보인다.
    zoomIn.disabled = false;
    zoomOut.disabled = false;
    zoomIn.addEventListener("click", () => map.setLevel(map.getLevel() - 1));
    zoomOut.addEventListener("click", () => map.setLevel(map.getLevel() + 1));

    // 창 크기가 바뀌면 지도 크기를 다시 재고, 중심을 캠퍼스로 맞춘다.
    window.addEventListener("resize", () => {
      map.relayout();
      map.setCenter(center);
    });

    kakao.maps.event.addListener(map, "click", (mouseEvent) => {
      const latLng = mouseEvent.latLng;

      if (!campus.contain(latLng)) {
        showNote(
          "캠퍼스 밖에는 핀을 찍을 수 없어요. 캠퍼스 안을 눌러 주세요.",
          true,
        );
        return;
      }

      pin.setPosition(latLng);
      pin.setMap(map);
      hint.hidden = true;
      showNote(DEFAULT_NOTE, false);

      latInput.value = latLng.getLat().toFixed(6);
      lngInput.value = latLng.getLng().toFixed(6);

      geocoder.coord2Address(
        latLng.getLng(),
        latLng.getLat(),
        (result, status) => {
          const place =
            status === kakao.maps.services.Status.OK
              ? toPlaceName(result[0])
              : "";
          // 주소를 못 찾아도 좌표는 저장된다. 이름만 사용자가 직접 적으면 된다.
          addressInput.value = place || addressInput.value;
          addressInput.dataset.pinnedValue = addressInput.value;
          pin.getContent().querySelector("span").textContent =
            place || "선택한 위치";
          updateSelected(
            place || "선택한 위치",
            "핀을 옮기려면 지도의 다른 곳을 누르세요.",
            true,
          );
        },
      );
    });

    // 핀을 찍은 뒤 주소를 손으로 고치면, 그 주소는 더 이상 핀 위치가 아니다.
    addressInput.addEventListener("input", () => {
      if (
        !latInput.value ||
        addressInput.value === addressInput.dataset.pinnedValue
      )
        return;
      latInput.value = "";
      lngInput.value = "";
      pin.setMap(null);
      hint.hidden = false;
      updateSelected(
        "선택한 장소가 없어요.",
        "핀을 찍지 않고 직접 입력해도 돼요.",
        false,
      );
    });
  }

  /* ---------- 작은 도우미 함수들 ---------- */

  // 도로명 주소가 있으면 건물 이름까지, 없으면 지번 주소를 쓴다.
  function toPlaceName(item) {
    const road = item.road_address;
    if (road) {
      return road.building_name
        ? `${road.building_name} (${road.address_name})`
        : road.address_name;
    }
    return item.address ? item.address.address_name : "";
  }

  function createPinElement() {
    const element = document.createElement("div");
    element.className = "pg-trade-pin";
    element.innerHTML = `
      <span></span>
      <svg width="32" height="45" viewBox="0 0 32 45" aria-hidden="true">
        <path d="M16 45C5 29 0 22 0 16a16 16 0 0 1 32 0c0 6-5 13-16 29z" fill="#191919" />
        <circle cx="16" cy="16" r="6" fill="#fff" />
      </svg>`;
    return element;
  }

  function updateSelected(title, text, isSelected) {
    selected.classList.toggle("is-selected", isSelected);
    selectedTitle.textContent = title;
    selectedText.textContent = text;
  }

  function showNote(message, isError) {
    note.textContent = message;
    note.classList.toggle("is-error", isError);
  }

  function showMapUnavailable() {
    hint.hidden = true;
    showNote(
      "지도를 불러오지 못했어요. 거래 희망 장소를 직접 입력해 주세요.",
      true,
    );
  }
})();
