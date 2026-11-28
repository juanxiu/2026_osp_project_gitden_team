(() => {
  const spin = document.querySelector(".roulette-button");
  const hint= document.querySelector('.roulette-hint');
  const originalButtonText = spin.textContent;
  const originalHintText = hint.textContent;
  const wheelImage = document.querySelector("#rouletteWheel");

  const result = document.querySelector("#roulette-result");
  const heading = document.querySelector("#roulette-result-title");
  const message = document.querySelector("#roulette-result-message");
  const illustrations = result.querySelectorAll("[data-result-art]");
  const wheel = ["튤립 화분", null, "포근방석", null, "햇살창문", null];
  const artByReward = {"튤립 화분": "tulip", "포근방석": "cushion", "햇살창문": "window"};

  function startSpinning() {
    spin.disabled = true;
    spin.textContent = '룰렛이 돌아가고 있어요...';
    hint.textContent = '잠시만 기다려 주세요. 곧 결과가 나와요!';
  }
  function stopSpinning() {
    spin.disabled = false;
    spin.textContent = originalButtonText;
    hint.textContent = originalHintText;
  }

  function showResult(reward) {  
    const illustration = reward ? artByReward[reward] : "miss";
    heading.textContent = reward ? `아이템 ‘${reward}’에 당첨됐어요!` : "아쉽게도 꽝이에요";
    message.textContent = reward
      ? "캐릭터 꾸미기에 사용할 수 있는 아이템이에요."
      : "다음 도전에서 새로운 행운을 만나보세요.";
    for (const figure of illustrations) {
      figure.hidden = figure.dataset.resultArt !== illustration;
    }
    result.showModal();
  }

  const SLICE = 360 / wheel.length; 
  let rotation = 0; 

  spin.addEventListener("click", () => {
    startSpinning();

    const index = Math.floor(Math.random() * wheel.length);
    const reward = wheel[index];

    const target = (360 - index * SLICE) % 360; 
    const jitter = (Math.random() - 0.5) * 40;
    const current = rotation % 360;
    let delta = target + jitter - current;
    if (delta < 0) delta += 360;
    rotation += 360 * 3 + delta;

    wheelImage.style.transform = `rotate(${rotation}deg)`;
    wheelImage.addEventListener("transitionend", () => showResult(reward), { once: true });

    result.addEventListener("close", stopSpinning);
  });
})();
