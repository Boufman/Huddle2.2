import { useState, useEffect, useRef, useCallback } from "react";

const MANUAL_DEBRIEF_SECONDS = 870; // 14.5 min industry benchmark

/**
 * useTimer — v2
 *  - Uses a ref for the start timestamp so elapsed time is accurate
 *    even across re-renders (no stale closure).
 *  - `stop()` returns the exact elapsed value synchronously (no state lag).
 *  - Optionally syncs start/stop with the backend timer endpoints.
 *  - Exposes `personalBest` from the last session for motivational UI.
 */
export const useTimer = (apiBase = null, token = null) => {
  const [isRunning,      setIsRunning]      = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [sessionId,      setSessionId]      = useState(null);
  const [personalBest,   setPersonalBest]   = useState(null);

  const intervalRef    = useRef(null);
  const startEpochRef  = useRef(null);   // ms epoch when timer started
  const elapsedRef     = useRef(0);      // mirror of elapsedSeconds for sync reads

  // Keep ref in sync with state
  useEffect(() => { elapsedRef.current = elapsedSeconds; }, [elapsedSeconds]);

  // ── Interval driver ───────────────────────────────────────────────────────
  useEffect(() => {
    if (isRunning) {
      intervalRef.current = setInterval(() => {
        const secs = Math.floor((Date.now() - startEpochRef.current) / 1000);
        setElapsedSeconds(secs);
      }, 500); // 500 ms tick for smoother display
    } else {
      clearInterval(intervalRef.current);
    }
    return () => clearInterval(intervalRef.current);
  }, [isRunning]);

  // ── Backend sync helpers ──────────────────────────────────────────────────
  const backendStart = useCallback(async (workOrderId = null) => {
    if (!apiBase || !token) return null;
    try {
      const res = await fetch(`${apiBase}/timer/start`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ work_order_id: workOrderId }),
      });
      if (!res.ok) return null;
      const data = await res.json();
      return data.session_id;
    } catch { return null; }
  }, [apiBase, token]);

  const backendStop = useCallback(async (sid, workOrderId = null) => {
    if (!apiBase || !token || !sid) return null;
    try {
      const url = `${apiBase}/timer/${sid}/stop${workOrderId ? `?work_order_id=${workOrderId}` : ""}`;
      const res = await fetch(url, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) return null;
      return await res.json();
    } catch { return null; }
  }, [apiBase, token]);

  // ── Public API ────────────────────────────────────────────────────────────
  const start = useCallback(async (workOrderId = null) => {
    startEpochRef.current = Date.now();
    setElapsedSeconds(0);
    setIsRunning(true);

    const sid = await backendStart(workOrderId);
    setSessionId(sid);
    return sid;
  }, [backendStart]);

  const stop = useCallback(async (workOrderId = null) => {
    setIsRunning(false);
    const elapsed = elapsedRef.current;

    const result = await backendStop(sessionId, workOrderId);
    if (result?.personal_best) setPersonalBest(result.personal_best);

    return { elapsed, backendResult: result };
  }, [sessionId, backendStop]);

  const reset = useCallback(() => {
    setIsRunning(false);
    setElapsedSeconds(0);
    setSessionId(null);
    startEpochRef.current = null;
  }, []);

  // ── Formatting ────────────────────────────────────────────────────────────
  const fmt = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  };

  const timeSaved = Math.max(0, MANUAL_DEBRIEF_SECONDS - elapsedSeconds);

  // Speed grade: Blitz <2min, Fast <5min, On-Track <10min, Manual >10min
  const speedGrade = () => {
    if (elapsedSeconds < 120)  return { label: "⚡ Blitz",    color: "text-purple-400" };
    if (elapsedSeconds < 300)  return { label: "🚀 Fast",     color: "text-blue-400"   };
    if (elapsedSeconds < 600)  return { label: "✅ On-Track", color: "text-green-400"  };
    return                            { label: "🐢 Manual",   color: "text-amber-400"  };
  };

  return {
    isRunning,
    elapsedSeconds,
    sessionId,
    personalBest,
    start,
    stop,
    reset,
    fmt,
    formattedTime:      fmt(elapsedSeconds),
    timeSaved,
    formattedTimeSaved: fmt(timeSaved),
    speedGrade:         speedGrade(),
    benchmarkSeconds:   MANUAL_DEBRIEF_SECONDS,
  };
};

export default useTimer;
