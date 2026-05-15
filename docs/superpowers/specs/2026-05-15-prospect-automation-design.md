# Diseño: automatización de prospectos (Sheets + Tavily + DeepSeek)

**Fecha:** 2026-05-15  
**Estado:** propuesta de diseño aprobada en conversación; pendiente de revisión final del archivo antes del plan de implementación.

## 1. Objetivo

Leer una lista de URLs de perfiles de LinkedIn desde **Google Sheets**, **enriquecer** cada fila con información **pública** recuperable vía **Tavily** (plan gratuito / bajo coste), persistir un **JSON estructurado** y su **proyección a columnas** en la misma hoja, y **puntuar** cada prospecto con **DeepSeek** (API, uso acotado y asumido como “casi gratis”) según un **ICP base** editable en el repositorio, generando textos de justificación en **español**.

## 2. Alcance y no-objetivos

### 2.1 Incluido (MVP)

- Autenticación a Google Sheets con **cuenta de servicio** (JSON); la hoja se comparte con el email `…@…gserviceaccount.com`.
- Lectura de una columna de URLs (configurable por nombre de columna o letra).
- Fase **enriquecer**: llamadas a Tavily con reintentos y pausa entre filas; salida **JSON** validada; escritura a columnas en Sheets.
- Fase **puntuar**: entrada = URL + JSON/resumen de enriquecimiento + texto de ICP; salida **JSON** validada; escritura a columnas en español.
- CLI con fases: `enriquecer`, `puntuar`, `todo`; flag `--forzar` para reprocesar filas ya completas.
- Objetivo de volumen: **&lt; 50 perfiles por ejecución** (sin colas distribuidas en MVP).
- Gestión de dependencias con **`uv`**.

### 2.2 No incluido (MVP)

- Integración con **proveedores B2B de pago** (Apollo, ZoomInfo, Proxycurl de pago, etc.).
- Datos “**como si estuviese logueado**” en LinkedIn mediante scraping o automatización de navegador: **fuera de alcance** por riesgo de ToS y fragilidad; el MVP asume **cobertura parcial** desde fuentes públicas.
- Logging de **coste aproximado por fila** (explícitamente excluido del MVP).
- Modelo **local** (Ollama): **no** en el MVP mientras se use la opción **B** (DeepSeek API); el diseño permite añadir un proveedor LLM alternativo más adelante sin romper el contrato JSON.

## 3. Decisiones acordadas

| Tema | Decisión |
|------|-----------|
| Fuente de URLs | Google Sheets |
| ICP | Plantilla **YAML** en el repo (ICP no documentado inicialmente; se afinará después) |
| Ejecución | **Local** (PC del usuario) |
| Auth Google | **Cuenta de servicio** |
| Volumen | **&lt; 50** por corrida |
| Idioma salida modelo | **Español** |
| Enriquecimiento | **Solo Tavily** (sin proveedores de pago) |
| Coste | **Sin pago** en enriquecimiento; **DeepSeek API** permitida con uso bajo |
| Salida intermedia | **JSON** en memoria; persistencia en Sheets como **columnas** (mapeo clave → columna) |
| Empaquetado | **`uv`** |

## 4. Limitaciones técnicas y legales (explícitas)

- **Tavily** opera sobre **búsqueda web**; no garantiza el contenido completo del perfil de LinkedIn. Muchos fragmentos serán incompletos o genéricos.
- El usuario es responsable del **cumplimiento** de términos de uso de LinkedIn, Tavily y DeepSeek según su caso de uso y jurisdicción.
- La calidad del fit depende de la **calidad del contexto** recuperado: el diseño debe incluir **confianza** y **transparencia de fuentes**.

## 5. Arquitectura lógica

```
Google Sheets (URLs)
       ↓ leer filas pendientes
  [Enriquecer] — Tavily (HTTP)
       ↓ JSON perfil_enriquecido (+ metadatos)
  escribir columnas en Sheets
       ↓
  [Puntuar] — DeepSeek (API compatible OpenAI)
       ↓ JSON puntuacion
  escribir columnas en Sheets
```

- **Desac acoplamiento:** la fase de puntuación **no** debe repetir Tavily si ya existe enriquecimiento válido (salvo `--forzar`).
- **Contratos JSON:** esquemas versionados (p. ej. `v1`) con campos obligatorios y tipos claros para evitar filas corruptas en Sheets.

## 6. Esquema sugerido de columnas (Google Sheets)

Nombres orientativos; se harán configurables vía constantes o archivo de config.

### 6.1 Entrada

- `linkedin_url` (o nombre configurado): URL del perfil.

### 6.2 Enriquecimiento (salida de Tavily → columnas)

