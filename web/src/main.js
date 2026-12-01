import * as THREE from "three";
import { sound } from "./audio.js";

// ─────────────────────────────────────────────────────────────
//  CONSTANTS & CONFIG
// ─────────────────────────────────────────────────────────────
const TILE_SIZE = 3.0;
const BLOCK_DEPTH = 1.0;
const STEP_HEIGHT = 0.6;
const PILLAR_HEIGHT = 3.8;
const PILLAR_PROB = 0.09;
const STEP_PROB = 0.18;

const BASE_RENDER_RAD = 8;
const BLIND_RENDER_RAD = 3;
const GAME_DURATION = 105;
const MAX_BONUS_TIME = 15.0;
const PLAYER_WALK_SPEED = 6.8;
const PLAYER_RADIUS = 0.65;
const EYE_HEIGHT = 2.05;
const GRAVITY = 28.0;
const JUMP_SPEED = 11.2;
const MAX_HEALTH = 5;

const DASH_COOLDOWN = 2.6;
const DASH_DURATION = 0.22;
const DASH_SPEED_MULT = 2.4;
const TRAP_FUSE_TIME = 0.55;
const COMBO_WINDOW = 9.0;

const ITEM_PROB = 0.025;
const POWERUP_PROB = 0.018;
const TRAP_PROB_BY_LEVEL = { 1: 0.11, 2: 0.18, 3: 0.28 };

const LEVEL_THEMES = {
  1: { name: "EMERALD DAY",   sky: 0x213b66, safe: 0x3d8f42, unseen: 0x262e42, pillar: 0x575c6b, accent: "#59ff73" },
  2: { name: "AMBER SUNSET",  sky: 0x47212e, safe: 0x945c33, unseen: 0x33212e, pillar: 0x6b3d38, accent: "#ffb826" },
  3: { name: "NEON MIDNIGHT", sky: 0x0d0a1f, safe: 0x243d6b, unseen: 0x141429, pillar: 0x38295c, accent: "#ff4747" },
};

const SHAPE_QUOTA = { sphere: 3, cube: 2, cone: 2, torus: 2, diamond: 3, star: 3 };
const SHAPES = Object.keys(SHAPE_QUOTA);
const SHAPE_COLOR = {
  sphere:  0xe633f2,
  cube:    0x33d9ff,
  cone:    0xff8000,
  torus:   0x1aff8c,
  diamond: 0xffeb1a,
  star:    0xff598c,
};
const SHAPE_CSS = {
  sphere:  "#e633f2",
  cube:    "#33d9ff",
  cone:    "#ff8000",
  torus:   "#1aff8c",
  diamond: "#ffeb1a",
  star:    "#ff598c",
};

const TRAP_TYPES = ["damage", "slow", "blind", "score"];
const TRAP_COLOR = { damage: 0xd90d0d, slow: 0xf2cc0d, blind: 0x8c0dd9, score: 0x0d73e6 };
const TRAP_CSS   = { damage: "#d90d0d", slow: "#f2cc0d", blind: "#8c0dd9", score: "#0d73e6" };

const POWERUP_TYPES = ["shield", "reveal", "speed", "magnet"];
const POWERUP_COLOR = { shield: 0x1a99ff, reveal: 0xffe61a, speed: 0x1affe0, magnet: 0xff59d9 };
const POWERUP_CSS   = { shield: "#1a99ff", reveal: "#ffe61a", speed: "#1affe0", magnet: "#ff59d9" };

const CAMERA_MODES = ["angled", "first_person", "top_down"];
const ENEMY_SPAWN_PROGRESS = 0.40;
const ENEMY_BASE_SPEED = 3.0;
const ENEMY_FAST_SPEED = 5.1;
const ENEMY_SHOOT_RANGE = 15.0;
const ENEMY_SHOOT_CD = 2.5;
const PLAYER_SHOOT_CD = 0.16;

// ─────────────────────────────────────────────────────────────
//  THREE.JS SCENE SETUP
// ─────────────────────────────────────────────────────────────
const canvas = document.getElementById("game-canvas");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);

const scene = new THREE.Scene();
scene.background = new THREE.Color(LEVEL_THEMES[1].sky);
scene.fog = new THREE.Fog(LEVEL_THEMES[1].sky, TILE_SIZE * (BASE_RENDER_RAD - 2.5), TILE_SIZE * (BASE_RENDER_RAD + 0.5));

const camera = new THREE.PerspectiveCamera(65, window.innerWidth / window.innerHeight, 0.1, 300);

const ambientLight = new THREE.AmbientLight(0xffffff, 0.65);
scene.add(ambientLight);
const sunLight = new THREE.DirectionalLight(0xfff6e5, 1.15);
sunLight.position.set(18, 36, 22);
scene.add(sunLight);

const worldGroup = new THREE.Group();
const entityGroup = new THREE.Group();
const fxGroup = new THREE.Group();
scene.add(worldGroup, entityGroup, fxGroup);

// Shared geometries
const unitBoxGeo = new THREE.BoxGeometry(1, 1, 1);
const shadowGeo = new THREE.CircleGeometry(0.55, 16);
shadowGeo.rotateX(-Math.PI / 2);
const shadowMat = new THREE.MeshBasicMaterial({ color: 0x0a0d12, transparent: true, opacity: 0.45 });

function makeStarGeo() {
  const shape = new THREE.Shape();
  const pts = 6, rOut = 0.68, rIn = 0.32;
  for (let i = 0; i < pts * 2; i++) {
    const a = (Math.PI / pts) * i;
    const r = i % 2 === 0 ? rOut : rIn;
    if (i === 0) shape.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    else shape.lineTo(Math.cos(a) * r, Math.sin(a) * r);
  }
  shape.closePath();
  const g = new THREE.ExtrudeGeometry(shape, { depth: 0.25, bevelEnabled: false });
  g.center();
  return g;
}

function makeBoltGeo() {
  const s = new THREE.Shape();
  s.moveTo(0.10, 0.68);
  s.lineTo(-0.36, 0.04);
  s.lineTo(-0.04, 0.04);
  s.lineTo(-0.20, -0.68);
  s.lineTo(0.36, -0.06);
  s.lineTo(0.05, -0.06);
  s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: 0.20, bevelEnabled: false });
  g.center();
  return g;
}

function makeShieldGeo() {
  const s = new THREE.Shape();
  s.moveTo(-0.44, 0.48);
  s.lineTo(0.0, 0.60);
  s.lineTo(0.44, 0.48);
  s.lineTo(0.40, -0.06);
  s.lineTo(0.0, -0.60);
  s.lineTo(-0.40, -0.06);
  s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: 0.16, bevelEnabled: false });
  g.center();
  return g;
}

const SHAPE_GEOS = {
  sphere:  new THREE.SphereGeometry(0.55, 18, 16),
  cube:    new THREE.BoxGeometry(0.95, 0.95, 0.95),
  cone:    new THREE.ConeGeometry(0.56, 1.15, 16),
  torus:   new THREE.TorusGeometry(0.52, 0.20, 12, 22),
  diamond: new THREE.OctahedronGeometry(0.65, 0),
  star:    makeStarGeo(),
};

const BOLT_GEO = makeBoltGeo();
const SHIELD_GEO = makeShieldGeo();

// ─────────────────────────────────────────────────────────────
//  BUILD 3D MODELS (AK-47, Max Payne Human Figure, Powerups, Traps)
// ─────────────────────────────────────────────────────────────
function buildAK47() {
  const g = new THREE.Group();
  const wood = new THREE.MeshLambertMaterial({ color: 0x7a421f });
  const steel = new THREE.MeshLambertMaterial({ color: 0x262930 });
  const magMat = new THREE.MeshLambertMaterial({ color: 0x3b362d });

  const addPart = (mat, sx, sy, sz, x, y, z, rx = 0) => {
    const m = new THREE.Mesh(unitBoxGeo, mat);
    m.scale.set(sx, sy, sz);
    m.position.set(x, y, z);
    m.rotation.x = rx;
    g.add(m);
  };
  // Stock (+Z = back, -Z = barrel forward)
  addPart(wood, 0.08, 0.14, 0.30, 0, -0.02, 0.36);
  // Receiver
  addPart(steel, 0.09, 0.14, 0.38, 0, 0.01, 0.04);
  // Grip
  addPart(wood, 0.07, 0.18, 0.09, 0, -0.10, 0.16, 0.35);
  // Curved banana mag
  addPart(magMat, 0.065, 0.22, 0.10, 0, -0.14, -0.05, -0.32);
  addPart(magMat, 0.065, 0.15, 0.09, 0, -0.27, -0.12, -0.62);
  // Handguard
  addPart(wood, 0.095, 0.11, 0.26, 0, 0.01, -0.26);
  // Barrel & gas tube
  addPart(steel, 0.048, 0.048, 0.42, 0, 0.03, -0.56);
  addPart(steel, 0.038, 0.038, 0.22, 0, 0.07, -0.38);
  // Front sight
  addPart(steel, 0.03, 0.08, 0.04, 0, 0.08, -0.72);
  return g;
}

function buildPlayerMesh(vestColorHex = 0x47543a) {
  const root = new THREE.Group();
  const pantsMat = new THREE.MeshLambertMaterial({ color: 0x424d38 });
  const jacketMat = new THREE.MeshLambertMaterial({ color: 0x262422 });
  const vestMat = new THREE.MeshLambertMaterial({ color: vestColorHex });
  const bootMat = new THREE.MeshLambertMaterial({ color: 0x171412 });
  const skinMat = new THREE.MeshLambertMaterial({ color: 0xe0b594 });
  const hairMat = new THREE.MeshLambertMaterial({ color: 0x241a14 });

  const box = (mat, sx, sy, sz, x, y, z) => {
    const m = new THREE.Mesh(unitBoxGeo, mat);
    m.scale.set(sx, sy, sz);
    m.position.set(x, y, z);
    return m;
  };

  // Legs
  const legs = [];
  for (const sx of [-0.20, 0.20]) {
    const legPivot = new THREE.Group();
    legPivot.position.set(sx, 0.86, 0);
    legPivot.add(box(pantsMat, 0.22, 0.44, 0.22, 0, -0.22, 0));
    legPivot.add(box(bootMat, 0.24, 0.14, 0.24, 0, -0.44, -0.02));
    legPivot.add(box(pantsMat, 0.20, 0.34, 0.20, 0, -0.62, 0));
    legPivot.add(box(bootMat, 0.22, 0.15, 0.34, 0, -0.80, -0.05));
    root.add(legPivot);
    legs.push(legPivot);
  }

  // Torso + Army Vest + Belt
  root.add(box(bootMat, 0.64, 0.13, 0.38, 0, 0.92, 0));
  root.add(box(jacketMat, 0.66, 0.68, 0.38, 0, 1.32, 0));
  const vest = box(vestMat, 0.56, 0.52, 0.42, 0, 1.34, -0.02);
  root.add(vest);
  for (const px of [-0.16, 0, 0.16]) {
    root.add(box(pantsMat, 0.12, 0.16, 0.08, px, 1.18, -0.24));
  }

  // Arms + AK-47
  const leftArm = new THREE.Group();
  leftArm.position.set(-0.44, 1.58, 0);
  leftArm.add(box(jacketMat, 0.19, 0.48, 0.19, 0, -0.22, 0));
  leftArm.add(box(skinMat, 0.16, 0.16, 0.16, 0, -0.52, 0));
  root.add(leftArm);

  const rightArm = new THREE.Group();
  rightArm.position.set(0.44, 1.58, 0);
  rightArm.add(box(jacketMat, 0.19, 0.48, 0.19, 0, -0.22, 0));
  rightArm.add(box(skinMat, 0.16, 0.16, 0.16, 0, -0.52, 0));
  root.add(rightArm);

  const rifle = buildAK47();
  rifle.position.set(0.32, 1.44, -0.46);
  rifle.visible = false;
  root.add(rifle);

  // Neck + Sculpted Human Head + Hair + Eyes
  root.add(box(skinMat, 0.22, 0.18, 0.22, 0, 1.74, 0));
  root.add(box(skinMat, 0.38, 0.44, 0.40, 0, 2.02, 0));
  root.add(box(hairMat, 0.41, 0.14, 0.43, 0, 2.25, 0.02));
  root.add(box(hairMat, 0.40, 0.34, 0.10, 0, 2.06, 0.19));
  const eyeMat = new THREE.MeshBasicMaterial({ color: 0x111116 });
  root.add(box(eyeMat, 0.07, 0.05, 0.04, -0.09, 2.06, -0.21));
  root.add(box(eyeMat, 0.07, 0.05, 0.04, 0.09, 2.06, -0.21));

  // Translucent 3D Shield Bubble
  const shieldGroup = new THREE.Group();
  shieldGroup.position.set(0, 1.2, 0);
  const bubble = new THREE.Mesh(
    new THREE.SphereGeometry(1.45, 20, 16),
    new THREE.MeshBasicMaterial({ color: 0x26b8ff, transparent: true, opacity: 0.22, depthWrite: false })
  );
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.48, 0.05, 8, 28),
    new THREE.MeshBasicMaterial({ color: 0x66ebff, transparent: true, opacity: 0.75 })
  );
  ring.rotation.x = Math.PI / 2;
  shieldGroup.add(bubble, ring);
  shieldGroup.visible = false;
  root.add(shieldGroup);

  return { root, legs, leftArm, rightArm, rifle, vest, shieldGroup, bubble, ring };
}

