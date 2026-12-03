import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";

beforeEach(() => {
  vi.stubGlobal("scrollTo", vi.fn());
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const summary = {
  conversations: 0, memories: 0, inspected_turns: 0, average_input_tokens: null,
};

test("shows API metrics and opens the guided recall experiment", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url.includes("/analytics/summary")) return Response.json(summary);
    return Response.json([]);
  }));
  render(<App />);
  expect(await screen.findByText("Backend connected")).toBeTruthy();
  expect(await screen.findAllByText("0")).toHaveLength(3);
  fireEvent.click(screen.getByRole("button", { name: "Open the guide" }));
  expect(screen.getByRole("heading", { name: "Run your first recall experiment" })).toBeTruthy();
});

test("shows the connection error and persists the dark theme choice", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("Offline"); }));
  render(<App />);
  expect(await screen.findByRole("alert")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Switch to dark mode" }));
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(localStorage.getItem("chatmind-theme")).toBe("dark");
});

test("allows a benchmark run after loading the empty analytics view", async () => {
  const fetcher = vi.fn(async (url: string, options?: RequestInit) => {
    if (url.includes("/evaluations/latest")) return Response.json(null);
    if (url.includes("/analytics/summary")) return Response.json({
      ...summary, messages: 0, shared_memories: 0, retrieved_memories: 0,
      average_generation_ms: null, average_retrieved_memories: null, by_strategy: {},
    });
    if (url.includes("/evaluations/run") && options?.method === "POST") {
      return Response.json({ detail: "Benchmark temporarily unavailable." }, { status: 503 });
    }
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetcher);
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Analytics" }));
  expect(await screen.findByText("No runs yet. Run the benchmark to see results.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Run benchmark" }));
  expect(await screen.findByText("Benchmark temporarily unavailable.")).toBeTruthy();
});
