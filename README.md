# Maya Report Maker

A Maya tool that automatically generates progress report images for 3D models.  
It duplicates objects at multiple angles, composites textures and UV captures,  
and produces side-by-side **Today / Yesterday** comparison screenshots in one click.

---

## Requirements

| Maya Version | Python | Qt |
|---|---|---|
| 2018 – 2020 | 2.7 | PySide2 |
| 2022 – 2024 | 3.x | PySide2 |
| 2025 – 2026 | 3.x | PySide6 |

Windows only.

---

## Installation

### 1. Copy the script to Maya's user scripts directory

Copy `maya_report_maker.py` to your Maya user scripts folder.

```
C:\Users\<username>\Documents\maya\<version>\scripts\
```

Only **`maya_report_maker.py`** is required.  
`maya_report_maker_test.py` and `maya_bustup.py` are for development purposes only.

### 2. Launch from the Script Editor

Open Maya, switch to the **Python** tab in the Script Editor, and run:

```python
import importlib
import maya_report_maker
importlib.reload(maya_report_maker)
maya_report_maker.show()
```

### 3. Add to a shelf (recommended)

1. Type the code above in the Script Editor.
2. Select all the code, then **Ctrl + Shift + drag** it onto a shelf button (or middle-click drag).
3. Set an icon and label as desired and save.

---

## Workflow Overview

```
1. Select objects in the scene
2. [Create]  — generate duplicated groups at each angle
3. [Capture] — capture a UV layout screenshot (optional)
4. Fill in Report Text fields
5. [Generate Text Plane] — create text label planes in the scene
6. [PrintScreen] — export the report image
```

---

## Angle Selector

The drag-and-drop chip UI at the top of the window controls which angles are used.

- **Active (left)**: Angles that will be duplicated when Create is pressed. Up to 3 rows.
- **excluded (right)**: Inactive angles that will not be used.
- Chips can be dragged between Active ↔ excluded or reordered within rows.
- The **0°** chip is fixed (front view) and cannot be moved or removed.

---

## Create

1. Select the model(s) you want to report on.
2. Press **[Create]**.  
   The selection is duplicated into a group named `reportGroup#`.
3. Additional copies are rotated to each active angle and automatically arranged to fit the front camera's film gate.
4. The original objects are hidden and textures are collected automatically.

> Only root nodes of a hierarchy are duplicated; child objects are included within those roots.

---

## Open UV Editor / Capture

1. **[Open UV Editor]** opens Maya's UV Editor.
2. **[Capture]** overlays a selection rectangle on your screen.
3. Drag to select the region you want to capture.
4. The captured image appears as a thumbnail in the UI. Click it to view full size.

---

## Report Text

| Field | Description |
|---|---|
| Scene Name | Populated from the current scene file name |
| Staff Name | Artist or team member name |
| Deadline | Delivery deadline. The color swatch button changes the text color |
| Dynamic rows | Progress entries for Model / UV / Texture / Setup, etc. |

### Dynamic row controls

| Control | Action |
|---|---|
| Color button (left) | Change the text color for that row |
| `+` button | Insert a new empty row below |
| `-` button | Remove this row |
| **Reset** | Restore all rows and the deadline to their default values |

### Calendar date picker

Clicking on any field that contains a `yyyy/MM/dd` date opens a calendar popup.

- Click a date to replace the existing value.
- **[add late]** appends `(late yyyy/MM/dd)` to the end of the field.

---

## Generate Text Plane

Pressing **[Generate Text Plane]** builds texture images from the Report Text fields and places three polygon planes in the scene:

| Node | Content |
|---|---|
| `reportTextPlane1` | Full progress text |
| `reportTextPlane2` | "Today" label |
| `reportTextPlane3` | "Yesterday" label |

- Plane size is calculated relative to the height of `reportGroup1`.
- If the planes already exist, only the texture is updated.

---

## Reference Image (optional)

Specify a reference image (concept art, specification sheet, etc.) for visual comparison.  
Use **[Browse]** to select a file or type the path directly.  
The image is composited at the top of the Combined output at PrintScreen time.

---

## Save Directory

The folder where the Combined report image is saved.  
Defaults to the `dailyreport/` subfolder of the current Maya project.  
Use **[Browse]** to choose a different folder.

---

## Composite Options

| Checkbox | Effect |
|---|---|
| Composite textures | Overlays the model's texture images in the top-right corner |
| Composite UV capture | Overlays the UV capture image in the top-right corner |

---

## PrintScreen

Pressing **[PrintScreen]** runs the following steps automatically:

1. Adjusts the front camera to frame all report nodes and left-aligns the content.
2. Runs a Playblast at 1920 px width.
3. Composites textures and/or UV capture into the top-right corner.
4. Saves a **Today** backup (`_td.png`) and a **Yesterday** backup (`_yd.png`).
5. Stacks Reference Image + Today + previous day report vertically into a **Combined** image.

A result dialog shows the saved file paths with **Open Folder** buttons.

### Output files

| File | Contents |
|---|---|
| `dailyreport/<SceneName>_<date>.png` | Main report image |
| `dailyreport/dailyreport_<SceneName>_<datetime>_td.png` | Today backup |
| `dailyreport/dailyreport_<SceneName>_<datetime>_yd.png` | Yesterday backup |
| `dailyreport/dailyreport_<SceneName>_combined_<date>.png` | Combined comparison image |

All files are saved under the Maya project's `dailyreport/` folder (or the specified Save Directory).

---

## Language Toggle

The **EN / JP** button at the top-right of the window switches the UI language.  
The setting persists across Maya sessions.

---

## Persistent Settings

The following settings are saved automatically when the window is closed  
(stored in Maya's `optionVar`):

- Staff Name
- Deadline text and color
- Dynamic row labels, values, and colors
- Angle selector layout (active rows and excluded angles)
- Composite texture / UV checkbox states
- Language selection

---

## File Structure

```
maya_report_maker.py        Production version — the only file needed
maya_report_maker_test.py   Development / testing version (not needed for normal use)
maya_bustup.py              Bust-up module under development (not needed for normal use)
```

---

## License

MIT License
