# -*- coding: utf-8 -*-
import maya.cmds as cmds
import datetime
import math
import os
import shutil
import tempfile

try:
    from PySide2 import QtGui, QtCore
except ImportError:
    from PySide6 import QtGui, QtCore


WINDOW_NAME = "mayaReportMakerWindow"
WINDOW_TITLE = "Maya Report Maker"

_FONT_CANDIDATES = [
    "Yu Gothic",
    "Meiryo",
    "MS Gothic",
    "Hiragino Sans",
    "Osaka",
    "Arial",
]

_PREF_KEYS = {
    "staff_name": "mayaReport_staffName",
    "deadline":   "mayaReport_deadline",
}

_ROW_COUNT_KEY = "mayaReport_rowCount"
_ROW_LABEL_FMT = "mayaReport_rowLabel_{}"
_ROW_VALUE_FMT = "mayaReport_rowValue_{}"
_ROW_COLOR_FMT = "mayaReport_rowColor_{}"

_DEFAULT_ROW_COLOR      = [0.0, 0.0, 0.0]
_DEFAULT_DEADLINE_COLOR = [1.0, 0.0, 0.0]
_DEADLINE_COLOR_KEY     = "mayaReport_deadlineColor"
_COMP_TEX_KEY           = "mayaReport_compositeTextures"
_COMP_UV_KEY            = "mayaReport_compositeUV"

_ROT_ANGLES_KEY     = "mayaReport_rotAngles"
_ROT_ROWS_KEY       = "mayaReport_rotRows"
_ROT_INACTIVE_KEY   = "mayaReport_rotInactive"
_ALL_ROT_ANGLES     = [-45, -90, -135, 180, 135, 90, 45]
_DEFAULT_ROT_ANGLES = [-45, -90, 180]


_uv_capture_overlay = None

_LANG_KEY = "mayaReport_lang"

_LABEL_MAP = {
    "Start date:":      "開始日:",
    "completion date:": "完了予定日:",
    "Spend Time:":      "作業時間:",
}
_LABEL_MAP_REV = {v: k for k, v in _LABEL_MAP.items()}


def _get_lang():
    if cmds.optionVar(exists=_LANG_KEY):
        return cmds.optionVar(q=_LANG_KEY)
    return "EN"


def _set_lang(lang):
    cmds.optionVar(sv=(_LANG_KEY, lang))


def _load_deadline_color():
    if cmds.optionVar(exists=_DEADLINE_COLOR_KEY):
        return [float(x) for x in cmds.optionVar(q=_DEADLINE_COLOR_KEY).split(",")]
    return list(_DEFAULT_DEADLINE_COLOR)


def _default_row_data():
    today = datetime.date.today().strftime("%Y/%m/%d")
    pct   = "0% ({})".format(today)
    c     = list(_DEFAULT_ROW_COLOR)
    g     = [0.0, 1.0, 0.0]
    if _get_lang() == "JP":
        start_lbl = "開始日:"
        comp_lbl  = "完了予定日:"
        spend_lbl = "作業時間:"
    else:
        start_lbl = "Start date:"
        comp_lbl  = "completion date:"
        spend_lbl = "Spend Time:"
    return [
        ("Model:",   pct,       c),
        ("UV:",      pct,       c),
        ("Texture:", pct,       c),
        ("Setup:",   pct,       c),
        (start_lbl,  today,     c),
        (comp_lbl,   today,     c),
        (spend_lbl,  "(0 day)", g),
    ]


def _load_dynamic_row_data():
    if not cmds.optionVar(exists=_ROW_COUNT_KEY):
        return _default_row_data()
    count = int(cmds.optionVar(q=_ROW_COUNT_KEY))
    rows = []
    for i in range(count):
        lk = _ROW_LABEL_FMT.format(i)
        vk = _ROW_VALUE_FMT.format(i)
        ck = _ROW_COLOR_FMT.format(i)
        label = cmds.optionVar(q=lk) if cmds.optionVar(exists=lk) else ""
        value = cmds.optionVar(q=vk) if cmds.optionVar(exists=vk) else ""
        if cmds.optionVar(exists=ck):
            color = [float(x) for x in cmds.optionVar(q=ck).split(",")]
        else:
            color = list(_DEFAULT_ROW_COLOR)
        rows.append((label, value, color))
    return rows


def _save_settings(fixed_fields, dynamic_rows, deadline_color=None):
    for key in ("staff_name", "deadline"):
        if key in fixed_fields:
            cmds.optionVar(sv=(_PREF_KEYS[key],
                               cmds.textField(fixed_fields[key], q=True, text=True)))
    if deadline_color is not None:
        cmds.optionVar(sv=(_DEADLINE_COLOR_KEY,
                           "{},{},{}".format(deadline_color[0], deadline_color[1], deadline_color[2])))
    count = len(dynamic_rows)
    cmds.optionVar(iv=(_ROW_COUNT_KEY, count))
    for i, row in enumerate(dynamic_rows):
        cmds.optionVar(sv=(_ROW_LABEL_FMT.format(i),
                           cmds.textField(row["label"], q=True, text=True)))
        cmds.optionVar(sv=(_ROW_VALUE_FMT.format(i),
                           cmds.textField(row["value"], q=True, text=True)))
        color = row.get("color", list(_DEFAULT_ROW_COLOR))
        cmds.optionVar(sv=(_ROW_COLOR_FMT.format(i),
                           "{},{},{}".format(color[0], color[1], color[2])))


def _load_setting(key, default=""):
    var = _PREF_KEYS.get(key, "")
    if var and cmds.optionVar(exists=var):
        return cmds.optionVar(q=var)
    return default


def _load_rot_angles():
    if cmds.optionVar(exists=_ROT_ANGLES_KEY):
        val = cmds.optionVar(q=_ROT_ANGLES_KEY)
        if val:
            return [int(x) for x in val.split(",") if x.strip()]
    return list(_DEFAULT_ROT_ANGLES)


def _save_rot_angles(angles):
    cmds.optionVar(sv=(_ROT_ANGLES_KEY, ",".join(str(a) for a in angles)))


def _load_rot_rows():
    rows = []
    if cmds.optionVar(exists=_ROT_ROWS_KEY):
        val = cmds.optionVar(q=_ROT_ROWS_KEY)
        for part in val.split("|"):
            row = [int(x) for x in part.split(",") if x.strip()]
            if row:
                rows.append(row)
    if not rows:
        rows = [list(_DEFAULT_ROT_ANGLES)]

    inactive = []
    if cmds.optionVar(exists=_ROT_INACTIVE_KEY):
        val = cmds.optionVar(q=_ROT_INACTIVE_KEY)
        inactive = [int(x) for x in val.split(",") if x.strip()]
    else:
        active_flat = [a for row in rows for a in row]
        inactive = [a for a in _ALL_ROT_ANGLES if a not in active_flat]

    return rows, inactive


def _save_rot_rows(rows, inactive):
    cmds.optionVar(sv=(_ROT_ROWS_KEY,
                       "|".join(",".join(str(a) for a in r) for r in rows if r)))
    cmds.optionVar(sv=(_ROT_INACTIVE_KEY,
                       ",".join(str(a) for a in inactive)))
    flat = [a for row in rows for a in row]
    _save_rot_angles(flat)


# ---------------------------------------------------------------------------
# Group duplication
# ---------------------------------------------------------------------------

def _up_axis():
    return cmds.upAxis(q=True, axis=True)  # "y" or "z"


def _film_gate_world_width(depth_pos):
    # depth_pos: the scene-depth coordinate of the objects
    # Y-up: front cam is at Z+, depth axis = Z (index 2)
    # Z-up: front cam is at Y+, depth axis = Y (index 1)
    cam       = "front"
    cam_t     = cmds.xform(cam, q=True, worldSpace=True, translation=True)
    depth_idx = 1 if _up_axis() == "z" else 2
    dist      = max(abs(cam_t[depth_idx] - depth_pos), 0.001)
    focal     = cmds.camera(cam, q=True, focalLength=True)
    aperture  = cmds.camera(cam, q=True, horizontalFilmAperture=True)
    return 2.0 * dist * math.tan(math.atan2(aperture * 25.4, 2.0 * focal))


def _arrange_groups(groups, padding):
    if not groups:
        return 0.0

    zup    = _up_axis() == "z"
    bboxes = [cmds.exactWorldBoundingBox(g) for g in groups]
    widths = [b[3] - b[0] for b in bboxes]
    if zup:
        heights   = [b[5] - b[2] for b in bboxes]
        depth_cx  = (bboxes[0][1] + bboxes[0][4]) / 2.0  # Y = depth in Z-up
        top_idx   = 5   # zmax
    else:
        heights   = [b[4] - b[1] for b in bboxes]
        depth_cx  = (bboxes[0][2] + bboxes[0][5]) / 2.0  # Z = depth in Y-up
        top_idx   = 4   # ymax

    gate_w     = _film_gate_world_width(depth_cx)
    total_1row = sum(widths) + padding * (len(groups) - 1)

    if total_1row <= gate_w:
        cur_xmin = bboxes[0][0]
        for g, bbox, w in zip(groups, bboxes, widths):
            cmds.move(cur_xmin - bbox[0], 0, 0, g, relative=True)
            cur_xmin += w + padding
        layout = "single row"
    else:
        max_cols = min(4, len(groups))
        row_top  = bboxes[0][top_idx]
        start_x  = bboxes[0][0]
        i = 0
        num_rows = 0
        while i < len(groups):
            row_slice = groups[i:i + max_cols]
            cur_x = start_x
            row_h = 0
            for g in row_slice:
                gi = groups.index(g)
                dx = cur_x - bboxes[gi][0]
                dv = row_top - bboxes[gi][top_idx]
                if zup:
                    cmds.move(dx, 0, dv, g, relative=True)
                else:
                    cmds.move(dx, dv, 0, g, relative=True)
                cur_x += widths[gi] + padding
                row_h = max(row_h, heights[gi])
            row_top -= row_h + padding
            i += max_cols
            num_rows += 1
        layout = "grid ({}r x {}c)".format(num_rows, max_cols)

    print("Layout complete: {}  (film gate width: {:.2f} / used width: {:.2f})".format(
        layout, gate_w, total_1row))


def _arrange_groups_rows(groups_by_row, padding):
    if not groups_by_row:
        return

    if groups_by_row[0]:
        _arrange_groups(groups_by_row[0], padding)

    if len(groups_by_row) <= 1:
        return

    zup     = _up_axis() == "z"
    bot_idx = 2 if zup else 1  # zmin / ymin
    top_idx = 5 if zup else 4  # zmax / ymax

    row0_bboxes = [cmds.exactWorldBoundingBox(g) for g in groups_by_row[0]]
    prev_vmin   = min(b[bot_idx] for b in row0_bboxes)
    row0_xmin   = min(b[0]       for b in row0_bboxes)

    for row_groups in groups_by_row[1:]:
        if not row_groups:
            continue

        bboxes     = [cmds.exactWorldBoundingBox(g) for g in row_groups]
        target_top = prev_vmin - padding
        cur_x      = row0_xmin

        for g, bbox in zip(row_groups, bboxes):
            w  = bbox[3] - bbox[0]
            dx = cur_x - bbox[0]
            dv = target_top - bbox[top_idx]
            if zup:
                cmds.move(dx, 0, dv, g, relative=True)
            else:
                cmds.move(dx, dv, 0, g, relative=True)
            cur_x += w + padding

        new_bboxes = [cmds.exactWorldBoundingBox(g) for g in row_groups]
        prev_vmin  = min(b[bot_idx] for b in new_bboxes)


