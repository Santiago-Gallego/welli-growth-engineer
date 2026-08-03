// Persistencia en localStorage. No se guarda PII (nombre, nit, contacto) --
// solo el perfil de negocio del aliado y el resultado del score.

const KEYS = {
  variant: "welli_ab_variant",
  stats: "welli_ab_stats",
  history: "welli_lead_history",
};

export function getOrAssignVariant() {
  // Override manual para QA/demos: ?variant=A o ?variant=B en la URL fuerza
  // la variante (y la deja persistida, como si hubiera tocado por azar).
  const forced = new URLSearchParams(window.location.search).get("variant");
  if (forced === "A" || forced === "B") {
    localStorage.setItem(KEYS.variant, forced);
    return forced;
  }

  let variant = localStorage.getItem(KEYS.variant);
  if (variant !== "A" && variant !== "B") {
    variant = Math.random() < 0.5 ? "A" : "B";
    localStorage.setItem(KEYS.variant, variant);
  }
  return variant;
}

function readStats() {
  try {
    const raw = JSON.parse(localStorage.getItem(KEYS.stats));
    return {
      A: { views: raw?.A?.views ?? 0, completions: raw?.A?.completions ?? 0 },
      B: { views: raw?.B?.views ?? 0, completions: raw?.B?.completions ?? 0 },
    };
  } catch {
    return { A: { views: 0, completions: 0 }, B: { views: 0, completions: 0 } };
  }
}

function writeStats(stats) {
  localStorage.setItem(KEYS.stats, JSON.stringify(stats));
}

export function getStats() {
  return readStats();
}

export function trackView(variant) {
  const stats = readStats();
  stats[variant].views += 1;
  writeStats(stats);
  return stats;
}

export function trackCompletion(variant) {
  const stats = readStats();
  stats[variant].completions += 1;
  writeStats(stats);
  return stats;
}

export function getHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEYS.history)) ?? [];
  } catch {
    return [];
  }
}

export function pushHistoryEntry(entry) {
  const history = getHistory();
  history.unshift(entry);
  localStorage.setItem(KEYS.history, JSON.stringify(history.slice(0, 20)));
  return history;
}
