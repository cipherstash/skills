type LoadingState = { status: "loading" };
type SuccessState = { status: "success"; data: string[] };
type ErrorState = { status: "error"; error: Error };
/** The state of a request, told apart by `status`. */
export type RequestState = LoadingState | SuccessState | ErrorState;

/**
 * Renders a request's state. The switch handles every `status`, so the
 * compiler reports a new one that it misses.
 */
export function renderState(state: RequestState): string {
  switch (state.status) {
    case "loading":
      return "Loading…";
    case "success":
      return state.data.join(", ");
    case "error":
      return state.error.message;
    default: {
      const _exhaustive: never = state;
      throw new Error("Unhandled state");
    }
  }
}