- `tavily_estado`: `ok` \| `sin_resultados` \| `error` \| `omitido`.
- `tavily_fuentes`: lista de URLs separadas por `;` o JSON string compacto (decisión de implementación: preferir texto legible en una celda con límite de longitud).
- `tavily_resumen`: texto agregado **truncado** a un máximo definido (p. ej. 4–8k caracteres) para uso humano y para contexto del LLM.
- `enriquecimiento_json`: JSON completo **truncado** si excede el límite de celda de Sheets (~50k); si no cabe, guardar versión reducida + advertencia en `tavily_estado` o campo `enriquecimiento_truncado`.
- `enriquecido_en`: ISO-8601 timestamp.

### 6.3 Puntuación (salida DeepSeek → columnas)

- `puntuacion`: entero **0–100** (valor por defecto del producto; si se cambia el rango, debe actualizarse también el prompt y la validación Pydantic).
- `etiqueta`: p. ej. `alto` \| `medio` \| `bajo` (enum cerrado).
- `justificacion_es`: texto breve en español.
- `senales_positivas_es`: texto o lista serializada.
- `riesgos_o_dudas_es`: texto (incluye “faltan datos públicos”).
- `puntuacion_json`: JSON completo de la respuesta para trazabilidad (truncado si aplica).
- `puntuado_en`: ISO-8601 timestamp.

### 6.4 Errores

- `ultimo_error`: mensaje corto de la última falla por fila (no bloquear procesamiento del resto).

## 7. ICP base (YAML en repo)

Plantilla inicial con secciones mínimas:

- `perfil_ideal`: bullets genéricos a refinar por el usuario.
- `senales_positivas`: ejemplos de señales públicas que aumentan el fit.
- `exclusiones`: roles o contextos que bajan el fit.
- `instrucciones_ambiguiedad`: si hay poca evidencia pública, exigir baja confianza y explicarlo en español.

El archivo se versiona en git para que cambios de criterio no requieran tocar código.

## 8. CLI y comportamiento

- Comandos o subcomandos: `enriquecer`, `puntuar`, `todo`.
- `--forzar`: reprocesa aunque existan columnas de salida.
- Por defecto: **idempotencia** — saltar enriquecimiento si `enriquecimiento_json` o `tavily_estado=ok` (reglas exactas en implementación); saltar puntuación si `puntuado_en` existe y hay `puntuacion_json` válido.
- **Backoff** y reintentos en errores HTTP 429/5xx para Tavily y DeepSeek.
- **Pausa corta** entre filas para respetar límites del plan gratuito de Tavily.

## 9. Configuración y secretos

Variables de entorno (nombres orientativos):

- `GOOGLE_APPLICATION_CREDENTIALS` o ruta equivalente al JSON de cuenta de servicio.
- `GOOGLE_SHEET_ID` (o `SPREADSHEET_ID`).
- `GOOGLE_SHEET_TAB` (nombre de pestaña).
- `COLUMN_LINKEDIN_URL` (nombre de cabecera).
- `TAVILY_API_KEY`
- `DEEPSEEK_API_KEY`
- `DEEPSEEK_BASE_URL` (valor por defecto según documentación DeepSeek OpenAI-compatible)

**No** commitear claves ni JSON de servicio.

## 10. Stack técnico

- **Python** (versión mínima a fijar en implementación, recomendado 3.11+).
- **uv** para entorno y dependencias.
- Cliente Sheets: `gspread` + `google-auth` (o API v4 directa si se prefiere; decidir en plan de implementación).
- HTTP: `httpx` (async opcional; MVP puede ser sync por simplicidad).
- Validación JSON: `pydantic` v2 recomendado para esquemas de entrada/salida.

## 11. Manejo de errores

- Fallo en una fila: registrar en `ultimo_error`, continuar con las demás.
- Truncamiento: si Sheets no admite el tamaño, degradar a resumen + marca de truncado.
- Respuesta LLM inválida: reintento con prompt de “solo JSON”; tras N intentos, marcar error y no sobrescribir datos previos salvo `--forzar`.

## 12. Pruebas (MVP)

- Pruebas **manuales** con una hoja de prueba de 2–3 filas y claves de API en `.env` local.
- Tests automatizados mínimos (opcional en MVP): validación de parsing JSON con fixtures offline.

## 13. Próximo paso (fuera de este documento)

Tras la revisión y aprobación explícita de este archivo por el usuario, crear el **plan de implementación** detallado (tareas, archivos, orden) siguiendo el flujo de trabajo del proyecto, **sin** iniciar codificación hasta aprobar ese plan si así lo exige el proceso interno.