def _source_roots(nodes):
    node_set = set(nodes)
    roots = []
    for node in nodes:
        parts = node.split("|")
        has_selected_ancestor = False
        for depth in range(1, len(parts)):
            ancestor = "|".join(parts[:depth])
            if ancestor and ancestor in node_set:
                has_selected_ancestor = True
                break
        if not has_selected_ancestor:
            roots.append(node)
    return roots


def create_group_and_duplicate(angles=None, rows=None):
    # rows overrides angles when provided (list of lists)
    if rows is not None:
        pass
    elif angles is not None:
        rows = [angles]
    else:
        rows = [list(_DEFAULT_ROT_ANGLES)]

    # Remove empty rows
    rows = [r for r in rows if r]
    if not rows:
        rows = [[]]

    sel_long = cmds.ls(selection=True, long=True) or []
    if not sel_long:
        cmds.confirmDialog(title="Error", message="Please select objects.", button=["OK"])
        return

    roots     = _source_roots(sel_long)
    dup_parts = [cmds.duplicate(r, renameChildren=True)[0] for r in roots]
    base_group = cmds.group(dup_parts, name="reportGroup#")

    base_bbox  = cmds.exactWorldBoundingBox(base_group)
    base_width = base_bbox[3] - base_bbox[0]
    padding    = base_width * 0.02

    # Build groups_by_row:
    # Row 0 starts with the 0° (front) group, followed by row-0 angles
    # Rows 1+ contain only their specified angles
    groups_by_row = []
    for row_idx, row_angles in enumerate(rows):
        if row_idx == 0:
            row_groups = [base_group]
            for rot_y in row_angles:
                dup = cmds.duplicate(base_group, renameChildren=True)[0]
                cmds.rotate(0, rot_y, 0, dup, relative=True)
                row_groups.append(dup)
        else:
            row_groups = []
            for rot_y in row_angles:
                dup = cmds.duplicate(base_group, renameChildren=True)[0]
                cmds.rotate(0, rot_y, 0, dup, relative=True)
                row_groups.append(dup)
        groups_by_row.append(row_groups)

    all_flat = [g for row in groups_by_row for g in row]

    if len(groups_by_row) == 1:
        if len(groups_by_row[0]) > 1:
            _arrange_groups(groups_by_row[0], padding)
    else:
        _arrange_groups_rows(groups_by_row, padding)

    _collect_textures_to_tmp(sel_long)
    cmds.hide(sel_long)
    cmds.select(all_flat)
    print("Done: {} group(s) created ({} row(s)).".format(len(all_flat), len(groups_by_row)))


# ---------------------------------------------------------------------------
# UV editor capture
# ---------------------------------------------------------------------------

def _open_uv_editor():
    """Open the UV Editor (TextureViewWindow)."""
    import maya.mel as mel
    mel.eval("TextureViewWindow")


def _capture_uv_editor(thumb_updater=None):
    """Show a screen-region selector for the user to capture."""
    try:
        from PySide2 import QtWidgets, QtCore
    except ImportError:
        from PySide6 import QtWidgets, QtCore

    try:
        _CM_CLEAR = QtGui.QPainter.CompositionMode_Clear
        _CM_OVER  = QtGui.QPainter.CompositionMode_SourceOver
    except AttributeError:
        _CM_CLEAR = QtGui.QPainter.CompositionMode.CompositionMode_Clear
        _CM_OVER  = QtGui.QPainter.CompositionMode.CompositionMode_SourceOver

    class _RegionCapture(QtWidgets.QWidget):
        def __init__(self, save_cb):
            super(_RegionCapture, self).__init__()
            self._cb    = save_cb
            self._start = None
            self._end   = None

            self.setWindowFlags(
                QtCore.Qt.FramelessWindowHint |
                QtCore.Qt.WindowStaysOnTopHint |
                QtCore.Qt.Tool
            )
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self.setCursor(QtGui.QCursor(QtCore.Qt.CrossCursor))
            self.setMouseTracking(True)

            # Cover virtual desktop (all monitors)
            geom = QtWidgets.QApplication.instance().primaryScreen().virtualGeometry()
            self.setGeometry(geom)
            self.show()
            self.raise_()
            self.activateWindow()

        def paintEvent(self, _event):
            p = QtGui.QPainter(self)
            p.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 80))
            if self._start and self._end:
                sel = QtCore.QRect(self._start, self._end).normalized()
                p.setCompositionMode(_CM_CLEAR)
                p.fillRect(sel, QtGui.QColor(0, 0, 0, 0))
                p.setCompositionMode(_CM_OVER)
                p.setPen(QtGui.QPen(QtGui.QColor(30, 144, 255), 2))
                p.drawRect(sel)
            p.end()

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                self._start = event.pos()
                self._end   = event.pos()

        def mouseMoveEvent(self, event):
            if self._start is not None:
                self._end = event.pos()
                self.update()

        def mouseReleaseEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton and self._start is not None:
                self._end = event.pos()
                sel = QtCore.QRect(self._start, self._end).normalized()
                self._start = None
                self.hide()
                if sel.width() > 4 and sel.height() > 4:
                    global_tl = self.mapToGlobal(sel.topLeft())
                    screen    = QtWidgets.QApplication.primaryScreen()
                    pixmap    = screen.grabWindow(
                        0,
                        global_tl.x(), global_tl.y(),
                        sel.width(), sel.height(),
                    )
                    self._cb(pixmap)
                self.deleteLater()

        def keyPressEvent(self, event):
            if event.key() == QtCore.Qt.Key_Escape:
                self.deleteLater()

    def _on_captured(pixmap):
        dr_dir  = _dailyreport_dir()
        tmp_dir = os.path.join(dr_dir, "tmp").replace("\\", "/")
        if not os.path.exists(tmp_dir):
            os.makedirs(tmp_dir)
        dst = os.path.join(tmp_dir, "uv_capture.png").replace("\\", "/")
        if pixmap.save(dst):
            print("UV capture saved: {}".format(dst))
            if thumb_updater:
                SIDE = 64
                sq = pixmap.scaled(SIDE, SIDE, QtCore.Qt.KeepAspectRatioByExpanding,
                                   QtCore.Qt.SmoothTransformation)
                ox = (sq.width()  - SIDE) // 2
                oy = (sq.height() - SIDE) // 2
                sq = sq.copy(ox, oy, SIDE, SIDE)
                # Remove old thumbnails so Maya doesn't serve a cached image
                for old in os.listdir(tmp_dir):
                    if old.lower().startswith("uv_thumb") and old.lower().endswith(".png"):
                        try:
                            os.remove(os.path.join(tmp_dir, old))
                        except Exception:
                            pass
                stamp     = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                thumb_dst = os.path.join(tmp_dir, "uv_thumb_{}.png".format(stamp)).replace("\\", "/")
                sq.save(thumb_dst)
                thumb_updater(thumb_dst, dst)
            cmds.confirmDialog(
                title="UV Capture",
                message="UV capture saved:\n{}".format(dst),
                button=["OK"],
            )
        else:
            cmds.warning("Failed to save UV capture: {}".format(dst))

    try:
        global _uv_capture_overlay
        _uv_capture_overlay = _RegionCapture(_on_captured)
    except Exception as e:
        cmds.confirmDialog(title="Error", message=str(e), button=["OK"])


# ---------------------------------------------------------------------------
# Texture collection / compositing
# ---------------------------------------------------------------------------

def _collect_textures_to_tmp(selection):
    dr_dir  = _dailyreport_dir()
    tmp_dir = os.path.join(dr_dir, "tmp").replace("\\", "/")
    if not os.path.exists(tmp_dir):
        os.makedirs(tmp_dir)

    for f in os.listdir(tmp_dir):
        fl = f.lower()
        if fl.endswith(".png"):
            try:
                os.remove(os.path.join(tmp_dir, f))
            except Exception:
                pass

    seen_sgs   = set()
    seen_paths = set()
    file_paths = []
    for obj in selection:
        candidates = [obj] + (
            cmds.listRelatives(obj, allDescendents=True, fullPath=True) or [])
        shapes = []
        for s in candidates:
            if cmds.nodeType(s) != "mesh":
                continue
            try:
                if cmds.getAttr(s + ".intermediateObject"):
                    continue
            except Exception:
                continue
            if not cmds.ls(s, visible=True):
                continue
            shapes.append(s)

        for shape in shapes:
            sgs = cmds.listSets(type=1, o=shape) or []
            for sg in sgs:
                if sg in seen_sgs:
                    continue
                seen_sgs.add(sg)
                shaders = cmds.listConnections(
                    sg + ".surfaceShader", source=True, destination=False) or []
                for shader in shaders:
                    if shader.split(":")[-1] == "lambert1":
                        continue
                    try:
                        history = cmds.listHistory(
                            shader, pruneDagObjects=True) or []
                    except Exception:
                        history = []
                    for node in history:
                        if cmds.nodeType(node) != "file":
                            continue
                        tex_path = cmds.getAttr(node + ".fileTextureName") or ""
                        tex_path = tex_path.replace("\\", "/")
                        if tex_path and os.path.isfile(tex_path) \
                                and tex_path not in seen_paths:
                            seen_paths.add(tex_path)
                            file_paths.append(tex_path)

    MAX_SIDE = 512
    for i, src in enumerate(file_paths):
        img = QtGui.QImage(src)
        if img.isNull():
            cmds.warning("Could not load texture: {}".format(src))
            continue
        w, h = img.width(), img.height()
        if max(w, h) > MAX_SIDE:
            if w >= h:
                img = img.scaledToWidth(MAX_SIDE, QtCore.Qt.SmoothTransformation)
            else:
                img = img.scaledToHeight(MAX_SIDE, QtCore.Qt.SmoothTransformation)
        dst = os.path.join(tmp_dir, "tex_{:03d}.png".format(i)).replace("\\", "/")
        if not img.save(dst):
            cmds.warning("Failed to save tmp texture: {}".format(dst))

    print("Textures collected to tmp: {}  ({} files)".format(tmp_dir, len(file_paths)))


def _prepare_reference_image(src_path):
    dr_dir  = _dailyreport_dir()
    tmp_dir = os.path.join(dr_dir, "tmp").replace("\\", "/")
    if not os.path.exists(tmp_dir):
        os.makedirs(tmp_dir)

    img = QtGui.QImage(src_path)
    if img.isNull():
        cmds.warning("Could not load reference image: {}".format(src_path))
        return None

    TARGET_H = 512
    img = img.scaledToHeight(TARGET_H, QtCore.Qt.SmoothTransformation)

    dst = os.path.join(tmp_dir, "ref_image.png").replace("\\", "/")
    if not img.save(dst):
        cmds.warning("Failed to save reference image to tmp: {}".format(dst))
        return None
    return dst


def _find_prev_report(dr_dir, scene_name):
    """Return the most recent _yd.png from before today, or None."""
    today_prefix = datetime.date.today().strftime("%Y%m%d")
    prefix       = "dailyreport_{}_".format(scene_name)
    candidates   = []
    for f in os.listdir(dr_dir):
        if not (f.startswith(prefix) and f.endswith("_yd.png")):
            continue
        rest      = f[len(prefix):]   # "YYYYMMDD_HHMMSS_yd.png"
        date_part = rest[:8]          # "YYYYMMDD"
        if len(date_part) == 8 and date_part.isdigit() and date_part < today_prefix:
            candidates.append(os.path.join(dr_dir, f).replace("\\", "/"))
    return sorted(candidates)[-1] if candidates else None