function buildPowerupMesh(ptype) {
  const g = new THREE.Group();
  if (ptype === "magnet") {
    const red = new THREE.MeshLambertMaterial({ color: 0xf22429 });
    const white = new THREE.MeshLambertMaterial({ color: 0xf2f5fa });
    const arch = new THREE.Mesh(unitBoxGeo, red);
    arch.scale.set(0.86, 0.26, 0.32);
    arch.position.set(0, 0.28, 0);
    g.add(arch);
    for (const sx of [-0.32, 0.32]) {
      const arm = new THREE.Mesh(unitBoxGeo, red);
      arm.scale.set(0.24, 0.52, 0.32);
      arm.position.set(sx, 0.02, 0);
      const tip = new THREE.Mesh(unitBoxGeo, white);
      tip.scale.set(0.26, 0.22, 0.34);
      tip.position.set(sx, -0.34, 0);
      g.add(arm, tip);
    }
  } else if (ptype === "speed") {
    const m = new THREE.Mesh(BOLT_GEO, new THREE.MeshLambertMaterial({ color: 0xffe61a, emissive: 0x443300 }));
    g.add(m);
  } else if (ptype === "shield") {
    const rim = new THREE.Mesh(SHIELD_GEO, new THREE.MeshLambertMaterial({ color: 0xc2e0f8 }));
    const core = new THREE.Mesh(SHIELD_GEO, new THREE.MeshLambertMaterial({ color: 0x1aadff, emissive: 0x083355 }));
    core.scale.set(0.72, 0.72, 1.3);
    g.add(rim, core);
  } else {
    const handle = new THREE.Mesh(unitBoxGeo, new THREE.MeshLambertMaterial({ color: 0x61381a }));
    handle.scale.set(0.14, 0.55, 0.14);
    handle.position.set(-0.30, -0.36, 0);
    handle.rotation.z = -0.7;
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.09, 10, 20), new THREE.MeshLambertMaterial({ color: 0xffdb26 }));
    rim.position.set(0.10, 0.12, 0);
    const lens = new THREE.Mesh(new THREE.SphereGeometry(0.30, 12, 12), new THREE.MeshLambertMaterial({ color: 0x73ebff, transparent: true, opacity: 0.75 }));
    lens.scale.set(1, 1, 0.25);
    lens.position.set(0.10, 0.12, 0);
    g.add(handle, rim, lens);
  }
  return g;
}

function buildTrapMarker(ttype) {
  const g = new THREE.Group();
  if (ttype === "damage") {
    const mat = new THREE.MeshLambertMaterial({ color: 0xd91f1f });
    const cone = new THREE.ConeGeometry(0.22, 0.75, 8);
    for (const [sx, sz] of [[0, 0], [-0.6, -0.6], [0.6, -0.6], [-0.6, 0.6], [0.6, 0.6]]) {
      const sp = new THREE.Mesh(cone, mat);
      sp.position.set(sx, 0.38, sz);
      g.add(sp);
    }
  } else if (ttype === "slow") {
    const pool = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.08, 16), new THREE.MeshLambertMaterial({ color: 0x52380a }));
    pool.position.y = 0.04;
    g.add(pool);
    const bubMat = new THREE.MeshLambertMaterial({ color: 0xf2b814 });
    for (const [bx, bz] of [[-0.35, 0.25], [0.38, -0.22], [0, -0.45]]) {
      const b = new THREE.Mesh(new THREE.SphereGeometry(0.14, 8, 8), bubMat);
      b.position.set(bx, 0.12, bz);
      g.add(b);
    }
  } else if (ttype === "blind") {
    const can = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.45, 10), new THREE.MeshLambertMaterial({ color: 0x591a8c }));
    can.position.y = 0.22;
    g.add(can);
    const puffMat = new THREE.MeshLambertMaterial({ color: 0xad33f2, transparent: true, opacity: 0.75 });
    for (const [gx, gy, gz] of [[-0.25, 0.58, 0.2], [0.25, 0.70, -0.2], [0, 0.85, 0]]) {
      const p = new THREE.Mesh(new THREE.SphereGeometry(0.20, 8, 8), puffMat);
      p.position.set(gx, gy, gz);
      g.add(p);
    }
  } else {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.65, 0.12, 8, 18), new THREE.MeshLambertMaterial({ color: 0x268cff }));
    ring.rotation.x = Math.PI / 2;
    ring.position.y = 0.14;
    g.add(ring);
  }
  return g;
}

// ─────────────────────────────────────────────────────────────
//  GAME STATE
// ─────────────────────────────────────────────────────────────
let gameState = "menu"; // "menu" | "playing" | "win" | "lose_hp" | "lose_time"
let cameraModeIdx = 0;  // 0: angled (PUBG OTS), 1: first_person, 2: top_down
let currentLevel = 1;
let startTime = 0;
let timeLeft = GAME_DURATION;
let bonusTime = 0;
let animTime = 0;

let playerGrid = [0, 0];
let playerPos = new THREE.Vector3(0, 0, 0);
let playerVy = 0;
let playerGrounded = true;
let playerYaw = 0;    // radians: 0 = -Z forward
let playerPitch = -0.10;
let playerFacing = 0;
let playerMoving = false;
let bobPhase = 0;
let playerHealth = MAX_HEALTH;

let shapeCollected = {};
let statusEffects = [];
let armedTraps = [];
let enemies = [];
let bullets = [];
let pBullets = [];
let particles = [];
let drops = [];
let tileMap = new Map();

let gunAcquired = false;
let lastPlayerShot = -10;
let hitmarkerUntil = 0;
let comboCount = 0;
let comboUntil = 0;
let dashUntil = 0;
let lastDash = -10;
let lastTickSecond = -1;
let eventMsgUntil = 0;

const keysDown = new Set();
let mouseDown = false;
const joyInput = { x: 0, y: 0 };
const isTouchDevice = ("ontouchstart" in window) || (navigator.maxTouchPoints > 0);
let lastCamEye = new THREE.Vector3(0, 3, 5);
let lastCamDir = new THREE.Vector3(0, 0, -1);

const playerModel = buildPlayerMesh(0x47543a);
entityGroup.add(playerModel.root);

// Opponent 3D Action Figure (crimson vest) for 1v1 PvP mode
const oppModel = buildPlayerMesh(0xa82834);
oppModel.root.visible = false;
oppModel.rifle.visible = true;
entityGroup.add(oppModel.root);

const pvp = {
  active: false,
  code: null,
  slot: "p1",
  seed: 0,
  syncTimer: null,
  lobbyTimer: null,
  syncInFlight: false,
  pendingTiles: [],
  pendingHits: 0,
  pendingShots: [],
  opp: null,
  oppTargetPos: new THREE.Vector3(9, 0, 0),
};

// First-person AK-47 viewmodel attached to camera
const fpGun = buildAK47();
fpGun.scale.set(0.42, 0.42, 0.42);
fpGun.position.set(0.28, -0.24, -0.48);
fpGun.visible = false;
camera.add(fpGun);
scene.add(camera);

// ─────────────────────────────────────────────────────────────
//  UI ELEMENTS & HELPERS
// ─────────────────────────────────────────────────────────────
const ui = {
  levelAccent: document.getElementById("level-accent"),
  lvlBadge: document.getElementById("lvl-badge"),
  hearts: document.getElementById("hearts-container"),
  hpText: document.getElementById("hp-text"),
  timerFill: document.getElementById("timer-fill"),
  timerText: document.getElementById("timer-text"),
  progFill: document.getElementById("prog-fill"),
  progText: document.getElementById("prog-text"),
  effects: document.getElementById("effects-container"),
  shapesList: document.getElementById("shapes-list"),
  shapesDone: document.getElementById("shapes-done-text"),
  comboBadge: document.getElementById("combo-badge"),
  dashFill: document.getElementById("dash-fill"),
  dashText: document.getElementById("dash-text"),
  gunHint: document.getElementById("gun-hint"),
  camLabel: document.getElementById("cam-label"),
  sndLabel: document.getElementById("snd-label"),
  eventBanner: document.getElementById("event-banner"),
  nextTargets: document.getElementById("next-targets"),
  huntersLabel: document.getElementById("hunters-label"),
  minimapTitle: document.getElementById("minimap-title"),
  minimapCtx: document.getElementById("minimap-canvas").getContext("2d"),
  crosshair: document.getElementById("crosshair"),
  hitmarker: document.getElementById("hitmarker"),
  flash: document.getElementById("screen-flash"),
  modalOverlay: document.getElementById("modal-overlay"),
  menuBox: document.getElementById("menu-box"),
  lobbyBox: document.getElementById("lobby-box"),
  lobbyCode: document.getElementById("lobby-code"),
  roomCodeInput: document.getElementById("room-code-input"),
  roomStatusMsg: document.getElementById("room-status-msg"),
  pvpCard: document.getElementById("pvp-card"),
  pvpOppName: document.getElementById("pvp-opp-name"),
  pvpOppHp: document.getElementById("pvp-opp-hp"),
  pvpOppProg: document.getElementById("pvp-opp-prog"),
  endBox: document.getElementById("end-box"),
  endTitle: document.getElementById("end-title"),
  endStats: document.getElementById("end-stats"),
  submitRow: document.getElementById("submit-score-row"),
  menuNameInput: document.getElementById("menu-name-input"),
  nameInput: document.getElementById("player-name-input"),
  submitBtn: document.getElementById("submit-score-btn"),
  submitStatus: document.getElementById("submit-status"),
  lbList: document.getElementById("lb-list"),
};

function shapeSvgIcon(shape, color) {
  const svgs = {
    sphere:  `<svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="${color}"/></svg>`,
    cube:    `<svg width="16" height="16"><rect x="3" y="3" width="10" height="10" rx="1.5" fill="${color}"/></svg>`,
    cone:    `<svg width="16" height="16"><polygon points="8,2 14,14 2,14" fill="${color}"/></svg>`,
    torus:   `<svg width="16" height="16"><circle cx="8" cy="8" r="5" fill="none" stroke="${color}" stroke-width="3.2"/></svg>`,
    diamond: `<svg width="16" height="16"><polygon points="8,1 14,8 8,15 2,8" fill="${color}"/></svg>`,
    star:    `<svg width="16" height="16"><polygon points="8,1 10,6 15,6 11,9 12.5,14.5 8,11.5 3.5,14.5 5,9 1,6 6,6" fill="${color}"/></svg>`,
  };
  return svgs[shape] || "";
}

function showEvent(msg, dur = 1.6) {
  ui.eventBanner.textContent = msg;
  ui.eventBanner.classList.remove("hidden");
  eventMsgUntil = performance.now() / 1000 + dur;
}

function flashScreen(color, alpha = 0.45) {
  ui.flash.style.background = color;
  ui.flash.style.opacity = String(alpha);
  setTimeout(() => { ui.flash.style.opacity = "0"; }, 220);
}

// ─────────────────────────────────────────────────────────────
//  PROGRESS & STATUS EFFECTS
// ─────────────────────────────────────────────────────────────
function totalTarget() {
  return SHAPES.reduce((a, s) => a + SHAPE_QUOTA[s], 0);
}

