import streamlit as st
import sqlite3
import pandas as pd
import json
import io
import base64
import re
from datetime import date, datetime, timedelta
from urllib.parse import quote
from PIL import Image, ImageDraw, ImageOps

# Tailor Measurement Keeper
# PWA / deployment note:
# Streamlit apps are web apps, not native APKs. Deploy this project to Streamlit
# Community Cloud (https://share.streamlit.io) to get a public HTTPS URL such as
# https://your-app-name.streamlit.app. On Android, open that URL in Chrome,
# tap the three-dot menu, then "Add to Home screen" (wording may vary).
# A true PWA manifest/service worker is not served by standard Streamlit alone;
# this app uses the browser's home-screen shortcut/install flow.

st.set_page_config(
    page_title="Tailor Measurement Keeper",
    page_icon=":material/content_cut:",
    layout="wide",
)

DB_PATH = "tailor_measurements.db"

MEASUREMENTS = {
    "Male / Agbada": ["Neck", "Shoulder", "Sleeve", "Chest", "Waist", "Trouser Length", "Thigh", "Knee", "Ankle", "Agbada Length"],
    "Female": ["Shoulder", "Sleeve", "Bust", "Waist", "Hip", "Dress Length", "Skirt Length", "Blouse Length"],
    "Child": ["Neck", "Shoulder", "Sleeve", "Chest", "Waist", "Trouser Length"],
}

FABRIC_SWATCHES = [
    {"name": "Ankara", "description": "Wax-print cotton", "base": "#D95372", "accent": "#F4D35E", "pattern": "wax"},
    {"name": "Denim", "description": "Classic twill", "base": "#315C82", "accent": "#91B5D1", "pattern": "denim"},
    {"name": "Cotton", "description": "Soft plain weave", "base": "#E7D9BD", "accent": "#C79A68", "pattern": "cotton"},
    {"name": "Satin", "description": "Smooth and glossy", "base": "#A84D79", "accent": "#E6A6C1", "pattern": "satin"},
    {"name": "Linen", "description": "Natural texture", "base": "#BFAF88", "accent": "#E8DDC3", "pattern": "linen"},
]

TAILOR_TOOLS = [
    ("Fabric scissors", ":material/content_cut:"),
    ("Tape measure / tape rule", ":material/straighten:"),
    ("Straight ruler", ":material/square_foot:"),
    ("French curve", ":material/gesture:"),
    ("Tailor's chalk", ":material/edit:"),
    ("Pins", ":material/push_pin:"),
    ("Seam ripper", ":material/build:"),
    ("Pattern paper", ":material/description:"),
]


def fabric_preview(fabric, size=(320, 180)):
    width, height = size
    image = Image.new("RGB", size, fabric["base"])
    draw = ImageDraw.Draw(image)
    pattern = fabric["pattern"]
    accent = fabric["accent"]

    if pattern == "wax":
        for y in range(-20, height + 20, 48):
            for x in range(-20, width + 20, 48):
                draw.polygon([(x, y + 16), (x + 16, y), (x + 32, y + 16), (x + 16, y + 32)], outline=accent, width=4)
                draw.ellipse((x + 12, y + 12, x + 20, y + 20), fill=accent)
    elif pattern == "denim":
        for offset in range(-height, width, 16):
            draw.line((offset, 0, offset + height, height), fill=accent, width=2)
    elif pattern == "cotton":
        for x in range(0, width, 24):
            draw.line((x, 0, x, height), fill=accent, width=2)
    elif pattern == "satin":
        for x in range(0, width, 16):
            draw.rectangle((x, 0, x + 5, height), fill=accent)
    elif pattern == "linen":
        for x in range(0, width, 14):
            draw.line((x, 0, x, height), fill=accent, width=1)
        for y in range(0, height, 14):
            draw.line((0, y, width, y), fill=accent, width=1)
    return image


def shade_color(color, factor):
    channels = [int(color[index:index + 2], 16) for index in (1, 3, 5)]
    return tuple(max(0, min(255, int(channel * factor))) for channel in channels)


def render_workshop_table(material=None):
    width, height = 1440, 900
    image = Image.new("RGB", (width, height), "#E9E0D3")
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((70, 58, 1370, 842), radius=42, fill="#68472F", outline="#402B1E", width=8)
    draw.rounded_rectangle((105, 94, 1335, 806), radius=28, fill="#B98456", outline="#D4AE88", width=10)
    for y in range(142, 790, 48):
        draw.line((122, y, 1318, y), fill="#A8744D", width=2)
        draw.line((122, y + 3, 1318, y + 3), fill="#C79567", width=1)
        for x in (280, 620, 960, 1220):
            if y % 3 == 0:
                draw.ellipse((x, y - 5, x + 44, y + 5), outline="#A8744D", width=1)

    for tick in range(130, 1310, 20):
        length = 18 if (tick - 130) % 100 == 0 else 9
        draw.line((tick, 104, tick, 104 + length), fill="#E8C9A6", width=2)
        draw.line((tick, 796 - length, tick, 796), fill="#E8C9A6", width=2)

    if material is None:
        return image

    if material.get("image"):
        with Image.open(io.BytesIO(material["image"])) as source:
            texture = ImageOps.fit(source.convert("RGB"), (width, height))
        base_color = "#9A7258"
    else:
        fabric = material["fabric"]
        texture = fabric_preview(fabric, (width, height))
        base_color = fabric["base"]

    dark = shade_color(base_color, 0.58)
    crease = shade_color(base_color, 0.68)
    highlight = shade_color(base_color, 1.35)
    left, top, right, bottom = 238, 210, 1202, 690
    flap_polygons = [
        [(left, top), (right, top), (1240, 42), (200, 42)],
        [(left, bottom), (right, bottom), (1240, 858), (200, 858)],
        [(left, top), (left, bottom), (48, 748), (48, 152)],
        [(right, top), (right, bottom), (1392, 748), (1392, 152)],
    ]
    corner_polygons = [
        [(left, top), (200, 42), (48, 42), (48, 152)],
        [(right, top), (1240, 42), (1392, 42), (1392, 152)],
        [(left, bottom), (200, 858), (48, 858), (48, 748)],
        [(right, bottom), (1240, 858), (1392, 858), (1392, 748)],
    ]

    for polygon in flap_polygons + corner_polygons:
        draw.polygon([(x + 8, y + 10) for x, y in polygon], fill=dark)

    def paste_fabric(polygon):
        mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)
        image.paste(texture, (0, 0), mask)

    for polygon in flap_polygons + corner_polygons:
        paste_fabric(polygon)
    paste_fabric([(left, top), (right, top), (right, bottom), (left, bottom)])

    draw = ImageDraw.Draw(image)
    draw.line((left, top, right, top), fill=crease, width=8)
    draw.line((left, bottom, right, bottom), fill=crease, width=8)
    draw.line((left, top, left, bottom), fill=crease, width=8)
    draw.line((right, top, right, bottom), fill=crease, width=8)
    draw.line((left, top + 5, right, top + 5), fill=highlight, width=2)
    draw.line((left, bottom - 5, right, bottom - 5), fill=highlight, width=2)

    for x in (390, 610, 830, 1050):
        draw.line([(x, top), (x - 18, 155), (x + 12, 95), (x + 6, 48)], fill=crease, width=5)
        draw.line([(x + 5, top), (x - 12, 155), (x + 18, 95), (x + 12, 48)], fill=highlight, width=2)
        draw.line([(x, bottom), (x + 18, 755), (x - 12, 815), (x - 6, 852)], fill=crease, width=5)

    for y in (330, 470, 570):
        draw.line([(left, y), (155, y + 18), (95, y - 10), (52, y - 6)], fill=crease, width=5)
        draw.line([(right, y), (1285, y - 18), (1345, y + 10), (1388, y + 6)], fill=crease, width=5)

    return image