def _composite_textures_on_image(base_img_path, uv_capture_path=None, include_tex=True):
    dr_dir  = _dailyreport_dir()
    tmp_dir = os.path.join(dr_dir, "tmp").replace("\\", "/")
    if not os.path.exists(tmp_dir):
        return

    tex_files = sorted([
        os.path.join(tmp_dir, f).replace("\\", "/")
        for f in os.listdir(tmp_dir)
        if f.lower().endswith(".png")
        and f.lower() != "ref_image.png"
        and not f.lower().startswith("uv_thumb")
        and f.lower() != "uv_capture.png"
    ]) if include_tex else []
    if uv_capture_path and os.path.isfile(uv_capture_path):
        tex_files = [uv_capture_path] + tex_files
    if not tex_files:
        return

    base = QtGui.QImage(base_img_path)
    if base.isNull():
        cmds.warning("Could not load image for compositing: {}".format(base_img_path))
        return

    bw = base.width()
    bh = base.height()

    _AREA_W_RATIO = 1100.0 / 1920.0
    _AREA_H_RATIO =  650.0 / 1280.0
    max_area_w = max(1, int(bw * _AREA_W_RATIO))
    max_area_h = max(1, int(bh * _AREA_H_RATIO))

    images = [QtGui.QImage(p) for p in tex_files]
    images = [img for img in images if not img.isNull()]
    if not images:
        return

    n = len(images)

    def _compute_layout(count):
        if count <= 3:
            return [count]
        if count == 4:
            return [2, 2]
        num_rows = int(math.ceil(count / 3.0))
        rows = []
        remaining = count
        for r in range(num_rows):
            rc = int(math.ceil(remaining / float(num_rows - r)))
            rows.append(rc)
            remaining -= rc
        return rows

    layout   = _compute_layout(n)
    num_rows = len(layout)
    max_cols = max(layout)

    cell_w = max(1, max_area_w // max_cols)
    cell_h = max(1, max_area_h // num_rows)

    def _fit(img):
        w, h = img.width(), img.height()
        if w == 0 or h == 0:
            return img
        scale = min(cell_w / float(w), cell_h / float(h), 1.0)
        if scale >= 1.0:
            return img
        return img.scaled(
            max(1, int(w * scale)),
            max(1, int(h * scale)),
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation,
        )

    scaled  = [_fit(img) for img in images]
    painter = QtGui.QPainter(base)
    idx     = 0
    row_top = 0

    for row_count in layout:
        row_imgs = scaled[idx:idx + row_count]
        idx += row_count

        cur_x = bw
        for img in row_imgs:
            x = cur_x - img.width()
            painter.drawImage(x, row_top, img)
            cur_x = x

        row_top += cell_h

    painter.end()

    if not base.save(base_img_path):
        cmds.warning("Failed to save composited image: {}".format(base_img_path))


# ---------------------------------------------------------------------------
# Texture polygon plane
# ---------------------------------------------------------------------------

def _make_qt_font(size):
    try:
        db = QtGui.QFontDatabase()
        families = db.families()
    except TypeError:
        families = QtGui.QFontDatabase.families()
    for name in _FONT_CANDIDATES:
        if name in families:
            font = QtGui.QFont(name, size)
            font.setBold(True)
            return font
    font = QtGui.QFont()
    font.setPointSize(size)
    font.setBold(True)
    return font


def _build_image(lines, img_width=1024):
    SIZE_NORMAL = 36
    SIZE_LARGE  = 52
    LINE_PAD    = 14
    MARGIN      = 28

    fn = _make_qt_font(SIZE_NORMAL)
    fl = _make_qt_font(SIZE_LARGE)

    row_info = []
    total_h  = MARGIN
    for item in lines:
        text  = item[0]
        size  = item[1]
        color = item[2] if len(item) > 2 else (0, 0, 0)
        font = fl if size == "large" else fn
        fm   = QtGui.QFontMetrics(font)
        h    = fm.height()
        row_info.append((text, font, fm, h, color))
        total_h += h + LINE_PAD
    total_h += MARGIN - LINE_PAD

    img = QtGui.QImage(img_width, max(total_h, 1), QtGui.QImage.Format_RGBA8888)
    img.fill(QtGui.QColor(0, 0, 0, 0))

    painter = QtGui.QPainter(img)

    y = MARGIN
    for text, font, fm, h, color in row_info:
        painter.setFont(font)
        painter.setPen(QtGui.QColor(int(color[0]), int(color[1]), int(color[2]), 255))
        painter.drawText(MARGIN, y + fm.ascent(), text)
        y += h + LINE_PAD

    painter.end()
    return img, img_width, max(total_h, 1)


def _safe_bbox(node):
    bb = cmds.exactWorldBoundingBox(node)
    if any(abs(v) > 1e10 for v in bb):
        return None
    return bb


def _unlock_default_nodes():
    for node in ("initialShadingGroup", "defaultTextureList1"):
        if cmds.objExists(node):
            try:
                # lockUnpublished=False is needed to unlock compound/internal attrs
                cmds.lockNode(node, lock=False, lockUnpublished=False)
            except Exception:
                try:
                    cmds.lockNode(node, lock=False)
                except Exception:
                    pass
    # API-level unlock of initialShadingGroup.dagSetMembers, which
    # cmds.lockNode alone may not reach in some Maya configurations.
    try:
        import maya.api.OpenMaya as _om2
        if cmds.objExists("initialShadingGroup"):
            _sel = _om2.MSelectionList()
            _sel.add("initialShadingGroup")
            _fn = _om2.MFnDependencyNode(_sel.getDependNode(0))
            _fn.isLocked = False
            _plug = _fn.findPlug("dagSetMembers", False)
            _plug.isLocked = False
    except Exception:
        pass


def _apply_texture_to_plane(plane_name, image_path):
    shader = cmds.shadingNode("lambert", asShader=True, name="reportShader#")
    sg     = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="reportSG#")
    cmds.connectAttr(shader + ".outColor", sg + ".surfaceShader", force=True)

    file_node = cmds.createNode("file", name="reportTex#")
    cmds.setAttr(file_node + ".fileTextureName", image_path, type="string")

    p2d = cmds.shadingNode("place2dTexture", asUtility=True, name="reportP2D#")
    for attr in ["coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV",
                 "stagger", "wrapU", "wrapV", "repeatUV", "offset", "rotateUV",
                 "noiseUV", "vertexUvOne", "vertexUvTwo", "vertexUvThree",
                 "vertexCameraOne"]:
        try:
            cmds.connectAttr(p2d + "." + attr, file_node + "." + attr, force=True)
        except Exception:
            pass
    cmds.connectAttr(p2d + ".outUV",           file_node + ".uv",            force=True)
    cmds.connectAttr(p2d + ".outUvFilterSize",  file_node + ".uvFilterSize",  force=True)
    cmds.connectAttr(file_node + ".outColor",        shader + ".color",        force=True)
    cmds.connectAttr(file_node + ".outTransparency", shader + ".transparency", force=True)

    cmds.sets(plane_name, edit=True, forceElement=sg)


def _find_file_node_on_plane(plane):
    shape = (cmds.listRelatives(plane, shapes=True) or [None])[0]
    if not shape:
        return None
    sgs = cmds.listSets(type=1, o=shape) or []
    if not sgs:
        return None
    shaders = cmds.listConnections(sgs[0] + ".surfaceShader", source=True) or []
    if not shaders:
        return None
    file_nodes = cmds.listConnections(shaders[0] + ".color", source=True, type="file") or []
    return file_nodes[0] if file_nodes else None


def _make_plane(name, img, img_w, img_h, plane_h, image_path):
    plane_w = plane_h * (img_w / float(img_h))
    if not img.save(image_path):
        cmds.warning("Failed to save texture: {}".format(image_path))
        return None
    _unlock_default_nodes()
    # Y-up: plane faces front cam (-Z), normal = (0,0,1) → plane in XY
    # Z-up: plane faces front cam (-Y), normal = (0,1,0) → plane in XZ
    # The axis parameter is processed by the polyPlane history node, so we
    # must create WITH history for it to work correctly, then delete history
    # after the geometry has been evaluated.
    plane_axis = (0, 1, 0) if _up_axis() == "z" else (0, 0, 1)
    plane = cmds.polyPlane(
        name=name, width=plane_w, height=plane_h,
        subdivisionsX=1, subdivisionsY=1, axis=plane_axis,
    )[0]
    cmds.delete(plane, constructionHistory=True)
    _apply_texture_to_plane(plane, image_path)
    return plane


def _update_plane_texture(plane_name, img, image_path):
    if not cmds.objExists(plane_name):
        return False
    file_node = _find_file_node_on_plane(plane_name)
    if not file_node:
        return False
    if not img.save(image_path):
        return False
    cmds.setAttr(file_node + ".fileTextureName", image_path, type="string")
    cmds.dgdirty(file_node)
    return True


def create_texture_plane(fixed_fields, dynamic_rows, deadline_color_ref=None):
    deadline_color = deadline_color_ref[0] if deadline_color_ref else _load_deadline_color()
    _save_settings(fixed_fields, dynamic_rows, deadline_color)

    scene_name = cmds.textField(fixed_fields["scene_name"], q=True, text=True) or "untitled"
    staff_name = cmds.textField(fixed_fields["staff_name"], q=True, text=True)

    zup      = _up_axis() == "z"
    ref_node = "reportGroup1"
    ref_h    = 5.0
    if cmds.objExists(ref_node):
        _rb = _safe_bbox(ref_node)
        if _rb:
            ref_h = (_rb[5] - _rb[2]) if zup else (_rb[4] - _rb[1])

    dyn_lines = []
    for row in dynamic_rows:
        label    = cmds.textField(row["label"], q=True, text=True).strip()
        value    = cmds.textField(row["value"], q=True, text=True).strip()
        color_01 = row.get("color", list(_DEFAULT_ROW_COLOR))
        color_255 = tuple(int(c * 255) for c in color_01)
        if label or value:
            dyn_lines.append(("{} {}".format(label, value).strip(), "normal", color_255))

    deadline_val   = cmds.textField(fixed_fields["deadline"], q=True, text=True).strip()
    dl_color_255   = tuple(int(c * 255) for c in deadline_color)

    header = [(scene_name, "normal", (0, 0, 0))]
    if staff_name:
        header.append((staff_name, "normal", (0, 0, 0)))
    if deadline_val:
        header.append(("Deadline: {}".format(deadline_val), "normal", dl_color_255))
    lines1 = header + dyn_lines

    dr_dir = _dailyreport_dir()

    img1, w1, h1 = _build_image(lines1)
    path1 = os.path.join(dr_dir,  "maya_report_texture1.png").replace("\\", "/")

    img2, w2, h2 = _build_image([("Today",     "large")])
    path2 = os.path.join(dr_dir,  "maya_report_texture2.png").replace("\\", "/")
    plane2_h = ref_h * (h2 / float(h1))

    img3, w3, h3 = _build_image([("Yesterday", "large")])
    path3 = os.path.join(dr_dir,  "maya_report_texture3.png").replace("\\", "/")
    plane3_h = ref_h * (h3 / float(h1))

    for pname, img, img_w, img_h, ph, path in [
        ("reportTextPlane1", img1, w1, h1, ref_h,    path1),
        ("reportTextPlane2", img2, w2, h2, plane2_h, path2),
        ("reportTextPlane3", img3, w3, h3, plane3_h, path3),
    ]:
        if _update_plane_texture(pname, img, path):
            print("Texture updated: {}".format(pname))
        else:
            # If the plane already exists but update failed (e.g. SG lookup missed),
            # delete it first so _make_plane can recreate it with the correct name.
            if cmds.objExists(pname):
                cmds.delete(pname)
            node = _make_plane(pname, img, img_w, img_h, ph, path)
            if node:
                print("Plane created: {}".format(node))

    if cmds.objExists("reportTextPlane3"):
        cmds.hide("reportTextPlane3")
    if cmds.objExists("reportTextPlane2"):
        cmds.showHidden("reportTextPlane2")

    p1 = cmds.ls("reportTextPlane1", type="transform")

    p2 = cmds.ls("reportTextPlane2", type="transform")
    p3 = cmds.ls("reportTextPlane3", type="transform")

    if not p1:
        cmds.warning("reportTextPlane1 not found. Cannot position planes.")
        return

    ref_bbox = _safe_bbox(ref_node)
    if ref_bbox:
        ref_cx   = (ref_bbox[0] + ref_bbox[3]) / 2.0
        base_top = ref_bbox[5] if zup else ref_bbox[4]
    else:
        cmds.warning("reportGroup1 bounding box is invalid. Planes placed above world origin.")
        ref_cx   = 0.0
        base_top = 0.0
    pad = ref_h * 0.02

    bot_idx = 2 if zup else 1  # zmin / ymin
    top_idx = 5 if zup else 4  # zmax / ymax

    def center_above(plane_node, above_top):
        bb = _safe_bbox(plane_node)
        if not bb:
            return above_top
        pcx = (bb[0] + bb[3]) / 2.0
        dv  = (above_top + pad) - bb[bot_idx]
        if zup:
            cmds.move(ref_cx - pcx, 0, dv, plane_node, relative=True)
        else:
            cmds.move(ref_cx - pcx, dv, 0, plane_node, relative=True)
        rb = _safe_bbox(plane_node)
        return (rb[top_idx] if rb else above_top)

    p1_top = center_above(p1[0], base_top) if p1 else base_top

    if p2:
        center_above(p2[0], p1_top)
    if p3 and p2:
        bb2 = _safe_bbox(p2[0])
        bb3 = _safe_bbox(p3[0])
        if bb2 and bb3:
            p2_cx = (bb2[0] + bb2[3]) / 2.0
            p3_cx = (bb3[0] + bb3[3]) / 2.0
            if zup:
                cmds.move(p2_cx - p3_cx, 0, bb2[bot_idx] - bb3[bot_idx], p3[0], relative=True)
            else:
                cmds.move(p2_cx - p3_cx, bb2[bot_idx] - bb3[bot_idx], 0, p3[0], relative=True)
    elif p3:
        center_above(p3[0], p1_top)

    cmds.select([n[0] for n in [p1, p2, p3] if n])
    print("Generate Text Plane complete: reportTextPlane1/2/3")


# ---------------------------------------------------------------------------
# Shared dailyreport directory
# ---------------------------------------------------------------------------

def _dailyreport_dir():
    proj = (cmds.workspace(q=True, rootDirectory=True) or "").rstrip("/\\").replace("\\", "/")
    if not proj:
        proj = cmds.internalVar(userScriptDir=True).rstrip("/\\").replace("\\", "/")
    dr_dir = proj + "/dailyreport"
    if not os.path.exists(dr_dir):
        os.makedirs(dr_dir)
    return dr_dir


# ---------------------------------------------------------------------------
# PrintScreen capture
# ---------------------------------------------------------------------------

def _show_capture_result_dialog(entries):
    try:
        from PySide2 import QtWidgets, QtCore
    except ImportError:
        from PySide6 import QtWidgets, QtCore

    import maya.OpenMayaUI as omui
    try:
        from shiboken2 import wrapInstance
    except ImportError:
        from shiboken6 import wrapInstance

    try:
        _HLine  = QtWidgets.QFrame.Shape.HLine
        _Sunken = QtWidgets.QFrame.Shadow.Sunken
        _Expand = QtWidgets.QSizePolicy.Policy.Expanding
        _Prefer = QtWidgets.QSizePolicy.Policy.Preferred
    except AttributeError:
        _HLine  = QtWidgets.QFrame.HLine
        _Sunken = QtWidgets.QFrame.Sunken
        _Expand = QtWidgets.QSizePolicy.Expanding
        _Prefer = QtWidgets.QSizePolicy.Preferred

    ptr    = omui.MQtUtil.mainWindow()
    parent = wrapInstance(int(ptr), QtWidgets.QWidget)

    dlg = QtWidgets.QDialog(parent)
    dlg.setWindowTitle("Capture Saved")
    dlg.setMinimumWidth(560)

    root_layout = QtWidgets.QVBoxLayout(dlg)
    root_layout.setSpacing(8)
    root_layout.setContentsMargins(12, 12, 12, 12)

    grid = QtWidgets.QGridLayout()
    grid.setSpacing(6)
    grid.setColumnStretch(1, 1)

    row_idx = 0
    for label, path in entries:
        if not path:
            continue

        lbl = QtWidgets.QLabel("<b>{}</b>".format(label))
        lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

        path_lbl = QtWidgets.QLabel(path)
        path_lbl.setWordWrap(False)
        path_lbl.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        path_lbl.setToolTip(path)
        path_lbl.setSizePolicy(_Expand, _Prefer)

        open_btn = QtWidgets.QPushButton("Open Folder")
        open_btn.setFixedWidth(90)

        def _make_opener(p):
            def _open():
                folder = os.path.dirname(p).replace("/", "\\")
                os.startfile(folder)
            return _open

        open_btn.clicked.connect(_make_opener(path))

        grid.addWidget(lbl,      row_idx, 0)
        grid.addWidget(path_lbl, row_idx, 1)
        grid.addWidget(open_btn, row_idx, 2)
        row_idx += 1

    root_layout.addLayout(grid)

    sep = QtWidgets.QFrame()
    sep.setFrameShape(_HLine)
    sep.setFrameShadow(_Sunken)
    root_layout.addWidget(sep)

    ok_btn = QtWidgets.QPushButton("OK")
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dlg.accept)
    root_layout.addWidget(ok_btn, alignment=QtCore.Qt.AlignRight)

    _exec = getattr(dlg, "exec", None) or dlg.exec_
    _exec()