function totalCollected() {
  return SHAPES.reduce((a, s) => a + Math.min(shapeCollected[s] || 0, SHAPE_QUOTA[s]), 0);
}

function progressFraction() {
  const t = totalTarget();
  return t ? Math.min(1, totalCollected() / t) : 0;
}

function hasEffect(type) {
  const now = performance.now() / 1000;
  return statusEffects.some((e) => e.type === type && e.until > now);
}

function addEffect(type, duration) {
  const now = performance.now() / 1000;
  statusEffects = statusEffects.filter((e) => e.type !== type);
  statusEffects.push({ type, until: now + duration, duration });
}

function consumeShield() {
  if (!hasEffect("shield")) return false;
  statusEffects = statusEffects.filter((e) => e.type !== "shield");
  spawnParticles(playerPos.x, playerPos.y + 1.2, playerPos.z, 0x40d9ff, 16);
  sound.play("dodge");
  return true;
}

function updateLevel() {
  const prev = currentLevel;
  const p = progressFraction();
  currentLevel = p >= 0.70 ? 3 : (p >= 0.40 ? 2 : 1);
  if (currentLevel > prev) {
    sound.play("level_up");
    const theme = LEVEL_THEMES[currentLevel];
    scene.background.setHex(theme.sky);
    if (!hasEffect("blind")) scene.fog.color.setHex(theme.sky);
    // Re-color existing safe/unseen/pillar tiles for new theme
    for (const tile of tileMap.values()) updateTileVisual(tile);
  }
}

// ─────────────────────────────────────────────────────────────
//  TILE GENERATION & VISUALS
// ─────────────────────────────────────────────────────────────
function chooseItemShape() {
  const needed = SHAPES.filter((s) => (shapeCollected[s] || 0) < SHAPE_QUOTA[s]);
  if (needed.length && Math.random() < 0.55) {
    return needed[Math.floor(Math.random() * needed.length)];
  }
  return SHAPES[Math.floor(Math.random() * SHAPES.length)];
}

function updateTileVisual(tile) {
  const theme = LEVEL_THEMES[currentLevel];
  let capColor = theme.unseen;
  if (tile.type === "pillar") {
    capColor = theme.pillar;
  } else if (tile.visible || tile.revealed) {
    if (tile.type === "safe" || tile.type === "collected" || tile.type === "powerup") {
      capColor = theme.safe;
    } else if (tile.type === "trap") {
      capColor = TRAP_COLOR[tile.trapType];
    } else if (tile.type === "item") {
      capColor = SHAPE_COLOR[tile.shape];
    }
  }
  if (tile.armed) capColor = 0xf2550d;
  tile.capMesh.material.color.setHex(capColor);
  tile.baseMesh.material.color.setHex(capColor).multiplyScalar(0.55);
}

function seededRand(seed, c, r, salt) {
  let h = (seed ^ Math.imul(c, 374761393) ^ Math.imul(r, 668265263) ^ Math.imul(salt, 1442695041)) >>> 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function getTile(col, row) {
  const key = `${col},${row}`;
  if (tileMap.has(key)) return tileMap.get(key);

  // In PvP mode, use 180-degree rotational symmetry around (0,0) so both players
  // get an identically fair world and equidistant collectibles/powerups!
  let hCol = col, hRow = row;
  if (pvp.active) {
    if (col < 0 || (col === 0 && row < 0)) {
      hCol = -col;
      hRow = -row;
    }
  }
  const rand = (salt) => (pvp.active ? seededRand(pvp.seed, hCol, hRow, salt) : Math.random());

  const nearSoloSpawn = !pvp.active && Math.abs(col) <= 2 && Math.abs(row) <= 2;
  const nearPvpSpawn = pvp.active && ((Math.abs(col + 3) <= 1 && Math.abs(row) <= 1) || (Math.abs(col - 3) <= 1 && Math.abs(row) <= 1));
  const nearSpawn = nearSoloSpawn || nearPvpSpawn;
  const isOriginSpawn = !pvp.active && col === 0 && row === 0;
  const isPvpPad = pvp.active && ((col === -3 && row === 0) || (col === 3 && row === 0));

  let type = "safe", shape = null, powerup = null, trapType = null, height = 0, pillar = false;
  let revealed = isOriginSpawn || isPvpPad;
  let visible = revealed;

  if (!isOriginSpawn && !isPvpPad) {
    const r = rand(1);
    if (r < ITEM_PROB) {
      type = "item";
      shape = pvp.active
        ? SHAPES[Math.floor(rand(2) * SHAPES.length)]
        : chooseItemShape();
      height = rand(3) < 0.25 ? STEP_HEIGHT : 0;
    } else if (r < ITEM_PROB + POWERUP_PROB) {
      type = "powerup";
      powerup = POWERUP_TYPES[Math.floor(rand(4) * POWERUP_TYPES.length)];
    } else if (!nearSpawn && r < ITEM_PROB + POWERUP_PROB + TRAP_PROB_BY_LEVEL[currentLevel]) {
      type = "trap";
      trapType = TRAP_TYPES[Math.floor(rand(5) * TRAP_TYPES.length)];
    } else if (!nearSpawn && rand(6) < PILLAR_PROB) {
      type = "pillar";
      height = PILLAR_HEIGHT;
      pillar = true;
      revealed = true;
      visible = true;
    } else {
      height = rand(7) < STEP_PROB ? STEP_HEIGHT : 0;
    }
  }

  const group = new THREE.Group();
  group.position.set(col * TILE_SIZE, 0, row * TILE_SIZE);

  const totalH = BLOCK_DEPTH + height;
  const capH = Math.min(0.22, totalH);
  const baseH = totalH - capH;
  const size = TILE_SIZE - 0.08;

  const baseMesh = new THREE.Mesh(unitBoxGeo, new THREE.MeshLambertMaterial({ color: 0x222233 }));
  baseMesh.scale.set(size, baseH, size);
  baseMesh.position.y = height - capH - baseH * 0.5;
  group.add(baseMesh);

  const capMesh = new THREE.Mesh(unitBoxGeo, new THREE.MeshLambertMaterial({ color: 0x334455 }));
  capMesh.scale.set(size, capH, size);
  capMesh.position.y = height - capH * 0.5;
  group.add(capMesh);

  let floatObj = null;
  if (type === "item" && shape) {
    floatObj = new THREE.Group();
    const mesh = new THREE.Mesh(
      SHAPE_GEOS[shape],
      new THREE.MeshLambertMaterial({ color: SHAPE_COLOR[shape], emissive: SHAPE_COLOR[shape], emissiveIntensity: 0.15 })
    );
    const sh = new THREE.Mesh(shadowGeo, shadowMat);
    sh.position.y = -1.2;
    floatObj.add(mesh, sh);
    floatObj.position.y = height + 1.25;
    group.add(floatObj);
  } else if (type === "powerup" && powerup) {
    floatObj = new THREE.Group();
    const pm = buildPowerupMesh(powerup);
    const sh = new THREE.Mesh(shadowGeo, shadowMat);
    sh.position.y = -1.2;
    floatObj.add(pm, sh);
    floatObj.position.y = height + 1.25;
    group.add(floatObj);
  }

  worldGroup.add(group);
  const tile = {
    col, row, key, type, shape, powerup, trapType, height, pillar,
    revealed, visible, armed: false,
    group, baseMesh, capMesh, floatObj, trapMarker: null,
  };
  updateTileVisual(tile);
  tileMap.set(key, tile);
  return tile;
}

// ─────────────────────────────────────────────────────────────
//  GAMEPLAY: COLLECT, POWERUPS, TRAPS, COMBO, PARTICLES
// ─────────────────────────────────────────────────────────────
function spawnParticles(x, y, z, colorHex, count = 14) {
  const mat = new THREE.MeshBasicMaterial({ color: colorHex });
  for (let i = 0; i < count; i++) {
    const m = new THREE.Mesh(unitBoxGeo, mat);
    const s = 0.12 + Math.random() * 0.14;
    m.scale.set(s, s, s);
    m.position.set(x, y, z);
    fxGroup.add(m);
    const ang = Math.random() * Math.PI * 2;
    const spd = 2.0 + Math.random() * 4.5;
    particles.push({
      mesh: m,
      vx: Math.cos(ang) * spd,
      vy: 2.5 + Math.random() * 5.0,
      vz: Math.sin(ang) * spd,
      life: 0.45 + Math.random() * 0.4,
    });
  }
}

function collectItemTile(tile) {
  const sh = tile.shape;
  shapeCollected[sh] = (shapeCollected[sh] || 0) + 1;
  tile.type = "collected";
  tile.revealed = true;
  tile.visible = true;
  if (pvp.active) pvp.pendingTiles.push(tile.key);
  if (tile.floatObj) {
    tile.group.remove(tile.floatObj);
    tile.floatObj = null;
  }
  updateTileVisual(tile);
  spawnParticles(tile.col * TILE_SIZE, tile.height + 1.0, tile.row * TILE_SIZE, SHAPE_COLOR[sh], 16);

  const now = performance.now() / 1000;
  comboCount = now <= comboUntil ? comboCount + 1 : 1;
  comboUntil = now + COMBO_WINDOW;

  if (comboCount >= 2) {
    const addT = Math.min(2.0, Math.max(0, MAX_BONUS_TIME - bonusTime));
    bonusTime += addT;
    showEvent(addT > 0 ? `COMBO x${comboCount}! +${Math.round(addT)}s BONUS TIME` : `COMBO x${comboCount}!`, 1.8);
  } else {
    showEvent(`Collected ${sh.toUpperCase()}! (${Math.min(shapeCollected[sh], SHAPE_QUOTA[sh])}/${SHAPE_QUOTA[sh]})`, 1.4);
  }

  if (SHAPES.every((s) => (shapeCollected[s] || 0) >= SHAPE_QUOTA[s])) {
    endGame("win");
  } else {
    sound.play("collect");
  }
}

function applyPowerup(tile) {
  const pt = tile.powerup;
  if (pvp.active) pvp.pendingTiles.push(tile.key);
  sound.play("powerup");
  spawnParticles(tile.col * TILE_SIZE, tile.height + 1.0, tile.row * TILE_SIZE, POWERUP_COLOR[pt], 16);

  if (pt === "shield") {
    addEffect("shield", 3.5);
    flashScreen("#0088ff", 0.30);
    showEvent("SHIELD! Absorbs 1 hit or trap (3.5s)", 1.6);
  } else if (pt === "reveal") {
    for (let dc = -3; dc <= 3; dc++) {
      for (let dr = -3; dr <= 3; dr++) {
        if (Math.hypot(dc, dr) <= 3.2) {
          const t = getTile(tile.col + dc, tile.row + dr);
          t.visible = true;
          updateTileVisual(t);
        }
      }
    }
    flashScreen("#ffe600", 0.25);
    showEvent("RADAR REVEAL! Nearby tiles uncovered!", 1.6);
  } else if (pt === "speed") {
    addEffect("speed", 4.0);
    flashScreen("#1affe0", 0.25);
    showEvent("SPEED BOOST! 75% faster (4s)!", 1.6);
  } else if (pt === "magnet") {
    addEffect("magnet", 4.0);
    flashScreen("#ff59d9", 0.25);
    showEvent("MAGNET ACTIVE! Pulling nearby shapes (4s)!", 1.6);
  }

  tile.type = "collected";
  if (tile.floatObj) {
    tile.group.remove(tile.floatObj);
    tile.floatObj = null;
  }
  updateTileVisual(tile);
}

function applyTrap(trapType) {
  if (consumeShield()) {
    showEvent("SHIELD SHATTERED! Blocked 1 trap!", 1.8);
    return;
  }
  if (trapType === "damage") {
    playerHealth -= 1;
    flashScreen("#cc0000", 0.45);
    showEvent("! SPIKE TRAP  -1 HEART", 1.8);
    if (playerHealth <= 0) {
      endGame("lose_hp");
    } else {
      sound.play("hurt");
    }
  } else if (trapType === "slow") {
    addEffect("slow", 5.0);
    flashScreen("#ccb800", 0.35);
    showEvent("~ TAR TRAP! Speed reduced for 5s", 1.8);
    sound.play("trap");
  } else if (trapType === "blind") {
    addEffect("blind", 4.0);
    flashScreen("#550099", 0.50);
    showEvent("* SMOKE MINE! Fog of war 4s", 1.8);
    sound.play("trap");
  } else if (trapType === "score") {
    let deducted = 0;
    const cands = SHAPES.filter((s) => (shapeCollected[s] || 0) > 0).sort(() => Math.random() - 0.5);
    for (const s of cands) {
      if (deducted >= 2) break;
      shapeCollected[s] = Math.max(0, shapeCollected[s] - 1);
      deducted++;
    }
    flashScreen("#0044cc", 0.38);
    showEvent(`$ DRAIN TRAP! -${deducted} item(s) lost`, 1.8);
    sound.play("trap");
  }
}

function revealTile(col, row) {
  const tile = getTile(col, row);
  if (tile.revealed) return;
  tile.revealed = true;
  tile.visible = true;
  updateTileVisual(tile);
  if (gameState !== "playing") return;

  if (tile.type === "trap") {
    if (consumeShield()) {
      showEvent("SHIELD SHATTERED! Blocked 1 trap!", 1.8);
      return;
    }
    const now = performance.now() / 1000;
    const fuse = TRAP_FUSE_TIME * (currentLevel >= 3 ? 0.75 : 1.0);
    tile.armed = true;
    if (!tile.trapMarker) {
      tile.trapMarker = buildTrapMarker(tile.trapType);
      tile.trapMarker.position.y = tile.height;
      tile.group.add(tile.trapMarker);
    }
    updateTileVisual(tile);
    armedTraps.push({ tile, triggerTime: now + fuse });
    sound.play("trap_arm");
    const warns = {
      damage: "! SPIKE TRAP — JUMP (SPACE) OR DASH !",
      slow:   "! TAR TRAP — JUMP OR DASH OFF !",
      blind:  "! SMOKE MINE — JUMP OR DASH OFF !",
      score:  "! DRAIN TRAP — JUMP OR DASH OFF !",
    };
    showEvent(warns[tile.trapType] || "! TRAP ARMED — JUMP OR DASH !", fuse);
  } else if (tile.type === "item") {
    collectItemTile(tile);
  } else if (tile.type === "powerup") {
    applyPowerup(tile);
  } else {
    sound.play("reveal");
  }
}

// ─────────────────────────────────────────────────────────────
//  ENEMIES, BULLETS, DROPS
// ─────────────────────────────────────────────────────────────
function buildEnemyMesh(kind) {
  const g = new THREE.Group();
  const color = kind === "sniper" ? 0xbf26d9 : (kind === "rusher" ? 0xff590d : 0xd91a1a);
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.42, 1.0, 10), new THREE.MeshLambertMaterial({ color }));
  body.position.y = 0.6;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.38, 12, 12), new THREE.MeshLambertMaterial({ color }));
  head.position.y = 1.25;
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.08, 8, 16), new THREE.MeshLambertMaterial({ color: kind === "rusher" ? 0x33e6ff : 0x4d1a1a }));
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 1.25;
  g.add(body, head, ring);
  return { g, ring };
}