WORKSHOP_CANVAS = st.components.v2.component(
    "tailor_workshop_canvas",
    html="""
    <div class="workshop-canvas">
      <div class="canvas-actions">
        <button id="rotate" type="button">Rotate ruler</button>
        <button id="clear" type="button">Clear markings</button>
      </div>
      <canvas aria-label="Interactive tailor's cutting table"></canvas>
    </div>
    """,
    css="""
    .workshop-canvas { width: 100%; }
    .canvas-actions { display: flex; gap: .5rem; margin-bottom: .5rem; }
    .canvas-actions button {
      border: 1px solid var(--st-border-color, #bbb);
      border-radius: .5rem;
      padding: .4rem .8rem;
      color: var(--st-text-color, #222);
      background: var(--st-secondary-background-color, #f5f5f5);
      cursor: pointer;
    }
    .workshop-canvas canvas {
      display: block;
      width: 100%;
      height: auto;
      border-radius: .5rem;
      touch-action: none;
    }
    """,
    js="""
    export default function (component) {
      const { data, parentElement, setStateValue } = component
      const canvas = parentElement.querySelector("canvas")
      const rotateButton = parentElement.querySelector("#rotate")
      const clearButton = parentElement.querySelector("#clear")
      if (!canvas || !rotateButton || !clearButton) return

      const ctx = canvas.getContext("2d")
      const W = 1440, H = 900
      const table = { left: 105, top: 94, right: 1335, bottom: 806 }
      const tableWidthCm = Number(data.tableWidthCm) || 120
      const tableDepthCm = Number(data.tableDepthCm) || 70
      const toolNames = {
        "Fabric scissors": "scissors",
        "Tape measure / tape rule": "tape",
        "Straight ruler": "straight",
        "French curve": "curve",
        "Tailor's chalk": "chalk",
        "Pins": "pins",
        "Seam ripper": "ripper",
        "Pattern paper": "paper"
      }
      const tool = toolNames[data.tool] || "none"
      const state = structuredClone(data.state || { marks: [], pins: [], ruler: null })
      state.marks ||= []
      state.pins ||= []
      if (["straight", "curve", "tape"].includes(tool)) {
        if (!state.ruler || state.ruler.kind !== tool) {
          state.ruler = { kind: tool, orientation: state.ruler?.orientation || "horizontal", position: 0.5 }
        }
      }

      canvas.width = W
      canvas.height = H
      canvas.setAttribute("aria-label", data.description || "Interactive tailor's cutting table")
      const background = new Image()
      background.onload = () => render()
      background.src = "data:image/png;base64," + data.background

      function emit() {
        setStateValue("state", JSON.parse(JSON.stringify(state)))
      }
      function cursorFor(name) {
        if (name === "none") {
          canvas.style.cursor = "default"
          return
        }
        const symbols = {
          scissors: '<path d="M5 6l14 12M19 6L5 18M6 6a2 2 0 1 0 0-4 2 2 0 0 0 0 4zm12 16a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"/>',
          tape: '<path d="M4 5h16v14H4zM8 5v5m4-5v3m4-3v5M8 15h8"/>',
          straight: '<path d="M4 8l12-4 4 12-12 4zM7 9l2 5m2-6 2 5m2-6 2 5"/>',
          curve: '<path d="M4 18c4-13 9-14 16-9M4 18c6-4 11-4 16-9"/>',
          chalk: '<path d="M5 19l11-15 4 3L9 22zM5 19l4 3"/>',
          pins: '<path d="M12 3v15m0-15l-3 4h6zM10 18l2 4 2-4"/>',
          ripper: '<path d="M7 4h10l-2 5H9zM12 9v12m-5-7 5-5 5 5"/>',
          paper: '<path d="M6 3h9l4 4v14H6zM15 3v5h5M9 12h7m-7 4h7"/>'
        }
        const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24"><g fill="none" stroke="#26211b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${symbols[name] || symbols.chalk}</g></svg>`
        canvas.style.cursor = `url("data:image/svg+xml,${encodeURIComponent(svg)}") 5 20, crosshair`
      }
      cursorFor(tool)

      function rulerPaths(ruler) {
        if (!ruler) return []
        const horizontal = ruler.orientation !== "vertical"
        const pos = Math.max(0, Math.min(1, ruler.position ?? 0.5))
        const middle = horizontal
          ? table.top + pos * (table.bottom - table.top)
          : table.left + pos * (table.right - table.left)
        const first = [], second = []
        const count = 240
        for (let i = 0; i <= count; i++) {
          const t = i / count
          let x, y
          if (horizontal) {
            x = table.left + t * (table.right - table.left)
            y = middle + (ruler.kind === "curve" ? -Math.sin(Math.PI * t) * 55 : 0)
          } else {
            y = table.top + t * (table.bottom - table.top)
            x = middle + (ruler.kind === "curve" ? Math.sin(Math.PI * t) * 55 : 0)
          }
          const offset = ruler.kind === "tape" ? 13 : 10
          first.push(horizontal ? [x, y - offset] : [x - offset, y])
          second.push(horizontal ? [x, y + offset] : [x + offset, y])
        }
        return [first, second]
      }
      function drawPath(points, color, width, dash) {
        if (!points?.length) return
        ctx.beginPath()
        ctx.moveTo(points[0][0], points[0][1])
        for (const point of points.slice(1)) ctx.lineTo(point[0], point[1])
        ctx.strokeStyle = color
        ctx.lineWidth = width
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        ctx.setLineDash(dash || [])
        ctx.stroke()
        ctx.setLineDash([])
      }
      function render() {
        ctx.clearRect(0, 0, W, H)
        if (background.complete && background.naturalWidth) ctx.drawImage(background, 0, 0, W, H)
        for (const mark of state.marks) {
          const points = mark.points || []
          if (mark.kind === "paper" && points.length >= 2) {
            const [a, b] = [points[0], points[1]]
            ctx.fillStyle = "rgba(248, 246, 232, .94)"
            ctx.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1])
            ctx.save()
            ctx.beginPath()
            ctx.rect(a[0], a[1], b[0] - a[0], b[1] - a[1])
            ctx.clip()
            ctx.strokeStyle = "rgba(106, 130, 137, .38)"
            ctx.lineWidth = 1
            for (let x = Math.min(a[0], b[0]) + 20; x < Math.max(a[0], b[0]); x += 20) {
              ctx.beginPath()
              ctx.moveTo(x, Math.min(a[1], b[1]))
              ctx.lineTo(x, Math.max(a[1], b[1]))
              ctx.stroke()
            }
            for (let y = Math.min(a[1], b[1]) + 20; y < Math.max(a[1], b[1]); y += 20) {
              ctx.beginPath()
              ctx.moveTo(Math.min(a[0], b[0]), y)
              ctx.lineTo(Math.max(a[0], b[0]), y)
              ctx.stroke()
            }
            ctx.restore()
            ctx.strokeStyle = "#8b7b5c"
            ctx.setLineDash([12, 8])
            ctx.strokeRect(a[0], a[1], b[0] - a[0], b[1] - a[1])
            ctx.setLineDash([])
            ctx.font = "bold 15px sans-serif"
            ctx.fillStyle = "#5b5241"
            ctx.fillText("PATTERN PAPER", Math.min(a[0], b[0]) + 8, Math.min(a[1], b[1]) + 20)
            continue
          }
          if (mark.kind === "cut") {
            drawPath(points, "rgba(62, 42, 27, .7)", 11, [])
            drawPath(points, "#b98456", 6, [])
            drawPath(points, "#9d2929", 2, [10, 7])
          } else {
            drawPath(points, mark.kind === "chalk" ? "#fff47a" : "#198754", mark.kind === "chalk" ? 4 : 3, [])
          }
          if (mark.kind === "measure" && points.length > 1) {
            const a = points[0], b = points[points.length - 1]
            const length = Math.hypot(
              (b[0] - a[0]) * tableWidthCm / (table.right - table.left),
              (b[1] - a[1]) * tableDepthCm / (table.bottom - table.top)
            )
            ctx.font = "bold 20px sans-serif"
            ctx.fillStyle = "#123c28"
            ctx.fillText(`${length.toFixed(1)} cm`, b[0] + 8, b[1] - 8)
          }
        }
        for (const pin of state.pins) {
          ctx.beginPath()
          ctx.arc(pin[0], pin[1], 9, 0, Math.PI * 2)
          ctx.fillStyle = "#c62828"
          ctx.fill()
          ctx.beginPath()
          ctx.moveTo(pin[0], pin[1] + 6)
          ctx.lineTo(pin[0] + 3, pin[1] + 23)
          ctx.strokeStyle = "#732323"
          ctx.lineWidth = 3
          ctx.stroke()
        }
        if (state.ruler) {
          const [edgeA, edgeB] = rulerPaths(state.ruler)
          if (edgeA.length) {
            ctx.beginPath()
            ctx.moveTo(edgeA[0][0], edgeA[0][1])
            for (const p of edgeA.slice(1)) ctx.lineTo(p[0], p[1])
            for (const p of [...edgeB].reverse()) ctx.lineTo(p[0], p[1])
            ctx.closePath()
            ctx.fillStyle = state.ruler.kind === "tape" ? "rgba(242, 201, 76, .52)" : "rgba(255, 244, 194, .72)"
            ctx.fill()
            drawPath(edgeA, "#53452d", 3)
            drawPath(edgeB, "#53452d", 3)
            const base = edgeA
            const horizontal = state.ruler.orientation !== "vertical"
            const scaleLength = horizontal ? tableWidthCm : tableDepthCm
            const pixelsPerCm = (horizontal ? table.right - table.left : table.bottom - table.top) / scaleLength
            const tickStep = Math.max(1, Math.ceil(4 / pixelsPerCm))
            for (let cm = 0; cm <= scaleLength; cm += tickStep) {
              const idx = Math.round(cm * (base.length - 1) / scaleLength)
              const p = base[idx], q = edgeB[idx]
              const major = cm % 10 === 0 || cm === scaleLength
              const mid = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]
              const dx = q[0] - p[0], dy = q[1] - p[1]
              const end = major ? 0.75 : 0.42
              ctx.beginPath()
              ctx.moveTo(p[0] + dx * end, p[1] + dy * end)
              ctx.lineTo(q[0] - dx * end, q[1] - dy * end)
              ctx.strokeStyle = "#53452d"
              ctx.lineWidth = major ? 2 : 1
              ctx.stroke()
              if (major && state.ruler.kind !== "curve") {
                ctx.font = "12px sans-serif"
                ctx.fillStyle = "#352c20"
                ctx.fillText(String(cm), mid[0] + (state.ruler.orientation === "vertical" ? 9 : 0), mid[1] - (state.ruler.orientation === "vertical" ? 0 : 7))
              }
            }
            const lengthName = state.ruler.orientation === "vertical"
              ? `TABLE DEPTH · ${tableDepthCm} cm`
              : `TABLE WIDTH · ${tableWidthCm} cm`
            ctx.font = "bold 15px sans-serif"
            ctx.fillStyle = "#352c20"
            const labelX = state.ruler.orientation === "vertical" ? edgeA[0][0] + 18 : (table.left + table.right) / 2 - 80
            const labelY = state.ruler.orientation === "vertical" ? (table.top + table.bottom) / 2 : edgeA[0][1] - 17
            ctx.fillText(lengthName, labelX, labelY)
          }
        }
      }
      function point(event) {
        const rect = canvas.getBoundingClientRect()
        return [(event.clientX - rect.left) * W / rect.width, (event.clientY - rect.top) * H / rect.height]
      }
      function insideTable(p) {
        return p[0] >= table.left && p[0] <= table.right && p[1] >= table.top && p[1] <= table.bottom
      }
      function distance(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1]) }
      function nearestRulerEdge(p) {
        if (!state.ruler) return null
        const paths = rulerPaths(state.ruler)
        let best = null
        paths.forEach((path, side) => path.forEach((q, index) => {
          const d = distance(p, q)
          if (!best || d < best.distance) best = { distance: d, path, side, index }
        }))
        return best
      }
      let action = null
      canvas.onpointerdown = event => {
        const p = point(event)
        if (!insideTable(p)) return
        canvas.setPointerCapture(event.pointerId)
        const onFabric = Boolean(data.hasFabric)
        if (["straight", "curve"].includes(tool)) {
          if (!state.ruler) state.ruler = { kind: tool, orientation: "horizontal", position: 0.5 }
          action = { kind: "move", start: p }
          const horizontal = state.ruler.orientation !== "vertical"
          state.ruler.position = horizontal
            ? Math.max(0, Math.min(1, (p[1] - table.top) / (table.bottom - table.top)))
            : Math.max(0, Math.min(1, (p[0] - table.left) / (table.right - table.left)))
        } else if (tool === "tape") {
          const edge = nearestRulerEdge(p)
          if (edge && edge.distance < 19 && state.ruler?.kind === "tape") action = { kind: "move", start: p }
          else action = { kind: "measure", points: [p] }
        } else if (tool === "chalk" && onFabric) {
          action = { kind: "chalk", points: [p] }
        } else if (tool === "scissors" && onFabric) {
          const edge = nearestRulerEdge(p)
          if (edge && edge.distance < 17) {
            action = { kind: "cut", points: edge.path, rulerCut: true }
          } else action = { kind: "cut", points: [p] }
        } else if (tool === "pins" && onFabric) {
          action = { kind: "pin", point: p }
        } else if (tool === "ripper" && onFabric) {
          action = { kind: "erase", points: [p] }
        } else if (tool === "paper" && onFabric) {
          const paperIndex = state.marks.findIndex(mark => {
            if (mark.kind !== "paper" || mark.points.length < 2) return false
            const [a, b] = mark.points
            return p[0] >= Math.min(a[0], b[0]) && p[0] <= Math.max(a[0], b[0])
              && p[1] >= Math.min(a[1], b[1]) && p[1] <= Math.max(a[1], b[1])
          })
          action = paperIndex >= 0
            ? { kind: "move_paper", index: paperIndex, last: p }
            : { kind: "paper", points: [p, p] }
        }
        render()
      }
      canvas.onpointermove = event => {
        if (!action) return
        const p = point(event)
        if (action.kind === "move") {
          const horizontal = state.ruler.orientation !== "vertical"
          state.ruler.position = horizontal
            ? Math.max(0, Math.min(1, (p[1] - table.top) / (table.bottom - table.top)))
            : Math.max(0, Math.min(1, (p[0] - table.left) / (table.right - table.left)))
        } else if (action.kind === "erase") action.points.push(p)
        else if (action.kind === "move_paper") {
          const paper = state.marks[action.index]
          if (paper) {
            const dx = p[0] - action.last[0], dy = p[1] - action.last[1]
            for (const corner of paper.points) {
              corner[0] = Math.max(table.left, Math.min(table.right, corner[0] + dx))
              corner[1] = Math.max(table.top, Math.min(table.bottom, corner[1] + dy))
            }
            action.last = p
          }
        }
        else if (action.kind === "paper") action.points[1] = p
        else if (action.kind === "measure" || action.kind === "chalk" || action.kind === "cut") {
          if (!action.rulerCut) action.points.push(p)
        }
        render()
      }
      canvas.onpointerup = event => {
        if (!action) return
        if (action.kind === "pin") {
          const index = state.pins.findIndex(pin => distance(pin, action.point) < 22)
          if (index >= 0) state.pins.splice(index, 1)
          else state.pins.push(action.point)
        } else if (action.kind === "erase") {
          const erasePoints = action.points
          state.marks = state.marks.filter(mark => {
            const paper = mark.kind === "paper" && mark.points.length >= 2
            const paperHit = paper && erasePoints.some(p => {
              const [a, b] = mark.points
              return p[0] >= Math.min(a[0], b[0]) && p[0] <= Math.max(a[0], b[0])
                && p[1] >= Math.min(a[1], b[1]) && p[1] <= Math.max(a[1], b[1])
            })
            const lineHit = mark.points.some(markPoint =>
              erasePoints.some(p => distance(p, markPoint) < 30)
            )
            return !paperHit && !lineHit
          })
          state.pins = state.pins.filter(pin => !erasePoints.some(p => distance(p, pin) < 30))
        } else if (["chalk", "cut", "measure", "paper"].includes(action.kind)) {
          if (action.kind !== "paper" || distance(action.points[0], action.points[1]) > 12) {
            state.marks.push({ kind: action.kind, points: action.points })
          }
        }
        action = null
        render()
        emit()
      }
      canvas.onpointercancel = () => { action = null; render() }
      rotateButton.onclick = () => {
        if (!state.ruler) state.ruler = { kind: ["straight", "curve"].includes(tool) ? tool : "straight", orientation: "horizontal", position: 0.5 }
        state.ruler.orientation = state.ruler.orientation === "horizontal" ? "vertical" : "horizontal"
        render()
        emit()
      }
      clearButton.onclick = () => {
        state.marks = []
        state.pins = []
        render()
        emit()
      }
      render()
    }
    """,
)

