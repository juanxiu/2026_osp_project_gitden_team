(() => {
  // A restored page may belong to a previous session or show a spent ticket.
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });

  const spin = document.querySelector("[data-spin-url]");
  if (!spin) return;

  const hint = document.querySelector("#roulette-hint");
  const wheelImage = document.querySelector("#rouletteWheel");
  const result = document.querySelector("#roulette-result");
  const heading = document.querySelector("#roulette-result-title");
  const message = document.querySelector("#roulette-result-message");
  const illustrations = result.querySelectorAll("[data-result-art]");
  const ticketCount = document.querySelector("#ticketCount");
  const resultCount = document.querySelector("#roulette-result-balance strong");
  const roomLink = document.querySelector("#roulette-room-link");
  const roomUrl = new URL(roomLink.href);
  const slice = 360 / 6;
  let rotation = 0;

  async function rotateTo(index) {
    const target = (360 - index * slice) % 360;
    const jitter = (Math.random() - 0.5) * 40;
    const advance = (target + jitter - rotation % 360 + 360) % 360;
    rotation += 360 * 3 + advance;
    wheelImage.style.transform = `rotate(${rotation}deg)`;
    await Promise.allSettled(wheelImage.getAnimations().map(animation => animation.finished));
  }

  function showResult(data) {
    heading.textContent = data.reward ? `아이템 ‘${data.rewardName}’에 당첨됐어요!` : "아쉽게도 꽝이에요";
    message.textContent = "다음 도전에서 새로운 행운을 만나보세요.";
    roomLink.hidden = !data.reward;
    if (data.reward) {
      message.textContent = data.duplicate
        ? "이미 보유한 아이템이에요. 내 방에서 배치할 수 있어요."
        : "내 아이템에 보관했어요. 내 방에 배치해 보세요.";
      roomUrl.searchParams.set("item", data.reward);
      roomLink.href = roomUrl.href;
    }
    for (const figure of illustrations) {
      figure.hidden = figure.dataset.resultArt !== (data.reward || "miss");
    }
    resultCount.textContent = data.tickets;
    result.showModal();
  }

  spin.addEventListener("click", async () => {
    if (spin.disabled || result.open) return;
    spin.disabled = true;
    spin.textContent = "룰렛이 돌아가고 있어요…";
    hint.textContent = "잠시만 기다려 주세요. 곧 결과가 나와요!";
    try {
      const response = await fetch(spin.dataset.spinUrl, { method: "POST" });
      if (response.status === 401) {
        location.assign(spin.dataset.loginUrl);
        return;
      }
      const data = await response.json();
      if (response.ok) {
        ticketCount.textContent = data.tickets;
        await rotateTo(data.index);
        showResult(data);
      } else if (data.error === "no_ticket") {
        ticketCount.textContent = "0";
      } else {
        throw new Error("Spin failed");
      }
      spin.disabled = Number(ticketCount.textContent) <= 0;
      hint.textContent = spin.disabled ? "뽑기권을 모두 사용했어요." : "한 번 돌릴 때 뽑기권 1장을 사용해요.";
    } catch {
      hint.textContent = "추첨 결과를 확인하지 못했어요. 새로고침해서 남은 뽑기권을 확인해 주세요.";
    } finally {
      spin.textContent = "룰렛 돌리기";
    }
  });
})();