function maybeSpawnEnemies() {
  if (pvp.active) return; // No AI enemies in 1v1 Private Room mode
  if (progressFraction() < ENEMY_SPAWN_PROGRESS) return;
  const maxE = currentLevel + 1;
  if (enemies.length >= maxE) return;

  for (let i = 0; i < 40; i++) {
    const ang = Math.random() * Math.PI * 2;
    const d = 4 + Math.random() * 9;
    const col = Math.round(playerGrid[0] + Math.cos(ang) * d);
    const row = Math.round(playerGrid[1] + Math.sin(ang) * d);
    const t = getTile(col, row);
    if (!t.pillar) {
      const kind = currentLevel >= 3 ? (Math.random() < 0.5 ? "rusher" : "sniper")
                 : currentLevel === 2 ? (Math.random() < 0.5 ? "drone" : "sniper") : "drone";
      const { g, ring } = buildEnemyMesh(kind);
      g.position.set(col * TILE_SIZE, t.height, row * TILE_SIZE);
      entityGroup.add(g);
      enemies.push({
        x: col * TILE_SIZE,
        z: row * TILE_SIZE,
        kind,
        health: kind === "rusher" ? 3 : 2,
        lastShot: performance.now() / 1000 - Math.random() * 1.2,
        lastRoar: 0,
        patrol: Math.random() * Math.PI * 2,
        mesh: g,
        ring,
      });
      if (!gunAcquired) {
        gunAcquired = true;
        playerModel.rifle.visible = true;
        showEvent("!! HUNTERS INCOMING — HOLD CLICK OR F TO SHOOT !!", 3.2);
      }
      sound.play("enemy_spawn");
      break;
    }
  }
}

function spawnDrop(e) {
  const ec = Math.round(e.x / TILE_SIZE);
  const er = Math.round(e.z / TILE_SIZE);
  const gz = getTile(ec, er).height;
  const needed = SHAPES.filter((s) => (shapeCollected[s] || 0) < SHAPE_QUOTA[s]);
  const r = Math.random();
  let kind = "time", shape = null, mesh;
  if (playerHealth < MAX_HEALTH && r < 0.45) {
    kind = "heal";
    mesh = new THREE.Mesh(unitBoxGeo, new THREE.MeshLambertMaterial({ color: 0xff334d }));
    mesh.scale.set(0.45, 0.45, 0.45);
  } else if (needed.length && r < 0.78) {
    kind = "shape";
    shape = needed[Math.floor(Math.random() * needed.length)];
    mesh = new THREE.Mesh(SHAPE_GEOS[shape], new THREE.MeshLambertMaterial({ color: SHAPE_COLOR[shape] }));
    mesh.scale.set(0.7, 0.7, 0.7);
  } else {
    mesh = new THREE.Mesh(SHAPE_GEOS.diamond, new THREE.MeshLambertMaterial({ color: 0x33ff8c }));
    mesh.scale.set(0.65, 0.65, 0.65);
  }
  mesh.position.set(e.x, gz + 0.85, e.z);
  fxGroup.add(mesh);
  drops.push({ x: e.x, y: gz, z: e.z, kind, shape, mesh });
}

function updateEnemies(dt) {
  const now = performance.now() / 1000;
  const spd = currentLevel >= 3 ? ENEMY_FAST_SPEED : ENEMY_BASE_SPEED;

  for (const e of enemies) {
    const dx = playerPos.x - e.x;
    const dz = playerPos.z - e.z;
    const dist = Math.hypot(dx, dz);

    if (dist > 0.2) {
      const chase = e.kind === "sniper" ? (dist > 8.5 ? 0.25 : -0.15) : (e.kind === "rusher" ? 0.95 : 0.50);
      e.patrol += 1.2 * dt;
      const nx = e.x + (dx / dist) * spd * chase * dt + Math.cos(e.patrol) * spd * 0.35 * dt;
      const nz = e.z + (dz / dist) * spd * chase * dt + Math.sin(e.patrol) * spd * 0.35 * dt;
      const ec = Math.round(nx / TILE_SIZE);
      const er = Math.round(nz / TILE_SIZE);
      if (!getTile(ec, er).pillar) {
        e.x = nx;
        e.z = nz;
      }
    }

    const ec = Math.round(e.x / TILE_SIZE);
    const er = Math.round(e.z / TILE_SIZE);
    const ey = getTile(ec, er).height;
    e.mesh.position.set(e.x, ey, e.z);

    if (dist < 11.0 && now - e.lastRoar > 4.5) {
      e.lastRoar = now;
      sound.play("enemy_roar");
      if (now >= eventMsgUntil) showEvent("! HUNTER APPROACHING !", 1.2);
    }

    const cd = ENEMY_SHOOT_CD * (e.kind === "sniper" ? 0.85 : 1.0);
    const rng = ENEMY_SHOOT_RANGE * (e.kind === "sniper" ? 1.3 : 1.0);
    const since = now - e.lastShot;
    e.ring.material.color.setHex(since > cd * 0.72 ? 0xff4000 : (e.kind === "rusher" && e.health >= 3 ? 0x33e6ff : 0x4d1a1a));

    if (dist < rng && since > cd && dist > 0.2) {
      e.lastShot = now;
      const by = ey + 1.1;
      const ty = playerPos.y + 1.2;
      const dy = ty - by;
      const d3 = Math.hypot(dx, dy, dz);
      const bSpd = e.kind === "sniper" ? 12.5 : (currentLevel >= 3 ? 11.0 : 8.5);
      const bm = new THREE.Mesh(new THREE.SphereGeometry(0.16, 8, 8), new THREE.MeshBasicMaterial({ color: 0xff3322 }));
      bm.position.set(e.x, by, e.z);
      fxGroup.add(bm);
      bullets.push({ x: e.x, y: by, z: e.z, vx: (dx / d3) * bSpd, vy: (dy / d3) * bSpd, vz: (dz / d3) * bSpd, mesh: bm });
    }
  }
}

function getCameraAimTarget() {
  const ex = lastCamEye.x, ey = lastCamEye.y, ez = lastCamEye.z;
  const dx = lastCamDir.x, dy = lastCamDir.y, dz = lastCamDir.z;
  let bestT = 30.0;
  for (const e of enemies) {
    const ec = Math.round(e.x / TILE_SIZE);
    const er = Math.round(e.z / TILE_SIZE);
    const ey_e = getTile(ec, er).height + 1.0;
    const vx = e.x - ex, vy = ey_e - ey, vz = e.z - ez;
    const proj = vx * dx + vy * dy + vz * dz;
    if (proj > 1.5) {
      const perp = Math.hypot(ex + dx * proj - e.x, ey + dy * proj - ey_e, ez + dz * proj - e.z);
      if (perp < 1.65 && proj < bestT) bestT = proj;
    }
  }
  if (pvp.active && pvp.opp && pvp.opp.alive !== false) {
    const ox = pvp.oppTargetPos.x, oy = pvp.oppTargetPos.y + 1.1, oz = pvp.oppTargetPos.z;
    const vx = ox - ex, vy = oy - ey, vz = oz - ez;
    const proj = vx * dx + vy * dy + vz * dz;
    if (proj > 1.5) {
      const perp = Math.hypot(ex + dx * proj - ox, ey + dy * proj - oy, ez + dz * proj - oz);
      if (perp < 1.65 && proj < bestT) bestT = proj;
    }
  }
  return new THREE.Vector3(ex + dx * bestT, ey + dy * bestT, ez + dz * bestT);
}

function playerShoot() {
  const now = performance.now() / 1000;
  if (!gunAcquired || gameState !== "playing") return;
  if (now - lastPlayerShot < PLAYER_SHOOT_CD) return;
  lastPlayerShot = now;
  sound.play("shoot");

  const mode = CAMERA_MODES[cameraModeIdx];
  const speed = 58.0;
  let sx, sy, sz, vx, vy, vz;

  if (mode === "top_down") {
    sx = playerPos.x - Math.sin(playerFacing) * 0.9;
    sy = playerPos.y + 1.45;
    sz = playerPos.z - Math.cos(playerFacing) * 0.9;
    vx = -Math.sin(playerFacing);
    vy = 0;
    vz = -Math.cos(playerFacing);
  } else {
    const tgt = getCameraAimTarget();
    if (mode === "angled") {
      playerFacing = playerYaw;
      sx = playerPos.x - Math.sin(playerYaw) * 1.05 + Math.cos(playerYaw) * 0.34;
      sy = playerPos.y + 1.45;
      sz = playerPos.z - Math.cos(playerYaw) * 1.05 - Math.sin(playerYaw) * 0.34;
    } else {
      sx = playerPos.x + lastCamDir.x * 0.8;
      sy = playerPos.y + EYE_HEIGHT - 0.18 + lastCamDir.y * 0.8;
      sz = playerPos.z + lastCamDir.z * 0.8;
    }
    const dir = new THREE.Vector3(tgt.x - sx, tgt.y - sy, tgt.z - sz).normalize();
    const spread = playerMoving ? 0.022 : 0.005;
    vx = dir.x + (Math.random() * 2 - 1) * spread;
    vy = dir.y + (Math.random() * 2 - 1) * spread * 0.5;
    vz = dir.z + (Math.random() * 2 - 1) * spread;
  }

  spawnParticles(sx, sy, sz, 0xffc833, 3);
  const bm = new THREE.Mesh(
    new THREE.BoxGeometry(0.06, 0.06, 0.52),
    new THREE.MeshBasicMaterial({ color: 0xffd648 })
  );
  bm.position.set(sx, sy, sz);
  bm.lookAt(sx + vx, sy + vy, sz + vz);
  fxGroup.add(bm);
  pBullets.push({ x: sx, y: sy, z: sz, vx: vx * speed, vy: vy * speed, vz: vz * speed, mesh: bm });
  if (pvp.active) {
    pvp.pendingShots.push({ x: sx, y: sy, z: sz, vx: vx * speed, vy: vy * speed, vz: vz * speed });
  }
}

