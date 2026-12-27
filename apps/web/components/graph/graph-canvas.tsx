"use client"

import { useEffect, useRef } from "react"
import type { Core, Css, ElementDefinition, StylesheetJson } from "cytoscape"
import { Maximize, Minus, Plus } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { NodeKind, ProjectGraph } from "@/lib/paper-format"

/**
 * One colour per node type, for light and dark pages. Amber is kept for warnings,
 * so no type uses it. Each type also has its own shape, so colour isn't the only cue.
 */
export const KIND_STYLE: Record<
  NodeKind,
  { light: string; dark: string; shape: Css.NodeShape }
> = {
  paper: { light: "#4f46e5", dark: "#818cf8", shape: "round-rectangle" },
  model: { light: "#0891b2", dark: "#22d3ee", shape: "ellipse" },
  dataset: { light: "#059669", dark: "#34d399", shape: "round-hexagon" },
  metric: { light: "#c026d3", dark: "#e879f9", shape: "round-diamond" },
}

function short(text: string, length: number) {
  return text.length > length ? `${text.slice(0, length - 1).trimEnd()}…` : text
}

function elements(graph: ProjectGraph): ElementDefinition[] {
  const nodes: ElementDefinition[] = graph.nodes.map((node) => ({
    group: "nodes",
    data: {
      id: node.id,
      kind: node.kind,
      label:
        node.kind === "paper"
          ? `${short(node.label, 38)}${node.year ? ` (${node.year})` : ""}`
          : short(node.label, 30),
      // Entities grow with the number of papers that use them.
      size:
        node.kind === "paper"
          ? 30
          : Math.min(64, 18 + 10 * Math.sqrt(node.degree)),
    },
  }))
  const edges: ElementDefinition[] = graph.edges.map((edge) => ({
    group: "edges",
    data: {
      id: `${edge.paper_id}-${edge.entity_id}`,
      source: edge.paper_id,
      target: edge.entity_id,
      evidence: edge.evidence,
    },
  }))
  return [...nodes, ...edges]
}

function stylesheet(dark: boolean): StylesheetJson {
  const text = dark ? "#e4e4e7" : "#27272a"
  const page = dark ? "#18181b" : "#ffffff"
  const line = dark ? "#52525b" : "#d4d4d8"
  const selected = dark ? "#fafafa" : "#18181b"
  const colour = (kind: NodeKind) => KIND_STYLE[kind][dark ? "dark" : "light"]
  return [
    {
      selector: "node",
      style: {
        width: "data(size)",
        height: "data(size)",
        label: "data(label)",
        color: text,
        "font-family": "ui-sans-serif, system-ui, sans-serif",
        "font-size": 11,
        "text-valign": "bottom",
        "text-margin-y": 5,
        "text-wrap": "wrap",
        "text-max-width": "140px",
        "text-background-color": page,
        "text-background-opacity": 0.8,
        "text-background-padding": "2px",
        "text-background-shape": "roundrectangle",
        // Labels vanish when zoomed far out, so a big graph stays readable.
        "min-zoomed-font-size": 7,
        "border-width": 2,
        "border-color": page,
        "transition-property": "opacity, border-width",
        "transition-duration": 150,
      },
    },
    ...(Object.keys(KIND_STYLE) as NodeKind[]).map((kind) => ({
      selector: `node[kind = "${kind}"]`,
      style: {
        "background-color": colour(kind),
        shape: KIND_STYLE[kind].shape,
      },
    })),
    { selector: 'node[kind = "paper"]', style: { "font-weight": 600 } },
    {
      selector: "edge",
      style: {
        width: 1.5,
        "line-color": line,
        "curve-style": "straight",
        opacity: 0.9,
        "transition-property": "opacity, line-color, width",
        "transition-duration": 150,
      },
    },
    // Unverified evidence is never drawn like confirmed evidence.
    {
      selector: 'edge[evidence = "unverified"]',
      style: { "line-style": "dashed", "line-dash-pattern": [5, 4] },
    },
    { selector: ".faded", style: { opacity: 0.12 } },
    {
      selector: "edge.near",
      style: { width: 2.5, "line-color": dark ? "#a1a1aa" : "#71717a" },
    },
    {
      selector: "node:selected",
      style: { "border-width": 4, "border-color": selected },
    },
    { selector: "node.hover", style: { "border-color": selected } },
  ]
}

type Props = {
  graph: ProjectGraph
  hidden: ReadonlySet<NodeKind>
  selectedId: string | null
  onSelect: (id: string | null) => void
  dark: boolean
}

