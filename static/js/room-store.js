(() => {
  const items = [
    { id: "tulip", name: "튤립 화분" },
    { id: "cushion", name: "포근방석" },
    { id: "window", name: "햇살창문" },
  ];
  const itemIds = new Set(items.map((item) => item.id));

  function inventory() {
    const userId = localStorage.getItem("id");
    const owner = userId ? "user:" + encodeURIComponent(userId) : "guest";
    const prefix = "gitden:room:v1:" + owner + ":";
    const account = userId ? window.GitdenAccounts.current() : null;
    const awarded = account?.id === userId ? account.owned : [];
    // Keep items won in versions that stored ownership separately from accounts.
    const owns = id => awarded.includes(id) || localStorage.getItem(prefix + "owned:" + id) === "1";
    return { prefix, owns };
  }

  function read() {
    const owned = [];
    const equipped = [];
    try {
      const { prefix, owns } = inventory();
      for (const { id } of items) {
        if (owns(id)) {
          owned.push(id);
          if (localStorage.getItem(prefix + "equipped:" + id) === "1") {
            equipped.push(id);
          }
        }
      }
    } catch {
      return { owned: [], equipped: [] };
    }
    return { owned, equipped };
  }

  function setEquipped(id, enabled) {
    if (!itemIds.has(id) || typeof enabled !== "boolean") return false;
    try {
      const { prefix, owns } = inventory();
      if (!owns(id)) return false;
      const key = prefix + "equipped:" + id;
      if (enabled) {
        localStorage.setItem(key, "1");
      } else {
        localStorage.removeItem(key);
      }
      return true;
    } catch {
      return false;
    }
  }

  window.GitdenRoom = { items, read, setEquipped };
})();
