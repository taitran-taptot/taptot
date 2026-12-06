"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import PoseOverlay from "@/components/fitness-test/PoseOverlay";
import { useLandscape } from "@/components/fitness-test/useLandscape";
import EventResultPopup, { plankResultCopy } from "@/components/fitness-test/EventResultPopup";
import { brandRichText } from "@/components/brandRichText";
import { PRIVACY_HREF, TERMS_HREF } from "@/lib/legalMeta";
import {
  CAMERA_HEIGHT,
  CAMERA_WIDTH,
  PoseEngine,
  cameraErrorMessage,
  PlankDetector,
  PLANK_FORM_BREAK_MS,
  PUSHUP_PREP_SEC,
  PUSHUP_ROUND_MS,
  ScreenWakeLock,
  savePlankDiscount,
  savePushupTicket,
  unlockBeeps,
  plankRoundStatus,
  type ExerciseProgress,
  type Point2D,
} from "@/lib/fitness-tracker";
import { formatCountdown } from "@/lib/fitness-tracker/session/offers";
import { useEventListed, useSiteCopy } from "@/lib/useSiteCopy";
import { pushupChallengeApi } from "@/lib/pushupChallengeApi";

export default function PlankDiscountSession() {
  const router = useRouter();
  const rules = useSiteCopy().events.plank;
  const listed = useEventListed(1);
  const videoRef = useRef<HTMLVideoElement>(null);
  const engineRef = useRef<PoseEngine | null>(null);
  const detectorRef = useRef(new PlankDetector());
  const wakeRef = useRef(new ScreenWakeLock());
  const lastUiAtRef = useRef(0);
  const lastUiKeyRef = useRef("");
  const phaseRef = useRef<"idle" | "loading" | "countdown" | "running" | "done">("idle");
  const runningStartedAtRef = useRef(0);
  const brokenSinceRef = useRef<number | null>(null);
  const failedRef = useRef(false);
  const finishingRef = useRef(false);
  const sessionIdRef = useRef("");

  const [phase, setPhase] = useState<"idle" | "loading" | "countdown" | "running" | "done">("idle");
  const [left, setLeft] = useState(PUSHUP_PREP_SEC);
  const [elapsed, setElapsed] = useState(0);
  const [progress, setProgress] = useState<ExerciseProgress | null>(null);
  const [landmarks, setLandmarks] = useState<Point2D[] | null>(null);
  const [error, setError] = useState("");
  const [breakLeft, setBreakLeft] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  const [camBusy, setCamBusy] = useState(false);
  const landscape = useLandscape();
  const wide = landscape && phase !== "idle";

  phaseRef.current = phase;

  useEffect(() => {
    return () => {
      engineRef.current?.stop();
      void wakeRef.current.release();
    };
  }, []);

  const finish = useCallback((formFailed: boolean) => {
    if (finishingRef.current || phaseRef.current === "done") return;
    finishingRef.current = true;
    failedRef.current = formFailed;
    setFailed(formFailed);
    setPhase("done");
    phaseRef.current = "done";
    engineRef.current?.stop();
    void wakeRef.current.release();
    if (formFailed) return;
    savePlankDiscount();
    const sid = sessionIdRef.current;
    if (!sid) return;
    void pushupChallengeApi
      .finishSession(sid, 0, "plank")
      .then((out) => {
        if (out.ticket) savePushupTicket(out.ticket);
      })
      .catch(() => {
        /* local plank discount already saved */
      });
  }, []);

  async function startCam() {
    setError("");
    finishingRef.current = false;
    failedRef.current = false;
    setFailed(false);
    sessionIdRef.current = "";
    const video = videoRef.current;
    if (!video) return;
    setCamBusy(true);
    engineRef.current?.stop();
    const engine = new PoseEngine();
    engineRef.current = engine;
    detectorRef.current.reset();
    brokenSinceRef.current = null;
    setBreakLeft(null);
    let cameraOn = false;
    try {
      void pushupChallengeApi
        .startSession()
        .then((started) => {
          sessionIdRef.current = started.session_id;
        })
        .catch(() => {
          /* ticket may fail later; camera still works */
        });
      await unlockBeeps();
      await wakeRef.current.request();
      await engine.startCamera(video);
      cameraOn = true;
      setPhase("loading");
      phaseRef.current = "loading";
      await engine.startPose(video, (frame) => {
        detectorRef.current.process(frame.landmarks);
        const prog = detectorRef.current.getProgress();
        const scored = phaseRef.current === "running";
        if (scored) {
          if (prog.isValidForm) brokenSinceRef.current = null;
          else if (brokenSinceRef.current == null) brokenSinceRef.current = performance.now();
        }
        const key = `${prog.state ?? ""}:${prog.isValidForm}`;
        const now = performance.now();
        if (key !== lastUiKeyRef.current || now - lastUiAtRef.current >= 100) {
          lastUiKeyRef.current = key;
          lastUiAtRef.current = now;
          setLandmarks(frame.landmarks);
          setProgress(prog);
        }
      });
      setPhase("countdown");
    } catch (err) {
      if (!cameraOn) {
        engine.stop();
        engineRef.current = null;
        setPhase("idle");
        phaseRef.current = "idle";
      }
      setError(cameraErrorMessage(err));
    } finally {
      setCamBusy(false);
    }
  }

  useEffect(() => {
    if (phase !== "countdown") return;
    setLeft(PUSHUP_PREP_SEC);
    const id = window.setInterval(() => {
      setLeft((n) => {
        if (n <= 1) {
          window.clearInterval(id);
          runningStartedAtRef.current = performance.now();
          brokenSinceRef.current = null;
          detectorRef.current.reset();
          setBreakLeft(null);
          setElapsed(0);
          phaseRef.current = "running";
          setPhase("running");
          return 0;
        }
        return n - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [phase]);

  useEffect(() => {
    if (phase !== "running") return;
    const id = window.setInterval(() => {
      const now = performance.now();
      const started = runningStartedAtRef.current;
      setElapsed(Math.max(0, Math.floor((now - started) / 1000)));
      const brokenSince = brokenSinceRef.current;
      const status = plankRoundStatus(started, brokenSince, now);
      if (status === "failed") {
        window.clearInterval(id);
        finish(true);
        return;
      }
      if (brokenSince != null) {
        setBreakLeft(Math.max(1, Math.ceil((PLANK_FORM_BREAK_MS - (now - brokenSince)) / 1000)));
      } else {
        setBreakLeft(null);
      }
      if (status === "success") {
        window.clearInterval(id);
        finish(false);
      }
    }, 200);
    return () => window.clearInterval(id);
  }, [finish, phase]);

  const result = plankResultCopy(!failed);
  if (listed === null) return null;
  if (listed === false) {
    return (
      <div className="rounded-3xl bg-white px-6 py-10 text-center shadow-soft ring-1 ring-slate-200">
        <p className="text-lg font-bold text-slate-900">Sự kiện này đang tạm ẩn.</p>
        <Link
          href="/sukien"
          className="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-slate-900 px-5 text-sm font-bold text-white"
        >
          Về trang sự kiện
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <header className={`rounded-3xl bg-gradient-to-br from-emerald-50 to-white px-6 py-8 shadow-soft ring-1 ring-emerald-100 ${wide ? "hidden" : ""}`}>
        <button
          type="button"
          className="mb-4 inline-flex min-h-11 items-center rounded-xl border border-emerald-200 bg-white px-4 py-2 text-sm font-bold text-emerald-800 transition hover:bg-emerald-50"
          onClick={() => {
            if (typeof window !== "undefined" && window.history.length > 1) {
              router.back();
              return;
            }
            router.push("/sukien");
          }}
        >
          ← Quay lại
        </button>
        <h1 className="type-display">{rules.heading}</h1>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-slate-600">
          <li>{brandRichText(rules.prep)}</li>
          <li>{brandRichText(rules.form)}</li>
          <li>{brandRichText(rules.start)}</li>
          <li>
            {rules.camera_title}
            <ul className="mt-1 list-disc space-y-0.5 pl-5">
              {rules.camera.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </li>
          <li>
            Bằng cách nhấp chuột vào nút{" "}
            <span className="whitespace-nowrap">「Bật camera」</span> là bạn đã đồng ý với{" "}
            <Link
              href={TERMS_HREF}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
            >
              điều khoản
            </Link>{" "}
            và{" "}
            <Link
              href={PRIVACY_HREF}
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
            >
              chính sách bảo mật
            </Link>{" "}
            của {brandRichText("TAPTOT")}.
          </li>
        </ol>
        {error && <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
        {(phase === "idle" || (phase === "loading" && error)) && (
          <button
            type="button"
            className="mt-4 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-bold text-white disabled:opacity-60"
            disabled={camBusy}
            onClick={() => void startCam()}
          >
            {camBusy ? "Đang bật camera…" : error ? "Thử lại" : "Bật camera"}
          </button>
        )}
      </header>

      <div
        className={
          wide
            ? "fixed inset-0 z-50 flex flex-col bg-slate-950 text-white"
            : "relative overflow-hidden rounded-3xl bg-slate-950 text-white shadow-soft"
        }
      >
        <div className={wide ? "relative min-h-0 flex-1 bg-black" : "relative aspect-[4/3] bg-black"}>
          <video
            ref={videoRef}
            className={wide ? "h-full w-full object-contain" : "h-full w-full object-cover"}
            playsInline
            muted
            style={{ transform: "scaleX(-1)" }}
          />
          <div className="absolute inset-0" style={{ transform: "scaleX(-1)" }}>
            <PoseOverlay
              landmarks={landmarks}
              width={CAMERA_WIDTH}
              height={CAMERA_HEIGHT}
              valid={progress?.isValidForm ?? true}
            />
          </div>
          {phase === "idle" && !camBusy && (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-950/40">
              <p className="text-sm text-slate-200">
                Bấm <span className="whitespace-nowrap">「Bật camera」</span> ở trên để bắt đầu.
              </p>
            </div>
          )}
          {(phase === "loading" || (phase === "idle" && camBusy)) && !error && (
            <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/45">
              <p className="text-lg font-bold">{camBusy && phase === "idle" ? "Đang bật camera…" : "Đang tải nhận dạng…"}</p>
              <p className="mt-2 px-4 text-center text-sm text-slate-200">Giữ người trong khung hình.</p>
            </div>
          )}
          {phase === "countdown" && (
            <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/55">
              <p className="text-7xl font-bold">{left}</p>
              <p className="mt-2 text-sm">Vào plank, đếm ngược xong giữ trong 1 phút.</p>
            </div>
          )}
          {phase === "running" && breakLeft != null && (
            <div className="absolute inset-x-0 bottom-4 flex justify-center">
              <p className="rounded-2xl bg-slate-950/80 px-4 py-2 text-sm font-bold">
                Vỡ form. Đồng hồ vẫn chạy. Còn {breakLeft} giây trước khi thất bại.
              </p>
            </div>
          )}
          {wide && (
            <button
              type="button"
              className="absolute left-4 top-4 z-10 inline-flex min-h-11 items-center rounded-xl bg-white/90 px-4 py-2 text-sm font-bold text-emerald-800"
              onClick={() => {
                if (typeof window !== "undefined" && window.history.length > 1) {
                  router.back();
                  return;
                }
                router.push("/sukien");
              }}
            >
              ← Quay lại
            </button>
          )}
        </div>
        <div className="flex items-center justify-between px-5 py-4">
          <p className="text-lg font-bold">Plank 1 phút</p>
          <div className="text-right">
            <p className="text-xl font-bold">
              {phase === "running"
                ? formatCountdown(Math.max(0, PUSHUP_ROUND_MS / 1000 - elapsed))
                : phase === "done"
                  ? "Kết thúc"
                  : "—"}
            </p>
            {phase === "running" && (
              <p className="mt-0.5 text-xs font-semibold text-emerald-200">Còn lại trong vòng 1 phút</p>
            )}
            {wide && progress && phase === "running" && (
              <p className={`mt-1 text-xs font-semibold ${progress.isValidForm ? "text-emerald-200" : "text-rose-200"}`}>
                {progress.statusText}
              </p>
            )}
          </div>
        </div>
      </div>

      {error && <p className="text-sm text-rose-600">{error}</p>}
      {progress && phase === "running" && !wide && (
        <p className={progress.isValidForm ? "text-sm text-brand-700" : "text-sm text-rose-600"}>
          {progress.statusText}
        </p>
      )}

      {phase === "done" && <EventResultPopup open {...result} />}
    </div>
  );
}