def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT,
            gender TEXT NOT NULL, photo BLOB, measurements TEXT DEFAULT '{}', notes TEXT DEFAULT '',
            style_photo BLOB, fabric TEXT DEFAULT '', due_date TEXT, total_price REAL DEFAULT 0,
            deposit_paid REAL DEFAULT 0, status TEXT DEFAULT 'Pending',
            created_at TEXT NOT NULL
        )""")
        count = con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        if count == 0:
            demos = [
                ("Musa - Agbada", "08030000001", "Male / Agbada", "Due Today", "Pending", date.today().isoformat()),
                ("Adaeze - Dress", "08030000002", "Female", "", "Pending", date.today().isoformat()),
                ("Chidi - Trouser", "08030000003", "Male / Agbada", "", "Ready", date.today().isoformat()),
            ]
            for name, phone, gender, _, status, due in demos:
                con.execute("""INSERT INTO customers
                    (name,phone,gender,measurements,due_date,status,created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                    (name, phone, gender, json.dumps({k: 0 for k in MEASUREMENTS[gender]}), due, status, datetime.now().isoformat()))

def get_customers():
    with connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()]

def get_customer(cid):
    with connect() as con:
        r = con.execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone()
        return dict(r) if r else None

def save_customer(data, cid=None):
    with connect() as con:
        if cid:
            fields = ["name","phone","gender","photo","measurements","notes","style_photo","fabric","due_date","total_price","deposit_paid","status"]
            vals = [data.get(k) for k in fields]
            con.execute("UPDATE customers SET " + ",".join(f"{k}=?" for k in fields) + " WHERE id=?", vals + [cid])
        else:
            fields = ["name","phone","gender","photo","measurements","notes","style_photo","fabric","due_date","total_price","deposit_paid","status","created_at"]
            vals = [data.get(k) for k in fields[:-1]] + [datetime.now().isoformat()]
            con.execute("INSERT INTO customers (" + ",".join(fields) + ") VALUES (" + ",".join("?" for _ in fields) + ")", vals)