function updateBullets(dt) {
  const now = performance.now() / 1000;
  for (let i = bullets.length - 1; i >= 0; i--) {
    const b = bullets[i];
    b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt;
    b.mesh.position.set(b.x, b.y, b.z);
    const d = Math.hypot(b.x - playerPos.x, b.y - (playerPos.y + 1.2), b.z - playerPos.z);
    if (!b.visualOnly && d < 1.2) {
      if (consumeShield()) {
        showEvent("SHIELD SHATTERED! Blocked 1 shot!", 1.5);
      } else {
        playerHealth -= 1;
        flashScreen("#cc0000", 0.5);
        showEvent("! Enemy hit  -1 heart", 1.8);
        spawnParticles(playerPos.x, playerPos.y + 1.2, playerPos.z, 0xff2626, 12);
        if (playerHealth <= 0) endGame("lose_hp");
        else sound.play("hurt");
      }
      fxGroup.remove(b.mesh);
      bullets.splice(i, 1);
      continue;
    }
    const bc = Math.round(b.x / TILE_SIZE), br = Math.round(b.z / TILE_SIZE);
    if ((getTile(bc, br).pillar && b.y < PILLAR_HEIGHT) || Math.hypot(b.x - playerPos.x, b.z - playerPos.z) > 45 || b.y < -0.5) {
      fxGroup.remove(b.mesh);
      bullets.splice(i, 1);
    }
  }

  for (let i = pBullets.length - 1; i >= 0; i--) {
    const b = pBullets[i];
    b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt;
    b.mesh.position.set(b.x, b.y, b.z);
    let hit = false;
    for (let j = enemies.length - 1; j >= 0; j--) {
      const e = enemies[j];
      const ey = getTile(Math.round(e.x / TILE_SIZE), Math.round(e.z / TILE_SIZE)).height + 1.0;
      if (Math.hypot(b.x - e.x, b.y - ey, b.z - e.z) < 1.35) {
        e.health -= 1;
        hitmarkerUntil = now + 0.16;
        spawnParticles(b.x, b.y, b.z, 0xffc840, 8);
        if (e.health <= 0) {
          entityGroup.remove(e.mesh);
          enemies.splice(j, 1);
          spawnParticles(e.x, ey, e.z, 0xff401a, 20);
          spawnDrop(e);
          sound.play("enemy_kill");
        } else {
          sound.play("enemy_hit");
        }
        hit = true;
        break;
      }
    }
    if (!hit && pvp.active && pvp.opp && pvp.opp.alive) {
      const ox = pvp.oppTargetPos.x, oy = pvp.oppTargetPos.y + 1.1, oz = pvp.oppTargetPos.z;
      if (Math.hypot(b.x - ox, b.y - oy, b.z - oz) < 1.25) {
        pvp.pendingHits += 1;
        hitmarkerUntil = now + 0.16;
        spawnParticles(b.x, b.y, b.z, 0xff4040, 10);
        sound.play("enemy_hit");
        hit = true;
      }
    }
    const bc = Math.round(b.x / TILE_SIZE), br = Math.round(b.z / TILE_SIZE);
    if (!hit && getTile(bc, br).pillar && b.y < PILLAR_HEIGHT) hit = true;
    if (hit || Math.hypot(b.x - playerPos.x, b.z - playerPos.z) > 45 || b.y < -0.5) {
      fxGroup.remove(b.mesh);
      pBullets.splice(i, 1);
    }
  }
}

// ─────────────────────────────────────────────────────────────
//  MOVEMENT & CAMERA
// ─────────────────────────────────────────────────────────────
function canOccupy(wx, wz, yFoot) {
  for (const ox of [-PLAYER_RADIUS, PLAYER_RADIUS]) {
    for (const oz of [-PLAYER_RADIUS, PLAYER_RADIUS]) {
      const t = getTile(Math.round((wx + ox) / TILE_SIZE), Math.round((wz + oz) / TILE_SIZE));
      if (t.pillar || t.height - yFoot > 0.35) return false;
    }
  }
  return true;
}

function updateMovement(dt) {
  if (gameState !== "playing") {
    playerMoving = false;
    return;
  }
  const turnSpd = 2.4 * dt;
  if (keysDown.has("ArrowLeft")) playerYaw += turnSpd;
  if (keysDown.has("ArrowRight")) playerYaw -= turnSpd;

  const yaw = CAMERA_MODES[cameraModeIdx] === "top_down" ? 0 : playerYaw;
  const fwdX = -Math.sin(yaw), fwdZ = -Math.cos(yaw);
  const rightX = Math.cos(yaw), rightZ = -Math.sin(yaw);

  let mf = -joyInput.y, mr = joyInput.x;
  if (keysDown.has("KeyW") || keysDown.has("ArrowUp")) mf += 1;
  if (keysDown.has("KeyS") || keysDown.has("ArrowDown")) mf -= 1;
  if (keysDown.has("KeyD")) mr += 1;
  if (keysDown.has("KeyA")) mr -= 1;

  let vx = fwdX * mf + rightX * mr;
  let vz = fwdZ * mf + rightZ * mr;
  const mag = Math.hypot(vx, vz);

  if (mag > 0.001) {
    vx /= mag; vz /= mag;
    const now = performance.now() / 1000;
    let spd = PLAYER_WALK_SPEED * (hasEffect("slow") ? 0.35 : (hasEffect("speed") ? 1.75 : 1.0));
    const onArmed = armedTraps.some((at) => at.tile.col === playerGrid[0] && at.tile.row === playerGrid[1]);
    if (onArmed && now >= dashUntil) spd *= 0.45;
    if (now < dashUntil) spd *= DASH_SPEED_MULT;

    const nx = playerPos.x + vx * spd * dt;
    const nz = playerPos.z + vz * spd * dt;
    if (canOccupy(nx, playerPos.z, playerPos.y)) playerPos.x = nx;
    if (canOccupy(playerPos.x, nz, playerPos.y)) playerPos.z = nz;

    playerMoving = true;
    bobPhase += dt * 11;
    if (!(mouseDown || keysDown.has("KeyF"))) {
      playerFacing = Math.atan2(-vx, -vz);
    }
  } else {
    playerMoving = false;
  }

  const curC = Math.round(playerPos.x / TILE_SIZE);
  const curR = Math.round(playerPos.z / TILE_SIZE);
  const groundY = getTile(curC, curR).height;
  playerVy -= GRAVITY * dt;
  playerPos.y += playerVy * dt;
  if (playerPos.y <= groundY) {
    playerPos.y = groundY;
    playerVy = 0;
    playerGrounded = true;
  } else {
    playerGrounded = false;
  }

  if (curC !== playerGrid[0] || curR !== playerGrid[1]) {
    playerGrid = [curC, curR];
    revealTile(curC, curR);
  }
}

function updateCamera() {
  if (gameState === "menu") {
    const a = animTime * 0.25;
    camera.position.set(Math.cos(a) * 14, 9, Math.sin(a) * 14);
    camera.lookAt(0, 0.8, 0);
    return;
  }

  const mode = CAMERA_MODES[cameraModeIdx];
  if (mode === "top_down") {
    camera.position.set(playerPos.x, playerPos.y + 24, playerPos.z + 0.01);
    camera.lookAt(playerPos.x, playerPos.y, playerPos.z);
    playerModel.root.visible = true;
    fpGun.visible = false;
  } else if (mode === "angled") {
    const fwdX = -Math.sin(playerYaw), fwdZ = -Math.cos(playerYaw);
    const rightX = Math.cos(playerYaw), rightZ = -Math.sin(playerYaw);
    const p = Math.max(-0.7, Math.min(0.7, playerPitch));
    const cx = playerPos.x + rightX * 0.95 - fwdX * 5.0 * Math.cos(p * 0.4);
    const cz = playerPos.z + rightZ * 0.95 - fwdZ * 5.0 * Math.cos(p * 0.4);
    const cy = Math.max(playerPos.y + 1.0, playerPos.y + 2.75 - 5.0 * Math.sin(p) * 0.45);
    const lx = playerPos.x + rightX * 0.95 + fwdX * 7.5 * Math.cos(p);
    const lz = playerPos.z + rightZ * 0.95 + fwdZ * 7.5 * Math.cos(p);
    const ly = playerPos.y + 2.3 + 7.5 * Math.sin(p);
    camera.position.set(cx, cy, cz);
    camera.lookAt(lx, ly, lz);
    lastCamEye.set(cx, cy, cz);
    lastCamDir.set(lx - cx, ly - cy, lz - cz).normalize();
    playerModel.root.visible = true;
    fpGun.visible = false;
  } else {
    const bob = playerMoving && playerGrounded ? Math.sin(bobPhase) * 0.08 : 0;
    const eyeY = playerPos.y + EYE_HEIGHT + bob;
    const cp = Math.cos(playerPitch);
    const dx = -Math.sin(playerYaw) * cp;
    const dy = Math.sin(playerPitch);
    const dz = -Math.cos(playerYaw) * cp;
    camera.position.set(playerPos.x, eyeY, playerPos.z);
    camera.lookAt(playerPos.x + dx * 5, eyeY + dy * 5, playerPos.z + dz * 5);
    lastCamEye.set(playerPos.x, eyeY, playerPos.z);
    lastCamDir.set(dx, dy, dz).normalize();
    playerModel.root.visible = false;
    fpGun.visible = gunAcquired;
  }
}

// ─────────────────────────────────────────────────────────────
//  LEADERBOARD API (MongoDB Atlas via /api/leaderboard)
// ─────────────────────────────────────────────────────────────
// Persistent Player Name / Guest_ID
function getPlayerName() {
  const fromMenu = ui.menuNameInput?.value.trim();
  if (fromMenu) {
    localStorage.setItem("cq_player_name", fromMenu);
    return fromMenu;
  }
  let saved = localStorage.getItem("cq_player_name");
  if (!saved) {
    saved = "Guest_" + Math.floor(1000 + Math.random() * 9000);
    localStorage.setItem("cq_player_name", saved);
  }
  return saved;
}
if (ui.menuNameInput) {
  ui.menuNameInput.value = getPlayerName();
}

async function fetchLeaderboard() {
  try {
    const res = await fetch("/api/leaderboard", { cache: "no-store" });
    const data = await res.json();
    renderLeaderboard(data.scores || [], data.storage);
  } catch {
    ui.lbList.textContent = "Leaderboard available when deployed on Vercel or running API.";
  }
}

function renderLeaderboard(scores, storage) {
  if (!scores.length) {
    ui.lbList.innerHTML = `<div style="color:#8da0c4">No scores yet — play a round!</div>`;
    return;
  }
  ui.lbList.innerHTML = scores.map((s, i) => {
    const cls = i === 0 ? "top1" : i === 1 ? "top2" : i === 2 ? "top3" : "";
    const won = s.won !== false;
    const scoreText = won
      ? `WIN &bull; ${Number(s.timeSeconds).toFixed(2)}s`
      : `${s.collected ?? 0}/${s.total ?? totalTarget()} objects`;
    return `<div class="lb-row ${cls}"><span>#${i + 1} ${s.name}</span><span>${scoreText}</span></div>`;
  }).join("");
  if (storage === "local") {
    ui.lbList.innerHTML += `<div style="font-size:11px;color:#8da0c4;margin-top:6px">Local preview mode (set MONGODB_URI in Vercel for Atlas)</div>`;
  }
}

// ─────────────────────────────────────────────────────────────
//  RESET / END GAME / HUD
// ─────────────────────────────────────────────────────────────
function stopPvpTimers() {
  if (pvp.syncTimer) { clearInterval(pvp.syncTimer); pvp.syncTimer = null; }
  if (pvp.lobbyTimer) { clearInterval(pvp.lobbyTimer); pvp.lobbyTimer = null; }
}

