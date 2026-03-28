'use client'

import { useEffect, useMemo, useRef, useState } from 'react'

type ViewState = {
  scale: number
  offsetX: number
  offsetY: number
}

const MIN_SCALE = 0.15
const MAX_SCALE = 8
const WHEEL_ZOOM_FACTOR = 0.0015
const CLICK_ZOOM_MULTIPLIER = 1.25

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value))
}

export function ZoomCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const containerRef = useRef<HTMLDivElement | null>(null)
  const dragStateRef = useRef<{ x: number; y: number; dragging: boolean } | null>(null)

  const [view, setView] = useState<ViewState>({
    scale: 1,
    offsetX: 0,
    offsetY: 0
  })

  useEffect(() => {
    const container = containerRef.current
    const canvas = canvasRef.current
    if (!container || !canvas) {
      return
    }

    const context = canvas.getContext('2d')
    if (!context) {
      return
    }

    const resize = () => {
      const { width, height } = container.getBoundingClientRect()
      const dpr = window.devicePixelRatio || 1

      canvas.width = Math.floor(width * dpr)
      canvas.height = Math.floor(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`

      context.setTransform(dpr, 0, 0, dpr, 0, 0)
      draw(context, width, height, view)
    }

    resize()
    window.addEventListener('resize', resize)

    return () => {
      window.removeEventListener('resize', resize)
    }
  }, [view])

  const viewLabel = useMemo(
    () => `scale ${view.scale.toFixed(2)} • x ${view.offsetX.toFixed(0)} • y ${view.offsetY.toFixed(0)}`,
    [view]
  )

  const zoomAtPoint = (clientX: number, clientY: number, nextScale: number) => {
    const container = containerRef.current
    if (!container) {
      return
    }

    const rect = container.getBoundingClientRect()
    const cx = clientX - rect.left
    const cy = clientY - rect.top

    setView((prev) => {
      const scale = clamp(nextScale, MIN_SCALE, MAX_SCALE)
      const worldX = (cx - prev.offsetX) / prev.scale
      const worldY = (cy - prev.offsetY) / prev.scale

      return {
        scale,
        offsetX: cx - worldX * scale,
        offsetY: cy - worldY * scale
      }
    })
  }

  return (
    <div
      ref={containerRef}
      className="relative h-screen w-screen overflow-hidden"
      onWheel={(event) => {
        event.preventDefault()
        const delta = -event.deltaY * WHEEL_ZOOM_FACTOR
        zoomAtPoint(event.clientX, event.clientY, view.scale * (1 + delta))
      }}
      onClick={(event) => {
        zoomAtPoint(event.clientX, event.clientY, view.scale * CLICK_ZOOM_MULTIPLIER)
      }}
      onMouseDown={(event) => {
        dragStateRef.current = {
          x: event.clientX,
          y: event.clientY,
          dragging: true
        }
      }}
      onMouseMove={(event) => {
        const dragState = dragStateRef.current
        if (!dragState?.dragging) {
          return
        }

        const dx = event.clientX - dragState.x
        const dy = event.clientY - dragState.y

        dragStateRef.current = {
          ...dragState,
          x: event.clientX,
          y: event.clientY
        }

        setView((prev) => ({
          ...prev,
          offsetX: prev.offsetX + dx,
          offsetY: prev.offsetY + dy
        }))
      }}
      onMouseUp={() => {
        if (dragStateRef.current) {
          dragStateRef.current.dragging = false
        }
      }}
      onMouseLeave={() => {
        if (dragStateRef.current) {
          dragStateRef.current.dragging = false
        }
      }}
    >
      <canvas ref={canvasRef} className="block h-full w-full" />
      <div className="pointer-events-none absolute bottom-3 left-3 rounded border border-zinc-700 bg-black/70 px-3 py-2 text-xs text-zinc-300">
        {viewLabel}
      </div>
    </div>
  )
}

function draw(context: CanvasRenderingContext2D, width: number, height: number, view: ViewState) {
  context.clearRect(0, 0, width, height)

  context.save()
  context.fillStyle = '#020617'
  context.fillRect(0, 0, width, height)

  context.translate(view.offsetX, view.offsetY)
  context.scale(view.scale, view.scale)

  drawGrid(context, width / view.scale, height / view.scale)

  context.fillStyle = '#38bdf8'
  context.beginPath()
  context.arc(0, 0, 35, 0, Math.PI * 2)
  context.fill()

  context.restore()
}

function drawGrid(context: CanvasRenderingContext2D, width: number, height: number) {
  const gridSize = 96

  context.strokeStyle = 'rgba(148, 163, 184, 0.25)'
  context.lineWidth = 1

  const minX = -2000
  const maxX = 2000 + width
  const minY = -2000
  const maxY = 2000 + height

  for (let x = minX; x <= maxX; x += gridSize) {
    context.beginPath()
    context.moveTo(x, minY)
    context.lineTo(x, maxY)
    context.stroke()
  }

  for (let y = minY; y <= maxY; y += gridSize) {
    context.beginPath()
    context.moveTo(minX, y)
    context.lineTo(maxX, y)
    context.stroke()
  }
}