def img_bytes(upload):
    return upload.getvalue() if upload is not None else None

def phone_digits(value):
    return re.sub(r"\D", "", value or "")

init_db()
if "customers" not in st.session_state:
    st.session_state.customers = get_customers()
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "page" not in st.session_state:
    st.session_state.page = "Login"
if "selected_id" not in st.session_state:
    st.session_state.selected_id = None
if "new_customer" not in st.session_state:
    st.session_state.new_customer = None

st.title(":material/content_cut: Tailor Measurement Keeper")
st.caption("Customer measurements and tailoring jobs, all in one place.")

with st.expander("📲 How to Install This App on Your Phone", expanded=False):
    st.markdown("""
    1. Open this app's shareable link in **Chrome** on your phone.
    2. Tap the **three dots** menu.
    3. Tap **Add to Home screen** (or **Install app**, if shown).
    4. The app shortcut will appear on your phone like WhatsApp.

    The app runs in your browser. Keep the deployed app link to open it again.
    """)

def refresh():
    st.session_state.customers = get_customers()

def status_badge(status):
    colors = {"Pending": "orange", "Sewing": "blue", "Ready": "green", "Collected": "gray"}
    return colors.get(status, "gray")

def customer_card(c):
    due = c.get("due_date") or "Not set"
    with st.container(border=True):
        name_col, status_col = st.columns([3, 1], vertical_alignment="center")
        name_col.markdown(f"**{c['name']}**")
        status_col.badge(c["status"], color=status_badge(c["status"]))
        st.caption(f"Phone: {c.get('phone') or 'Not provided'}  ·  Due: {due}")
        if st.button(
            "View customer",
            key=f"open_{c['id']}",
            icon=":material/arrow_forward:",
            width="stretch",
        ):
            st.session_state.selected_id = c["id"]
            st.session_state.page = "Customer Details"
            st.rerun()

