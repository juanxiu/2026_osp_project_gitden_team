(() => {
  let room = JSON.parse(document.querySelector("#room-state").textContent);
  let saving = false;
  const stage = document.querySelector("[data-room-stage]");
  const sceneDescription = stage.getAttribute("aria-label") || "캐릭터의 방";
  const notice = document.querySelector("[data-room-notice]");
  const ownedCount = document.querySelector("[data-owned-count]");
  const newItemId = new URLSearchParams(location.search).get("item");
  const controls = Array.from(document.querySelectorAll("[data-item-card]"), (card) => {
    const id = card.dataset.itemCard;
    const name = card.querySelector("h3").textContent;
    return {
      id,
      name,
      card,
      button: card.querySelector("[data-toggle-item]"),
      status: card.querySelector("[data-item-status]"),
      decoration: stage.querySelector(`[data-room-item="${id}"]`),
    };
  });

  function render() {
    const { owned, equipped } = room;
    const placedNames = [];
    ownedCount.textContent = String(owned.length);

    for (const { id, name, card, button, status, decoration } of controls) {
      const isOwned = owned.includes(id);
      const isEquipped = isOwned && equipped.includes(id);
      card.classList.toggle("is-owned", isOwned);
      card.classList.toggle("is-equipped", isEquipped);
      card.classList.toggle("is-new-focus", isOwned && id === newItemId);
      decoration.toggleAttribute("hidden", !isEquipped);
      if (isEquipped) placedNames.push(name);

      button.disabled = saving || !isOwned;
      if (isOwned) {
        status.textContent = isEquipped ? "배치 중" : "보유 중";
        button.textContent = isEquipped ? "치우기" : "배치하기";
        button.setAttribute("aria-label", `${name} 배치하기 또는 치우기`);
        button.setAttribute("aria-pressed", String(isEquipped));
      } else {
        status.textContent = "미보유";
        button.textContent = "잠김";
        button.removeAttribute("aria-label");
        button.removeAttribute("aria-pressed");
      }
    }

    const details = placedNames.length
      ? `현재 배치한 아이템은 ${placedNames.join(", ")}입니다.`
      : "아직 배치한 아이템이 없어요.";
    stage.setAttribute("aria-label", `${sceneDescription} ${details}`);
  }

  for (const { id, name, card, button } of controls) {
    button.addEventListener("click", async () => {
      if (saving || !room.owned.includes(id)) return;
      const placing = !room.equipped.includes(id);
      saving = true;
      render();
      try {
        const response = await fetch(card.dataset.placeUrl, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ equipped: placing }),
        });
        if (response.status === 401) {
          location.assign(document.querySelector("[data-login-url]").dataset.loginUrl);
          return;
        }
        if (!response.ok) throw new Error("Room update failed");
        room = await response.json();
        notice.textContent = `${name} ${placing ? "배치 완료" : "치우기 완료"}`;
      } catch {
        notice.textContent = "방 배치를 확인하지 못했어요. 다시 시도해 주세요.";
      } finally {
        saving = false;
        render();
      }
    });
  }

  render();
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
})();
