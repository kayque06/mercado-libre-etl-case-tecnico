# ETL Mercado Libre — Caso Técnico

## 1. Objetivo

Desarrollar una automatización ETL en Python para obtener y analizar publicaciones nuevas de teléfonos Samsung Galaxy en Mercado Libre Argentina, responder las preguntas del desafío y almacenar ejecuciones históricas en BigQuery.

La entrega busca demostrar capacidad técnica en integración de APIs, procesamiento de datos con pandas, diseño modular, pruebas automatizadas, persistencia histórica, SQL y documentación reproducible.

> Los datos analíticos utilizados en la demostración son sintéticos. La API mock no es una API oficial de Mercado Libre.

## 2. Resumen de la solución

El proyecto mantiene un único pipeline:

```text
Fuente de datos → Extractor → Transformer → Loader → CSV / BigQuery
```

La misma transformación puede ejecutarse con tres orígenes:

- `api / official`: realiza llamadas HTTP reales a la API oficial.
- `api / mock`: consume la API mock pública desplegada en Render.
- `file / local`: procesa los contratos desde archivos JSON locales.

Las restricciones encontradas en la API oficial no se ocultaron. El pipeline registra los retornos HTTP reales de cada endpoint en `result/api_validation.json`. Para completar una ejecución reproducible, se desarrolló una API mock siguiendo los contratos necesarios del caso y se mantuvo una alternativa local con JSON.

## 3. Arquitectura

```text
API oficial ────────────────┐
                            │
API mock pública ───────────┼──> MercadoLibreAPI ──> Extractor
                            │                           │
Archivos JSON locales ──────┘                           ▼
                                                   Transformer
                                                        │
                                                        ▼
                                                     Loader
                                          ┌─────────────┼─────────────┐
                                          ▼             ▼             ▼
                                       latest       snapshots      BigQuery
                                                        │
                                                        ▼
                                                     history
```

### Responsabilidades

- `ConfigLoader`: carga y valida configuraciones.
- `MercadoLibreAPI`: centraliza autenticación, llamadas HTTP, reintentos, diagnóstico y errores.
- `Extractor`: realiza paginación, procesa lotes y normaliza la entrada.
- `Transformer`: cruza búsquedas e ítems con pandas, aplica reglas y genera la tabla analítica.
- `Loader`: genera archivos locales, historial, manifiestos y carga opcional en BigQuery.
- `main.py`: orquesta el pipeline y presenta el resumen de cada etapa.

## 4. Estructura del proyecto

```text
mercado-libre-etl-case-tecnico/
├── config/                     # Configuración de fuentes, productos y endpoints
│   ├── endpoints.json
│   ├── products.json
│   └── settings.json
├── data/                       # Fixtures JSON para el modo file/local
├── docs/                       # Documentación complementaria
│   ├── DICCIONARIO_DE_DATOS.md
│   └── RESPUESTAS_DEL_CASO.md
├── result/                     # Evidencias y resultados generados
│   ├── api_validation.json
│   └── analytical_results.json
├── sql/                        # DDL y consultas analíticas
│   ├── crear_tablas.sql
│   └── consultas_analiticas.sql
├── src/                        # Componentes del ETL
│   ├── config_loader.py
│   ├── constants.py
│   ├── exceptions.py
│   ├── extract.py
│   ├── load.py
│   ├── mercado_libre_api.py
│   └── transform.py
├── tests/                      # Pruebas automatizadas
├── .env.example
├── .gitignore
├── main.py
├── requirements.txt
└── README.md
```

Las salidas grandes y repetibles (`latest`, `snapshots`, `history` y `runs`) son generadas por el pipeline y pueden mantenerse fuera del control de versiones.

## 5. Endpoints y relación entre las fuentes

| Endpoint | Función | Uso dentro del ETL |
|---|---|---|
| `/sites/{site_id}/search` | Busca publicaciones para cada producto configurado y devuelve sus IDs. | Se relaciona con `/items/bulk` mediante `item_id`. |
| `/items/bulk` | Devuelve vendedor, precio, cantidad vendida, garantía, envío y demás detalles. | Es la fuente principal de la tabla analítica. |
| `/currency_conversions/search` | Devuelve la tasa para convertir el precio a USD. | Se aplica cuando `currency_id` coincide con `currency_base`. |
| `/currencies` | Devuelve el catálogo de monedas. | Se usa como referencia y validación; no agrega columnas a la tabla final. |
| `/products/search` | Busca productos de catálogo. | Se usa para validación y posible enriquecimiento; no participa del cruce principal actual. |