def capture_report(fixed_fields, ref_img_field=None, uv_capture_path=None, combined_dir=None,
                   composite_tex=True, composite_uv=True):
    scene_name = cmds.textField(fixed_fields["scene_name"], q=True, text=True) or "untitled"
    today_str  = datetime.date.today().strftime("%Y%m%d")
    basename   = "dailyreport_{}_{}".format(scene_name, today_str)

    dr_dir     = _dailyreport_dir()
    final_path = os.path.join(dr_dir, basename + ".png").replace("\\", "/")

    nodes = []
    for pattern in ("reportGroup*", "reportTextPlane*"):
        nodes.extend(cmds.ls(pattern, type="transform") or [])

    if not nodes:
        cmds.confirmDialog(
            title="Error",
            message="No reportGroup or reportTextPlane found.",
            button=["OK"],
        )
        return

    zup  = _up_axis() == "z"
    xmin = vmin =  float("inf")
    xmax = vmax = -float("inf")
    for node in nodes:
        bb = cmds.exactWorldBoundingBox(node)
        xmin = min(xmin, bb[0]); xmax = max(xmax, bb[3])
        if zup:
            vmin = min(vmin, bb[2]); vmax = max(vmax, bb[5])
        else:
            vmin = min(vmin, bb[1]); vmax = max(vmax, bb[4])

    cv = (vmin + vmax) / 2.0

    cam     = "front"
    h_ap    = cmds.camera(cam, q=True, horizontalFilmAperture=True)
    v_ap    = cmds.camera(cam, q=True, verticalFilmAperture=True)
    film_ar = h_ap / v_ap

    img_w   = 1920
    img_h   = int(img_w / film_ar)

    LEFT_PAD  = 0.03   # left margin: 3% of content width
    V_PAD     = 0.055  # top/bottom margin: 5.5% of content height (unchanged)

    content_w   = xmax - xmin
    content_h   = vmax - vmin
    left_margin = content_w * LEFT_PAD

    # orth_w driven by vertical fit; must also fit content + left margin
    orth_w_v = content_h * (1.0 + V_PAD * 2) * film_ar
    orth_w   = max(orth_w_v, content_w + left_margin)

    # Left-align: place content just to the right of the left margin
    cam_x = xmin - left_margin + orth_w / 2.0

    cam_t_orig  = cmds.xform(cam, q=True, worldSpace=True, translation=True)
    orth_w_orig = cmds.camera(cam, q=True, orthographicWidth=True)

    if zup:
        cmds.xform(cam, worldSpace=True, translation=(cam_x, cam_t_orig[1], cv))
    else:
        cmds.xform(cam, worldSpace=True, translation=(cam_x, cv, cam_t_orig[2]))
    cmds.camera(cam, e=True, orthographicWidth=orth_w)

    panel = cmds.getPanel(withFocus=True)
    if cmds.getPanel(typeOf=panel) != "modelPanel":
        panels = cmds.getPanel(type="modelPanel") or []
        panel  = panels[0] if panels else None

    if panel is None:
        cmds.xform(cam, worldSpace=True, translation=cam_t_orig)
        cmds.camera(cam, e=True, orthographicWidth=orth_w_orig)
        cmds.confirmDialog(title="Error", message="No model panel found.", button=["OK"])
        return

    orig_cam  = cmds.modelEditor(panel, q=True, camera=True)
    orig_grid = cmds.modelEditor(panel, q=True, grid=True)
    frame     = int(cmds.currentTime(q=True))

    _pw_active = [False]
    try:
        cmds.modelEditor(panel, e=True, camera=cam)
        cmds.modelEditor(panel, e=True, grid=False)
        cmds.progressWindow(title="PrintScreen", progress=0, status="準備中...",
                            isInterruptable=False, maxValue=100)
        _pw_active[0] = True
        cmds.refresh()

        def _prog(value, status):
            cmds.progressWindow(edit=True, progress=value, status=status)
            cmds.refresh()

        def playblast_to(path, tmp_name):
            import glob as _glob
            tmp = os.path.join(tempfile.gettempdir(), tmp_name).replace("\\", "/")
            cmds.playblast(
                frame=[frame], format="image", compression="png",
                filename=tmp, widthHeight=(img_w, img_h),
                percent=100, viewer=False, showOrnaments=False, forceOverwrite=True,
            )
            # Maya's frame-number suffix format varies (negative frames get a
            # minus sign, making "{:04d}".format(frame) unreliable). Use glob
            # to find whatever file Maya actually wrote.
            matches = _glob.glob(tmp.replace("/", os.sep) + ".*.png")
            if not matches:
                raise RuntimeError("Playblast output not found: {}*.png".format(tmp))
            shutil.move(matches[0], path)

        now_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dr_dir  = _dailyreport_dir()
        dr_td   = os.path.join(dr_dir, "dailyreport_{}_{}_td.png".format(
            scene_name, now_str)).replace("\\", "/")
        dr_yd   = os.path.join(dr_dir, "dailyreport_{}_{}_yd.png".format(
            scene_name, now_str)).replace("\\", "/")

        p2 = "reportTextPlane2"
        p3 = "reportTextPlane3"
        p2_exists = cmds.objExists(p2)
        p3_exists = cmds.objExists(p3)
        p2_vis_orig = cmds.getAttr(p2 + ".visibility") if p2_exists else None
        p3_vis_orig = cmds.getAttr(p3 + ".visibility") if p3_exists else None

        try:
            if p2_exists: cmds.showHidden(p2)
            if p3_exists: cmds.hide(p3)
            cmds.refresh()
            _prog(10, "Today をキャプチャ中...")
            playblast_to(final_path, "maya_report_capture_td")
            _prog(40, "テクスチャを合成中 (Today)...")
            _uv_arg = uv_capture_path if composite_uv else None
            if composite_tex or composite_uv:
                _composite_textures_on_image(final_path, uv_capture_path=_uv_arg,
                                             include_tex=composite_tex)
            shutil.copy2(final_path, dr_td)

            if p2_exists: cmds.hide(p2)
            if p3_exists: cmds.showHidden(p3)
            cmds.refresh()
            _prog(55, "Yesterday をキャプチャ中...")
            playblast_to(dr_yd, "maya_report_capture_yd")
            _prog(82, "テクスチャを合成中 (Yesterday)...")
            if composite_tex or composite_uv:
                _composite_textures_on_image(dr_yd, uv_capture_path=_uv_arg,
                                             include_tex=composite_tex)
        finally:
            if p2_exists:
                (cmds.showHidden if p2_vis_orig else cmds.hide)(p2)
            if p3_exists:
                (cmds.showHidden if p3_vis_orig else cmds.hide)(p3)

        _prog(88, "参照画像を準備中...")
        ref_tmp_path = None
        if ref_img_field and cmds.textField(ref_img_field, exists=True):
            ref_src = cmds.textField(ref_img_field, q=True, text=True).strip()
            if ref_src and os.path.isfile(ref_src):
                ref_tmp_path = _prepare_reference_image(ref_src)

        _prog(93, "Combined 画像を生成中...")
        prev_report_path = _find_prev_report(dr_dir, scene_name)
        combined_path = None
        try:
            today_img = QtGui.QImage(dr_td)
            ref_img   = QtGui.QImage(ref_tmp_path) if ref_tmp_path else None
            prev_img  = QtGui.QImage(prev_report_path) if prev_report_path else None

            parts = [img for img in [ref_img, today_img, prev_img]
                     if img is not None and not img.isNull()]

            width      = max(p.width()  for p in parts) if parts else today_img.width()
            combined_h = sum(p.height() for p in parts) if parts else today_img.height()

            combined = QtGui.QImage(width, combined_h, QtGui.QImage.Format_RGBA8888)
            combined.fill(QtGui.QColor(0x5c, 0x5c, 0x5c, 255))
            painter  = QtGui.QPainter(combined)
            y_offset = 0
            for part in parts:
                painter.drawImage(0, y_offset, part)
                y_offset += part.height()
            painter.end()
            today_str_disp = datetime.date.today().strftime("%Y%m%d")
            combined_save_dir = (
                combined_dir.strip()
                if combined_dir and os.path.isdir(combined_dir.strip())
                else dr_dir
            )
            combined_path  = os.path.join(
                combined_save_dir,
                "dailyreport_{}_combined_{}.png".format(scene_name, today_str_disp),
            ).replace("\\", "/")
            if not combined.save(combined_path):
                cmds.warning("Failed to save combined report.")
                combined_path = None
            else:
                print("Combined report saved: {}".format(combined_path))
        except Exception as ce:
            cmds.warning("Combine failed: {}".format(str(ce)))

        _prog(100, "完了")
        cmds.progressWindow(endProgress=True)
        _pw_active[0] = False

        print("Capture complete: {}".format(final_path))
        _show_capture_result_dialog([
            ("Saved:",       final_path),
            ("Backup (td):", dr_td),
            ("Backup (yd):", dr_yd),
            ("Combined:",    combined_path),
        ])
    except Exception as e:
        cmds.confirmDialog(title="Error", message=str(e), button=["OK"])
    finally:
        if _pw_active[0]:
            cmds.progressWindow(endProgress=True)
        cmds.modelEditor(panel, e=True, camera=orig_cam)
        cmds.modelEditor(panel, e=True, grid=orig_grid)
        cmds.xform(cam, worldSpace=True, translation=cam_t_orig)
        cmds.camera(cam, e=True, orthographicWidth=orth_w_orig)


