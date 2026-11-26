import { afterEach, describe, expect, it, vi } from "vitest";
import { mlWarmupMessage, watchMlWarmup, type MlWarmupState } from "../src/lib/ml-warmup";

type WarmupRequest = (signal: AbortSignal) => Promise<{ state: MlWarmupState }>;

function installDocument(initialVisibility: "visible" | "hidden" = "visible") {
  const target = new EventTarget();
  let visibility = initialVisibility;
  Object.defineProperty(target, "visibilityState", { get: () => visibility, configurable: true });
  vi.stubGlobal("document", target as Document);
  return {
    setVisibility(value: "visible" | "hidden") {
      visibility = value;
      target.dispatchEvent(new Event("visibilitychange"));
    },
  };
}

const flush = async () => {
  await Promise.resolve();
  await Promise.resolve();
  await Promise.resolve();
};

function rejectOnAbort(signal: AbortSignal) {
  return new Promise<{ state: MlWarmupState }>((_resolve, reject) => {
    signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
  });
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("automatic ML warm-up polling", () => {
  it("polls immediately, transitions from starting to ready, then displays the ready message", async () => {
    vi.useFakeTimers();
    installDocument();
    const request = vi.fn<WarmupRequest>()
      .mockResolvedValueOnce({ state: "starting" })
      .mockResolvedValueOnce({ state: "ready" });
    const onState = vi.fn();
    const stop = watchMlWarmup(request, onState);

    await flush();
    expect(request).toHaveBeenCalledTimes(1);
    expect(onState).toHaveBeenLastCalledWith("starting");
    await vi.advanceTimersByTimeAsync(3_000);
    expect(request).toHaveBeenCalledTimes(2);
    expect(onState).toHaveBeenLastCalledWith("ready");
    expect(mlWarmupMessage(onState.mock.lastCall?.[0])).toBe("Language detection ready.");
    await vi.advanceTimersByTimeAsync(50_000);
    expect(request).toHaveBeenCalledTimes(2);
    stop();
  });

  it("pauses while hidden and immediately resumes when visible, including rechecking after ready", async () => {
    vi.useFakeTimers();
    const page = installDocument();
    const request = vi.fn<WarmupRequest>()
      .mockResolvedValueOnce({ state: "starting" })
      .mockResolvedValueOnce({ state: "ready" })
      .mockResolvedValueOnce({ state: "ready" });
    const onState = vi.fn();
    const stop = watchMlWarmup(request, onState);

    await flush();
    expect(request).toHaveBeenCalledTimes(1);
    page.setVisibility("hidden");
    await vi.advanceTimersByTimeAsync(30_000);
    expect(request).toHaveBeenCalledTimes(1);

    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(2);
    expect(onState).toHaveBeenLastCalledWith("ready");

    page.setVisibility("hidden");
    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(3);
    expect(onState).toHaveBeenLastCalledWith("ready");
    stop();
  });

  it("does not report a hidden-tab request abort as a connection failure", async () => {
    vi.useFakeTimers();
    const page = installDocument();
    const request = vi.fn<WarmupRequest>()
      .mockImplementationOnce((signal) => rejectOnAbort(signal))
      .mockResolvedValueOnce({ state: "ready" });
    const onState = vi.fn();
    const stop = watchMlWarmup(request, onState);
    await flush();
    expect(request).toHaveBeenCalledTimes(1);

    page.setVisibility("hidden");
    await flush();
    expect(onState).not.toHaveBeenCalledWith("unavailable");

    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(2);
    expect(onState).toHaveBeenLastCalledWith("ready");
    stop();
  });

  it("prevents overlapping requests and duplicate retry timers", async () => {
    vi.useFakeTimers();
    const page = installDocument();
    let resolveFirst!: (value: { state: MlWarmupState }) => void;
    const request = vi.fn<WarmupRequest>()
      .mockImplementationOnce(() => new Promise((resolve) => { resolveFirst = resolve; }))
      .mockResolvedValueOnce({ state: "starting" });
    const stop = watchMlWarmup(request, vi.fn());

    expect(request).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(request).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
    resolveFirst({ state: "starting" });
    await flush();
    expect(vi.getTimerCount()).toBe(1);

    page.setVisibility("hidden");
    expect(vi.getTimerCount()).toBe(0);
    page.setVisibility("visible");
    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(2);
    expect(vi.getTimerCount()).toBe(1);
    stop();
  });

  it("cleans up retry timers, aborts active requests, and removes the visibility listener on unmount", async () => {
    vi.useFakeTimers();
    const page = installDocument();
    const request = vi.fn<WarmupRequest>()
      .mockResolvedValueOnce({ state: "starting" })
      .mockImplementationOnce((signal) => rejectOnAbort(signal));
    const stop = watchMlWarmup(request, vi.fn());
    await flush();
    expect(vi.getTimerCount()).toBe(1);

    page.setVisibility("hidden");
    expect(vi.getTimerCount()).toBe(0);
    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(2);
    const activeSignal = request.mock.calls[1][0];
    stop();
    expect(activeSignal.aborted).toBe(true);
    await flush();
    expect(vi.getTimerCount()).toBe(0);

    page.setVisibility("hidden");
    page.setVisibility("visible");
    await flush();
    expect(request).toHaveBeenCalledTimes(2);
  });

  it("retries network failures with the existing three-second first backoff", async () => {
    vi.useFakeTimers();
    installDocument();
    const request = vi.fn<WarmupRequest>()
      .mockRejectedValueOnce(new Error("network"))
      .mockResolvedValueOnce({ state: "starting" });
    const onState = vi.fn();
    const stop = watchMlWarmup(request, onState);
    await flush();
    expect(onState).toHaveBeenLastCalledWith("unavailable");
    expect(mlWarmupMessage("unavailable")).toBe("Unable to connect. Retrying…");
    await vi.advanceTimersByTimeAsync(2_999);
    expect(request).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(request).toHaveBeenCalledTimes(2);
    stop();
  });
});