function startPvpSync() {
  stopPvpTimers();
  pvp.syncTimer = setInterval(async () => {
    if (!pvp.active || gameState !== "playing" || pvp.syncInFlight) return;
    pvp.syncInFlight = true;
    const sendTiles = pvp.pendingTiles.splice(0, pvp.pendingTiles.length);
    const sendHits = pvp.pendingHits;
    pvp.pendingHits = 0;
    const sendShots = pvp.pendingShots.splice(0, pvp.pendingShots.length);
    try {
      const res = await fetch("/api/room", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "sync",
          code: pvp.code,
          slot: pvp.slot,
          state: {
            name: getPlayerName(),
            x: playerPos.x,
            y: playerPos.y,
            z: playerPos.z,
            yaw: playerYaw,
            facing: playerFacing,
            hp: playerHealth,
            collected: totalCollected(),
            alive: playerHealth > 0,
            won: false,
            shield: hasEffect("shield"),
            moving: playerMoving,
          },
          newTiles: sendTiles,
          hitsOnOpp: sendHits,
          newShots: sendShots,
        }),
      });
      const data = await res.json();
      if (!data.ok || gameState !== "playing") return;

      if (data.opponent) {
        pvp.opp = data.opponent;
        pvp.oppTargetPos.set(data.opponent.x, data.opponent.y, data.opponent.z);
        oppModel.root.visible = data.opponent.alive !== false;
        ui.pvpOppName.textContent = `VS: ${data.opponent.name || "Opponent"}`;
        ui.pvpOppHp.textContent = `OPP HP: ${Math.max(0, data.opponent.hp)}/${MAX_HEALTH}`;
        ui.pvpOppProg.textContent = `OPP SHAPES: ${data.opponent.collected || 0}/${totalTarget()}`;
      }

      // Sync tiles collected by opponent
      for (const key of (data.collectedTiles || [])) {
        const t = tileMap.get(key);
        if (t && (t.type === "item" || t.type === "powerup")) {
          t.type = "collected";
          t.revealed = true;
          t.visible = true;
          if (t.floatObj) { t.group.remove(t.floatObj); t.floatObj = null; }
          updateTileVisual(t);
        }
      }

      // Spawn opponent bullet tracers
      for (const s of (data.oppShots || [])) {
        const bm = new THREE.Mesh(
          new THREE.BoxGeometry(0.06, 0.06, 0.52),
          new THREE.MeshBasicMaterial({ color: 0xff4433 })
        );
        bm.position.set(s.x, s.y, s.z);
        bm.lookAt(s.x + s.vx, s.y + s.vy, s.z + s.vz);
        fxGroup.add(bm);
        // Visual bullet (damage is authoritative via hitsOnMe)
        bullets.push({ x: s.x, y: s.y, z: s.z, vx: s.vx, vy: s.vy, vz: s.vz, mesh: bm, visualOnly: true });
      }

      // Apply hits dealt by opponent
      for (let h = 0; h < (data.hitsOnMe || 0); h++) {
        if (consumeShield()) {
          showEvent("SHIELD SHATTERED! Blocked opponent shot!", 1.5);
        } else {
          playerHealth -= 1;
          flashScreen("#cc0000", 0.5);
          showEvent("! HIT BY OPPONENT  -1 HEART !", 1.5);
          spawnParticles(playerPos.x, playerPos.y + 1.2, playerPos.z, 0xff2626, 12);
          if (playerHealth <= 0) {
            endGame("lose_hp", "Eliminated by opponent!");
            return;
          }
          sound.play("hurt");
        }
      }

      // Check authoritative room winner
      if (data.winnerSlot && gameState === "playing") {
        if (data.winnerSlot === pvp.slot) {
          const msg = data.winReason === "eliminated" ? "Opponent eliminated!" : "Collected all shapes first!";
          endGame("win", msg);
        } else {
          const msg = data.winReason === "collected" ? "Opponent collected all shapes first!" : "You were eliminated!";
          endGame("lose_hp", msg);
        }
      }
    } catch {
      // Ignore transient network hiccups
    } finally {
      pvp.syncInFlight = false;
    }
  }, 140);
}

function resetGame(pvpConfig = null) {
  stopPvpTimers();
  for (const t of tileMap.values()) worldGroup.remove(t.group);
  tileMap.clear();
  for (const e of enemies) entityGroup.remove(e.mesh);
  enemies = [];
  for (const b of bullets) fxGroup.remove(b.mesh);
  bullets = [];
  for (const b of pBullets) fxGroup.remove(b.mesh);
  pBullets = [];
  for (const p of particles) fxGroup.remove(p.mesh);
  particles = [];
  for (const d of drops) fxGroup.remove(d.mesh);
  drops = [];
  armedTraps = [];
  statusEffects = [];

  if (pvpConfig) {
    pvp.active = true;
    pvp.code = pvpConfig.code;
    pvp.slot = pvpConfig.slot;
    pvp.seed = pvpConfig.seed;
    pvp.pendingTiles = [];
    pvp.pendingHits = 0;
    pvp.pendingShots = [];
    pvp.opp = null;
    const spawnCol = pvp.slot === "p1" ? -3 : 3;
    playerGrid = [spawnCol, 0];
    playerPos.set(spawnCol * TILE_SIZE, 0, 0);
    playerYaw = pvp.slot === "p1" ? -Math.PI / 2 : Math.PI / 2;
    playerFacing = playerYaw;
    pvp.oppTargetPos.set(-spawnCol * TILE_SIZE, 0, 0);
    oppModel.root.position.copy(pvp.oppTargetPos);
    oppModel.root.visible = true;
    gunAcquired = true;
    playerModel.rifle.visible = true;
    ui.pvpCard.classList.remove("hidden");
  } else {
    pvp.active = false;
    pvp.code = null;
    oppModel.root.visible = false;
    ui.pvpCard.classList.add("hidden");
    playerGrid = [0, 0];
    playerPos.set(0, 0, 0);
    playerYaw = 0;
    playerFacing = 0;
    gunAcquired = false;
    playerModel.rifle.visible = false;
  }

  playerVy = 0;
  playerGrounded = true;
  playerPitch = -0.10;
  playerHealth = MAX_HEALTH;
  shapeCollected = Object.fromEntries(SHAPES.map((s) => [s, 0]));
  currentLevel = 1;
  fpGun.visible = false;
  comboCount = 0;
  comboUntil = 0;
  bonusTime = 0;
  dashUntil = 0;
  lastDash = -10;
  lastTickSecond = -1;
  startTime = performance.now() / 1000;
  timeLeft = GAME_DURATION;
  gameState = "playing";

  scene.background.setHex(LEVEL_THEMES[1].sky);
  scene.fog.color.setHex(LEVEL_THEMES[1].sky);
  getTile(playerGrid[0], playerGrid[1]);

  ui.modalOverlay.classList.add("hidden");
  ui.menuBox.classList.add("hidden");
  ui.lobbyBox.classList.add("hidden");
  ui.endBox.classList.add("hidden");
  sound.startDuff();
  if (isTouchDevice) {
    document.documentElement.requestFullscreen?.().catch(() => {});
    screen.orientation?.lock?.("landscape").catch(() => {});
  }
  if (pvp.active) {
    showEvent("1v1 MATCH STARTED! AK-47 ACTIVE — RACE OR ELIMINATE!", 2.8);
    startPvpSync();
  }
  canvas.requestPointerLock?.();
}

function endGame(state, customMsg = null) {
  const wasPvp = pvp.active;
  const elapsed = Math.max(0.1, performance.now() / 1000 - startTime);
  const won = state === "win";

  if (wasPvp && pvp.code) {
    // Send final state to room so opponent immediately sees the result
    fetch("/api/room", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "sync",
        code: pvp.code,
        slot: pvp.slot,
        state: {
          name: getPlayerName(),
          x: playerPos.x, y: playerPos.y, z: playerPos.z,
          yaw: playerYaw, facing: playerFacing,
          hp: playerHealth,
          collected: totalCollected(),
          alive: state !== "lose_hp",
          won,
          shield: false,
          moving: false,
        },
        newTiles: pvp.pendingTiles.splice(0, pvp.pendingTiles.length),
        hitsOnOpp: pvp.pendingHits,
      }),
    }).catch(() => {});
  }

  stopPvpTimers();
  gameState = state;
  document.exitPointerLock?.();
  sound.stopDuff();
  sound.play(won ? "win" : "lose");

  ui.modalOverlay.classList.remove("hidden");
  ui.menuBox.classList.add("hidden");
  ui.lobbyBox.classList.add("hidden");
  ui.endBox.classList.remove("hidden");
  ui.submitStatus.textContent = "";

  const collected = totalCollected();
  const total = totalTarget();
  const activeName = getPlayerName();

  if (won) {
    ui.endTitle.textContent = "YOU WIN!";
    ui.endTitle.style.color = "#45ff66";
    ui.endStats.textContent = customMsg || `Collected all ${total} shapes in ${elapsed.toFixed(2)}s!`;
  } else {
    ui.endTitle.textContent = state === "lose_hp" ? "YOU DIED!" : "TIME'S UP!";
    ui.endTitle.style.color = "#ff4040";
    ui.endStats.textContent = customMsg || `Collected ${collected} / ${total} required shapes.`;
  }

  ui.submitRow.classList.remove("hidden");
  ui.nameInput.value = activeName;
  ui.submitBtn.disabled = false;

  const submitScore = async (nameToSave) => {
    ui.submitStatus.textContent = "Saving score...";
    try {
      const res = await fetch("/api/leaderboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: nameToSave || activeName,
          won,
          timeSeconds: elapsed,
          collected,
          total,
        }),
      });
      const data = await res.json();
      if (data.ok) {
        ui.submitStatus.textContent = `Saved as "${nameToSave || activeName}"!`;
        if (data.scores) renderLeaderboard(data.scores, data.storage);
      } else {
        ui.submitStatus.textContent = data.error || "Could not save score.";
        fetchLeaderboard();
      }
    } catch {
      ui.submitStatus.textContent = "API unavailable in offline preview.";
      fetchLeaderboard();
    }
  };

  // Auto-save score on both win (fastest time) and loss (objects collected)
  submitScore(activeName);

  ui.submitBtn.onclick = () => {
    const customName = ui.nameInput.value.trim() || activeName;
    localStorage.setItem("cq_player_name", customName);
    if (ui.menuNameInput) ui.menuNameInput.value = customName;
    submitScore(customName);
  };
  ui.nameInput.onkeydown = (ev) => {
    if (ev.key === "Enter") {
      ev.preventDefault();
      ui.submitBtn.onclick();
    }
  };
}

