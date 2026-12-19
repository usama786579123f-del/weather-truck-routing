// Index = risk level number returned by the API (0-4).
export const RISK = [
  { name: "Low", color: "#22a652" },
  { name: "Moderate", color: "#f2c200" },
  { name: "High", color: "#f28a00" },
  { name: "Severe", color: "#d92d20" },
  { name: "No Travel", color: "#111111" },
];

// Route colours are deliberately different from the risk colours.
export const ROUTE_COLORS = { A: "#2563eb", B: "#9333ea", C: "#0d9488" };

const timeFormats = new Map();

// Format a moment in the origin's time zone, e.g. "Dec 21, 4:35 AM CST".
export function formatTime(ms, timeZone) {
  if (!timeFormats.has(timeZone)) {
    timeFormats.set(
      timeZone,
      new Intl.DateTimeFormat("en-US", {
        timeZone,
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZoneName: "short",
      })
    );
  }
  return timeFormats.get(timeZone).format(ms);
}
