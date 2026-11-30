/* ==========================================================
  깃든마켓 · 상품 등록 > 지도에서 거래 희망 장소 선택하기
  - 카카오맵을 띄우고, 지도를 누르면 그 자리에 핀을 찍는다.
  - 누른 곳에서 가장 가까운 캠퍼스 건물 이름을 찾아 "거래 희망 장소" 칸에 채운다.
    건물을 못 찾으면 주소를 쓴다.
  - 위도·경도는 숨은 입력칸(lat, lng)에 담아 폼과 함께 보낸다.
  - 핀을 찍으면 "상세 위치" 칸이 나타나 층이나 만날 지점을 더 적을 수 있다.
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
  const detailField = document.querySelector("#address-detail-field");
  const detailInput = document.querySelector("#address_detail");

  const DEFAULT_NOTE = note.textContent;
  // 이화여대 ECC 근처. 지도를 처음 열었을 때의 중심
  const CAMPUS_CENTER = { lat: 37.56225, lng: 126.94685 };
  // 캠퍼스를 감싸는 사각형(남서쪽, 북동쪽 꼭짓점). 대략적인 범위
  const CAMPUS_SW = { lat: 37.5597, lng: 126.9428 };
  const CAMPUS_NE = { lat: 37.5682, lng: 126.9515 };
  // 캠퍼스 건물은 카카오맵에 "이화여자대학교 아산공학관"처럼 등록되어 있다.
  const CAMPUS_KEYWORD = "이화여자대학교";
  const BUILDING_RADIUS = 60; // 누른 곳에서 이 거리(m) 안의 건물만 찾는다.

  /* ---------- SDK가 없을 때: 그림 지도를 그대로 두고 직접 입력 안내 ---------- */
  if (!window.kakao || !window.kakao.maps) {
    showMapUnavailable();
    return;
  }
  // autoload=false로 불러왔으므로 load()가 끝난 뒤에 지도를 만든다.
  kakao.maps.load(initMap);

  function initMap() {
    // 지도 상자를 먼저 보이게 해야 카카오맵이 크기를 제대로 잰다.
    mapBox.classList.add("is-map-ready");

    const center = new kakao.maps.LatLng(CAMPUS_CENTER.lat, CAMPUS_CENTER.lng);
    const map = new kakao.maps.Map(mapElement, { center, level: 3 });
    const campus = new kakao.maps.LatLngBounds(
      new kakao.maps.LatLng(CAMPUS_SW.lat, CAMPUS_SW.lng),
      new kakao.maps.LatLng(CAMPUS_NE.lat, CAMPUS_NE.lng),
    );
    const places = new kakao.maps.services.Places();
    const geocoder = new kakao.maps.services.Geocoder();
    const pin = new kakao.maps.CustomOverlay({
      content: createPinElement(),
      yAnchor: 1, // 핀 아래 끝이 클릭한 지점에 오도록
    });
    let lastRequest = 0; // 가장 마지막에 누른 곳의 결과만 쓰기 위한 번호

    // 서버 검증에서 돌아온 경우: 이미 고른 좌표가 있으면 핀을 다시 찍어 둔다.
    if (latInput.value && lngInput.value) {
      const saved = new kakao.maps.LatLng(Number(latInput.value), Number(lngInput.value));
      pin.setPosition(saved);
      pin.setMap(map);
      map.setCenter(saved);
      hint.hidden = true;
      addressInput.dataset.pinnedValue = addressInput.value;
      setPinLabel(shortName(addressInput.value) || "선택한 위치");
      updateSelected(
        addressInput.value || "선택한 위치",
        "층이나 만날 지점은 상세 위치에 적어 주세요.",
        true,
      );
    }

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

    kakao.maps.event.addListener(map, "click", async (mouseEvent) => {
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
      setPinLabel("장소를 찾는 중…");

      latInput.value = latLng.getLat().toFixed(6);
      lngInput.value = latLng.getLng().toFixed(6);

      const request = ++lastRequest;
      const place =
        (await findNearestBuilding(places, latLng)) ||
        (await findAddress(geocoder, latLng));
      // 기다리는 동안 다른 곳을 눌렀다면, 이 결과는 버린다.
      if (request !== lastRequest) return;

      addressInput.value = place || addressInput.value;
      addressInput.dataset.pinnedValue = addressInput.value;
      setPinLabel(shortName(place) || "선택한 위치");
      updateSelected(
        place || "선택한 위치",
        "층이나 만날 지점은 상세 위치에 적어 주세요.",
        true,
      );
      showDetailField();
    });

    // 핀을 찍은 뒤 주소를 손으로 고치면, 그 주소는 더 이상 핀 위치가 아니다.
    addressInput.addEventListener("input", () => {
      if (
        !latInput.value ||
        addressInput.value === addressInput.dataset.pinnedValue
      )
        return;
      lastRequest += 1; // 아직 오지 않은 검색 결과가 덮어쓰지 않도록
      latInput.value = "";
      lngInput.value = "";
      pin.setMap(null);
      hint.hidden = false;
      hideDetailField(); // 핀이 없어졌으니 그 건물 기준으로 적은 상세 위치도 지운다.
      updateSelected(
        "선택한 장소가 없어요.",
        "핀을 찍지 않고 직접 입력해도 돼요.",
        false,
      );
    });

    function setPinLabel(text) {
      pin.getContent().querySelector("span").textContent = text;
    }
  }

  /* ---------- 장소 이름 찾기 ---------- */

  // 1순위: 누른 곳 근처에서 "이화여자대학교 ○○관" 형태의 장소를 가까운 순으로 찾는다.
  function findNearestBuilding(places, latLng) {
    return new Promise((resolve) => {
      places.keywordSearch(
        CAMPUS_KEYWORD,
        (data, status) => {
          if (status !== kakao.maps.services.Status.OK) return resolve("");
          const building = data.find((item) =>
            item.place_name.startsWith(`${CAMPUS_KEYWORD} `),
          );
          resolve(building ? building.place_name : "");
        },
        {
          location: latLng,
          radius: BUILDING_RADIUS,
          sort: kakao.maps.services.SortBy.DISTANCE,
        },
      );
    });
  }

  // 2순위: 건물을 못 찾으면 좌표를 주소로 바꾼다. (도로명 주소 → 지번 주소)
  function findAddress(geocoder, latLng) {
    return new Promise((resolve) => {
      geocoder.coord2Address(
        latLng.getLng(),
        latLng.getLat(),
        (result, status) => {
          if (status !== kakao.maps.services.Status.OK) return resolve("");
          const item = result[0];
          resolve(
            (item.road_address && item.road_address.address_name) ||
              (item.address && item.address.address_name) ||
              "",
          );
        },
      );
    });
  }

  // 핀 이름표에는 "이화여자대학교 "를 떼고 건물 이름만 짧게 보여 준다.
  function shortName(place) {
    return place.replace(`${CAMPUS_KEYWORD} `, "");
  }

  /* ---------- 화면을 바꾸는 작은 함수들 ---------- */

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

  // 핀을 처음 찍었을 때 상세 위치 칸을 보여 주고 바로 입력할 수 있게 한다.
  function showDetailField() {
    if (!detailField.hidden) return;
    detailField.hidden = false;
    detailInput.focus();
  }

  function hideDetailField() {
    detailField.hidden = true;
    detailInput.value = "";
    detailInput.removeAttribute("aria-invalid");
    const error = document.querySelector("#address_detail-error");
    if (error) error.hidden = true;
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
