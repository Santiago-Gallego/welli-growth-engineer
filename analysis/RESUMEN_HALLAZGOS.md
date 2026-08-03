# EDA · Resumen de hallazgos

Base: 500 aliados, 16,371 créditos, 15,000 pacientes. 481 aliados (96%) tienen al menos
un crédito solicitado; el resto son leads/aliados sin actividad todavía.

## Definición de "buen aliado" usada en este ejercicio

Un aliado con **≥3 solicitudes** (para no juzgar con 1 crédito de suerte), **tasa de
conversión por encima de la mediana** de ese grupo, y **tasa de mora ≤ 15%** sobre lo
desembolsado. Con esta regla, 44.2% de los aliados con volumen califican como "buenos".
Es una definición binaria simple a propósito — el objetivo es priorizar sales, no un
modelo de riesgo.

`tasa_conversion = creditos_desembolsados / creditos_solicitados` (fórmula dada).
`tasa_mora = en_mora / (al_dia + en_mora)` — solo sobre lo que sí se desembolsó.

## Señales que SÍ predicen buen desempeño (disponibles al momento del lead)

- **Especialidad**: fertilidad (73% buenos), bariátrica (68%) y estética (56%) superan
  claramente a medicina general (30%) y veterinaria (31%). Tiene sentido de negocio:
  tickets más altos y pacientes más comprometidos con el tratamiento → mejor pago.
- **Número de sedes**: relación monótona y clara. 1 sede → 45% buenos; 5+ sedes → 82%
  buenos. Una cadena tiene procesos más maduros de facturación/cobro que un consultorio
  individual.
- **Ciudad**: Medellín y Cartagena rinden mejor que Bogotá (que tiene más volumen pero
  desempeño promedio); Ibagué y Bucaramanga quedan atrás. Efecto real pero más débil que
  especialidad y tamaño — se usa como ajuste fino, no como filtro duro.

## Señales que NO predicen (y por qué las descartamos del score)

- **Antigüedad en Welli** (`fecha_afiliacion`): un *lead* nuevo no tiene antigüedad todavía (es
  el mismo día de firma), así que no es una variable utilizable para puntuar un
  prospecto — la excluimos del scoring aunque estuviera "disponible en la tabla".
- Cualquier variable de `creditos` (mora, volumen, tasa de conversión) es **leakage**
  para un lead: no existen filas de crédito hasta que el aliado ya está activo y
  originando. Se usan aquí solo para *aprender* el patrón sobre aliados existentes, nunca
  para puntuar al prospecto.

## Implicación para el score (Parte 2) y el ICP (Parte 3)

El score de un lead nuevo se construye solo con: especialidad, ciudad, num_sedes (datos
que ya tenemos) + los campos que el formulario le pide directamente al aliado (volumen
estimado de pacientes, ticket promedio, uso de CRM, doctores en sede) como proxy de
madurez operativa — el mismo tipo de señal que "número de sedes" ya demostró que
funciona.
