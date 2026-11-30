const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = readFileSync(path.join(__dirname, "../static/js/room-store.js"), "utf8");

function openRoom(storage) {
  const window = {};
  vm.runInNewContext(script, { window, localStorage: storage });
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

test("only won items can be placed, and winning one twice preserves its placement", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  assert.equal(room.read().owned.length, 0);
  assert.equal(room.setEquipped("cushion", true), false);
  assert.equal(room.award(null), false);
  assert.equal(room.award("cushion"), true);
  assert.equal(room.read().equipped.length, 0);
  assert.equal(room.setEquipped("cushion", true), true);
  assert.equal(room.award("cushion"), true);
  assert.deepEqual([...openRoom(storage).read().equipped], ["cushion"]);
  assert.equal(room.setEquipped("cushion", false), true);
  assert.equal(room.read().equipped.length, 0);
  assert.deepEqual([...room.read().owned], ["cushion"]);
});

test("guests and signed-in accounts keep separate items across pages", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  room.award("window");
  storage.setItem("id", "guest");
  assert.equal(room.read().owned.length, 0);
  room.award("tulip");
  storage.setItem("id", "사용자:1");
  assert.equal(room.read().owned.length, 0);
  storage.setItem("id", "guest");
  assert.deepEqual([...openRoom(storage).read().owned], ["tulip"]);
  storage.removeItem("id");
  assert.deepEqual([...room.read().owned], ["window"]);
});

test("unavailable storage and rejected writes report failure", () => {
  const storage = browserStorage();
  const room = openRoom(storage);
  room.award("tulip");
  storage.setItem = () => { throw new Error("Storage is full"); };
  assert.equal(room.award("cushion"), false);
  assert.equal(room.setEquipped("tulip", true), false);
  assert.deepEqual([...room.read().owned], ["tulip"]);
  assert.equal(room.read().equipped.length, 0);
  storage.getItem = () => { throw new Error("Storage access denied"); };
  assert.equal(room.read().owned.length, 0);
  assert.equal(room.award("cushion"), false);
});
