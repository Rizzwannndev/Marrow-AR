# Marrow AR

Pinch your thumb and index finger together, drag a rectangle in the air, then let go. The rectangle stays put. Move your face or hands through it to reveal a translucent 3D skull, moving jaw and articulated fingers.

[![Side-by-side comparison of the original footage and Marrow AR as both hands rotate and the subject turns into profile](docs/marrow-preview.webp)](docs/marrow-demo.mp4)

**[Full demo · 15 seconds · MP4](docs/marrow-demo.mp4)** &nbsp; · &nbsp; [Still preview](Preview.png) &nbsp; · &nbsp; [Quick start](#quick-start) &nbsp; · &nbsp; [Controls](#controls)

The left panel shows the source video. The right panel uses Marrow AR’s tracker and renderer on the same frames. The scan windows were positioned and animated for this comparison. In the app, you control them with a pinch or a mouse.

| In the demo | What to watch |
| --- | --- |
| 0–3 s | A window expands across the face, revealing the skull. |
| 3–6 s | A narrow window isolates the jaw as the subject speaks. |
| 6–10 s | Two side windows reveal the hand bones as the palms turn over. |
| 10–15 s | The skull follows the head through left and right profiles. |

Marrow AR runs locally on Windows with a webcam or a video file. It tracks **one face and up to two hands** and supports **three scan windows**. The app processes frames in memory without recording or uploading them.

> The X-ray effect uses generic anatomical models. It cannot see through skin or provide medical measurements.

## Quick start

You’ll need 64-bit Python 3.12, a Windows graphics driver supporting OpenGL 3.3 with 4× multisampling, and either a webcam or a local video. The tracking models and anatomy meshes are included in [assets](assets/).

### First run from a fresh checkout

Download or clone the repository, open PowerShell in the project folder and run these commands. Check that the first command reports Python 3.12.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

For later launches, double-click **[Start X Ray.cmd](Start%20X%20Ray.cmd)**. The desktop window and launcher use the original **X Ray** name.

### Choose a video source

The default camera is device `0`. To select a second camera, run

```powershell
.\.venv\Scripts\python.exe main.py --camera 1
```

To try a recording, substitute the path to your own local video in this command.

```powershell
.\.venv\Scripts\python.exe main.py --video "path\to\your-video.mp4"
```

If no camera is available, select **Open video** on the startup screen. Playback loops silently. A webcam feed is mirrored, while a file keeps its original orientation. The demo MP4 already contains overlays, so use the original footage to try your own window placement.

## Controls

**For your first scan**, press **Space** to place a window in the middle of the frame. Lean into it, turn your head and open your mouth. Then try placing a smaller window over one eye or drawing two windows for your hands.

| Action | Hand gesture | Mouse |
| --- | --- | --- |
| Draw | Pinch in an empty area, wait for the ring, then move diagonally | Drag across an empty area |
| Move | Pinch inside a window and move your hand | Drag inside the window |
| Resize | Pinch near a corner and move it | Drag a corner |
| Set in place | Separate your thumb and index finger | Release the mouse button |

One gesture controls a window at a time. Creating a fourth window replaces the least recently selected one. Overlapping windows show a single layer of anatomy.

| Shortcut | Action |
| --- | --- |
| **Space** | Add a centered window |
| **Backspace** | Remove the most recently selected window |
| **C** | Clear all windows |
| **H** | Toggle the gesture guide |
| **F** or **F11** | Enter or leave full screen |
| **Esc** | Cancel a drag, dismiss the guide, leave full screen or close the app, in that order |

Drag the top strip to move the desktop window. Drag an edge or corner to resize it.

## How it works

| Stage | Implementation |
| --- | --- |
| [Capture](camera.py) | OpenCV reads the webcam or file on a Qt worker thread. Video frames are scaled to fit within 1280 × 720 while preserving aspect ratio. |
| [Tracking](tracking.py) | MediaPipe’s [Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python) and [Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python) run concurrently on the CPU. Head rotation, face scale and lip separation drive the skull and jaw. |
| [Interaction](windows.py) | The app compares fingertip distance with palm length. Separate pinch and release thresholds help keep a drag active when the fingertips briefly overlap. |
| [Anatomy](anatomy.py) | [ModernGL](https://moderngl.readthedocs.io/en/latest/reference/moderngl.html) positions each bone, rotates the mandible and lower teeth together, and combines translucent surfaces with bright edges and a soft glow. |
| [Compositing](overlay.py) | [Qt for Python](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QPainter.html) clips the projection to the combined scan areas, then draws the face markers, corner brackets, ruler ticks and readout. |
| [Desktop interface](main.py) | PySide6 provides the rounded window, floating toolbar, keyboard controls and camera recovery screen. |

The readout shows head rotation in degrees, estimated jaw opening, approximate range and the selected window’s dimensions in pixels. Range assumes a 90° horizontal camera field of view and a typical face size. Different lenses and face proportions affect the estimate.

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| Camera unavailable | Connect a webcam or start your virtual camera. Check Windows camera permissions, close other camera apps and select **Retry camera**. |
| Pinches release too early | Keep your entire hand in view, including the wrist. Use even lighting and open your fingers clearly between gestures. |
| Bones drift or disappear | Move back slightly and avoid covering your eyes or fingertips. Fast motion and extreme angles can interrupt tracking. |
| Graphics initialization fails | Update the GPU driver and check OpenGL 3.3 and 4× multisampling support. |
| Launcher reports a missing environment | Run the first-time setup from the repository root. Recreate `.venv` after moving the project to another computer. |

## Tests

Run the regression suite from PowerShell.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

The [tests](test_xray.py) cover pinch and release, temporary tracking loss, moving and resizing, the three-window limit, overlap clipping, window controls and jaw movement. They do not open the webcam or require a source video.

## Credits and licensing

**Anatomy.** BodyParts3D, (c) The Database Center for Life Science licensed under [CC Attribution-Share Alike 2.1 Japan](https://creativecommons.org/licenses/by-sa/2.1/jp/). The [BodyParts3D mirror by Kevin M. Moerman](https://github.com/Kevin-Mattheus-Moerman/BodyParts3D) supplied the meshes. Adaptations include grouping, reorientation, tooth simplification, smooth normals, articulation and shading. The adapted meshes in `assets/anatomy.npz` and their renders in `assets/scan.png`, `Preview.png` and the demo overlays share that license. See Mitsuhashi et al., [BodyParts3D, 3D structure database for anatomical concepts](https://doi.org/10.1093/nar/gkn613).

**Tracking.** Google’s unmodified MediaPipe float16 model bundles are included locally. Original downloads are available for the [face model](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) and [hand model](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task).

**Demo.** The [MP4](docs/marrow-demo.mp4) is a silent, frame-by-frame render at 24 fps. The [animated preview](docs/marrow-preview.webp) is a shorter excerpt. Live performance depends on the hardware.

The asset licenses above apply to their respective materials. This repository does not currently specify a separate source code license.