def export_csv():
    rows = get_customers()
    out = []
    for c in rows:
        m = json.loads(c.get("measurements") or "{}")
        out.append({**{k:v for k,v in c.items() if k not in ("photo","style_photo","measurements")}, **m, "notes": c.get("notes","")})
    return pd.DataFrame(out).to_csv(index=False).encode("utf-8-sig")

def export_excel():
    rows = get_customers()
    out = []
    for c in rows:
        m = json.loads(c.get("measurements") or "{}")
        out.append({**{k:v for k,v in c.items() if k not in ("photo","style_photo","measurements")}, **m, "notes": c.get("notes","")})
    frame = pd.DataFrame(out)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Customers")
    return buffer.getvalue()

def backup_bytes():
    rows = get_customers()
    safe = [{k:(v.hex() if isinstance(v, bytes) else v) for k,v in r.items()} for r in rows]
    return json.dumps({"backup_created": datetime.now().isoformat(), "customers": safe}, indent=2).encode("utf-8")

def login_page():
    _, center, _ = st.columns([1, 1.25, 1])
    with center:
        with st.container(border=True):
            st.subheader("Welcome back")
            st.write("Enter your phone number and 4-digit PIN to continue.")
            with st.form("login_form"):
                phone = st.text_input("Phone number", placeholder="e.g. 08012345678")
                pin = st.text_input("4-digit PIN", type="password", max_chars=4, placeholder="1234")
                ok = st.form_submit_button("Login", width="stretch", icon=":material/login:")
    if ok:
        if phone_digits(phone) and pin == "1234":
            st.session_state.logged_in = True
            st.session_state.login_phone = phone
            st.session_state.page = "Home"
            st.success("Welcome, Tailor")
            st.rerun()
        else:
            st.error("Enter a valid phone number and the default PIN 1234.")