# ---------------------------------------------------------------------------
# Calendar date picker popup
# ---------------------------------------------------------------------------

_date_picker_popup = [None]
_DATE_RE = __import__("re").compile(r"\d{4}/\d{2}/\d{2}")


def _install_date_click_filter(field_name):
    import maya.OpenMayaUI as omui
    try:
        from shiboken2 import wrapInstance
    except ImportError:
        from shiboken6 import wrapInstance
    try:
        from PySide2 import QtWidgets, QtCore
    except ImportError:
        from PySide6 import QtWidgets, QtCore

    try:
        _MouseRelease = QtCore.QEvent.Type.MouseButtonRelease
    except AttributeError:
        _MouseRelease = QtCore.QEvent.MouseButtonRelease

    class _Filter(QtCore.QObject):
        def __init__(self, fname, parent=None):
            super(_Filter, self).__init__(parent)
            self._fname = fname

        def eventFilter(self, obj, event):
            if (event.type() == _MouseRelease and
                    event.button() == QtCore.Qt.LeftButton):
                QtCore.QTimer.singleShot(0, self._on_click)
            return False

        def _on_click(self):
            try:
                pos = cmds.textField(self._fname, q=True, insertionPosition=True)
                _show_date_picker(self._fname, cursor_pos=pos)
            except Exception:
                pass

    ptr = omui.MQtUtil.findControl(field_name)
    if not ptr:
        return None
    widget = wrapInstance(int(ptr), QtWidgets.QWidget)
    filt   = _Filter(field_name, widget)
    widget.installEventFilter(filt)
    return filt


def _show_date_picker(field, cursor_pos=None):
    if _date_picker_popup[0] is not None:
        try:
            _date_picker_popup[0].close()
        except Exception:
            pass
        _date_picker_popup[0] = None

    text = cmds.textField(field, q=True, text=True)
    matches = list(_DATE_RE.finditer(text))
    if not matches:
        return

    try:
        from PySide2 import QtWidgets, QtCore, QtGui as _PQG
    except ImportError:
        from PySide6 import QtWidgets, QtCore, QtGui as _PQG

    def _open_calendar(start, end, date_str):
        year, month, day = [int(x) for x in date_str.split("/")]

        cal_popup = QtWidgets.QWidget(None, QtCore.Qt.Popup)
        cal_popup.setAttribute(QtCore.Qt.WA_DeleteOnClose)

        cal = QtWidgets.QCalendarWidget(cal_popup)
        cal.setSelectedDate(QtCore.QDate(year, month, day))
        cal.setGridVisible(True)
        try:
            _NoVH = QtWidgets.QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        except AttributeError:
            _NoVH = QtWidgets.QCalendarWidget.NoVerticalHeader
        cal.setVerticalHeaderFormat(_NoVH)

        add_late_btn = QtWidgets.QPushButton("[add late]")

        v = QtWidgets.QVBoxLayout(cal_popup)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(2)
        v.addWidget(cal)
        v.addWidget(add_late_btn)
        cal_popup.adjustSize()

        cpos = _PQG.QCursor.pos()
        cpos.setY(cpos.y() + 20)
        cal_popup.move(cpos)

        _date_picker_popup[0] = cal_popup

        def on_activated(date):
            new_date = date.toString("yyyy/MM/dd")
            cur = cmds.textField(field, q=True, text=True)
            cmds.textField(field, e=True, text=cur[:start] + new_date + cur[end:])
            cal_popup.close()

        def on_add_late():
            new_date = cal.selectedDate().toString("yyyy/MM/dd")
            cur = cmds.textField(field, q=True, text=True)
            cmds.textField(field, e=True, text=cur + " (late {})".format(new_date))
            cal_popup.close()

        def on_destroyed():
            _date_picker_popup[0] = None

        cal.activated.connect(on_activated)
        add_late_btn.clicked.connect(on_add_late)
        cal_popup.destroyed.connect(on_destroyed)
        cal_popup.show()

    if cursor_pos is not None:
        for m in matches:
            if m.start() <= cursor_pos <= m.end():
                _open_calendar(m.start(), m.end(), m.group(0))
                return
        return  # cursor was not on any date

    if len(matches) == 1:
        m = matches[0]
        _open_calendar(m.start(), m.end(), m.group(0))
        return

    selector = QtWidgets.QWidget(None, QtCore.Qt.Popup)
    selector.setAttribute(QtCore.Qt.WA_DeleteOnClose)

    v = QtWidgets.QVBoxLayout(selector)
    v.setContentsMargins(6, 6, 6, 6)
    v.setSpacing(3)
    v.addWidget(QtWidgets.QLabel("Select date to edit:"))

    _date_picker_popup[0] = selector

    def _make_handler(start, end, date_str):
        def handler():
            selector.close()
            _open_calendar(start, end, date_str)
        return handler

    for i, m in enumerate(matches):
        btn = QtWidgets.QPushButton("Date {}: {}".format(i + 1, m.group(0)))
        btn.clicked.connect(_make_handler(m.start(), m.end(), m.group(0)))
        v.addWidget(btn)

    selector.adjustSize()
    cpos = _PQG.QCursor.pos()
    cpos.setY(cpos.y() + 20)
    selector.move(cpos)

    def on_selector_destroyed():
        _date_picker_popup[0] = None

    selector.destroyed.connect(on_selector_destroyed)
    selector.show()


# ---------------------------------------------------------------------------
# Angle selector (chip drag-and-drop)
# ---------------------------------------------------------------------------