function updateHUD() {
  const now = performance.now() / 1000;
  const theme = LEVEL_THEMES[currentLevel];
  ui.levelAccent.style.background = theme.accent;
  ui.lvlBadge.textContent = `LVL ${currentLevel}`;
  ui.lvlBadge.style.color = theme.accent;
  ui.minimapTitle.textContent = `MINIMAP [${theme.name}]`;

  ui.hearts.innerHTML = Array.from({ length: MAX_HEALTH }, (_, i) =>
    `<div class="heart-box ${i < playerHealth ? "" : "lost"}"></div>`
  ).join("");
  ui.hpText.textContent = `HP ${playerHealth}/${MAX_HEALTH}`;

  const tPct = Math.max(0, Math.min(100, (timeLeft / GAME_DURATION) * 100));
  ui.timerFill.style.width = `${tPct}%`;
  const tColor = timeLeft <= 20 ? "#ff3838" : (timeLeft <= 45 ? "#ffb81c" : "#73ff8c");
  ui.timerFill.style.background = tColor;
  ui.timerText.style.color = tColor;
  ui.timerText.textContent = `TIME LEFT: ${String(Math.ceil(timeLeft)).padStart(3, "0")}s`;

  const prog = progressFraction();
  ui.progFill.style.width = `${prog * 100}%`;
  ui.progText.textContent = `PROGRESS: ${Math.round(prog * 100)}% (${totalCollected()}/${totalTarget()} required)`;

  ui.effects.innerHTML = statusEffects.map((e) => {
    const rem = Math.max(0, e.until - now);
    const pct = Math.min(100, (rem / e.duration) * 100);
    const col = TRAP_CSS[e.type] || POWERUP_CSS[e.type] || "#fff";
    return `<div class="effect-bar-wrap"><div class="effect-bar-fill" style="width:${pct}%;background:${col}"></div><div class="effect-bar-text">${e.type.toUpperCase()} ${rem.toFixed(1)}s</div></div>`;
  }).join("");

  let doneShapes = 0;
  ui.shapesList.innerHTML = SHAPES.map((s) => {
    const have = shapeCollected[s] || 0;
    const need = SHAPE_QUOTA[s];
    const done = have >= need;
    if (done) doneShapes++;
    const col = SHAPE_CSS[s];
    const pct = Math.min(100, (have / need) * 100);
    return `<div class="shape-row">
      <div class="shape-icon">${shapeSvgIcon(s, col)}</div>
      <div class="shape-name" style="color:${done ? "#59ff66" : col}">${s.toUpperCase()}</div>
      <div class="shape-bar-bg"><div class="shape-bar-fill" style="width:${pct}%;background:${done ? "#26e059" : col}"></div></div>
      <div class="shape-count" style="color:${done ? "#59ff66" : "#fff"}">${done ? "DONE" : `${have}/${need}`}</div>
    </div>`;
  }).join("");
  ui.shapesDone.textContent = `SHAPES COMPLETED: ${doneShapes}/${SHAPES.length}`;

  const dashFrac = Math.min(1, (now - lastDash) / DASH_COOLDOWN);
  ui.dashFill.style.width = `${dashFrac * 100}%`;
  ui.dashText.textContent = dashFrac >= 1 ? "DASH READY" : "DASH";

  if (comboCount >= 2 && now <= comboUntil) {
    ui.comboBadge.classList.remove("hidden");
    ui.comboBadge.textContent = `COMBO x${comboCount}! (${(comboUntil - now).toFixed(1)}s)`;
  } else {
    ui.comboBadge.classList.add("hidden");
  }

  ui.gunHint.classList.toggle("hidden", !gunAcquired);
  ui.camLabel.textContent = CAMERA_MODES[cameraModeIdx].replace("_", " ").toUpperCase();
  ui.sndLabel.textContent = sound.enabled ? "ON" : "OFF";

  if (now > eventMsgUntil) ui.eventBanner.classList.add("hidden");

  const still = SHAPES.filter((s) => (shapeCollected[s] || 0) < SHAPE_QUOTA[s])
    .map((s) => `${s.toUpperCase()}(${SHAPE_QUOTA[s] - (shapeCollected[s] || 0)})`);
  ui.nextTargets.textContent = still.length ? `NEXT TARGETS: ${still.slice(0, 3).join("  ")}` : "";

  ui.huntersLabel.classList.toggle("hidden", enemies.length === 0);
  ui.huntersLabel.textContent = `HUNTERS: ${enemies.length} (RED = APPROACHING)`;

  const showCross = gameState === "playing" && CAMERA_MODES[cameraModeIdx] !== "top_down";
  ui.crosshair.classList.toggle("hidden", !showCross);
  ui.hitmarker.classList.toggle("hidden", now > hitmarkerUntil);

  const mobCtrl = document.getElementById("mobile-controls");
  const mobShoot = document.getElementById("mob-shoot-btn");
  if (mobCtrl) mobCtrl.classList.toggle("hidden", !isTouchDevice || gameState !== "playing");
  if (mobShoot) mobShoot.classList.toggle("hidden", !gunAcquired);

  // GTA-style Minimap
  const ctx = ui.minimapCtx;
  const W = 166, H = 166, cx = W / 2, cy = H / 2, half = W / 2 - 6;
  ctx.clearRect(0, 0, W, H);
  const cosY = Math.cos(playerYaw), sinY = Math.sin(playerYaw);
  const pxPerUnit = 3.0; // 3.0m tile = 9px

  for (let dc = -9; dc <= 9; dc++) {
    for (let dr = -9; dr <= 9; dr++) {
      const t = getTile(playerGrid[0] + dc, playerGrid[1] + dr);
      const wx = t.col * TILE_SIZE - playerPos.x;
      const wz = t.row * TILE_SIZE - playerPos.z;
      const lx = (wx * cosY - wz * sinY) * pxPerUnit;
      const ly = (wx * sinY + wz * cosY) * pxPerUnit;
      if (Math.abs(lx) > half - 4 || Math.abs(ly) > half - 4) continue;
      const sx = cx + lx, sy = cy + ly;
      if (t.pillar) {
        ctx.fillStyle = "#7a8499";
        ctx.fillRect(sx - 3, sy - 3, 6, 6);
      } else if (t.type === "item" && t.shape) {
        ctx.fillStyle = SHAPE_CSS[t.shape];
        ctx.beginPath(); ctx.arc(sx, sy, 3.8, 0, Math.PI * 2); ctx.fill();
      } else if (t.revealed && t.type === "trap") {
        ctx.fillStyle = TRAP_CSS[t.trapType];
        ctx.fillRect(sx - 2, sy - 2, 5, 5);
      } else if (t.visible || t.revealed) {
        ctx.fillStyle = "rgba(46, 87, 56, 0.55)";
        ctx.fillRect(sx - 3, sy - 3, 6, 6);
      }
    }
  }

  const pulseR = 5.5 + 2.2 * Math.sin(animTime * 8);
  for (const e of enemies) {
    const dx = e.x - playerPos.x, dz = e.z - playerPos.z;
    let lx = (dx * cosY - dz * sinY) * pxPerUnit;
    let ly = (dx * sinY + dz * cosY) * pxPerUnit;
    let clamped = false;
    if (Math.abs(lx) > half - 4 || Math.abs(ly) > half - 4) {
      const sc = (half - 4) / Math.max(Math.abs(lx), Math.abs(ly));
      lx *= sc; ly *= sc; clamped = true;
    }
    const sx = cx + lx, sy = cy + ly;
    ctx.fillStyle = "#ff2626";
    ctx.beginPath(); ctx.arc(sx, sy, clamped ? 3.2 : 4.0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(255, 64, 64, 0.85)";
    ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.arc(sx, sy, pulseR + (clamped ? 2 : 0), 0, Math.PI * 2); ctx.stroke();
  }

  // Opponent blip on GTA Minimap in PvP mode
  if (pvp.active && pvp.opp && pvp.opp.alive !== false) {
    const dx = pvp.oppTargetPos.x - playerPos.x, dz = pvp.oppTargetPos.z - playerPos.z;
    let lx = (dx * cosY - dz * sinY) * pxPerUnit;
    let ly = (dx * sinY + dz * cosY) * pxPerUnit;
    let clamped = false;
    if (Math.abs(lx) > half - 4 || Math.abs(ly) > half - 4) {
      const sc = (half - 4) / Math.max(Math.abs(lx), Math.abs(ly));
      lx *= sc; ly *= sc; clamped = true;
    }
    const sx = cx + lx, sy = cy + ly;
    ctx.fillStyle = "#ff4757";
    ctx.beginPath(); ctx.arc(sx, sy, clamped ? 3.8 : 4.6, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(255, 107, 129, 0.9)";
    ctx.lineWidth = 1.8;
    ctx.beginPath(); ctx.arc(sx, sy, pulseR + (clamped ? 2 : 0), 0, Math.PI * 2); ctx.stroke();
  }

  ctx.fillStyle = "#ffffff";
  ctx.beginPath(); ctx.arc(cx, cy, 4.2, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#4dffe6";
  ctx.fillRect(cx - 1.5, cy - 8, 3, 5);
}

// ─────────────────────────────────────────────────────────────
//  INPUT & EVENTS
// ─────────────────────────────────────────────────────────────
const handleResize = () => {
  const w = window.innerWidth;
  const h = window.innerHeight;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
};
window.addEventListener("resize", handleResize);
window.addEventListener("orientationchange", () => setTimeout(handleResize, 120));

window.addEventListener("keydown", (e) => {
  if (e.target && e.target.tagName === "INPUT") return;
  keysDown.add(e.code);
  if (gameState === "menu" && (e.code === "Enter" || e.code === "Space")) {
    resetGame();
    return;
  }
  if (e.code === "KeyC") cameraModeIdx = (cameraModeIdx + 1) % CAMERA_MODES.length;
  if (e.code === "KeyR" && gameState !== "menu") resetGame();
  if (e.code === "KeyV") {
    const on = sound.toggle();
    showEvent(`Sound ${on ? "ON" : "MUTED"}`, 1.4);
    if (on && gameState === "playing") sound.startDuff();
  }
  if (e.code === "F11") {
    e.preventDefault();
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
    else document.exitFullscreen?.();
  }
  if (e.code === "Space" && gameState === "playing" && playerGrounded) {
    playerVy = JUMP_SPEED;
    playerGrounded = false;
    sound.play("jump");
  }
  if ((e.code === "ShiftLeft" || e.code === "ShiftRight") && gameState === "playing") {
    const now = performance.now() / 1000;
    if (now - lastDash >= DASH_COOLDOWN) {
      lastDash = now;
      dashUntil = now + DASH_DURATION;
      sound.play("dash");
      spawnParticles(playerPos.x, playerPos.y + 0.6, playerPos.z, 0x33f2ff, 10);
    }
  }
});

window.addEventListener("keyup", (e) => keysDown.delete(e.code));

canvas.addEventListener("mousedown", (e) => {
  if (e.button !== 0) return;
  mouseDown = true;
  if (gameState === "playing" && document.pointerLockElement !== canvas) {
    canvas.requestPointerLock?.();
  }
  playerShoot();
});
window.addEventListener("mouseup", () => { mouseDown = false; });

window.addEventListener("mousemove", (e) => {
  if (document.pointerLockElement !== canvas || gameState !== "playing") return;
  playerYaw -= e.movementX * 0.0028;
  playerPitch = Math.max(-1.2, Math.min(1.2, playerPitch - e.movementY * 0.0028));
});

// Mobile Touch Controls (Joystick + Swipe Aim + Action Buttons)
const joyBase = document.getElementById("mobile-joystick");
const joyKnob = document.getElementById("joystick-knob");
let joyTouchId = null;
let lookTouchId = null;
let lookLastX = 0, lookLastY = 0;

if (joyBase && joyKnob) {
  const updateJoy = (t) => {
    const rect = joyBase.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const maxR = rect.width * 0.36;
    let dx = t.clientX - cx;
    let dy = t.clientY - cy;
    const dist = Math.hypot(dx, dy);
    if (dist > maxR) { dx = (dx / dist) * maxR; dy = (dy / dist) * maxR; }
    joyKnob.style.transform = `translate(${dx}px, ${dy}px)`;
    joyInput.x = dx / maxR;
    joyInput.y = dy / maxR;
  };
  joyBase.addEventListener("touchstart", (e) => {
    e.preventDefault();
    const t = e.changedTouches[0];
    joyTouchId = t.identifier;
    updateJoy(t);
  }, { passive: false });
  joyBase.addEventListener("touchmove", (e) => {
    e.preventDefault();
    for (const t of e.changedTouches) {
      if (t.identifier === joyTouchId) updateJoy(t);
    }
  }, { passive: false });
  const resetJoy = (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === joyTouchId) {
        joyTouchId = null;
        joyInput.x = 0; joyInput.y = 0;
        joyKnob.style.transform = "translate(0px, 0px)";
      }
    }
  };
  joyBase.addEventListener("touchend", resetJoy);
  joyBase.addEventListener("touchcancel", resetJoy);
}

canvas.addEventListener("touchstart", (e) => {
  if (gameState !== "playing") return;
  for (const t of e.changedTouches) {
    if (lookTouchId === null) {
      lookTouchId = t.identifier;
      lookLastX = t.clientX;
      lookLastY = t.clientY;
    }
  }
}, { passive: true });
canvas.addEventListener("touchmove", (e) => {
  if (gameState !== "playing") return;
  for (const t of e.changedTouches) {
    if (t.identifier === lookTouchId) {
      const dx = t.clientX - lookLastX;
      const dy = t.clientY - lookLastY;
      lookLastX = t.clientX;
      lookLastY = t.clientY;
      playerYaw -= dx * 0.0055;
      playerPitch = Math.max(-1.2, Math.min(1.2, playerPitch - dy * 0.0045));
    }
  }
}, { passive: true });
const endLook = (e) => {
  for (const t of e.changedTouches) {
    if (t.identifier === lookTouchId) lookTouchId = null;
  }
};
canvas.addEventListener("touchend", endLook);
canvas.addEventListener("touchcancel", endLook);

document.getElementById("mob-jump-btn")?.addEventListener("touchstart", (e) => {
  e.preventDefault();
  if (gameState === "playing" && playerGrounded) {
    playerVy = JUMP_SPEED;
    playerGrounded = false;
    sound.play("jump");
  }
}, { passive: false });

document.getElementById("mob-dash-btn")?.addEventListener("touchstart", (e) => {
  e.preventDefault();
  const now = performance.now() / 1000;
  if (gameState === "playing" && now - lastDash >= DASH_COOLDOWN) {
    lastDash = now;
    dashUntil = now + DASH_DURATION;
    sound.play("dash");
    spawnParticles(playerPos.x, playerPos.y + 0.6, playerPos.z, 0x33f2ff, 10);
  }
}, { passive: false });

document.getElementById("mob-cam-btn")?.addEventListener("touchstart", (e) => {
  e.preventDefault();
  cameraModeIdx = (cameraModeIdx + 1) % CAMERA_MODES.length;
}, { passive: false });

const mobShootBtn = document.getElementById("mob-shoot-btn");
mobShootBtn?.addEventListener("touchstart", (e) => {
  e.preventDefault();
  mouseDown = true;
  playerShoot();
}, { passive: false });
mobShootBtn?.addEventListener("touchend", () => { mouseDown = false; });
mobShootBtn?.addEventListener("touchcancel", () => { mouseDown = false; });

document.getElementById("play-btn").onclick = () => resetGame(null);
document.getElementById("restart-btn").onclick = () => resetGame(null);
document.getElementById("back-menu-btn").onclick = () => {
  stopPvpTimers();
  pvp.active = false;
  oppModel.root.visible = false;
  ui.pvpCard.classList.add("hidden");
  gameState = "menu";
  ui.endBox.classList.add("hidden");
  ui.lobbyBox.classList.add("hidden");
  ui.menuBox.classList.remove("hidden");
};
document.getElementById("create-room-btn").onclick = async () => {
  ui.roomStatusMsg.textContent = "Creating private room...";
  try {
    const res = await fetch("/api/room", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "create", name: getPlayerName() }),
    });
    const data = await res.json();
    if (!data.ok) {
      ui.roomStatusMsg.textContent = data.error || "Could not create room.";
      return;
    }
    ui.roomStatusMsg.textContent = "";
    ui.menuBox.classList.add("hidden");
    ui.lobbyBox.classList.remove("hidden");
    ui.lobbyCode.textContent = data.room.code;
    stopPvpTimers();
    pvp.lobbyTimer = setInterval(async () => {
      try {
        const sres = await fetch("/api/room", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: "status", code: data.room.code }),
        });
        const sdata = await sres.json();
        if (sdata.ok && sdata.room.status === "playing") {
          stopPvpTimers();
          resetGame({ code: sdata.room.code, slot: "p1", seed: sdata.room.seed });
        }
      } catch {}
    }, 900);
  } catch {
    ui.roomStatusMsg.textContent = "Room API unavailable offline.";
  }
};
document.getElementById("join-room-btn").onclick = async () => {
  const code = ui.roomCodeInput.value.trim().toUpperCase();
  if (code.length < 4) {
    ui.roomStatusMsg.textContent = "Enter a valid 6-character room code.";
    return;
  }
  ui.roomStatusMsg.textContent = "Joining room...";
  try {
    const res = await fetch("/api/room", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "join", code, name: getPlayerName() }),
    });
    const data = await res.json();
    if (!data.ok) {
      ui.roomStatusMsg.textContent = data.error || "Could not join room.";
      return;
    }
    ui.roomStatusMsg.textContent = "";
    resetGame({ code: data.room.code, slot: "p2", seed: data.room.seed });
  } catch {
    ui.roomStatusMsg.textContent = "Room API unavailable offline.";
  }
};
document.getElementById("cancel-lobby-btn").onclick = () => {
  stopPvpTimers();
  ui.lobbyBox.classList.add("hidden");
  ui.menuBox.classList.remove("hidden");
};
document.getElementById("open-lb-btn").onclick = () => {
  ui.menuBox.classList.add("hidden");
  ui.endBox.classList.remove("hidden");
  ui.endTitle.textContent = "LEADERBOARD";
  ui.endTitle.style.color = "#ffd826";
  ui.endStats.textContent = "Top fastest completion times";
  ui.submitRow.classList.add("hidden");
  fetchLeaderboard();
};