def add_customer_page():
    st.subheader("Add customer")
    with st.form("add_customer_form", clear_on_submit=False):
        name = st.text_input("Customer name *")
        phone = st.text_input("Phone number")
        gender = st.selectbox("Gender", list(MEASUREMENTS.keys()), format_func=lambda x: {"Male / Agbada":"Male / Agbada","Female":"Female","Child":"Child"}[x])
        photo = st.file_uploader("Customer photo (optional)", type=["png","jpg","jpeg"])
        submitted = st.form_submit_button("Continue to measurements", width="stretch")
    if submitted:
        if not name.strip():
            st.error("Please enter the customer's name.")
        else:
            st.session_state.new_customer = {"name":name.strip(),"phone":phone.strip(),"gender":gender,"photo":img_bytes(photo)}
            st.session_state.page = "Measurements"
            st.rerun()

def measurements_page():
    draft = st.session_state.new_customer
    if not draft:
        st.warning("Start by adding a customer.")
        if st.button("Go to Add Customer"): st.session_state.page = "Add Customer"; st.rerun()
        return
    st.subheader(f"Measurements — {draft['name']}")
    values = {}
    with st.form("measurements_form"):
        cols = st.columns(2)
        for i, field in enumerate(MEASUREMENTS[draft["gender"]]):
            with cols[i % 2]:
                values[field] = st.number_input(f"{field}", min_value=0.0, value=0.0, step=0.25, format="%.2f")
        notes = st.text_area("Notes", placeholder="e.g. Tight fit, no pocket, wants long sleeve")
        save = st.form_submit_button("Save customer", width="stretch")
    if save:
        data = {**draft, "measurements":json.dumps(values), "notes":notes, "style_photo":None, "fabric":"", "due_date":None,
                "total_price":0.0, "deposit_paid":0.0, "status":"Pending"}
        save_customer(data)
        refresh()
        st.session_state.new_customer = None
        st.success("Customer and measurements saved successfully!")
        st.balloons()
        st.session_state.page = "Home"
        st.rerun()

def details_page():
    cid = st.session_state.selected_id
    c = get_customer(cid) if cid else None
    if not c:
        st.warning("Customer not found.")
        return
    st.subheader("Customer and job details")
    if c.get("photo"):
        st.image(c["photo"], width=180, caption="Customer photo", alt="Customer profile")
    name_col, status_col = st.columns([3, 1], vertical_alignment="center")
    name_col.subheader(c["name"])
    status_col.badge(c["status"], color=status_badge(c["status"]))
    st.caption(f"{c.get('phone') or 'No phone number'}  ·  {c['gender']}")
    measurements = json.loads(c.get("measurements") or "{}")
    st.markdown("#### Measurements")
    if measurements:
        st.dataframe(
            pd.DataFrame([{"Measurement": k, "Value": v} for k, v in measurements.items()]),
            hide_index=True,
            width="stretch",
            alt="Saved customer measurements",
        )
    else:
        st.info("No measurements saved.")
    st.markdown("#### Job information")
    style_photo = st.file_uploader("Style photo (optional)", type=["png","jpg","jpeg"], key=f"style_{cid}")
    if c.get("style_photo") and style_photo is None:
        st.image(c["style_photo"], width=180, caption="Saved style photo", alt="Saved clothing style")
    fabric = st.text_input("Fabric", value=c.get("fabric") or "", key=f"fabric_{cid}")
    due_default = date.fromisoformat(c["due_date"]) if c.get("due_date") else date.today()
    due_col, status_col = st.columns(2)
    due = due_col.date_input("Due date", value=due_default, key=f"due_date_{cid}")
    status_options = ["Pending", "Sewing", "Ready", "Collected"]
    status = status_col.selectbox(
        "Status",
        status_options,
        index=status_options.index(c.get("status", "Pending")),
        key=f"status_{cid}",
    )
    total_col, deposit_col = st.columns(2)
    total = total_col.number_input(
        "Total price",
        min_value=0.0,
        value=float(c.get("total_price") or 0),
        step=500.0,
        key=f"total_price_{cid}",
    )
    deposit = deposit_col.number_input(
        "Deposit paid",
        min_value=0.0,
        value=float(c.get("deposit_paid") or 0),
        step=500.0,
        key=f"deposit_paid_{cid}",
    )
    st.metric("Outstanding balance", f"₦{total - deposit:,.2f}", border=True)
    if deposit > total:
        st.warning("Deposit cannot be greater than total price.")
    save_job = st.button("Save job details", width="stretch")
    if save_job:
        if deposit > total:
            st.error("Deposit cannot be greater than total price.")
        else:
            data = {k:c.get(k) for k in ["name","phone","gender","photo","measurements","notes"]}
            data.update({"style_photo":img_bytes(style_photo) if style_photo else c.get("style_photo"),
                         "fabric":fabric,"due_date":due.isoformat(),"total_price":total,"deposit_paid":deposit,"status":status})
            previous = c.get("status")
            save_customer(data, cid)
            refresh()
            st.success("Job details updated.")
            if status == "Ready" and previous != "Ready": st.balloons()
            st.rerun()
    st.markdown("#### Contact customer")
    raw_phone = phone_digits(c.get("phone"))
    if raw_phone:
        wa_phone = raw_phone
        if wa_phone.startswith("0"): wa_phone = "234" + wa_phone[1:]
        msg = quote("Hello, your cloth is ready")
        a, b = st.columns(2)
        with a: st.link_button("Call customer", f"tel:{c.get('phone')}", icon=":material/call:", width="stretch")
        with b: st.link_button("WhatsApp", f"https://wa.me/{wa_phone}?text={msg}", icon=":material/chat:", width="stretch")
    else:
        st.caption("Add a phone number to enable Call and WhatsApp links.")
    if st.button("Back to home", icon=":material/arrow_back:", width="stretch"):
        st.session_state.page = "Home"; st.rerun()

def home_page():
    st.subheader("Your customers")
    search_col, action_col = st.columns([3, 1], vertical_alignment="bottom")
    with search_col:
        st.text_input(
            "Search customers",
            key="search_term",
            placeholder="Search by name or phone number",
            icon=":material/search:",
        )
    with action_col:
        if st.button("Add customer", key="home_add_customer", type="primary", icon=":material/person_add:", width="stretch"):
            st.session_state.page = "Add Customer"
            st.rerun()
    st.segmented_control(
        "Filter customers",
        options=["All", "Due today", "Pending", "Ready"],
        default="All",
        key="home_filter",
        label_visibility="collapsed",
        width="stretch",
    )
    customers = get_customers()
    query = st.session_state.get("search_term","").strip().lower()
    if query:
        customers = [c for c in customers if query in c["name"].lower() or query in (c.get("phone") or "").lower()]
    filt = st.session_state.home_filter
    if filt == "Due today": customers = [c for c in customers if c.get("due_date") == date.today().isoformat()]
    elif filt in ("Pending","Ready"): customers = [c for c in customers if c.get("status") == filt]
    st.caption(f"{len(customers)} customer(s) · Showing: {filt.lower()}")
    if customers:
        for c in customers: customer_card(c)
    else: st.info("No customers match this search.")