### Cruce principal

La búsqueda entrega los identificadores y el bulk devuelve el detalle. El `Transformer` realiza el cruce con pandas:

```python
items_df.merge(
    searches_df,
    on="item_id",
    how="left",
)
```

### Garantía y logística

La garantía no proviene de un endpoint separado. Se extrae de `warranty` y `sale_terms` dentro de cada publicación retornada por `/items/bulk`.

La logística tampoco requiere otro cruce. Se normaliza desde el objeto `shipping` incluido en la misma respuesta.

## 6. API oficial y evidencia de acceso

Con `api / official`, el terminal realiza llamadas HTTP reales a los cinco endpoints antes de iniciar la extracción. Los códigos, mensajes y cuerpos se obtienen directamente de la respuesta HTTP.

En la validación realizada sin credenciales válidas:

```text
search               -> ERROR 403: forbidden
products_search      -> ERROR 403: At least one policy returned UNAUTHORIZED.
items_bulk           -> ERROR 403: At least one policy returned UNAUTHORIZED.
currencies           -> OK 200: 22 registros devueltos
currency_conversion  -> ERROR 401: token not informed
```

La evidencia completa se guarda en `result/api_validation.json`. Tokens, secretos y encabezados de autorización no se almacenan.

## 7. API mock pública

La ejecución principal utiliza la API mock publicada en Render:

