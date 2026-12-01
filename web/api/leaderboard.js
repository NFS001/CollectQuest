import { MongoClient } from "mongodb";

const DB_NAME = "collectquest";
const COLLECTION_NAME = "leaderboard";

let cachedClient = null;
// Fallback in-memory store when MONGODB_URI is not configured yet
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
        const sorted = [...localFallbackScores]
          .sort((a, b) => a.timeSeconds - b.timeSeconds)
          .slice(0, 15);
        return res.status(200).json({ ok: true, storage: "local", scores: sorted });
      }
      const scores = await col
        .find({}, { projection: { _id: 0, name: 1, timeSeconds: 1, createdAt: 1 } })
        .sort({ timeSeconds: 1 })
        .limit(15)
        .toArray();
      return res.status(200).json({ ok: true, storage: "atlas", scores });
    }

    if (req.method === "POST") {
      const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
      const rawName = String(body.name || "Player").trim();
      const name = (rawName.replace(/[^a-zA-Z0-9 _-]/g, "").slice(0, 20)) || "Player";
      const timeSeconds = Number(body.timeSeconds);

      if (!Number.isFinite(timeSeconds) || timeSeconds <= 1 || timeSeconds > 600) {
        return res.status(400).json({ ok: false, error: "Invalid completion time." });
      }

      const entry = {
        name,
        timeSeconds: Math.round(timeSeconds * 100) / 100,
        createdAt: new Date().toISOString(),
      };

      if (!col) {
        localFallbackScores.push(entry);
        const sorted = [...localFallbackScores]
          .sort((a, b) => a.timeSeconds - b.timeSeconds)
          .slice(0, 15);
        return res.status(201).json({ ok: true, storage: "local", scores: sorted });
      }

      await col.insertOne(entry);
      const scores = await col
        .find({}, { projection: { _id: 0, name: 1, timeSeconds: 1, createdAt: 1 } })
        .sort({ timeSeconds: 1 })
        .limit(15)
        .toArray();
      return res.status(201).json({ ok: true, storage: "atlas", scores });
    }

    return res.status(405).json({ ok: false, error: "Method not allowed" });
  } catch (err) {
    console.error("Leaderboard API error:", err);
    return res.status(500).json({ ok: false, error: "Database error" });
  }
}