def dashboard_page():
    st.subheader("Studio overview")
    customers = get_customers()
    today = date.today().isoformat()
    due = [c for c in customers if c.get("due_date") == today and c.get("status") != "Collected"]
    pending = [c for c in customers if c.get("status") == "Pending"]
    ready = [c for c in customers if c.get("status") == "Ready"]
    sewing = [c for c in customers if c.get("status") == "Sewing"]
    a,b,c,d = st.columns(4)
    a.metric("Total customers", len(customers), border=True)
    b.metric("Due today", len(due), border=True)
    c.metric("Pending", len(pending), border=True)
    d.metric("Ready", len(ready), border=True)
    if sewing:
        st.caption(f"{len(sewing)} job(s) currently sewing")
    st.markdown("#### Due today")
    if due:
        st.dataframe(
            pd.DataFrame([{"Name": x["name"], "Phone": x.get("phone") or "—", "Due date": x["due_date"], "Status": x["status"]} for x in due]),
            width="stretch",
            hide_index=True,
            alt="Jobs due today",
        )
        for item in due:
            if st.button(f"Open {item['name']}", key=f"dash_{item['id']}", icon=":material/arrow_forward:"):
                st.session_state.selected_id=item["id"]; st.session_state.page="Customer Details"; st.rerun()
    else: st.success("No jobs are due today.")
    upcoming = []
    for customer in customers:
        if customer.get("status") == "Collected" or not customer.get("due_date"):
            continue
        due_date = date.fromisoformat(customer["due_date"])
        if today < due_date.isoformat() <= (date.today() + timedelta(days=7)).isoformat():
            upcoming.append(customer)
    st.markdown("#### Coming up this week")
    if upcoming:
        st.dataframe(
            pd.DataFrame([{"Name": x["name"], "Phone": x.get("phone") or "—", "Due date": x["due_date"], "Status": x["status"]} for x in upcoming]),
            width="stretch",
            hide_index=True,
            alt="Jobs due within the next seven days",
        )
    else:
        st.caption("No other jobs are due in the next seven days.")
    if customers:
        st.markdown("#### Job status")
        status_counts = {
            status: sum(customer.get("status") == status for customer in customers)
            for status in ["Pending", "Sewing", "Ready", "Collected"]
        }
        for column, status in zip(st.columns(4), status_counts):
            with column:
                st.metric(status, status_counts[status], border=True)

