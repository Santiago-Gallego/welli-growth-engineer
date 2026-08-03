import { useEffect, useMemo, useRef, useState } from "react";
import "./App.css";
import { scoreLead } from "./lib/api";
import { AB_COPY } from "./lib/abCopy";
import {
  getOrAssignVariant,
  getHistory,
  getStats,
  pushHistoryEntry,
  trackCompletion,
  trackView,
} from "./lib/storage";

const ESPECIALIDADES = [
  "odontologia",
  "estetica",
  "medicina_general",
  "veterinaria",
  "oftalmologia",
  "ortopedia",
  "fertilidad",
  "ginecologia",
  "bariatrica",
  "otro",
];

const CIUDADES = ["Bogota", "Medellin", "Cali", "Barranquilla", "Bucaramanga", "Cartagena", "Otra"];

const initialForm = {
  especialidad: "estetica",
  ciudad: "Bogota",
  num_sedes: 1,
  usa_crm: false,
  cantidad_doctores: "",
  volumen_mensual_pacientes: "",
  especialidades_secundarias: "",
};

function App() {
  const [variant] = useState(getOrAssignVariant);
  const [stats, setStats] = useState(getStats);
  const [history, setHistory] = useState(getHistory);
  const [form, setForm] = useState(initialForm);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const trackedView = useRef(false);

  useEffect(() => {
    if (trackedView.current) return;
    trackedView.current = true;
    setStats(trackView(variant));
  }, [variant]);

  const copy = AB_COPY[variant];

  const conversion = useMemo(() => {
    const rate = (v) => (v.views > 0 ? ((v.completions / v.views) * 100).toFixed(1) : "0.0");
    return { A: rate(stats.A), B: rate(stats.B) };
  }, [stats]);

  function handleChange(e) {
    const { name, value, type, checked } = e.target;
    setForm((f) => ({ ...f, [name]: type === "checkbox" ? checked : value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    setResult(null);
    setStats(trackView(variant));

    const payload = {
      especialidad: form.especialidad,
      ciudad: form.ciudad,
      num_sedes: Number(form.num_sedes) || 1,
      usa_crm: form.usa_crm,
      cantidad_doctores: form.cantidad_doctores === "" ? null : Number(form.cantidad_doctores),
      volumen_mensual_pacientes:
        form.volumen_mensual_pacientes === "" ? null : Number(form.volumen_mensual_pacientes),
      especialidades_secundarias: form.especialidades_secundarias
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };

    try {
      const data = await scoreLead(payload);
      setResult(data);
      setStats(trackCompletion(variant));
      setHistory(
        pushHistoryEntry({
          timestamp: new Date().toISOString(),
          especialidad: payload.especialidad,
          ciudad: payload.ciudad,
          num_sedes: payload.num_sedes,
          score: data.score,
          grade: data.grade,
          variant,
        })
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <header className="hero">
        <span className="badge">Welli · Aliados médicos</span>
        <h1>{copy.headline}</h1>
        <p>{copy.sub}</p>
        <span className="variant-tag">Variante asignada: {variant}</span>
      </header>

      <div className="layout">
        <form className="card form" onSubmit={handleSubmit}>
          <h2>Perfil del aliado</h2>

          <label>
            Especialidad
            <select name="especialidad" value={form.especialidad} onChange={handleChange}>
              {ESPECIALIDADES.map((e) => (
                <option key={e} value={e}>
                  {e.replace("_", " ")}
                </option>
              ))}
            </select>
          </label>

          <label>
            Ciudad
            <select name="ciudad" value={form.ciudad} onChange={handleChange}>
              {CIUDADES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>

          <label>
            Número de sedes
            <input
              type="number"
              name="num_sedes"
              min="1"
              max="200"
              value={form.num_sedes}
              onChange={handleChange}
              required
            />
          </label>

          <hr />
          <h3>Cuéntanos más de tu operación</h3>

          <label className="checkbox">
            <input type="checkbox" name="usa_crm" checked={form.usa_crm} onChange={handleChange} />
            Usamos un CRM o sistema de gestión de pacientes
          </label>

          <label>
            Cantidad de doctores en la sede
            <input
              type="number"
              name="cantidad_doctores"
              min="0"
              value={form.cantidad_doctores}
              onChange={handleChange}
              placeholder="ej. 3"
            />
          </label>

          <label>
            Volumen mensual estimado de pacientes atendidos
            <input
              type="number"
              name="volumen_mensual_pacientes"
              min="0"
              value={form.volumen_mensual_pacientes}
              onChange={handleChange}
              placeholder="ej. 150"
            />
          </label>

          <label>
            Especialidades secundarias (separadas por coma)
            <input
              type="text"
              name="especialidades_secundarias"
              value={form.especialidades_secundarias}
              onChange={handleChange}
              placeholder="ej. ortopedia, medicina_general"
            />
          </label>

          <button type="submit" disabled={loading}>
            {loading ? "Calculando..." : copy.cta}
          </button>

          {error && <p className="error">{error}</p>}
        </form>

        <div className="side">
          {result && (
            <div className="card result">
              <h2>
                Score: {result.score} <span className={`grade grade-${result.grade}`}>{result.grade}</span>
              </h2>
              <p className="explicacion">{result.explicacion}</p>
              <ul className="breakdown">
                <li>Especialidad: {result.breakdown.especialidad} pts</li>
                <li>Sedes: {result.breakdown.num_sedes} pts</li>
                <li>Ciudad: {result.breakdown.ciudad} pts</li>
                <li>Enriquecimiento: {result.breakdown.enriquecimiento} pts</li>
              </ul>
            </div>
          )}

          <div className="card">
            <h2>A/B test del copy</h2>
            <table>
              <thead>
                <tr>
                  <th>Variante</th>
                  <th>Vistas</th>
                  <th>Completados</th>
                  <th>Conversión</th>
                </tr>
              </thead>
              <tbody>
                <tr className={variant === "A" ? "current" : ""}>
                  <td>A · "{AB_COPY.A.headline}"</td>
                  <td>{stats.A.views}</td>
                  <td>{stats.A.completions}</td>
                  <td>{conversion.A}%</td>
                </tr>
                <tr className={variant === "B" ? "current" : ""}>
                  <td>B · "{AB_COPY.B.headline}"</td>
                  <td>{stats.B.views}</td>
                  <td>{stats.B.completions}</td>
                  <td>{conversion.B}%</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="card">
            <h2>Historial (este navegador)</h2>
            {history.length === 0 && <p className="muted">Sin envíos todavía.</p>}
            <ul className="history">
              {history.map((h, i) => (
                <li key={i}>
                  <strong>{h.especialidad}</strong> · {h.ciudad} · {h.num_sedes} sede(s) →{" "}
                  <span className={`grade grade-${h.grade}`}>{h.grade}</span> ({h.score})
                  <span className="muted"> · variante {h.variant}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;