- [Abrir API mock](https://mercado-libre-etl-mock-api.onrender.com)
- [Verificar health check](https://mercado-libre-etl-mock-api.onrender.com/health)
- [Abrir Swagger](https://mercado-libre-etl-mock-api.onrender.com/docs)
- [Consultar el código de la API mock](https://github.com/kayque06/mercado-libre-etl-mock-api)

La API reproduce únicamente los contratos necesarios para el desafío. Los datos son sintéticos y se identifican como tales.

## 8. Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

No se deben versionar `.env`, tokens ni credenciales de Google Cloud.

## 9. Modos de ejecución

### 9.1 API mock pública — recomendado

En `config/settings.json`:

```json
"source": {
  "mode": "api",
  "origin": "mock",
  "data_directory": "data"
}
```

En `config/endpoints.json`:

```json
"base_urls": {
  "official": "https://api.mercadolibre.com",
  "mock": "https://mercado-libre-etl-mock-api.onrender.com"
}
```

Ejecute:

```powershell
python main.py
```

No es necesario iniciar Uvicorn localmente. La primera llamada puede demorar si el servicio gratuito de Render está reactivándose.

### 9.2 API oficial sin Access Token

```json
"source": {
  "mode": "api",
  "origin": "official",
  "data_directory": "data"
}
```

Asegúrese de no tener un token definido y ejecute:

```powershell
Remove-Item Env:MERCADO_LIBRE_ACCESS_TOKEN -ErrorAction SilentlyContinue
python main.py
```

El pipeline prueba todos los endpoints, guarda la evidencia real y se interrumpe de forma controlada si los recursos obligatorios no están disponibles.

### 9.3 API oficial con Access Token

Defina el token solamente en el entorno:

```powershell
$env:MERCADO_LIBRE_ACCESS_TOKEN = "TOKEN_VALIDO"
python main.py
```

El cliente agrega el encabezado `Authorization: Bearer`. Si todos los endpoints obligatorios responden correctamente, la extracción continúa con la fuente oficial.

### 9.4 Archivos JSON locales

```json
"source": {
  "mode": "file",
  "origin": "local",
  "data_directory": "data"
}
```

Ejecute:

```powershell
python main.py
```

Este modo no realiza llamadas HTTP y reutiliza el mismo `Transformer` y `Loader`.

### 9.5 API mock local — opcional

Para desarrollo, clone el repositorio de la API mock y ejecute:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Luego cambie temporalmente la URL mock a `http://127.0.0.1:8000`.

## 10. Volumen validado

```text
Referencias encontradas : 5.200
Publicaciones válidas   : 5.100
Registros transformados : 5.000
Vendedores distintos    : 120
```

La extracción utiliza páginas de 50 registros. Para la API mock, los detalles se consultan en lotes de 100 IDs; la configuración oficial conserva lotes menores.

## 11. Reglas de transformación

- Conserva únicamente publicaciones con `condition = new`.
- Deduplica por `item_id`.
- Cruza búsqueda y detalle por `item_id`.
- Convierte precios de ARS a USD.
- Interpreta garantía desde `warranty` y `sale_terms`.
- Normaliza logística desde `shipping`.
- Mantiene `sold_quantity = NULL` cuando el valor no está informado.
- Genera un `JOB_RUN_ID`, `JOB_RUN` y `dt_carga` por ejecución.

## 12. Persistencia y snapshots

Cada ejecución genera:

```text
result/latest/       → última ejecución
result/snapshots/    → un CSV inmutable por ejecución
result/history/      → tabla local consolidada
result/runs/         → manifiesto JSON por ejecución
```

BigQuery usa `WRITE_APPEND`; cada ejecución agrega un snapshot identificado por `JOB_RUN_ID`.

## 13. BigQuery

Tabla:

```text
mercado-libre-etl-case.mercado_libre_etl.tb_publicaciones_mercado_libre
```

- [Abrir tabla en BigQuery](https://console.cloud.google.com/bigquery?ws=!1m5!1m4!4m3!1smercado-libre-etl-case!2smercado_libre_etl!3stb_publicaciones_mercado_libre)
- DDL: `sql/crear_tablas.sql`
- Consultas: `sql/consultas_analiticas.sql`
- Resultados: `result/analytical_results.json`

La carga final validada contiene:

```text
5.000 registros
5.000 item_id únicos
120 vendedores
1 JOB_RUN_ID
```

> El enlace de BigQuery no concede permisos automáticamente. El esquema, las consultas y los resultados reproducibles están versionados en el repositorio.

## 14. Respuestas del desafío

Todas las consultas consideran solamente el último `JOB_RUN_ID`.

### 14.1 Vendedores con múltiples publicaciones

117 de los 120 vendedores poseen más de una publicación, equivalentes al 97,50 %. El seller `210001` concentra 1.232 publicaciones.

### 14.2 Promedio de ventas por seller

El mayor promedio observado corresponde al seller `210072`, con 321,20 ventas promedio, 5 publicaciones y 1.606 ventas acumuladas. `AVG(sold_quantity)` ignora valores nulos.

### 14.3 Precio promedio en dólares

El precio promedio es de **USD 1.854,02**. Las 5.000 publicaciones poseen precio convertido.

### 14.4 Porcentaje con garantía

El **81,92 %** posee garantía: 4.096 publicaciones con garantía y 904 sin garantía.

### 14.5 Métodos de envío

`me2` es la modalidad dominante con 74,42 %. `fulfillment` es el tipo logístico más frecuente con 43,08 %. El 63,32 % ofrece envío gratuito.

Las consultas completas están en `sql/consultas_analiticas.sql` y los resultados detallados en `docs/RESPUESTAS_DEL_CASO.md`.

## 15. Documentación complementaria

- `docs/DICCIONARIO_DE_DATOS.md`: campos, tipos, reglas y nulos.
- `docs/RESPUESTAS_DEL_CASO.md`: resultados e interpretación.
- `result/api_validation.json`: evidencia de las llamadas HTTP.
- `result/analytical_results.json`: resultados consolidados.

## 16. Limitaciones

- Los datos son sintéticos y no representan precios, vendedores ni escala productiva real.
- El volumen de 5.000 registros demuestra funcionalidad, no rendimiento productivo.
- La API mock implementa solamente los contratos necesarios para el caso.
- La disponibilidad de la API pública depende del servicio de hosting.
- El acceso completo a la API oficial requiere credenciales y autorización válidas.

## 17. Oportunidades de mejora

- Renovación automática del Access Token mediante Refresh Token.
- Orquestación programada y monitoreo.
- Carga idempotente por `JOB_RUN_ID`.
- Validación de contratos con modelos tipados.
- Dashboard opcional en Looker Studio.

## 18. Uso de inteligencia artificial

Las herramientas de inteligencia artificial se utilizaron como apoyo para revisar alternativas, simplificar componentes, ampliar casos de prueba y organizar la documentación.

Las decisiones de arquitectura, implementación, modelado, validación y presentación fueron adaptadas y comprobadas durante el desarrollo. El pipeline no depende de inteligencia artificial para su ejecución.
