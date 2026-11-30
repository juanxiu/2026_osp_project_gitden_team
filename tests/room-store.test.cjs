const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function openRoom(storage) {
  const window = {};
  const context = vm.createContext({ window, localStorage: storage });
  for (const file of ["account-store.js", "room-store.js"]) {
    vm.runInContext(readFileSync(path.join(__dirname, "../static/js", file), "utf8"), context);
  }
  return window.GitdenRoom;
}

function browserStorage() {
  const entries = new Map();
  return {
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: (key) => entries.delete(key),
  };
}

test("guest items won in previous versions can still be placed and removed", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  assert.equal(room.read().owned.length, 0);
  assert.equal(room.setEquipped("cushion", true), false);
  storage.setItem("gitden:room:v1:guest:owned:cushion", "1");
  assert.equal(room.setEquipped("cushion", true), true);
  assert.deepEqual([...openRoom(storage).read().equipped], ["cushion"]);
  assert.equal(room.setEquipped("cushion", false), true);
  assert.deepEqual([...room.read().owned], ["cushion"]);
});

test("account rewards and legacy room items stay separate for each owner", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  storage.setItem("gitden:room:v1:guest:owned:window", "1");
  storage.setItem("gitden:room:v1:user:guest:owned:cushion", "1");
  storage.setItem("db", JSON.stringify({ user: { guest: { ticket: 1, roomItems: ["tulip", "cushion"] } } }));
  storage.setItem("id", "guest");
  assert.deepEqual([...room.read().owned], ["tulip", "cushion"]);
  assert.equal(room.setEquipped("tulip", true), true);
  storage.setItem("id", "다른사용자");
  assert.equal(room.read().owned.length, 0);
  storage.removeItem("id");
  assert.deepEqual([...room.read().owned], ["window"]);
  assert.equal(room.read().equipped.length, 0);
});

test("unavailable storage and rejected placement writes report failure", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  storage.setItem("gitden:room:v1:guest:owned:tulip", "1");
  storage.setItem = () => { throw new Error("Storage is full"); };
  assert.equal(room.setEquipped("tulip", true), false);
  assert.deepEqual([...room.read().owned], ["tulip"]);
  storage.getItem = () => { throw new Error("Storage access denied"); };
  assert.equal(room.read().owned.length, 0);
});