def workshop_page():
    if "workshop_materials" not in st.session_state:
        st.session_state.workshop_materials = []
    if "workshop_active_tool" not in st.session_state:
        st.session_state.workshop_active_tool = None
    if "workshop_next_material_id" not in st.session_state:
        st.session_state.workshop_next_material_id = 0
    if "workshop_selected_material_id" not in st.session_state:
        st.session_state.workshop_selected_material_id = None
    if "workshop_table_width_cm" not in st.session_state:
        st.session_state.workshop_table_width_cm = 120
    if "workshop_table_depth_cm" not in st.session_state:
        st.session_state.workshop_table_depth_cm = 70

    st.subheader("Virtual workshop")
    st.caption("Set your table size, place a fabric, then choose a tool to start working.")
    table_col, tools_col = st.columns([2.4, 1], gap="large")

    with table_col:
        width_col, depth_col = st.columns(2)
        table_width_cm = width_col.number_input(
            "Table width (cm)",
            min_value=30,
            max_value=500,
            step=5,
            key="workshop_table_width_cm",
            help="Calibrates the ruler and tape-measure readings.",
        )
        table_depth_cm = depth_col.number_input(
            "Table depth (cm)",
            min_value=30,
            max_value=300,
            step=5,
            key="workshop_table_depth_cm",
            help="Calibrates ruler readings when it is vertical.",
        )
        title_col, clear_col = st.columns([4, 1], vertical_alignment="center")
        title_col.markdown("#### Cutting table")
        with clear_col:
            if st.session_state.workshop_materials and st.button(
                "Clear table",
                icon=":material/delete:",
                key="workshop_clear",
                width="stretch",
            ):
                st.session_state.workshop_materials = []
                st.session_state.workshop_selected_material_id = None
                canvas_state = st.session_state.get(
                    "workshop_canvas_state",
                    {"marks": [], "pins": [], "ruler": None},
                )
                st.session_state.workshop_canvas_state = {
                    **canvas_state,
                    "marks": [],
                    "pins": [],
                }

        materials = st.session_state.workshop_materials
        if materials and not any(
            item["id"] == st.session_state.workshop_selected_material_id for item in materials
        ):
            st.session_state.workshop_selected_material_id = materials[-1]["id"]
        active_material = next(
            (
                item for item in materials
                if item["id"] == st.session_state.workshop_selected_material_id
            ),
            None,
        )

        with st.container(border=True):
            active_tool = st.session_state.workshop_active_tool
            if active_tool:
                tool_icons = dict(TAILOR_TOOLS)
                st.badge(
                    f"Selected tool: {active_tool}",
                    icon=tool_icons.get(active_tool, ":material/build:"),
                    color="green",
                )
            if active_material:
                description = f"Top-down cutting table with {active_material['name']} fabric draped over each side"
            else:
                description = "Top-down view of the empty tailor's cutting table"
            table_image = render_workshop_table(active_material)
            image_buffer = io.BytesIO()
            table_image.save(image_buffer, format="PNG")
            canvas_state = st.session_state.get(
                "workshop_canvas_state",
                {"marks": [], "pins": [], "ruler": None},
            )
            canvas_result = WORKSHOP_CANVAS(
                key="workshop_canvas",
                data={
                    "background": base64.b64encode(image_buffer.getvalue()).decode("ascii"),
                    "state": canvas_state,
                    "tool": st.session_state.workshop_active_tool,
                    "hasFabric": active_material is not None,
                    "description": description,
                    "tableWidthCm": table_width_cm,
                    "tableDepthCm": table_depth_cm,
                },
                on_state_change=lambda: None,
                width="stretch",
                height=650,
            )
            if canvas_result.state is not None:
                st.session_state.workshop_canvas_state = canvas_result.state
            st.caption("Overhead view · Fabric drapes over all four table edges")
            instructions = {
                "Fabric scissors": "Drag to cut fabric, or click either edge of a ruler to cut along that side.",
                "Tape measure / tape rule": "Drag on the table to measure. Set the table dimensions above to calibrate centimetre readings.",
                "Straight ruler": "Drag the ruler to position it. Use Rotate ruler to switch between table width and depth.",
                "French curve": "Drag the curve to position it; scissors can follow either curved edge.",
                "Tailor's chalk": "Drag across the fabric to draw chalk pattern lines.",
                "Pins": "Click the fabric to place a pin; click a pin again to remove it.",
                "Seam ripper": "Drag over a chalk line, cut, or pin to remove it.",
                "Pattern paper": "Drag on the fabric to place a pattern-paper piece.",
            }
            if st.session_state.workshop_active_tool:
                st.caption(instructions[st.session_state.workshop_active_tool])
            else:
                st.caption("Choose a tailoring tool to begin working on the table.")

        if materials:
            st.markdown("#### Fabrics on the table")
            for material in list(materials):
                select_col, remove_col = st.columns([3, 1], vertical_alignment="center")
                label = f"On table: {material['name']}" if active_material and material["id"] == active_material["id"] else f"Show {material['name']}"
                if select_col.button(
                    label,
                    key=f"workshop_select_{material['id']}",
                    type="primary" if active_material and material["id"] == active_material["id"] else "secondary",
                    width="stretch",
                ):
                    st.session_state.workshop_selected_material_id = material["id"]
                    st.rerun()
                if remove_col.button(
                    "Remove",
                    key=f"workshop_remove_{material['id']}",
                    icon=":material/close:",
                    width="stretch",
                ):
                    st.session_state.workshop_materials = [
                        item for item in st.session_state.workshop_materials
                        if item["id"] != material["id"]
                    ]
                    if material["id"] == st.session_state.workshop_selected_material_id:
                        remaining = st.session_state.workshop_materials
                        st.session_state.workshop_selected_material_id = remaining[-1]["id"] if remaining else None
                    st.rerun()

    with tools_col:
        st.markdown("#### Tailoring tools")
        for index, (tool, icon) in enumerate(TAILOR_TOOLS):
            selected = st.button(
                tool,
                key=f"workshop_tool_{index}",
                icon=icon,
                type="primary" if st.session_state.workshop_active_tool == tool else "secondary",
                width="stretch",
            )
            if selected:
                st.session_state.workshop_active_tool = tool
                st.rerun()

        st.markdown("#### Fabric library")
        for fabric in FABRIC_SWATCHES:
            with st.container(border=True):
                st.image(fabric_preview(fabric), alt=f"{fabric['name']} fabric sample", width="stretch")
                st.caption(f"{fabric['name']} · {fabric['description']}")
                if st.button(
                    f"Place {fabric['name']}",
                    key=f"workshop_fabric_{fabric['pattern']}",
                    icon=":material/add:",
                    width="stretch",
                ):
                    st.session_state.workshop_next_material_id += 1
                    material_id = st.session_state.workshop_next_material_id
                    st.session_state.workshop_materials.append({
                        "id": material_id,
                        "name": fabric["name"],
                        "fabric": fabric,
                    })
                    st.session_state.workshop_selected_material_id = material_id
                    st.rerun()

        with st.expander("Use your own fabric photo"):
            upload = st.file_uploader(
                "Choose a fabric image",
                type=["png", "jpg", "jpeg", "webp"],
                key="workshop_fabric_upload",
            )
            if upload:
                st.image(upload.getvalue(), alt="Uploaded fabric sample", width="stretch")
                if st.button(
                    "Place uploaded fabric",
                    key="workshop_place_upload",
                    icon=":material/add:",
                    width="stretch",
                ):
                    st.session_state.workshop_next_material_id += 1
                    material_id = st.session_state.workshop_next_material_id
                    st.session_state.workshop_materials.append({
                        "id": material_id,
                        "name": upload.name,
                        "image": upload.getvalue(),
                    })
                    st.session_state.workshop_selected_material_id = material_id
                    st.rerun()

if not st.session_state.logged_in:
    login_page()
else:
    st.sidebar.title("Studio menu")
    st.sidebar.caption("Manage your customers and jobs")
    pages = ["Home", "Add Customer", "Dashboard", "Workshop"]
    current = st.sidebar.radio("Navigation", pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else []),
                               index=(pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else [])).index(st.session_state.page)
                               if st.session_state.page in pages + (["Measurements"] if st.session_state.new_customer else []) + (["Customer Details"] if st.session_state.selected_id else []) else 0)
    st.session_state.page = current
    if st.sidebar.button("Log out", icon=":material/logout:", width="stretch"):
        st.session_state.logged_in = False; st.session_state.page = "Login"; st.rerun()
    st.sidebar.markdown("#### Export data")
    st.sidebar.download_button("Download CSV", data=export_csv(), file_name="tailor_customers.csv", mime="text/csv", icon=":material/download:", width="stretch")
    st.sidebar.download_button("Download Excel", data=export_excel(), file_name="tailor_customers.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/table_view:", width="stretch")
    st.sidebar.download_button("Download backup", data=backup_bytes(), file_name="tailor_app_backup.json", mime="application/json", icon=":material/archive:", width="stretch")
    if st.session_state.page == "Home": home_page()
    elif st.session_state.page == "Add Customer": add_customer_page()
    elif st.session_state.page == "Measurements": measurements_page()
    elif st.session_state.page == "Customer Details": details_page()
    elif st.session_state.page == "Dashboard": dashboard_page()
    elif st.session_state.page == "Workshop": workshop_page()

st.caption("Tailor Measurement Keeper · Customer records are stored in the app's SQLite database.")
