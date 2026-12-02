# Respuestas del caso técnico

## Contexto del análisis

- Snapshot analizado: último `JOB_RUN_ID`.
- Publicaciones: 5.000.
- Vendedores: 120.
- Origen: API mock por HTTP.
- Datos sintéticos: sí.

Los resultados demuestran la lógica analítica y no representan métricas oficiales de Mercado Libre.

## 1. Vendedores con múltiples publicaciones

### Respuesta

- Vendedores distintos: 120.
- Vendedores con más de una publicación: 117.
- Vendedores con una única publicación: 3.
- Porcentaje con múltiples publicaciones: 97,50 %.
- Seller con más publicaciones: `210001`.
- Publicaciones del seller principal: 1.232.
- Participación del seller principal: 24,64 %.
- Top 10: 3.224 publicaciones, 64,48 % del snapshot.

### Top 10

| Posición  | Seller ID | Publicaciones | Participación |
| 1         | 210001    | 1.232         | 24,64 %       |
| 2         | 210002    | 565           | 11,30 %       |
| 3         | 210003    | 357           | 7,14 %        |
| 4         | 210004    | 256           | 5,12 %        |
| 5         | 210005    | 200           | 4,00 %        |
| 6         | 210006    | 168           | 3,36 %        |
| 7         | 210007    | 126           | 2,52 %        |
| 8         | 210008    | 119           | 2,38 %        |
| 9         | 210009    | 109           | 2,18 %        |
| 10        | 210010    | 92            | 1,84 %        |

--------------------------------------------------------------

## 2. Promedio de ventas por seller

La mayor media corresponde al seller `210072`:

- Publicaciones: 5.
- Promedio de ventas: 321,20.
- Total de ventas informado: 1.606.

La métrica `AVG(sold_quantity)` excluye valores nulos. Un valor nulo significa que la cantidad vendida no fue informada; no se reemplaza por cero para evitar modificar el significado del dato.

--------------------------------------------------------------

## 3. Precio promedio en dólares

- Precio promedio: USD 1.854,02.
- Publicaciones con precio convertido: 5.000.
- Cobertura de conversión: 100 %.

El valor demuestra la regla de conversión del ETL y no es un indicador oficial del mercado.

--------------------------------------------------------------

## 4. Porcentaje de artículos con garantía

- Con garantía: 4.096.
- Sin garantía: 904.
- Total: 5.000.
- Porcentaje con garantía: 81,92 %.

Los valores nulos de `warranty_type` y `warranty_time` son esperados en publicaciones sin garantía.

--------------------------------------------------------------

## 5. Métodos de envío

### Modalidades

| Modalidad | Publicaciones | Porcentaje |
| me2       | 3.721         | 74,42 %    |
| me1       | 806           | 16,12 %    |
| custom    | 473           | 9,46 %     |

### Tipos logísticos

| Tipo logístico | Publicaciones | Porcentaje |
| fulfillment    | 2.154         | 43,08 %    |
| cross_docking  | 898           | 17,96 %    |
| default        | 806           | 16,12 %    |
| xd_drop_off    | 669           | 13,38 %    |
| custom         | 473           | 9,46 %     |

### Envío gratuito

- Publicaciones con envío gratuito: 3.166.
- Porcentaje: 63,32 %.

La consulta detallada produce 38 combinaciones de modalidad, tipo logístico, envío gratuito y opciones de retiro.
