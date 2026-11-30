(() => {
  const room = window.GitdenRoom;
  const stage = document.querySelector("[data-room-stage]");
  const sceneDescription = stage.getAttribute("aria-label") || "캐릭터의 방";
  const notice = document.querySelector("[data-room-notice]");
  const ownedCount = document.querySelector("[data-owned-count]");
  const newItemId = new URLSearchParams(location.search).get("item");
  const controls = room.items.map(({ id, name }) => {
    const card = document.querySelector(`[data-item-card="${id}"]`);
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
    const { owned, equipped } = room.read();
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

      button.disabled = !isOwned;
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

  for (const { id, name, button } of controls) {
    button.addEventListener("click", () => {
      const { owned, equipped } = room.read();
      if (!owned.includes(id)) {
        render();
        return;
      }
      const placing = !equipped.includes(id);
      const saved = room.setEquipped(id, placing);
      render();
      notice.textContent = saved
        ? `${name} ${placing ? "배치 완료" : "치우기 완료"}`
        : "방 배치를 저장하지 못했어요.";
    });
  }

  render();
  window.addEventListener("pageshow", render);
  window.addEventListener("storage", render);
})();