def _build_angle_selector(parent_qt, initial_rows, initial_inactive, on_change=None):
    try:
        from PySide2 import QtWidgets, QtCore, QtGui as _QG
    except ImportError:
        from PySide6 import QtWidgets, QtCore, QtGui as _QG

    CHIP_H   = 22
    ROW_H    = CHIP_H + 8       # active row height (chip + v-padding)
    FLOW_H   = ROW_H * 3        # inactive flow area: 3 rows minimum

    state = {
        "rows":     [list(r) for r in initial_rows],
        "inactive": list(initial_inactive),
    }

    # ------------------------------------------------------------------ chip
    class AngleChip(QtWidgets.QFrame):
        def __init__(self, angle, on_remove, parent=None):
            super(AngleChip, self).__init__(parent)
            self.angle     = angle
            self._drag_pos = None
            self.setFixedHeight(CHIP_H)
            self.setCursor(QtCore.Qt.OpenHandCursor)
            self.setStyleSheet(
                "QFrame{background:#555;border-radius:4px;}"
                "QFrame:hover{background:#666;}"
            )
            hl = QtWidgets.QHBoxLayout(self)
            hl.setContentsMargins(7, 0, 2, 0)
            hl.setSpacing(1)
            lbl = QtWidgets.QLabel("{}°".format(angle))
            lbl.setStyleSheet("color:#ddd;font-size:11px;")
            hl.addWidget(lbl)
            xb = QtWidgets.QPushButton("×")
            xb.setFixedSize(14, 14)
            xb.setStyleSheet(
                "QPushButton{background:transparent;color:#888;border:none;font-size:10px;}"
                "QPushButton:hover{color:#fff;}"
            )
            xb.clicked.connect(lambda: on_remove(angle))
            hl.addWidget(xb)
            self.adjustSize()

        def mousePressEvent(self, ev):
            if ev.button() == QtCore.Qt.LeftButton:
                self._drag_pos = ev.pos()
            super(AngleChip, self).mousePressEvent(ev)

        def mouseMoveEvent(self, ev):
            if self._drag_pos and ev.buttons() & QtCore.Qt.LeftButton:
                if ((ev.pos() - self._drag_pos).manhattanLength()
                        >= QtWidgets.QApplication.startDragDistance()):
                    self._begin_drag()
            super(AngleChip, self).mouseMoveEvent(ev)

        def _begin_drag(self):
            self.setCursor(QtCore.Qt.ClosedHandCursor)
            drag = _QG.QDrag(self)
            mime = QtCore.QMimeData()
            mime.setText(str(self.angle))
            drag.setMimeData(mime)
            drag.setPixmap(self.grab())
            drag.setHotSpot(self.rect().center())
            _exec = getattr(drag, "exec", None) or drag.exec_
            _exec(QtCore.Qt.MoveAction)
            self.setCursor(QtCore.Qt.OpenHandCursor)
            self._drag_pos = None

    # ------------------------------------------------- fixed 0° chip (row 1)
    class FixedChip(QtWidgets.QFrame):
        def __init__(self, parent=None):
            super(FixedChip, self).__init__(parent)
            self.setFixedHeight(CHIP_H)
            self.setStyleSheet(
                "QFrame{background:#303030;border-radius:4px;border:1px solid #444;}"
            )
            hl = QtWidgets.QHBoxLayout(self)
            hl.setContentsMargins(10, 0, 10, 0)
            hl.setSpacing(0)
            lbl = QtWidgets.QLabel("0°")
            lbl.setStyleSheet("color:#555;font-size:11px;")
            hl.addWidget(lbl)
            self.adjustSize()

    # ------------------------------------------------------ active chip row
    class ChipRow(QtWidgets.QWidget):
        def __init__(self, row_idx, selector, fixed_front=False, parent=None):
            super(ChipRow, self).__init__(parent)
            self.row_idx      = row_idx
            self._selector    = selector
            self._fixed_front = fixed_front
            self.setAcceptDrops(True)
            self.setMinimumHeight(ROW_H)
            hl = QtWidgets.QHBoxLayout(self)
            hl.setContentsMargins(4, 2, 4, 2)
            hl.setSpacing(4)
            hl.addStretch()
            self._is_empty = True
            self._set_bg(False)

        def _set_bg(self, highlight):
            if highlight:
                c = "#3d5a3d"
            elif self._is_empty:
                c = "#252525"
            else:
                c = "#323232"
            self.setStyleSheet("QWidget{{background:{};border-radius:3px;}}".format(c))

        def dragEnterEvent(self, ev):
            if ev.mimeData().hasText():
                self._set_bg(True)
                ev.acceptProposedAction()

        def dragLeaveEvent(self, ev):
            self._set_bg(False)
            super(ChipRow, self).dragLeaveEvent(ev)

        def _insert_idx_for(self, drop_x):
            lay = self.layout()
            chips = []
            for i in range(lay.count()):
                item = lay.itemAt(i)
                w = item.widget() if item else None
                if isinstance(w, AngleChip):
                    chips.append(w)
            for i, chip in enumerate(chips):
                if drop_x < chip.geometry().x() + chip.geometry().width() // 2:
                    return i
            return len(chips)

        def dropEvent(self, ev):
            self._set_bg(False)
            if ev.mimeData().hasText():
                angle = int(ev.mimeData().text())
                ri = self.row_idx
                idx = self._insert_idx_for(ev.pos().x())
                QtCore.QTimer.singleShot(
                    0, lambda: self._selector.move_to(angle, ri, False, idx)
                )
                ev.acceptProposedAction()

        def set_chips(self, angles, on_remove):
            self._is_empty = len(angles) == 0 and not self._fixed_front
            lay = self.layout()
            while lay.count() > 1:
                item = lay.takeAt(0)
                w = item.widget()
                if w:
                    w.deleteLater()
            insert_pos = 0
            if self._fixed_front:
                lay.insertWidget(0, FixedChip())
                insert_pos = 1
            if angles:
                for i, a in enumerate(angles):
                    lay.insertWidget(insert_pos + i, AngleChip(a, on_remove))
            elif not self._fixed_front:
                ph = QtWidgets.QLabel("row {}  — drop here".format(self.row_idx + 1))
                ph.setStyleSheet("color:#484848;font-size:9px;font-style:italic;padding-left:4px;")
                lay.insertWidget(0, ph)
            self._set_bg(False)

    # ---------------------------------------- inactive flow drop zone
    class InactiveFlow(QtWidgets.QWidget):
        """Wrapping (flow) container for inactive chips, accepts drops."""

        def __init__(self, drop_cb, parent=None):
            super(InactiveFlow, self).__init__(parent)
            self._drop_cb  = drop_cb
            self._chips    = []
            self._spacing  = 4
            self._margin   = 4
            self.setAcceptDrops(True)
            self.setMinimumHeight(FLOW_H)
            self._set_bg(False)

        def _set_bg(self, highlight):
            c = "#3d5a3d" if highlight else "#323232"
            self.setStyleSheet("QWidget{{background:{};border-radius:3px;}}".format(c))

        def set_chips(self, angles, on_remove):
            for w in self._chips:
                w.setParent(None)
                w.deleteLater()
            self._chips = []
            for a in angles:
                chip = AngleChip(a, on_remove, self)
                chip.show()
                self._chips.append(chip)
            self._relayout()

        def _relayout(self):
            m  = self._margin
            sp = self._spacing
            x, y = m, m
            rh   = 0
            lim  = max(self.width() - m, 1)
            for chip in self._chips:
                chip.adjustSize()
                ww = chip.sizeHint().width()
                wh = max(chip.sizeHint().height(), CHIP_H)
                if x + ww > lim and x > m:
                    x = m
                    y += rh + sp
                    rh = 0
                chip.setGeometry(x, y, ww, wh)
                x += ww + sp
                rh = max(rh, wh)

        def resizeEvent(self, ev):
            super(InactiveFlow, self).resizeEvent(ev)
            self._relayout()

        def dragEnterEvent(self, ev):
            if ev.mimeData().hasText():
                self._set_bg(True)
                ev.acceptProposedAction()

        def dragLeaveEvent(self, ev):
            self._set_bg(False)
            super(InactiveFlow, self).dragLeaveEvent(ev)

        def _insert_idx_for(self, pos):
            px, py = pos.x(), pos.y()
            for i, chip in enumerate(self._chips):
                geo = chip.geometry()
                if py < geo.y():
                    return i
                if py <= geo.y() + geo.height() and px < geo.x() + geo.width() // 2:
                    return i
            return len(self._chips)

        def dropEvent(self, ev):
            self._set_bg(False)
            if ev.mimeData().hasText():
                angle = int(ev.mimeData().text())
                idx = self._insert_idx_for(ev.pos())
                QtCore.QTimer.singleShot(0, lambda: self._drop_cb(angle, idx))
                ev.acceptProposedAction()

    # ----------------------------------------------------------- main widget
    class AngleSelector(QtWidgets.QWidget):
        def __init__(self, parent=None):
            super(AngleSelector, self).__init__(parent)
            self._rows = [list(r) for r in state["rows"]]
            while len(self._rows) < 3:
                self._rows.append([])
            self._rows = self._rows[:3]
            self._inactive      = list(state["inactive"])
            self._row_widgets   = []
            self._inactive_flow = None
            self._upper_layout  = None
            self._init_ui()

        def _init_ui(self):
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(0, 0, 0, 0)
            root.setSpacing(3)

            # side-by-side: active (left 50%) | inactive (right 50%)
            sides = QtWidgets.QHBoxLayout()
            sides.setContentsMargins(0, 0, 0, 0)
            sides.setSpacing(4)

            # ---- left column: active ----
            left_col = QtWidgets.QVBoxLayout()
            left_col.setContentsMargins(0, 0, 0, 0)
            left_col.setSpacing(2)

            lbl_active = QtWidgets.QLabel("Active")
            lbl_active.setStyleSheet("color:#bbb;font-size:10px;")
            left_col.addWidget(lbl_active)

            upper_box = QtWidgets.QWidget()
            upper_box.setStyleSheet("background:#282828;border-radius:4px;")
            upper_box.setFixedHeight(ROW_H * 3 + 14)  # 3 rows + margins + spacing
            self._upper_layout = QtWidgets.QVBoxLayout(upper_box)
            self._upper_layout.setContentsMargins(4, 4, 4, 4)
            self._upper_layout.setSpacing(3)
            left_col.addWidget(upper_box)
            sides.addLayout(left_col, 1)

            # ---- right column: inactive ----
            right_col = QtWidgets.QVBoxLayout()
            right_col.setContentsMargins(0, 0, 0, 0)
            right_col.setSpacing(2)

            lbl_inactive = QtWidgets.QLabel("excluded")
            lbl_inactive.setStyleSheet("color:#888;font-size:10px;")
            right_col.addWidget(lbl_inactive)

            lower_box = QtWidgets.QWidget()
            lower_box.setStyleSheet("background:#282828;border-radius:4px;")
            lower_box.setFixedHeight(ROW_H * 3 + 14)
            lower_vl = QtWidgets.QVBoxLayout(lower_box)
            lower_vl.setContentsMargins(4, 4, 4, 4)
            self._inactive_flow = InactiveFlow(
                drop_cb=lambda angle, idx: self.move_to(angle, -1, True, idx)
            )
            lower_vl.addWidget(self._inactive_flow)
            right_col.addWidget(lower_box)
            sides.addLayout(right_col, 1)

            root.addLayout(sides)
            self._rebuild()

        def _rebuild(self):
            for rw in self._row_widgets:
                rw.setParent(None)
                rw.deleteLater()
            self._row_widgets = []

            # always keep exactly 3 rows
            while len(self._rows) < 3:
                self._rows.append([])
            self._rows = self._rows[:3]

            for i, row in enumerate(self._rows):
                rw = ChipRow(i, self, fixed_front=(i == 0))
                rw.set_chips(row, self._deactivate)
                self._upper_layout.addWidget(rw)
                self._row_widgets.append(rw)

            self._inactive_flow.set_chips(self._inactive, self._activate)

            state["rows"]     = [list(r) for r in self._rows]
            state["inactive"] = list(self._inactive)
            if on_change:
                on_change(state["rows"], state["inactive"])

        def _deactivate(self, angle):
            for row in self._rows:
                if angle in row:
                    row.remove(angle)
            if angle not in self._inactive:
                self._inactive.append(angle)
            QtCore.QTimer.singleShot(0, self._rebuild)

        def _activate(self, angle):
            if angle in self._inactive:
                self._inactive.remove(angle)
            if angle not in [a for r in self._rows for a in r]:
                self._rows[0].append(angle)
            QtCore.QTimer.singleShot(0, self._rebuild)

        def move_to(self, angle, target_row, is_inactive, insert_idx=None):
            orig_row_pos = None
            for ri, row in enumerate(self._rows):
                if angle in row:
                    if not is_inactive and ri == target_row and insert_idx is not None:
                        orig_row_pos = row.index(angle)
                    row.remove(angle)
            orig_inactive_pos = None
            if angle in self._inactive:
                if is_inactive and insert_idx is not None:
                    orig_inactive_pos = self._inactive.index(angle)
                self._inactive.remove(angle)
            if is_inactive:
                if angle not in self._inactive:
                    if insert_idx is not None:
                        if orig_inactive_pos is not None and orig_inactive_pos < insert_idx:
                            insert_idx -= 1
                        insert_idx = max(0, min(insert_idx, len(self._inactive)))
                        self._inactive.insert(insert_idx, angle)
                    else:
                        self._inactive.append(angle)
            else:
                target_row = max(0, min(target_row, 2))
                if angle not in self._rows[target_row]:
                    if insert_idx is not None:
                        if orig_row_pos is not None and orig_row_pos < insert_idx:
                            insert_idx -= 1
                        insert_idx = max(0, min(insert_idx, len(self._rows[target_row])))
                        self._rows[target_row].insert(insert_idx, angle)
                    else:
                        self._rows[target_row].append(angle)
            self._rebuild()

    # label(16) + spacing(2) + upper_box(ROW_H*3+14) + root margins
    _min_h = 16 + 2 + (ROW_H * 3 + 14)
    widget = AngleSelector(parent_qt)
    widget.setMinimumHeight(_min_h)
    return widget


