# Mercado Libre ETL - Caso Técnico

## Descripción

Este proyecto fue desarrollado como parte de un caso técnico cuyo objetivo es construir un proceso ETL (Extract, Transform, Load) utilizando las APIs públicas de Mercado Libre.

La solución extrae información de publicaciones de productos Samsung Galaxy en Mercado Libre Argentina, realiza procesos de transformación y normalización de datos, y posteriormente almacena la información para responder preguntas de negocio mediante consultas SQL.

---

## Objetivo

Automatizar la extracción, transformación y carga de datos desde las APIs públicas de Mercado Libre para responder las siguientes preguntas:

1. ¿Existe algún vendedor con múltiples publicaciones?
2. ¿Cuál es el promedio de ventas por vendedor?
3. ¿Cuál es el precio promedio en dólares?
4. ¿Qué porcentaje de artículos ofrece garantía?
5. ¿Qué métodos de envío son ofrecidos?

---

## Arquitectura de la Solución

```text
Mercado Libre API
        │
        ▼
   Extract
        │
        ▼
  Transform
        │
        ▼
     Load
        │
        ▼
   Google BigQuery
        │
        ▼
 Consultas Analíticas
```

La solución fue diseñada siguiendo principios de simplicidad, mantenibilidad y separación de responsabilidades.

Cada módulo posee una única responsabilidad dentro del flujo ETL:

- Extract: Obtención de datos desde las APIs.
- Transform: Limpieza, normalización y enriquecimiento de datos.
- Load: Persistencia de datos en BigQuery.
- Analysis: Consultas SQL para responder requerimientos de negocio.

---

## Estructura del Proyecto

```text
mercado-libre-etl-case-tecnico/
│
├── src/
│   ├── config.py
│   ├── constants.py
│   ├── logger.py
│   ├── mercado_libre_api.py
│   ├── extract.py
│   ├── transform.py
│   └── load.py
│
├── sql/
│   ├── crear_tablas.sql
│   └── consultas_analiticas.sql
│
├── tests/
│
├── .env.example
├── requirements.txt
├── README.md
└── main.py
```
### Responsabilidades de los Módulos

| config.py | Gestión de variables de entorno y configuración del proyecto |
| constants.py | Definición de constantes compartidas utilizadas por la aplicación |
| logger.py | Configuración y gestión de logs |
| mercado_libre_api.py | Comunicación con las APIs de Mercado Libre |
| extract.py | Extracción de datos desde las APIs |
| transform.py | Limpieza, normalización y transformación de datos |
| load.py | Carga de información en BigQuery |
| main.py | Orquestación del proceso ETL |
```
---

## Tecnologías Utilizadas

- Python
- Google BigQuery
- Requests
- Pandas
- SQL
- Python Dotenv
- Logging

---

## APIs Utilizadas

- Search API
- Items API
- Currencies API
- Currency Conversions API

---

## Configuración

Crear un archivo `.env` basado en `.env.example`.

Ejemplo:

```env
SITE_ID=MLA
SEARCH_TERM=Samsung Galaxy S24

PAGE_SIZE=50
MAX_RECORDS=500

PROJECT_ID=
DATASET_ID=
TABLE_ID=

GOOGLE_APPLICATION_CREDENTIALS=
```

---

## Ejecución

Instalar dependencias:

```bash
pip install -r requirements.txt
```

Ejecutar el proceso ETL:

```bash
python main.py
```

---

## Modelo de Datos

El modelo de datos fue diseñado considerando únicamente los campos necesarios para responder las preguntas planteadas en el desafío.

La definición de tablas se encuentra en:

```text
sql/crear_tablas.sql
```

---

## Consultas Analíticas

Las consultas utilizadas para responder los requerimientos de negocio se encuentran en:

```text
sql/consultas_analiticas.sql
```

---

## Buenas Prácticas Aplicadas

- Separación de responsabilidades (Extract, Transform, Load)
- Uso de variables de entorno
- Manejo centralizado de configuración
- Registro de eventos mediante logging
- Código modular y mantenible
- Diseño orientado a simplicidad y escalabilidad
- Documentación del proceso

---

## Próximas Mejoras

- Implementación de pruebas automatizadas
- Integración con Looker Studio
- Orquestación programada del proceso ETL
- Monitoreo y alertas de ejecución
- Incremental Load para optimizar consumo de APIs

---

## Autor

Kayque Chaves Rodrigues Pereira

Caso técnico desarrollado utilizando las APIs públicas de Mercado Libre y Google BigQuery.
