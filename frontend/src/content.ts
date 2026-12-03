import { Brain, Layers3, ScanSearch, Waves } from "lucide-react";
import type { Strategy } from "./api";

export const strategies = {
  none: { name: "No memory", detail: "Start fresh on every turn using only the current question and system instructions.", icon: Waves, tone: "violet" },
  window: { name: "Sliding window", detail: "Bring the latest conversation turns forward for continuity.", icon: Layers3, tone: "blue" },
  summary: { name: "Summary memory", detail: "Keep recent turns and a compact record of earlier discussion.", icon: Brain, tone: "mint" },
  semantic: { name: "Semantic memory", detail: "Retrieve saved memories related to the question, within their approved scope.", icon: ScanSearch, tone: "amber" },
} satisfies Record<Strategy, { name: string; detail: string; icon: typeof Brain; tone: string }>;

export function displayDate(value: string, withTime = false) {
  return new Intl.DateTimeFormat(undefined, {
    month: "short", day: "numeric",
    ...(withTime ? { hour: "numeric", minute: "2-digit" } : {}),
  }).format(new Date(value));
}
