# CollectQuest 3D

CollectQuest 3D is an infinite 3D voxel-grid action-collection game built with Python, PyOpenGL, and GLUT. Explore procedurally generated 3D terrain, collect all required geometric shapes before time runs out, dodge telegraphed traps, and fight off incoming hunters with an AK-47.

![CollectQuest 3D gameplay screenshot](images/collectquest-gameplay.jpg)

## Features

- **3D Voxel World & Level Themes:** Layered 3D blocks, raised platforms, obstacle pillars, directional lighting, and atmospheric fog across three visual themes (*Emerald Day*, *Amber Sunset*, and *Neon Midnight*)
- **Third-Person & First-Person Cameras:** PUBG-style over-the-shoulder third-person camera by default, plus first-person and top-down views (`C`)
- **Six Collectible Shapes:** Live spinning 3D shape icons in the scorecard (`sphere`, `cube`, `cone`, `torus`, `diamond`, `star`) with quota-tracked progress and combo streak bonuses
- **3D Power-Ups:** Recognizable floating 3D icons for **Shield** (one-hit 3D shield bubble + timer), **Speed** (lightning bolt), **Magnet** (red-white horseshoe magnet), and **Reveal** (magnifying glass)
- **Telegraphed 3D Traps:** Spikes, tar pools, smoke mines, and drain vortices with a short fuse so you can **Jump (`Space`)** or **Dash (`Shift`)** to disarm them
- **CS:GO-Style AK-47 Combat & GTA Minimap:** Rapid-fire AK-47 with dynamic crosshair, hitmarkers, 3D particle bursts, enemy drops, and a rotating bottom-right minimap showing approaching hunters
- **Synthesized Audio:** Non-blocking Duff-style percussion loop and sound effects for actions, traps, timer ticks, and approaching enemies (`V` to mute)

## Requirements

- Python 3
- PyOpenGL
- A GLUT implementation, such as FreeGLUT

Install the Python packages:

```powershell
py -m pip install PyOpenGL PyOpenGL_accelerate
```

Install FreeGLUT separately if it is not already available on your system. PyOpenGL's GLUT bindings require the native GLUT library at runtime.

## Run

From the project directory:

```powershell
py CollectQuest.py
```

## Controls

| Key / Input | Action |
| --- | --- |
| `W / A / S / D` or Arrow `Up / Down` | Move forward / strafe / backward |
| `Mouse` or Arrow `Left / Right` | Look / orbit camera |
| `Space` | Jump |
| `Shift` | Dash |
| `Left Click` (hold) or `F` | Shoot AK-47 (unlocks at 40% progress) |
| `C` | Cycle camera (`Angled` 3rd-person, `First Person`, `Top Down`) |
| `M` / `Tab` / `Esc` | Lock / unlock mouse cursor |
| `V` | Mute / unmute sound & percussion |
| `F11` | Toggle fullscreen |
| `R` | Restart the game |

Collect every required shape before the timer expires. Losing all five hearts or running out of time ends the run.