# ---------------------------------------------------------------------------
# Help window
# ---------------------------------------------------------------------------

_HELP_TEXT_EN = """\
■ Create
  Select objects and click Create to place duplicate groups at the checked angles.
  The original objects are hidden and textures are auto-collected.

■ Open UV Editor / Capture
  Opens the UV Editor. Click Capture and drag on screen to capture a region.
  The captured image appears as a thumbnail; click it to view full size.

■ Report Text
  - Scene Name / Staff Name : Names written into the report.
  - Deadline : Enter the deadline. Click "..." to pick a date from a calendar.
  - Dynamic rows : Add/edit progress lines freely.
      Color button  : Change the text color for that row.
      "..." button  : Open a calendar to edit a date in the value field.
      "+" / "-"     : Insert / remove a row.
      Multiple yyyy/MM/dd dates in one field: a chooser selects which to edit.
      "(late yyyy/MM/dd)" can be appended via the [add late] button in the calendar.
  - Reset : Restores all rows to their default values.

■ Generate Text Plane
  Builds text textures from Report Text and places
  reportTextPlane1/2/3 (Today/Yesterday) in the scene.

■ Reference Image (optional)
  Specify a reference image for comparison.
  It is composited into the combined image at PrintScreen time.

■ Save Directory
  Folder where the combined report image is saved.
  Defaults to the current Maya project root.

■ PrintScreen
  Captures the report groups using the front camera.
  - Textures are auto-composited into the top-right corner.
  - Saves Today (td) and Yesterday (yd) versions.
  - Also creates a combined image: Reference + Today + previous day report.
  - Main save location: same folder as the scene file.
"""

_HELP_TEXT_JP = """\
■ Create
  オブジェクトを選択して Create を押すと、チェックした角度に複製グループを配置します。
  元のオブジェクトは非表示になり、テクスチャが自動収集されます。

■ Open UV Editor / Capture
  UV エディタを開きます。Capture ボタンで画面をドラッグして範囲撮影します。
  キャプチャ画像はサムネイルに表示され、クリックで全画面確認できます。

■ Report Text
  - Scene Name / Staff Name : レポートに記載する名前を入力。
  - Deadline : 期日を入力。右の「...」でカレンダーから日付選択が可能。
  - 動的行 : 進捗テキストを自由に追加できます。
      カラーボタン   : 行テキストの色を変更。
      「...」ボタン  : 値フィールド内の日付をカレンダーで編集。
      「+」/ 「-」   : 行の追加 / 削除。
      1 フィールドに yyyy/MM/dd が複数ある場合、編集する日付を選択できます。
      カレンダーの [add late] ボタンで "(late yyyy/MM/dd)" を末尾に追記できます。
  - Reset : 行を初期値に戻します。

■ Generate Text Plane
  Report Text をもとに文字テクスチャを生成し、
  reportTextPlane1/2/3 (Today/Yesterday) としてシーンに配置します。

■ Reference Image (任意)
  比較用の参照画像を指定します。
  PrintScreen 時に combined 画像へ合成されます。

■ Save Directory
  combined レポート画像の保存先フォルダ。
  デフォルトは Maya プロジェクトのルートフォルダ。

■ PrintScreen
  front カメラ視点でレポートグループをキャプチャします。
  - テクスチャ画像を右上に自動合成。
  - Today(td) / Yesterday(yd) の 2 パターンを保存。
  - 参照画像 + Today + 前日レポートを縦連結した combined 画像も生成。
  - メイン保存先 : シーンファイルと同じフォルダ。
"""

_HELP_WINDOW = "mayaReportMakerHelpWindow"


def _show_help():
    if cmds.window(_HELP_WINDOW, exists=True):
        cmds.deleteUI(_HELP_WINDOW)
    lang = _get_lang()
    if lang == "JP":
        win_title    = "Maya Report Maker — 使用方法"
        header_label = "Maya Report Maker  使用方法"
        close_label  = "閉じる"
        text         = _HELP_TEXT_JP
    else:
        win_title    = "Maya Report Maker — Help"
        header_label = "Maya Report Maker  How to Use"
        close_label  = "Close"
        text         = _HELP_TEXT_EN
    win = cmds.window(_HELP_WINDOW, title=win_title,
                      widthHeight=(500, 600), resizeToFitChildren=False)
    cmds.scrollLayout(horizontalScrollBarThickness=0, verticalScrollBarThickness=14)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4, columnOffset=("both", 12))
    cmds.text(label=header_label, height=28, font="boldLabelFont", align="left")
    cmds.separator(height=8)
    for line in text.split("\n"):
        cmds.text(label=line, align="left", height=18)
    cmds.separator(height=8)
    cmds.button(label=close_label, height=28, command=lambda _: cmds.deleteUI(_HELP_WINDOW))
    cmds.setParent("..")
    cmds.showWindow(win)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

