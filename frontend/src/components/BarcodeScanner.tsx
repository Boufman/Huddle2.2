// @ts-nocheck
import { useEffect, useRef, useState } from "react";
import { BrowserMultiFormatReader } from "@zxing/browser";
import { NotFoundException } from "@zxing/library";
import { Button } from "./ui/button";

interface BarcodeScannerProps {
  onDetected: (value: string) => void;
  onClose: () => void;
}

export default function BarcodeScanner({ onDetected, onClose }: BarcodeScannerProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const readerRef = useRef<BrowserMultiFormatReader | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const detectedRef = useRef(false);

  const [error, setError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;

    const start = async () => {
      try {
        // 🔥 1. Get camera stream yourself (DO NOT let ZXing do this)
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: "environment" }
          },
          audio: false
        });

        if (cancelled) return;

        streamRef.current = stream;

        const video = videoRef.current!;
        video.srcObject = stream;

        // 🔥 Critical for Safari
        await video.play();

        // 🔥 2. Initialise ZXing AFTER video is stable
        const reader = new BrowserMultiFormatReader();
        readerRef.current = reader;

        // Small delay helps Safari stabilise camera
        setTimeout(() => {
          if (cancelled) return;

          setReady(true);

          reader.decodeFromVideoElement(video, (result, err) => {
            if (cancelled) return;

            if (result && !detectedRef.current) {
              detectedRef.current = true;

              // Haptic feedback
              if (navigator.vibrate) navigator.vibrate(80);

              onDetected(result.getText());
            }

            // Ignore "no barcode found" noise
            if (err && !(err instanceof NotFoundException)) {
              console.warn("ZXing error:", err);
            }
          });
        }, 300);

      } catch (e: any) {
        if (!cancelled) {
          if (e?.name === "NotAllowedError") {
            setError("Camera permission denied — please allow access");
          } else {
            setError("Could not start camera");
          }
        }
      }
    };

    start();

    return () => {
      cancelled = true;

      // 🔥 Stop ZXing
      readerRef.current?.reset();

      // 🔥 Stop camera properly
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop());
      }
    };
  }, [onDetected]);

  return (
    <div className="fixed inset-0 z-50 bg-black flex flex-col">
      {/* Viewfinder */}
      <div className="relative flex-1 overflow-hidden">
        <video
          ref={videoRef}
          className="w-full h-full object-cover"
          playsInline
          muted
          autoPlay
        />

        {/* Targeting overlay */}
        {ready && !error && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
            <div className="absolute inset-0 bg-black/40" />

            <div className="relative w-64 h-40">
              <div className="absolute inset-0 border-2 border-white/20 rounded-lg" />

              {[
                "top-0 left-0 border-t-2 border-l-2 rounded-tl-lg",
                "top-0 right-0 border-t-2 border-r-2 rounded-tr-lg",
                "bottom-0 left-0 border-b-2 border-l-2 rounded-bl-lg",
                "bottom-0 right-0 border-b-2 border-r-2 rounded-br-lg",
              ].map((cls, i) => (
                <div
                  key={i}
                  className={`absolute w-6 h-6 border-primary ${cls}`}
                />
              ))}

              <div className="absolute inset-x-0 top-1/2 h-px bg-primary/70 animate-pulse" />
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="absolute inset-0 flex items-center justify-center p-6">
            <div className="bg-card rounded-xl p-6 text-center space-y-3 max-w-xs">
              <div className="text-3xl">📷</div>
              <p className="text-sm text-muted-foreground">{error}</p>
              <Button onClick={onClose} className="w-full">Close</Button>
            </div>
          </div>
        )}

        {/* Loading */}
        {!ready && !error && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-white/60 text-sm animate-pulse">
              Starting camera…
            </div>
          </div>
        )}
      </div>

      {/* Bottom bar */}
      <div className="bg-black/90 px-6 py-5 flex flex-col items-center gap-3">
        <p className="text-white/60 text-xs text-center">
          Point at a barcode — it will scan automatically
        </p>

        <Button
          variant="outline"
          onClick={onClose}
          className="w-full max-w-xs border-white/20 text-white hover:bg-white/10"
        >
          Cancel
        </Button>
      </div>
    </div>
  );
}
