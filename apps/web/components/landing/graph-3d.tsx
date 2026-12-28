"use client"

import { useEffect, useRef } from "react"

/**
 * The landing page's decorative graph, in 3D: papers (squares) linked to models
 * (circles), datasets (hexagons) and metrics (diamonds), in the graph's colours.
 * It turns slowly and can be dragged. No data: it only shows the idea.
 * Still when the visitor prefers reduced motion; paused while off screen.
 */

type Kind = "paper" | "model" | "dataset" | "metric"

const COLOURS: Record<Kind, { light: string; dark: string }> = {
  paper: { light: "#4f46e5", dark: "#818cf8" },
  model: { light: "#0891b2", dark: "#22d3ee" },
  dataset: { light: "#059669", dark: "#34d399" },
  metric: { light: "#c026d3", dark: "#e879f9" },
}

// Positions in a cube from -1 to 1, and a size. Fixed, so every visit looks the same.
const NODES: { kind: Kind; at: [number, number, number]; size: number }[] = [
  { kind: "paper", at: [-0.75, -0.55, 0.35], size: 15 },
  { kind: "paper", at: [0.55, -0.7, -0.3], size: 15 },
  { kind: "paper", at: [0.8, 0.45, 0.4], size: 15 },
  { kind: "paper", at: [-0.6, 0.65, -0.45], size: 15 },
  { kind: "paper", at: [0.05, 0.15, 0.9], size: 15 },
  { kind: "paper", at: [-0.1, -0.2, -0.95], size: 15 },
  { kind: "dataset", at: [0, 0, 0], size: 22 },
  { kind: "model", at: [0.6, -0.05, 0.05], size: 16 },
  { kind: "model", at: [-0.85, 0.05, 0.1], size: 11 },
  { kind: "metric", at: [0.15, 0.85, 0.15], size: 13 },
  { kind: "metric", at: [-0.25, -0.9, 0.05], size: 11 },
  { kind: "dataset", at: [0.65, -0.5, 0.55], size: 10 },
  { kind: "model", at: [-0.45, 0.2, 0.85], size: 10 },
]

// [paper, name, dashed?]: a dashed line is an unverified link, as in the app.
const EDGES: [number, number, boolean?][] = [
  [0, 6],
  [1, 6],
  [2, 6],
  [3, 6],
  [4, 6],
  [5, 6],
  [1, 7],
  [2, 7],
  [4, 7, true],
  [0, 8],
  [3, 8, true],
  [2, 9],
  [3, 9],
  [4, 9],
  [0, 10],
  [1, 10, true],
  [5, 10],
  [1, 11],
  [2, 11, true],
  [0, 12],
  [4, 12],
] // fmt: skip

const TURN_PER_SECOND = 0.18 // radians
const TILT = -0.35
// How far the eye is from the centre: further away means a gentler perspective.
const DISTANCE = 4.5
const SHAPE_SCALE = 1.4
// The furthest any node is from the centre, and the largest node.
const FARTHEST = Math.max(
  ...NODES.map(({ at: [x, y, z] }) => Math.hypot(x, y, z))
)
const LARGEST = Math.max(...NODES.map((n) => n.size))
// The furthest from the centre a node can appear on screen, over every turn (in
// units of reach): a node nearer the eye looks bigger but also sits more in front.
const EXTENT = Math.max(
  ...Array.from({ length: 101 }, (_, i) => {
    const z = FARTHEST * (i / 50 - 1)
    return (Math.sqrt(FARTHEST ** 2 - z ** 2) * DISTANCE) / (DISTANCE + z)
  })
)