export default function GraphCanvas({
  graph,
  hidden,
  selectedId,
  onSelect,
  dark,
}: Props) {
  const box = useRef<HTMLDivElement>(null)
  const cyRef = useRef<Core | null>(null)
  const onSelectRef = useRef(onSelect)
  // The latest values, read when the graph is first drawn.
  const startRef = useRef({ dark, hidden, selectedId })

  useEffect(() => {
    onSelectRef.current = onSelect
    startRef.current = { dark, hidden, selectedId }
  })

  // Draw the graph; again only when its data changes (after a merge, say).
  useEffect(() => {
    let cy: Core | null = null
    let cancelled = false
    import("cytoscape").then(({ default: cytoscape }) => {
      if (cancelled || !box.current) return
      const start = startRef.current
      cy = cytoscape({
        container: box.current,
        elements: elements(graph),
        style: stylesheet(start.dark),
        minZoom: 0.15,
        maxZoom: 3,
        wheelSensitivity: 0.3,
        boxSelectionEnabled: false,
        selectionType: "single",
        layout: {
          name: "cose",
          animate: false,
          randomize: true,
          nodeRepulsion: () => 9000,
          idealEdgeLength: () => 90,
          nodeOverlap: 20,
          padding: 40,
          componentSpacing: 80,
        },
      })
      cyRef.current = cy
      applyHidden(cy, start.hidden)
      if (start.selectedId) cy.getElementById(start.selectedId).select()
      highlight(cy)

      cy.on("tap", "node", (event) => onSelectRef.current(event.target.id()))
      cy.on("tap", (event) => {
        if (event.target === cy) onSelectRef.current(null)
      })
      cy.on("select unselect", "node", () => cy && highlight(cy))
      cy.on("mouseover", "node", (event) => {
        event.target.addClass("hover")
        if (box.current) box.current.style.cursor = "pointer"
      })
      cy.on("mouseout", "node", (event) => {
        event.target.removeClass("hover")
        if (box.current) box.current.style.cursor = ""
      })
    })
    return () => {
      cancelled = true
      cy?.destroy()
      cyRef.current = null
    }
  }, [graph])

  useEffect(() => {
    cyRef.current?.style(stylesheet(dark))
  }, [dark])

  useEffect(() => {
    if (cyRef.current) applyHidden(cyRef.current, hidden)
  }, [hidden])

  // Follow the selection made outside the canvas (search, the side panel).
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    const current = cy.$("node:selected")
    if (current.length === 1 && current.id() === selectedId) return
    current.unselect()
    if (!selectedId) return
    const node = cy.getElementById(selectedId)
    if (node.empty()) return
    node.select()
    cy.animate({
      center: { eles: node },
      zoom: Math.max(cy.zoom(), 1),
      duration: 300,
    })
  }, [selectedId])

  const zoomBy = (factor: number) => {
    const cy = cyRef.current
    if (!cy) return
    cy.animate({
      zoom: {
        level: cy.zoom() * factor,
        position: { x: cy.width() / 2, y: cy.height() / 2 },
      },
      duration: 150,
    })
  }

  return (
    <div className="relative size-full">
      <div
        ref={box}
        className="size-full"
        role="img"
        aria-label="Graph of the project's papers and the names they use. Use “Find a name” or the side panel to move around without a mouse."
      />
      <div className="absolute right-3 bottom-3 flex flex-col gap-1">
        <Button
          size="icon"
          variant="outline"
          className="size-8 bg-background/90"
          onClick={() => zoomBy(1.3)}
          aria-label="Zoom in"
        >
          <Plus aria-hidden />
        </Button>
        <Button
          size="icon"
          variant="outline"
          className="size-8 bg-background/90"
          onClick={() => zoomBy(1 / 1.3)}
          aria-label="Zoom out"
        >
          <Minus aria-hidden />
        </Button>
        <Button
          size="icon"
          variant="outline"
          className="size-8 bg-background/90"
          onClick={() =>
            cyRef.current?.animate({
              fit: { eles: cyRef.current.elements(":visible"), padding: 40 },
              duration: 300,
            })
          }
          aria-label="Fit the whole graph"
        >
          <Maximize aria-hidden />
        </Button>
      </div>
    </div>
  )
}

function applyHidden(cy: Core, hidden: ReadonlySet<NodeKind>) {
  cy.batch(() => {
    cy.nodes().forEach((node) => {
      node.style("display", hidden.has(node.data("kind")) ? "none" : "element")
    })
  })
}

/** Selected: it and its neighbours stand out, the rest fades. */
function highlight(cy: Core) {
  cy.batch(() => {
    cy.elements().removeClass("faded near")
    const selected = cy.$("node:selected")
    if (selected.empty()) return
    const near = selected.closedNeighborhood()
    cy.elements().not(near).addClass("faded")
    near.edges().addClass("near")
  })
}
