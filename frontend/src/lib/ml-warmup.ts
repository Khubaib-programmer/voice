export type MlWarmupState = "starting" | "ready" | "unavailable";

const retryDelays = [3_000, 5_000, 8_000, 13_000, 20_000];

export function watchMlWarmup(
  request: (signal: AbortSignal) => Promise<{ state: MlWarmupState }>,
  onState: (state: MlWarmupState) => void,
) {
  const pageDocument = typeof document === "undefined" ? undefined : document;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let activeController: AbortController | undefined;
  let requestInFlight = false;
  let paused = pageDocument?.visibilityState === "hidden";
  let disposed = false;
  let requestGeneration = 0;
  let attempts = 0;

  const schedule = (delay: number) => {
    if (disposed || paused || requestInFlight || timer) return;
    timer = setTimeout(() => {
      timer = undefined;
      void poll();
    }, delay);
  };

  const poll = async () => {
    if (disposed || paused || requestInFlight || pageDocument?.visibilityState === "hidden") return;
    requestInFlight = true;
    const controller = new AbortController();
    activeController = controller;
    const generation = ++requestGeneration;
    let nextState: MlWarmupState | undefined;

    try {
      const result = await request(controller.signal);
      if (disposed || paused || generation !== requestGeneration) return;
      onState(result.state);
      nextState = result.state;
    } catch {
      if (disposed || paused || generation !== requestGeneration || controller.signal.aborted) return;
      onState("unavailable");
      nextState = "unavailable";
    } finally {
      if (generation === requestGeneration) {
        requestInFlight = false;
        activeController = undefined;
        if (nextState === "ready") {
          attempts = 0;
        } else if (nextState) {
          schedule(retryDelays[Math.min(attempts, retryDelays.length - 1)]);
          attempts += 1;
        }
      }
    }
  };

  const onVisibilityChange = () => {
    if (pageDocument?.visibilityState === "hidden" && !paused) {
      paused = true;
      if (timer) clearTimeout(timer);
      timer = undefined;
      requestGeneration += 1;
      requestInFlight = false;
      activeController?.abort();
      activeController = undefined;
    } else if (pageDocument?.visibilityState === "visible" && paused && !disposed) {
      paused = false;
      void poll();
    }
  };
  pageDocument?.addEventListener("visibilitychange", onVisibilityChange);
  if (!paused) void poll();

  return () => {
    disposed = true;
    if (timer) clearTimeout(timer);
    timer = undefined;
    requestGeneration += 1;
    activeController?.abort();
    activeController = undefined;
    requestInFlight = false;
    pageDocument?.removeEventListener("visibilitychange", onVisibilityChange);
  };
}

export function mlWarmupMessage(state: MlWarmupState) {
  if (state === "ready") return "Language detection ready.";
  if (state === "unavailable") return "Unable to connect. Retrying…";
  return "Waking up language detection model…";
}
