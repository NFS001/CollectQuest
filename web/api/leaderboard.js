import { MongoClient } from "mongodb";

const DB_NAME = "collectquest";
const COLLECTION_NAME = "leaderboard";

let cachedClient = null;
const localFallbackScores = [];

async function getCollection() {
  const uri = process.env.MONGODB_URI;
  if (!uri) return null;
  if (!cachedClient) {
    cachedClient = new MongoClient(uri);
    await cachedClient.connect();
  }
  return cachedClient.db(DB_NAME).collection(COLLECTION_NAME);
}

function sortScores(list) {
  return [...list]
    .sort((a, b) => {
      const aWon = Boolean(a.won ?? true);
      const bWon = Boolean(b.won ?? true);
      if (aWon !== bWon) return aWon ? -1 : 1;
      if (aWon) return a.timeSeconds - b.timeSeconds;
      if ((b.collected ?? 0) !== (a.collected ?? 0)) {
        return (b.collected ?? 0) - (a.collected ?? 0);
      }
      return a.timeSeconds - b.timeSeconds;
    })
    .slice(0, 15);
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("Cache-Control", "no-store, no-cache, must-revalidate");

  if (req.method === "OPTIONS") {
    return res.status(200).end();
  }

  try {
    const col = await getCollection();

    if (req.method === "GET") {
      if (!col) {
        return res.status(200).json({ ok: true, storage: "local", scores: sortScores(localFallbackScores) });
      }
      const raw = await col
        .find({}, { projection: { _id: 0, name: 1, won: 1, timeSeconds: 1, collected: 1, total: 1, createdAt: 1 } })
        .sort({ won: -1, collected: -1, timeSeconds: 1 })
        .limit(50)
        .toArray();
      return res.status(200).json({ ok: true, storage: "atlas", scores: sortScores(raw) });
    }

    if (req.method === "POST") {
      const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
      const rawName = String(body.name || "Player").trim();
      const name = (rawName.replace(/[^a-zA-Z0-9 _-]/g, "").slice(0, 20)) || "Player";
      const won = Boolean(body.won);
      const timeSeconds = Number(body.timeSeconds);
      const collected = Math.max(0, Math.min(100, Math.floor(Number(body.collected ?? 0))));
      const total = Math.max(1, Math.min(100, Math.floor(Number(body.total ?? 15))));

      if (!Number.isFinite(timeSeconds) || timeSeconds < 0 || timeSeconds > 600) {
        return res.status(400).json({ ok: false, error: "Invalid time." });
      }

      const entry = {
        name,
        won,
        timeSeconds: Math.round(timeSeconds * 100) / 100,
        collected,
        total,
        createdAt: new Date().toISOString(),
      };

      if (!col) {
        localFallbackScores.push(entry);
        return res.status(201).json({ ok: true, storage: "local", scores: sortScores(localFallbackScores) });
      }

      await col.insertOne(entry);
      const raw = await col
        .find({}, { projection: { _id: 0, name: 1, won: 1, timeSeconds: 1, collected: 1, total: 1, createdAt: 1 } })
        .sort({ won: -1, collected: -1, timeSeconds: 1 })
        .limit(50)
        .toArray();
      return res.status(201).json({ ok: true, storage: "atlas", scores: sortScores(raw) });
    }

    return res.status(405).json({ ok: false, error: "Method not allowed" });
  } catch (err) {
    console.error("Leaderboard API error:", err);
    return res.status(500).json({ ok: false, error: "Database error" });
  }
}
