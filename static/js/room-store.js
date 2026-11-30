(() => {
  const items = [
    { id: "tulip", name: "튤립 화분" },
    { id: "cushion", name: "포근방석" },
    { id: "window", name: "햇살창문" },
  ];
  const itemIds = new Set(items.map((item) => item.id));

  function storagePrefix() {
    const userId = localStorage.getItem("id");
    const owner = userId ? "user:" + encodeURIComponent(userId) : "guest";
    return "gitden:room:v1:" + owner + ":";
  }

  function read() {
    const owned = [];
    const equipped = [];
    try {
      const prefix = storagePrefix();
      for (const { id } of items) {
        if (localStorage.getItem(prefix + "owned:" + id) === "1") {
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

  function award(id) {
    if (!itemIds.has(id)) return false;
    try {
      localStorage.setItem(storagePrefix() + "owned:" + id, "1");
      return true;
    } catch {
      return false;
    }
  }

  function setEquipped(id, enabled) {
    if (!itemIds.has(id) || typeof enabled !== "boolean") return false;
    try {
      const prefix = storagePrefix();
      if (localStorage.getItem(prefix + "owned:" + id) !== "1") return false;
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

  window.GitdenRoom = { items, read, award, setEquipped };
})();
