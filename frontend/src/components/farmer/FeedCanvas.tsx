"use client";

import { useEffect, useRef } from "react";
import type { VisionResult } from "@/types/api";

interface FeedCanvasProps {
  imageSrc: string | null;
  presetLabel: string;
  vision: VisionResult | null;
  showBoxes: boolean;
  showGradCam: boolean;
  isLoading: boolean;
}

export function FeedCanvas({
  imageSrc,
  presetLabel,
  vision,
  showBoxes,
  showGradCam,
  isLoading,
}: FeedCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;

    const drawOverlays = () => {
      if (!vision) return;

      if (showGradCam && vision.quality.passed) {
        ctx.save();
        const cellWidth = w / vision.heatmapGrid.length;
        const cellHeight = h / vision.heatmapGrid.length;
        vision.heatmapGrid.forEach((row, y) => {
          row.forEach((activation, x) => {
            if (activation < 0.2) return;
            ctx.fillStyle = `rgba(239, 68, 68, ${Math.min(0.55, activation * 0.55)})`;
            ctx.fillRect(x * cellWidth, y * cellHeight, cellWidth + 1, cellHeight + 1);
          });
        });
        ctx.restore();
      }

      if (showBoxes && vision.status === "OK") {
        ctx.save();
        ctx.lineWidth = 2.5;
        ctx.font = "700 15px 'Hind Siliguri', 'Noto Sans Bengali', sans-serif";
        for (const box of vision.detections) {
          const bx = box.x * w;
          const by = box.y * h;
          const bw = box.w * w;
          const bh = box.h * h;
          const stroke =
            box.label === "mold_spot" || box.label === "unhealthy"
              ? "#B4452A"
              : box.label === "healthy" || box.label === "intact"
                ? "#3A6342"
                : "#C98A1B";

          ctx.strokeStyle = stroke;
          ctx.strokeRect(bx, by, bw, bh);

          const labelText =
            box.label === "healthy" || box.label === "intact"
              ? "ভালো"
              : box.label === "unhealthy"
                ? "খারাপ"
                : box.label.replace("_", " ");
          const textW = ctx.measureText(labelText).width + 10;
          ctx.fillStyle = stroke;
          ctx.fillRect(bx, Math.max(0, by - 18), textW, 18);
          ctx.fillStyle = "#FFFFFF";
          ctx.fillText(labelText, bx + 5, Math.max(12, by - 5));
        }
        ctx.restore();
      }
    };

    if (imageSrc) {
      const img = new Image();
      img.onload = () => {
        ctx.clearRect(0, 0, w, h);
        ctx.drawImage(img, 0, 0, w, h);
        drawOverlays();
      };
      img.src = imageSrc;
      return;
    }

    // Procedural maize tray backdrop when using quick-test presets
    ctx.clearRect(0, 0, w, h);
    const bg = ctx.createLinearGradient(0, 0, w, h);
    bg.addColorStop(0, "#302D27");
    bg.addColorStop(1, "#1C1B17");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    // Subtle kernel grid
    for (let i = 0; i < 64; i++) {
      const kx = ((i * 53) % (w - 30)) + 15;
      const ky = ((i * 37) % (h - 30)) + 15;
      ctx.fillStyle =
        i % 5 === 0 && (vision?.damagedKernelPct ?? 0) > 15
          ? "rgba(180, 120, 45, 0.72)"
          : "rgba(234, 179, 8, 0.45)";
      ctx.beginPath();
      ctx.ellipse(kx, ky, 9, 6, (i % 4) * 0.4, 0, Math.PI * 2);
      ctx.fill();
    }

    if (vision?.status === "ABSTAIN") {
      ctx.fillStyle = "rgba(15, 23, 42, 0.72)";
      ctx.fillRect(0, 0, w, h);
    }

    drawOverlays();
  }, [imageSrc, vision, showBoxes, showGradCam]);

  return (
    <div className="relative rounded-lg overflow-hidden border border-slate-200 bg-slate-900 aspect-[4/3] w-full">
      <canvas
        ref={canvasRef}
        width={480}
        height={360}
        className="w-full h-full object-cover block"
        aria-label={`Feed inspection canvas for ${presetLabel}`}
      />

      {/* Top telemetry pill */}
      <div className="absolute top-2.5 left-2.5 right-2.5 flex items-center justify-between gap-2 pointer-events-none">
        <span className="px-2.5 py-1 rounded-lg bg-slate-950/80 backdrop-blur text-white font-bengali text-sm font-semibold tabular-nums">
          {isLoading
            ? "দেখা হচ্ছে…"
            : vision
              ? `খারাপ দানা ${String(Math.round(vision.damagedKernelPct)).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[Number(d)])}%`
              : "ছবির অপেক্ষায়"}
        </span>
        {vision?.status === "ABSTAIN" && !isLoading && (
          <span className="px-2 py-1 rounded-lg bg-slate-950/80 backdrop-blur text-violet-200 font-mono text-[11px] font-semibold">
            নিশ্চিত নয়
          </span>
        )}
      </div>

      {isLoading && (
        <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-[2px] flex items-center justify-center">
          <div className="px-4 py-2 rounded-xl bg-white/95 text-slate-900 font-bengali text-sm font-bold animate-pulse">
            ফোনে দেখা হচ্ছে…
          </div>
        </div>
      )}
      {vision?.status === "ABSTAIN" && !isLoading && (
        <div className="absolute inset-x-3 bottom-3 rounded-lg bg-violet-950/90 px-3 py-2 text-center font-bengali text-sm font-bold text-white">
          ছবি থেকে নিশ্চিত নয় — আবার তুলুন বা স্ট্রিপ টেস্ট করান
        </div>
      )}
    </div>
  );
}
