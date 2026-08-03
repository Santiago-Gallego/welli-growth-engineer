# Welli · Lead Scoring de Aliados Médicos

Prueba técnica Growth Engineer. Repo único con las 4 partes: EDA, API + formulario
con A/B test, query ICP en SQL, y slides de negocio.

## Arquitectura en 3 líneas

El EDA (`analysis/`) aprende, sobre aliados **ya activos**, qué atributos disponibles
al momento del lead (especialidad, ciudad, num_sedes) predicen buen desempeño. Esa
misma lógica alimenta el score de la API (`api/`), que un formulario React (`web/`)
consume para puntuar leads nuevos en tiempo real y correr un A/B test sobre el copy
de invitación a completar el perfil. `icp.sql` responde la misma pregunta que el EDA
pero como query reutilizable directo sobre la base.

## Cómo correr

### 1. Datos (SQLite local, no requiere Postgres instalado)

```bash
cd analysis
pip install -r requirements.txt
python load_db.py   # carga data/script.sql (Postgres) en welli.db (SQLite)
python eda.py        # imprime hallazgos + genera aliados_enriquecido.csv
```

Ver `analysis/RESUMEN_HALLAZGOS.md` para el resumen de negocio (½ página).

Si tienes Postgres a mano, `data/script.sql` corre tal cual (`psql -f data/script.sql`)
y `icp.sql` está escrito en dialecto Postgres — no necesitas `load_db.py` en ese caso.

### 2. API

```bash
cd api
pip install -r requirements.txt
cp .env.example .env   # WELLI_API_KEY=dev-local-key-change-me por defecto, se carga solo
python -m uvicorn main:app --reload --port 8000
```

Si cambias `WELLI_API_KEY` en `api/.env`, cambia también `VITE_API_KEY` en
`web/.env` al mismo valor — tienen que coincidir.

Prueba rápida:

```bash
curl -X POST http://127.0.0.1:8000/score \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-local-key-change-me" \
  -d '{"especialidad":"estetica","ciudad":"Bogota","num_sedes":2,"usa_crm":true,"cantidad_doctores":4,"volumen_mensual_pacientes":150}'
```

Sin la API key correcta el endpoint responde `401`.

### 3. Formulario web

```bash
cd web
npm install
cp .env.example .env   # VITE_API_KEY debe coincidir con WELLI_API_KEY de la API
npm run dev
```

Abre `http://localhost:5173`. Al cargar se asigna una variante A/B (persistida en
`localStorage`), se cuenta como "vista", y al enviar el formulario se llama al API,
se cuenta como "completado" de esa variante, y el resultado + historial se guardan
en `localStorage` (sin PII: no se piden ni persisten nombre, NIT ni datos de contacto).

### 4. Query ICP

`icp.sql` — correr contra la base Postgres del `script.sql`, o ver
`analysis/eda.py` para la versión validada contra SQLite con el mismo resultado.

### 5. Slides

Se entregan por separado (PDF/PPTX), no están en este repo.

## Decisiones y supuestos

- **Sin leakage**: el score de la API solo usa especialidad, ciudad,
  num_sedes y los campos que el propio aliado llena en el formulario. Nunca usa
  `creditos`, `dias_mora`, ni `fecha_afiliacion` (un lead nuevo no tiene antigüedad
  en Welli todavía — el EDA además mostró que esa variable no predice nada).
- **SQLite en vez de Postgres real**: no había un Postgres disponible en el entorno
  de desarrollo. `load_db.py` reescribe únicamente los literales `DATE '...'` /
  `TIMESTAMP '...'` (sintaxis Postgres) a strings planos — el resto del DDL corre
  igual en ambos motores. `icp.sql` se dejó en dialecto Postgres (pedido explícito)
  y se validó por separado contra SQLite para confirmar que el resultado es el mismo.
- **Definición de "buen aliado"**: simple a propósito (≥3 solicitudes,
  conversión sobre la mediana, mora ≤15%) — el objetivo es priorizar sales, no
  construir un modelo de riesgo. Ver `analysis/RESUMEN_HALLAZGOS.md`.
- **Score determinístico**: pesos por regla (especialidad/sedes/ciudad/
  enriquecimiento) justificados directamente por lo que salió en el EDA. Con 500
  aliados y un desbalance fuerte por especialidad, un modelo entrenado habría sido
  sobre-ingeniería para el timebox y menos explicable.
- **CORS abierto en la API**: solo para que el formulario local pueda llamarla en
  dev. En producción se restringiría a los dominios reales del formulario.

## Qué recorté (y por qué)

- No implementé reintentos/rate-limiting en la API — fuera del alcance para un solo
  endpoint interno.
- El formulario no valida "especialidades secundarias" contra el enum real (texto
  libre separado por comas) — suficiente para el propósito de scoring, no para
  producción.
- No contemplo el deploy, pero puedo exponer los puertos con visual studio para una prueba en vivo.

## Qué haría con más tiempo

- Correr el score contra una cohorte real de leads recientes para calibrar los
  pesos con datos out-of-sample, en vez de solo el mismo dataset que se definió el ICP.
- Mover el A/B test y el historial de `localStorage` a un backend real (hoy es
  por-navegador, no agregable entre usuarios) para medir conversión de verdad a
  nivel de producto.
- Explorar interacción especialidad × ciudad × sedes con un modelo simple
  (regresión logística) una vez haya suficiente volumen por celda para que valga
  la pena frente a las reglas actuales.
