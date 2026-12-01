import { MongoClient } from "mongodb";

const DB_NAME = "collectquest";
const ROOMS_COLLECTION = "rooms";

let cachedClient = null;
const localRooms = new Map();

async function getRoomsCollection() {
  const uri = process.env.MONGODB_URI;
  if (!uri) return null;
  if (!cachedClient) {
    cachedClient = new MongoClient(uri);
    await cachedClient.connect();
  }
  return cachedClient.db(DB_NAME).collection(ROOMS_COLLECTION);
}

function makeCode() {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let code = "";
  for (let i = 0; i < 6; i++) code += chars[Math.floor(Math.random() * chars.length)];
  return code;
}

function makePlayerState(name, spawnX) {
  return {
    name: String(name || "Player").slice(0, 20),
    x: spawnX,
    y: 0,
    z: 0,
    yaw: spawnX < 0 ? -Math.PI / 2 : Math.PI / 2,
    facing: spawnX < 0 ? -Math.PI / 2 : Math.PI / 2,
    hp: 5,
    collected: 0,
    alive: true,
    won: false,
    shield: false,
    moving: false,
    updatedAt: Date.now(),
  };
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate");

  if (req.method === "OPTIONS") return res.status(200).end();
  if (req.method !== "POST") return res.status(405).json({ ok: false, error: "POST only" });

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    const action = body.action;
    const col = await getRoomsCollection();

    const getRoom = async (code) => {
      if (!col) return localRooms.get(code) || null;
      return await col.findOne({ code });
    };

    const saveRoom = async (room) => {
      if (!col) {
        localRooms.set(room.code, room);
        return;
      }
      await col.updateOne({ code: room.code }, { $set: room }, { upsert: true });
    };

    if (action === "create") {
      const code = makeCode();
      const seed = Math.floor(100000 + Math.random() * 899999);
      const room = {
        code,
        seed,
        status: "waiting",
        createdAt: Date.now(),
        startedAt: null,
        winnerSlot: null,
        winReason: null,
        p1: makePlayerState(body.name, -9.0),
        p2: null,
        collectedTiles: [],
        hitsForP1: 0,
        hitsForP2: 0,
        shotsP1: [],
        shotsP2: [],
      };
      await saveRoom(room);
      return res.status(201).json({ ok: true, slot: "p1", room });
    }

    if (action === "join") {
      const code = String(body.code || "").trim().toUpperCase();
      const room = await getRoom(code);
      if (!room) return res.status(404).json({ ok: false, error: "Room not found." });
      if (room.p2 && room.status !== "waiting") {
        return res.status(409).json({ ok: false, error: "Room is already full." });
      }
      room.p2 = makePlayerState(body.name, 9.0);
      room.status = "playing";
      room.startedAt = Date.now();
      await saveRoom(room);
      return res.status(200).json({ ok: true, slot: "p2", room });
    }

    if (action === "status") {
      const code = String(body.code || "").trim().toUpperCase();
      const room = await getRoom(code);
      if (!room) return res.status(404).json({ ok: false, error: "Room not found." });
      return res.status(200).json({ ok: true, room });
    }

    if (action === "sync") {
      const code = String(body.code || "").trim().toUpperCase();
      const slot = body.slot === "p2" ? "p2" : "p1";
      const oppSlot = slot === "p1" ? "p2" : "p1";
      const room = await getRoom(code);
      if (!room) return res.status(404).json({ ok: false, error: "Room not found." });

      const me = body.state || {};
      const myTarget = room[slot] || makePlayerState(me.name, slot === "p1" ? -9.0 : 9.0);
      myTarget.x = Number(me.x ?? myTarget.x);
      myTarget.y = Number(me.y ?? myTarget.y);
      myTarget.z = Number(me.z ?? myTarget.z);
      myTarget.yaw = Number(me.yaw ?? myTarget.yaw);
      myTarget.facing = Number(me.facing ?? myTarget.facing);
      myTarget.hp = Number(me.hp ?? myTarget.hp);
      myTarget.collected = Number(me.collected ?? myTarget.collected);
      myTarget.alive = me.alive !== false;
      myTarget.won = Boolean(me.won);
      myTarget.shield = Boolean(me.shield);
      myTarget.moving = Boolean(me.moving);
      myTarget.updatedAt = Date.now();
      room[slot] = myTarget;

      // Merge newly collected tiles
      if (Array.isArray(body.newTiles) && body.newTiles.length) {
        const set = new Set(room.collectedTiles || []);
        for (const t of body.newTiles) set.add(t);
        room.collectedTiles = Array.from(set);
      }

      // Queue hits dealt to opponent
      const hitOppCount = Math.max(0, Math.min(5, Math.floor(Number(body.hitsOnOpp || 0))));
      if (hitOppCount > 0) {
        if (oppSlot === "p1") room.hitsForP1 = (room.hitsForP1 || 0) + hitOppCount;
        else room.hitsForP2 = (room.hitsForP2 || 0) + hitOppCount;
      }

      // Read & clear hits queued for me
      const hitsOnMe = slot === "p1" ? (room.hitsForP1 || 0) : (room.hitsForP2 || 0);
      if (slot === "p1") room.hitsForP1 = 0;
      else room.hitsForP2 = 0;

      // Queue shots for opponent visual tracers
      if (Array.isArray(body.newShots) && body.newShots.length) {
        const key = slot === "p1" ? "shotsP1" : "shotsP2";
        room[key] = [...(room[key] || []), ...body.newShots].slice(-8);
      }
      const oppShotKey = oppSlot === "p1" ? "shotsP1" : "shotsP2";
      const oppShots = room[oppShotKey] || [];
      room[oppShotKey] = [];

      // Check win conditions
      if (!room.winnerSlot) {
        if (myTarget.won) {
          room.winnerSlot = slot;
          room.winReason = "collected";
          room.status = "finished";
        } else if (!myTarget.alive) {
          room.winnerSlot = oppSlot;
          room.winReason = "eliminated";
          room.status = "finished";
        }
      }

      await saveRoom(room);
      return res.status(200).json({
        ok: true,
        status: room.status,
        winnerSlot: room.winnerSlot,
        winReason: room.winReason,
        opponent: room[oppSlot],
        collectedTiles: room.collectedTiles || [],
        hitsOnMe,
        oppShots,
      });
    }

    return res.status(400).json({ ok: false, error: "Unknown action" });
  } catch (err) {
    console.error("Room API error:", err);
    return res.status(500).json({ ok: false, error: "Room server error" });
  }
}