export function Graph3D({ className }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext("2d")
    if (!canvas || !context) return

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    let yaw = 0.6
    let pitch = TILT
    let dragging: { x: number; y: number; yaw: number; pitch: number } | null =
      null
    let visible = true
    let frame = 0
    let last = performance.now()
    let width = 0
    let height = 0

    const resize = () => {
      const box = canvas.getBoundingClientRect()
      const ratio = window.devicePixelRatio || 1
      width = box.width
      height = box.height
      canvas.width = Math.round(width * ratio)
      canvas.height = Math.round(height * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      draw()
    }

    function project([x, y, z]: [number, number, number]) {
      // Turn around the vertical axis, then tilt.
      const cy = Math.cos(yaw)
      const sy = Math.sin(yaw)
      const x1 = x * cy + z * sy
      const z1 = -x * sy + z * cy
      const cp = Math.cos(pitch)
      const sp = Math.sin(pitch)
      const y2 = y * cp - z1 * sp
      const z2 = y * sp + z1 * cp
      const scale = DISTANCE / (DISTANCE + z2)
      // Sized so that, however it turns, the outermost shape stays inside the canvas.
      const room = Math.min(width, height) / 2 - LARGEST * SHAPE_SCALE * 1.4
      const reach = room / EXTENT
      return {
        x: width / 2 + x1 * reach * scale,
        y: height / 2 + y2 * reach * scale,
        scale,
        depth: z2, // larger is further away
      }
    }

    function shape(kind: Kind, x: number, y: number, r: number) {
      if (!context) return
      context.beginPath()
      if (kind === "model") context.arc(x, y, r, 0, Math.PI * 2)
      else if (kind === "paper")
        context.roundRect(x - r, y - r, r * 2, r * 2, r * 0.35)
      else if (kind === "metric") {
        context.moveTo(x, y - r * 1.25)
        context.lineTo(x + r * 1.25, y)
        context.lineTo(x, y + r * 1.25)
        context.lineTo(x - r * 1.25, y)
        context.closePath()
      } else
        for (let i = 0; i < 6; i++) {
          const a = (Math.PI / 3) * i
          const px = x + r * Math.cos(a)
          const py = y + r * Math.sin(a)
          if (i === 0) context.moveTo(px, py)
          else context.lineTo(px, py)
        }
      context.closePath()
    }

    function draw() {
      if (!context || width === 0) return
      const dark = document.documentElement.classList.contains("dark")
      context.clearRect(0, 0, width, height)
      const points = NODES.map((n) => project(n.at))

      // Lines first, fainter when further away.
      context.lineWidth = 1.5
      for (const [a, b, dashed] of EDGES) {
        const p = points[a]
        const q = points[b]
        const near = 1 - ((p.depth + q.depth) / 2 + 1) / 2 // 1 near, 0 far
        context.strokeStyle = dark
          ? `rgba(161,161,170,${0.25 + 0.5 * near})`
          : `rgba(113,113,122,${0.2 + 0.45 * near})`
        context.setLineDash(dashed ? [5, 4] : [])
        context.beginPath()
        context.moveTo(p.x, p.y)
        context.lineTo(q.x, q.y)
        context.stroke()
      }
      context.setLineDash([])

      // Shapes from the back to the front, so near ones cover far ones.
      const order = NODES.map((_, i) => i).sort(
        (i, j) => points[j].depth - points[i].depth
      )
      for (const i of order) {
        const node = NODES[i]
        const p = points[i]
        const colour = COLOURS[node.kind][dark ? "dark" : "light"]
        context.globalAlpha = 0.55 + 0.45 * (1 - (p.depth + 1) / 2)
        context.shadowColor = colour
        context.shadowBlur = dark ? 18 * p.scale : 0
        context.fillStyle = colour
        shape(node.kind, p.x, p.y, node.size * SHAPE_SCALE * p.scale)
        context.fill()
      }
      context.globalAlpha = 1
      context.shadowBlur = 0
    }

    function tick(now: number) {
      const seconds = Math.min((now - last) / 1000, 0.1)
      last = now
      if (!dragging && !still) yaw += TURN_PER_SECOND * seconds
      draw()
      if (visible && !still) frame = requestAnimationFrame(tick)
    }

    const start = () => {
      cancelAnimationFrame(frame)
      last = performance.now()
      if (!still) frame = requestAnimationFrame(tick)
    }

    const onDown = (event: PointerEvent) => {
      dragging = { x: event.clientX, y: event.clientY, yaw, pitch }
      canvas.setPointerCapture(event.pointerId)
    }
    const onMove = (event: PointerEvent) => {
      if (!dragging) return
      yaw = dragging.yaw + (event.clientX - dragging.x) * 0.01
      pitch = Math.max(
        -1.2,
        Math.min(1.2, dragging.pitch + (event.clientY - dragging.y) * 0.01)
      )
      if (still) draw()
    }
    const onUp = () => {
      dragging = null
    }

    const watchSize = new ResizeObserver(resize)
    watchSize.observe(canvas)
    const watchView = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      if (visible) start()
      else cancelAnimationFrame(frame)
    })
    watchView.observe(canvas)
    // Redraw when the theme changes, even while still.
    const watchTheme = new MutationObserver(draw)
    watchTheme.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class"],
    })
    canvas.addEventListener("pointerdown", onDown)
    canvas.addEventListener("pointermove", onMove)
    canvas.addEventListener("pointerup", onUp)
    canvas.addEventListener("pointercancel", onUp)
    resize()
    start()

    return () => {
      cancelAnimationFrame(frame)
      watchSize.disconnect()
      watchView.disconnect()
      watchTheme.disconnect()
      canvas.removeEventListener("pointerdown", onDown)
      canvas.removeEventListener("pointermove", onMove)
      canvas.removeEventListener("pointerup", onUp)
      canvas.removeEventListener("pointercancel", onUp)
    }
  }, [])

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={className}
      style={{ touchAction: "none", cursor: "grab" }}
    />
  )
}
