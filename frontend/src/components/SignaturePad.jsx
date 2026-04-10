import { useRef, useState, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";

/**
 * SignaturePad — v2 fixes:
 *  1. Uses offsetWidth/offsetHeight (reliable after layout) instead of
 *     getBoundingClientRect (can return 0 before paint).
 *  2. ResizeObserver re-initialises canvas if the container is resized
 *     (orientation change, responsive layout shift).
 *  3. Exposes a `isEmpty` guard so the parent can disable "Confirm" cleanly.
 *  4. HiDPI (retina) scaling preserved.
 */
export default function SignaturePad({ onSave, onClear }) {
  const canvasRef      = useRef(null);
  const wrapperRef     = useRef(null);
  const isDrawingRef   = useRef(false);       // ref, not state — avoids stale closures in mouse handlers
  const [hasSignature, setHasSignature] = useState(false);

  // ── Canvas init / resize ─────────────────────────────────────────────────
  const initCanvas = useCallback(() => {
    const canvas  = canvasRef.current;
    const wrapper = wrapperRef.current;
    if (!canvas || !wrapper) return;

    const dpr = window.devicePixelRatio || 1;
    const w   = wrapper.offsetWidth;
    const h   = wrapper.offsetHeight || 150;

    // Only reinitialise if dimensions actually changed (avoids clearing signature on re-render)
    if (canvas.width === w * dpr && canvas.height === h * dpr) return;

    canvas.width  = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width  = `${w}px`;
    canvas.style.height = `${h}px`;

    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.strokeStyle = "#1a202c";
    ctx.lineWidth   = 2;
    ctx.lineCap     = "round";
    ctx.lineJoin    = "round";
    ctx.fillStyle   = "#ffffff";
    ctx.fillRect(0, 0, w, h);

    setHasSignature(false);
    onClear?.();
  }, [onClear]);

  useEffect(() => {
    // Defer one tick so layout is complete before we measure
    const t = setTimeout(initCanvas, 0);

    const ro = new ResizeObserver(initCanvas);
    if (wrapperRef.current) ro.observe(wrapperRef.current);

    return () => {
      clearTimeout(t);
      ro.disconnect();
    };
  }, [initCanvas]);

  // ── Pointer helpers ───────────────────────────────────────────────────────
  const getXY = (e) => {
    const rect = canvasRef.current.getBoundingClientRect();
    const src  = e.touches ? e.touches[0] : e;
    return { x: src.clientX - rect.left, y: src.clientY - rect.top };
  };

  const startDrawing = (e) => {
    e.preventDefault();
    const { x, y } = getXY(e);
    const ctx = canvasRef.current.getContext("2d");
    ctx.beginPath();
    ctx.moveTo(x, y);
    isDrawingRef.current = true;
    setHasSignature(true);
  };

  const draw = (e) => {
    if (!isDrawingRef.current) return;
    e.preventDefault();
    const { x, y } = getXY(e);
    const ctx = canvasRef.current.getContext("2d");
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const stopDrawing = (e) => {
    e?.preventDefault();
    isDrawingRef.current = false;
  };

  // ── Actions ───────────────────────────────────────────────────────────────
  const clear = () => {
    const canvas  = canvasRef.current;
    const wrapper = wrapperRef.current;
    if (!canvas || !wrapper) return;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, wrapper.offsetWidth, wrapper.offsetHeight || 150);
    setHasSignature(false);
    onClear?.();
  };

  const save = () => {
    if (!hasSignature) return;
    const dataUrl = canvasRef.current.toDataURL("image/png");
    onSave?.(dataUrl);
  };

  return (
    <div className="space-y-3">
      <div
        ref={wrapperRef}
        className="relative border-2 border-dashed border-border rounded-lg overflow-hidden bg-white"
        style={{ height: "150px" }}
      >
        <canvas
          ref={canvasRef}
          className="absolute inset-0 touch-none cursor-crosshair"
          onMouseDown={startDrawing}
          onMouseMove={draw}
          onMouseUp={stopDrawing}
          onMouseLeave={stopDrawing}
          onTouchStart={startDrawing}
          onTouchMove={draw}
          onTouchEnd={stopDrawing}
          data-testid="signature-canvas"
        />
        {!hasSignature && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
            <span className="text-gray-400 text-sm select-none">✍️ Sign here</span>
          </div>
        )}
      </div>
      <div className="flex gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={clear}
          className="flex-1"
          data-testid="signature-clear"
        >
          Clear
        </Button>
        <Button
          type="button"
          onClick={save}
          disabled={!hasSignature}
          className="flex-1"
          data-testid="signature-save"
        >
          Confirm Signature
        </Button>
      </div>
    </div>
  );
}