// ─────────────────────────────────────────────────────────────
//  MAIN LOOP
// ─────────────────────────────────────────────────────────────
getTile(0, 0);
let prevT = performance.now() / 1000;

function animate() {
  requestAnimationFrame(animate);
  const now = performance.now() / 1000;
  const dt = Math.min(0.05, now - prevT);
  prevT = now;
  animTime += dt;

  statusEffects = statusEffects.filter((e) => e.until > now);
  updateLevel();

  // Fog update
  if (hasEffect("blind")) {
    scene.fog.color.setHex(0x240a3d);
    scene.fog.near = TILE_SIZE * 0.5;
    scene.fog.far = TILE_SIZE * 2.2;
  } else {
    scene.fog.color.setHex(LEVEL_THEMES[currentLevel].sky);
    scene.fog.near = TILE_SIZE * (BASE_RENDER_RAD - 2.5);
    scene.fog.far = TILE_SIZE * (BASE_RENDER_RAD + 0.5);
  }

  if (gameState === "playing") {
    timeLeft = Math.max(0, (GAME_DURATION + bonusTime) - (now - startTime));
    if (timeLeft <= 0) {
      endGame("lose_time");
    } else {
      const sec = Math.ceil(timeLeft);
      if (sec <= 15 && sec !== lastTickSecond) {
        lastTickSecond = sec;
        sound.play("tick");
      }
    }

    maybeSpawnEnemies();
    if (mouseDown || keysDown.has("KeyF")) playerShoot();
    updateEnemies(dt);
    updateBullets(dt);

    // Armed traps
    for (let i = armedTraps.length - 1; i >= 0; i--) {
      const at = armedTraps[i];
      if (now >= at.triggerTime) {
        armedTraps.splice(i, 1);
        at.tile.armed = false;
        const onTile = playerGrid[0] === at.tile.col && playerGrid[1] === at.tile.row;
        if (onTile && playerPos.y <= at.tile.height + 0.45) {
          spawnParticles(at.tile.col * TILE_SIZE, at.tile.height + 0.4, at.tile.row * TILE_SIZE, TRAP_COLOR[at.tile.trapType], 16);
          applyTrap(at.tile.trapType);
        } else {
          at.tile.type = "collected";
          if (at.tile.trapMarker) {
            at.tile.group.remove(at.tile.trapMarker);
            at.tile.trapMarker = null;
          }
          sound.play("dodge");
          showEvent("TRAP DODGED! Tile disarmed!", 1.4);
          spawnParticles(at.tile.col * TILE_SIZE, at.tile.height + 0.4, at.tile.row * TILE_SIZE, 0x4dff66, 10);
        }
        updateTileVisual(at.tile);
      }
    }

    // Magnet auto-collect
    if (hasEffect("magnet")) {
      for (let dc = -2; dc <= 2; dc++) {
        for (let dr = -2; dr <= 2; dr++) {
          const t = getTile(playerGrid[0] + dc, playerGrid[1] + dr);
          if (t.type === "item" && t.shape) collectItemTile(t);
        }
      }
    }

    // Enemy drops
    for (let i = drops.length - 1; i >= 0; i--) {
      const d = drops[i];
      d.mesh.rotation.y += dt * 2.2;
      d.mesh.position.y = d.y + 0.85 + Math.sin(animTime * 4) * 0.16;
      if (Math.hypot(d.x - playerPos.x, d.z - playerPos.z) < 1.35 && Math.abs(playerPos.y - d.y) < 1.5) {
        if (d.kind === "heal") {
          playerHealth = Math.min(MAX_HEALTH, playerHealth + 1);
          showEvent("+1 HEART from enemy drop!", 1.8);
        } else if (d.kind === "time") {
          const addT = Math.min(4.0, Math.max(0, MAX_BONUS_TIME - bonusTime));
          bonusTime += addT;
          showEvent(addT > 0 ? `+${Math.round(addT)}s BONUS TIME!` : "TIME CAP REACHED!", 1.6);
        } else if (d.kind === "shape") {
          shapeCollected[d.shape] = (shapeCollected[d.shape] || 0) + 1;
          showEvent(`BONUS ${d.shape.toUpperCase()} from enemy drop!`, 1.8);
          if (SHAPES.every((s) => (shapeCollected[s] || 0) >= SHAPE_QUOTA[s])) {
            fxGroup.remove(d.mesh);
            drops.splice(i, 1);
            endGame("win");
            break;
          }
        }
        sound.play("powerup");
        fxGroup.remove(d.mesh);
        drops.splice(i, 1);
      }
    }
  }

  // Particles
  for (let i = particles.length - 1; i >= 0; i--) {
    const p = particles[i];
    p.life -= dt;
    if (p.life <= 0) {
      fxGroup.remove(p.mesh);
      particles.splice(i, 1);
      continue;
    }
    p.vy -= 20.0 * dt;
    p.mesh.position.x += p.vx * dt;
    p.mesh.position.y += p.vy * dt;
    p.mesh.position.z += p.vz * dt;
    if (p.mesh.position.y < 0) {
      p.mesh.position.y = 0;
      p.vy *= -0.35;
    }
  }

  updateMovement(dt);

  // Animate nearby tiles
  const rad = hasEffect("blind") ? BLIND_RENDER_RAD : BASE_RENDER_RAD;
  for (const tile of tileMap.values()) {
    const visible = Math.abs(tile.col - playerGrid[0]) <= rad && Math.abs(tile.row - playerGrid[1]) <= rad;
    tile.group.visible = visible;
    if (visible && tile.floatObj) {
      const ph = tile.col * 1.7 + tile.row * 1.1;
      tile.floatObj.position.y = tile.height + 1.25 + Math.sin(animTime * 2.4 + ph) * 0.25;
      tile.floatObj.children[0].rotation.y += dt * 1.6;
    }
  }

  // Animate player mesh
  playerModel.root.position.copy(playerPos);
  playerModel.root.rotation.y = playerFacing;
  const legSw = playerMoving ? Math.sin(animTime * 11) * 0.45 : (playerGrounded ? 0 : 0.28);
  playerModel.legs[0].rotation.x = legSw;
  playerModel.legs[1].rotation.x = -legSw;
  const aimP = gunAcquired ? Math.max(-0.5, Math.min(0.5, playerPitch)) : 0;
  playerModel.rightArm.rotation.x = gunAcquired ? (1.45 + aimP) : -legSw;
  playerModel.leftArm.rotation.x = gunAcquired ? (1.25 + aimP) : legSw;
  playerModel.rifle.rotation.x = aimP;
  playerModel.shieldGroup.visible = hasEffect("shield");
  if (playerModel.shieldGroup.visible) {
    playerModel.ring.rotation.z += dt * 1.6;
  }

  // Animate opponent mesh in PvP mode
  if (pvp.active && pvp.opp && oppModel.root.visible) {
    oppModel.root.position.lerp(pvp.oppTargetPos, Math.min(1, dt * 12));
    oppModel.root.rotation.y = pvp.opp.facing || 0;
    const oLeg = pvp.opp.moving ? Math.sin(animTime * 11) * 0.45 : 0;
    oppModel.legs[0].rotation.x = oLeg;
    oppModel.legs[1].rotation.x = -oLeg;
    oppModel.rightArm.rotation.x = 1.45;
    oppModel.leftArm.rotation.x = 1.25;
    oppModel.shieldGroup.visible = Boolean(pvp.opp.shield);
    if (oppModel.shieldGroup.visible) oppModel.ring.rotation.z += dt * 1.6;
  }

  updateCamera();
  updateHUD();
  renderer.render(scene, camera);
}

animate();