def show():
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)

    scene_path = cmds.file(q=True, sn=True) or ""
    scene_name = os.path.splitext(os.path.basename(scene_path))[0] if scene_path else "untitled"

    window = cmds.window(
        WINDOW_NAME,
        title=WINDOW_TITLE,
        widthHeight=(480, 600),
        resizeToFitChildren=True,
    )

    outer = cmds.columnLayout(adjustableColumn=True, rowSpacing=4, columnOffset=("both", 10))
    lang_btn_ref = [None]
    cmds.rowLayout(numberOfColumns=3, adjustableColumn=1,
                   columnAlign3=("left", "right", "right"), columnOffset3=(0, 4, 4))
    cmds.text(label=WINDOW_TITLE, height=30, font="boldLabelFont")
    lang_btn_ref[0] = cmds.button(label=_get_lang(), width=28, height=28)
    cmds.button(label="?", width=28, height=28, command=lambda _: _show_help())
    cmds.setParent("..")

    cmds.separator(height=10)

    _uv_info       = [None]
    _angle_state   = {"rows": [], "inactive": []}
    _lang_controls = []

    # --- Angle selector (chip drag-and-drop) ---
    SELECTOR_H = 134
    sel_container = cmds.columnLayout(adjustableColumn=True, height=SELECTOR_H)
    cmds.setParent(outer)

    # Embed Qt widget into the cmds container after window is built
    _sel_widget_ref = [None]

    cmds.separator(height=4)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnOffset2=(0, 4))
    create_btn = cmds.button(label="Create", height=32)
    _lang_controls.append((create_btn, "button", "Create", "回転モデルを生成する"))
    cmds.setParent(outer)

    cmds.separator(height=6)

    fl_bottom = cmds.formLayout(height=52)

    open_uv_btn = cmds.button(label="Open UV Editor",
                              command=lambda _: _open_uv_editor())
    capture_btn  = cmds.button(label="Capture")
    _lang_controls.append((capture_btn, "button", "Capture", "UVをキャプチャ"))

    uv_thumb_btn = cmds.iconTextButton(
        style="iconOnly",
        annotation="Click to open UV capture",
    )

    cmds.formLayout(fl_bottom, e=True,
        attachForm=[
            (open_uv_btn,  "left",   0),
            (open_uv_btn,  "top",    0),
            (open_uv_btn,  "bottom", 0),
            (capture_btn,  "top",    0),
            (capture_btn,  "bottom", 0),
            (uv_thumb_btn, "right",  0),
            (uv_thumb_btn, "top",    0),
            (uv_thumb_btn, "bottom", 0),
        ],
        attachPosition=[
            (open_uv_btn,  "right", 0, 37),
            (capture_btn,  "left",  0, 37),
            (capture_btn,  "right", 0, 75),
            (uv_thumb_btn, "left",  0, 75),
        ]
    )
    cmds.setParent(outer)

    def _update_uv_thumb(thumb_path, full_path):
        _uv_info[0] = full_path
        if cmds.iconTextButton(uv_thumb_btn, exists=True):
            cmds.iconTextButton(uv_thumb_btn, e=True, image=thumb_path)

    def _open_uv_full(_=None):
        if _uv_info[0] and os.path.isfile(_uv_info[0]):
            os.startfile(_uv_info[0].replace("/", "\\"))

    def _on_create(_=None):
        rows = _angle_state.get("rows") or [[]]
        _save_rot_rows(rows, _angle_state.get("inactive", []))
        create_group_and_duplicate(rows=rows)
        _uv_info[0] = None
        if cmds.iconTextButton(uv_thumb_btn, exists=True):
            cmds.iconTextButton(uv_thumb_btn, e=True, image="")

    cmds.button(create_btn,  e=True, command=_on_create)
    cmds.button(capture_btn, e=True, command=lambda _: _capture_uv_editor(_update_uv_thumb))
    cmds.iconTextButton(uv_thumb_btn, e=True, command=_open_uv_full)

    cmds.separator(height=14)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnAlign2=("left", "right"), columnOffset2=(0, 4))
    cmds.text(label="Report Text", height=20, font="boldLabelFont")
    reset_btn = cmds.button(label="Reset", height=20)
    cmds.setParent("..")
    cmds.separator(height=6)

    FIXED_LABEL_W = 130
    FIXED_FIELD_W = 240
    fixed_fields  = {}

    def add_fixed_row(label, key=None, default="", editable=True, jp_label=None):
        cmds.rowLayout(
            numberOfColumns=2,
            columnWidth2=(FIXED_LABEL_W, FIXED_FIELD_W),
            columnAlign2=("right", "left"),
            columnOffset2=(0, 6),
        )
        _lbl_ctrl = cmds.text(label=label)
        if editable:
            fixed_fields[key] = cmds.textField(text=default, width=FIXED_FIELD_W)
        else:
            cmds.textField(text=default, editable=False, width=FIXED_FIELD_W,
                           backgroundColor=(0.52, 0.52, 0.52))
        cmds.setParent("..")
        if jp_label is not None:
            _lang_controls.append((_lbl_ctrl, "text", label, jp_label))

    add_fixed_row("Scene Name:", key="scene_name", default=scene_name, jp_label="シーン名:")
    add_fixed_row("Staff Name:", key="staff_name",
                  default=_load_setting("staff_name", ""), jp_label="作業者名:")

    _dl_color = [_load_deadline_color()]
    FIXED_LABEL_W2 = FIXED_LABEL_W
    FIXED_FIELD_W2 = FIXED_FIELD_W - 32  # room for color btn (26) + offset
    cmds.rowLayout(numberOfColumns=3,
                   columnWidth3=(FIXED_LABEL_W2, FIXED_FIELD_W2, 26),
                   columnAlign3=("right", "left", "left"),
                   columnOffset3=(0, 6, 2))
    _dl_lbl = cmds.text(label="Deadline:")
    _lang_controls.append((_dl_lbl, "text", "Deadline:", "納品日:"))
    fixed_fields["deadline"] = cmds.textField(
        text=_load_setting("deadline", datetime.date.today().strftime("%Y/%m/%d")),
        width=FIXED_FIELD_W2)
    dl_color_btn = cmds.button(label=" ", width=26, height=20,
                               backgroundColor=_dl_color[0])
    cmds.setParent("..")
    _install_date_click_filter(fixed_fields["deadline"])

    def _pick_deadline_color(_=None):
        cmds.colorEditor(rgb=_dl_color[0])
        if cmds.colorEditor(query=True, result=True):
            _dl_color[0] = list(cmds.colorEditor(query=True, rgb=True))
            cmds.button(dl_color_btn, e=True, backgroundColor=_dl_color[0])

    cmds.button(dl_color_btn, e=True, command=_pick_deadline_color)

    cmds.separator(height=6)

    ROW_LABEL_W = 120
    ROW_BTN_W   = 26

    dynamic_rows   = []
    rows_container = cmds.columnLayout(adjustableColumn=True)

    def _collect_row_data():
        return [
            (cmds.textField(r["label"], q=True, text=True),
             cmds.textField(r["value"], q=True, text=True),
             list(r.get("color", list(_DEFAULT_ROW_COLOR))))
            for r in dynamic_rows
        ]

    def _rebuild_rows(data):
        for row in list(dynamic_rows):
            dynamic_rows.remove(row)
            if cmds.rowLayout(row["layout"], exists=True):
                cmds.deleteUI(row["layout"])
        for item in data:
            lbl = item[0]
            val = item[1]
            col = item[2] if len(item) > 2 else list(_DEFAULT_ROW_COLOR)
            _add_row_ui(lbl, val, col)

    def _add_row_ui(label_text="", value_text="", color=None):
        if color is None:
            color = list(_DEFAULT_ROW_COLOR)
        cmds.setParent(rows_container)
        rl = cmds.rowLayout(
            numberOfColumns=5,
            columnWidth5=(ROW_LABEL_W, 1, ROW_BTN_W, ROW_BTN_W, ROW_BTN_W),
            adjustableColumn=2,
            columnAlign5=("left", "left", "left", "left", "left"),
            columnOffset5=(0, 4, 2, 2, 2),
        )
        lf = cmds.textField(text=label_text, width=ROW_LABEL_W)
        vf = cmds.textField(text=value_text)
        cb = cmds.button(label=" ", width=ROW_BTN_W, height=24, backgroundColor=color)
        ab = cmds.button(label="+", width=ROW_BTN_W, height=24)
        db = cmds.button(label="-", width=ROW_BTN_W, height=24)
        cmds.setParent("..")
        _install_date_click_filter(vf)

        row_info = {"layout": rl, "label": lf, "value": vf, "color": list(color)}
        dynamic_rows.append(row_info)

        def pick_color(_=None):
            cmds.colorEditor(rgb=row_info["color"])
            if cmds.colorEditor(query=True, result=True):
                new_rgb = list(cmds.colorEditor(query=True, rgb=True))
                row_info["color"] = new_rgb
                cmds.button(cb, e=True, backgroundColor=new_rgb)

        def insert_after(_=None):
            data = _collect_row_data()
            idx  = dynamic_rows.index(row_info)
            data.insert(idx + 1, ("", "", list(_DEFAULT_ROW_COLOR)))
            _rebuild_rows(data)

        def remove(_=None):
            dynamic_rows.remove(row_info)
            if cmds.rowLayout(rl, exists=True):
                cmds.deleteUI(rl)

        cmds.button(cb, e=True, command=pick_color)
        cmds.button(ab, e=True, command=insert_after)
        cmds.button(db, e=True, command=remove)

    def reset_rows(_=None):
        _rebuild_rows(_default_row_data())
        today = datetime.date.today().strftime("%Y/%m/%d")
        cmds.textField(fixed_fields["deadline"], e=True, text=today)
        _dl_color[0] = list(_DEFAULT_DEADLINE_COLOR)
        cmds.button(dl_color_btn, e=True, backgroundColor=_dl_color[0])

    for lbl, val, col in _load_dynamic_row_data():
        _add_row_ui(lbl, val, col)

    cmds.setParent(outer)

    cmds.button(reset_btn, e=True, command=reset_rows)

    cmds.separator(height=6)
    _gen_plane_btn = cmds.button(
        label="Generate Text Plane", height=36,
        command=lambda _: create_texture_plane(fixed_fields, dynamic_rows, _dl_color),
    )
    _lang_controls.append((_gen_plane_btn, "button", "Generate Text Plane", "テキストを生成"))

    cmds.separator(height=10)
    _ref_img_lbl = cmds.text(label="Reference Image (optional):", height=20, font="boldLabelFont", align="left")
    _lang_controls.append((_ref_img_lbl, "text", "Reference Image (optional):", "参考画像など(任意):"))
    cmds.separator(height=4)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(310, 60),
                   columnAlign2=("left", "left"), columnOffset2=(0, 4))
    ref_img_field = cmds.textField(width=310, placeholderText="Image path...")
    cmds.button(label="Browse", width=60, height=24, command=lambda _: _browse_ref_image(ref_img_field))
    cmds.setParent("..")

    def _browse_ref_image(field):
        result = cmds.fileDialog2(
            fileMode=1,
            caption="Select Reference Image",
            fileFilter="Images (*.png *.jpg *.jpeg *.tga *.tif *.tiff *.exr)",
        )
        if result:
            cmds.textField(field, e=True, text=result[0])

    cmds.separator(height=10)
    _save_dir_lbl = cmds.text(label="Save Directory:", height=20, font="boldLabelFont", align="left")
    _lang_controls.append((_save_dir_lbl, "text", "Save Directory:", "保存先:"))
    cmds.separator(height=4)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(310, 60),
                   columnAlign2=("left", "left"), columnOffset2=(0, 4))
    _proj_dir = (cmds.workspace(q=True, rootDirectory=True) or "").rstrip("/\\")
    _default_dir = (_proj_dir + "/dailyreport") if _proj_dir else ""
    combined_dir_field = cmds.textField(width=310, text=_default_dir,
                                        placeholderText="Directory path...")
    cmds.button(label="Browse", width=60, height=24,
                command=lambda _: _browse_combined_dir(combined_dir_field))
    cmds.setParent("..")

    def _browse_combined_dir(field):
        result = cmds.fileDialog2(fileMode=3, caption="Select Combined Save Directory")
        if result:
            cmds.textField(field, e=True, text=result[0].rstrip("/\\"))

    cmds.separator(height=4)
    _comp_tex_cb = cmds.checkBox(
        label="Composite textures",
        value=bool(cmds.optionVar(q=_COMP_TEX_KEY)) if cmds.optionVar(exists=_COMP_TEX_KEY) else True,
        changeCommand=lambda v: cmds.optionVar(iv=(_COMP_TEX_KEY, int(v))),
    )
    _lang_controls.append((_comp_tex_cb, "checkBox", "Composite textures", "テクスチャを挿入する"))
    _comp_uv_cb = cmds.checkBox(
        label="Composite UV capture",
        value=bool(cmds.optionVar(q=_COMP_UV_KEY)) if cmds.optionVar(exists=_COMP_UV_KEY) else True,
        changeCommand=lambda v: cmds.optionVar(iv=(_COMP_UV_KEY, int(v))),
    )
    _lang_controls.append((_comp_uv_cb, "checkBox", "Composite UV capture", "UVキャプチャを挿入する"))

    cmds.separator(height=6)
    cmds.button(
        label="PrintScreen", height=36,
        command=lambda _: capture_report(
            fixed_fields, ref_img_field, _uv_info[0],
            cmds.textField(combined_dir_field, q=True, text=True).strip(),
            composite_tex=bool(cmds.checkBox(_comp_tex_cb, q=True, value=True)),
            composite_uv=bool(cmds.checkBox(_comp_uv_cb, q=True, value=True)),
        ),
    )
    cmds.separator(height=10)
    cmds.button(label="Close", height=28,
                command=lambda _: cmds.deleteUI(WINDOW_NAME))
    cmds.setParent("..")

    def _apply_lang(lang):
        cmds.button(lang_btn_ref[0], e=True, label=lang)
        for ctrl, ctrl_type, en_lbl, jp_lbl in _lang_controls:
            lbl = jp_lbl if lang == "JP" else en_lbl
            if ctrl_type == "button":
                cmds.button(ctrl, e=True, label=lbl)
            elif ctrl_type == "text":
                cmds.text(ctrl, e=True, label=lbl)
            elif ctrl_type == "checkBox":
                cmds.checkBox(ctrl, e=True, label=lbl)
        for row in dynamic_rows:
            cur_lbl = cmds.textField(row["label"], q=True, text=True)
            if lang == "JP" and cur_lbl in _LABEL_MAP:
                cmds.textField(row["label"], e=True, text=_LABEL_MAP[cur_lbl])
            elif lang == "EN" and cur_lbl in _LABEL_MAP_REV:
                cmds.textField(row["label"], e=True, text=_LABEL_MAP_REV[cur_lbl])

    def _on_toggle_lang(_=None):
        cur = _get_lang()
        new_lang = "JP" if cur == "EN" else "EN"
        _set_lang(new_lang)
        _apply_lang(new_lang)

    cmds.button(lang_btn_ref[0], e=True, command=_on_toggle_lang)

    # --- Embed angle-selector Qt widget into sel_container ---
    import maya.OpenMayaUI as omui
    try:
        from shiboken2 import wrapInstance
    except ImportError:
        from shiboken6 import wrapInstance
    try:
        from PySide2 import QtWidgets as _QW
    except ImportError:
        from PySide6 import QtWidgets as _QW

    ptr = omui.MQtUtil.findLayout(sel_container)
    if ptr:
        qt_parent = wrapInstance(int(ptr), _QW.QWidget)

        init_rows, init_inactive = _load_rot_rows()
        _angle_state["rows"]     = init_rows
        _angle_state["inactive"] = init_inactive

        def _on_angle_change(rows, inactive):
            _angle_state["rows"]     = rows
            _angle_state["inactive"] = inactive

        sel_w = _build_angle_selector(qt_parent, init_rows, init_inactive, _on_angle_change)
        sel_w.setFixedHeight(SELECTOR_H - 4)
        try:
            _Expand = _QW.QSizePolicy.Policy.Expanding
            _SFixed = _QW.QSizePolicy.Policy.Fixed
        except AttributeError:
            _Expand = _QW.QSizePolicy.Expanding
            _SFixed = _QW.QSizePolicy.Fixed
        sel_w.setSizePolicy(_Expand, _SFixed)
        qt_lay = qt_parent.layout()
        if qt_lay is not None:
            qt_lay.addWidget(sel_w)
        else:
            sel_w.move(0, 0)
            sel_w.show()
        _sel_widget_ref[0] = sel_w
    else:
        # Fallback: no embedding, use flat angle list from optionVar
        init_rows, init_inactive = _load_rot_rows()
        _angle_state["rows"]     = init_rows
        _angle_state["inactive"] = init_inactive

    if _get_lang() == "JP":
        _apply_lang("JP")

    def _on_close():
        try:
            _save_settings(fixed_fields, dynamic_rows, _dl_color[0])
        except Exception:
            pass
    cmds.scriptJob(uiDeleted=(window, _on_close))
    cmds.showWindow(window)


if __name__ == "__main__":
    show()
