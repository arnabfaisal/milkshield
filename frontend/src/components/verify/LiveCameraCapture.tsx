"use client";

import { useEffect, useRef, useState } from "react";
import { Camera, CircleStop, LoaderCircle, RotateCcw } from "lucide-react";

export interface CapturedCameraFrame {
  imageB64: string;
  dataUrl: string;
  capturedAtUtc: string;
}

interface LiveCameraCaptureProps {
  capturedFrame: CapturedCameraFrame | null;
  onCapture: (frame: CapturedCameraFrame) => void;
  onRetake: () => void;
}

type CameraState = "idle" | "starting" | "ready" | "error";

export default function LiveCameraCapture({
  capturedFrame,
  onCapture,
  onRetake,
}: LiveCameraCaptureProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [state, setState] = useState<CameraState>("idle");
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    const video = videoRef.current;
    const stream = streamRef.current;
    if (video !== null && stream !== null) {
      video.srcObject = stream;
      void video.play().catch(() => {
        setState("error");
        setErrorMessage("Camera preview could not start. Check browser permissions.");
      });
    }
  }, [state]);

  useEffect(
    () => () => {
      streamRef.current?.getTracks().forEach((track) => track.stop());
    },
    []
  );

  async function startCamera() {
    setState("starting");
    setErrorMessage("");
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("This browser does not support live camera capture.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" } },
      });
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = stream;
      setState("ready");
    } catch (error) {
      setState("error");
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Camera access was denied or unavailable."
      );
    }
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setState("idle");
  }

  function captureFrame() {
    const video = videoRef.current;
    if (video === null || video.videoWidth === 0 || video.videoHeight === 0) {
      setState("error");
      setErrorMessage("Wait for the camera preview before capturing.");
      return;
    }
    const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    const context = canvas.getContext("2d");
    if (context === null) {
      setState("error");
      setErrorMessage("The browser could not prepare the camera image.");
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.76);
    const imageB64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
    onCapture({
      imageB64,
      dataUrl,
      capturedAtUtc: new Date().toISOString(),
    });
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setState("idle");
  }

  return (
    <section className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-bold text-slate-900">
            Live-camera attestation only
          </p>
          <p className="mt-0.5 text-[11px] text-slate-600">
            Gallery upload is not available. The frame stays in memory until submitted.
          </p>
        </div>
        {state === "ready" && (
          <button
            className="inline-flex min-h-[52px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-bold text-slate-700"
            onClick={stopCamera}
            type="button"
          >
            <CircleStop aria-hidden="true" className="h-4 w-4" />
            Stop camera
          </button>
        )}
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
        {capturedFrame ? (
          // The preview is generated from a camera frame, never a gallery file.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            alt="Captured live-camera feed tray"
            className="max-h-64 w-full object-contain"
            src={capturedFrame.dataUrl}
          />
        ) : (
          <video
            autoPlay
            className={`max-h-64 min-h-40 w-full object-contain ${
              state === "ready" ? "block" : "hidden"
            }`}
            muted
            playsInline
            ref={videoRef}
          />
        )}
        {state !== "ready" && capturedFrame === null && (
          <div className="flex min-h-40 items-center justify-center px-4 text-center text-sm text-slate-300">
            Camera preview will appear here after permission is granted.
          </div>
        )}
      </div>

      {state === "error" && (
        <p role="alert" className="text-sm text-red-800">
          {errorMessage}
        </p>
      )}
      {capturedFrame ? (
        <button
          className="inline-flex min-h-[52px] items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-800"
          onClick={() => {
            onRetake();
            void startCamera();
          }}
          type="button"
        >
          <RotateCcw aria-hidden="true" className="h-4 w-4" />
          Retake from camera
        </button>
      ) : state === "ready" ? (
        <button
          className="inline-flex min-h-[52px] items-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white"
          onClick={captureFrame}
          type="button"
        >
          <Camera aria-hidden="true" className="h-4 w-4" />
          Capture live frame
        </button>
      ) : (
        <button
          className="inline-flex min-h-[52px] items-center gap-2 rounded-xl bg-emerald-900 px-4 text-sm font-bold text-white disabled:opacity-60"
          disabled={state === "starting"}
          onClick={() => void startCamera()}
          type="button"
        >
          {state === "starting" ? (
            <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
          ) : (
            <Camera aria-hidden="true" className="h-4 w-4" />
          )}
          {state === "starting" ? "Requesting camera…" : "Enable live camera"}
        </button>
      )}
    </section>
  );
}
