# Northwind Pipeline Service

## 📋 ¿Qué es esto?

Un servicio de pipeline de datos de grado productivo que ingiere la clásica base de datos comercial Northwind, la procesa a través de un pipeline de múltiples etapas y expone datos empresariales limpios y validados a través de una API REST. El servicio transforma datos operativos sin procesar en un modelo de negocio canónico, aplicando reglas de negocio, detectando inconsistencias y garantizando la calidad de los datos.

**Problema**: Los datos empresariales sin procesar a menudo contienen inconsistencias, duplicados y problemas de calidad que los hacen inadecuados para análisis o inteligencia de negocio. Este pipeline demuestra cómo limpiar, validar y servir datos empresariales de manera sistemática.

**Usuarios**: Ingenieros de datos, analistas y herramientas de inteligencia de negocio que necesitan datos empresariales fiables y verificados.

## 🏗️ Arquitectura

```mermaid
graph TB
    A[Fuente Northwind SQLite] --> B[Etapa 1: Ingesta]
    B --> C[Etapa 2: Validación]
    C --> D[Etapa 3: Normalización]
    D --> E[Etapa 4: Deduplicación]
    E --> F[Etapa 5: Verificaciones de Consistencia]
    F --> G[Etapa 6: Persistencia]
    G --> H[PostgreSQL]
    H --> I[API REST]
    I --> J[Consumidores Externos]
    
    K[Autenticación API Key] --> I
    L[Logging Estructurado] --> M[Logs JSON]
    
    style A fill:#f9f,stroke:#333,stroke-width:2px
    style H fill:#bbf,stroke:#333,stroke-width:2px
    style I fill:#bfb,stroke:#333,stroke-width:2px
```

## 📊 Fuente Northwind y Verificación

**URL de la fuente**: 
```
https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/4f56e7f5906dfd23b25244c5bfe8fb5da6402efd/dist/northwind.db
```

**Verificación** (opcional pero recomendada):
```bash
# Descargar y verificar
wget https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/4f56e7f5906dfd23b25244c5bfe8fb5da6402efd/dist/northwind.db

# Tamaño esperado: ~24MB
ls -lh northwind.db

# SHA-256 (ejemplo - el hash real puede variar)
sha256sum northwind.db
# Esperado: 4f56e7f5906dfd23b25244c5bfe8fb5da6402efd...
```

**Importante**: El archivo fuente es inmutable en nuestro pipeline. Lo descargamos a una ubicación temporal, extraemos los datos y nunca modificamos el original.

## 📝 Modelo Canónico

```json
{
  "order_id": 10248,
  "customer_id": "VINET",
  "employee_id": 5,
  "order_date": "1996-07-04T00:00:00",
  "required_date": "1996-08-01T00:00:00",
  "shipped_date": "1996-07-16T00:00:00",
  "status": "shipped",
  "freight": 32.38,
  "currency": "USD",
  "ship_address": "59 rue de l'Abbaye",
  "ship_city": "Reims",
  "ship_country": "France",
  "total_amount": 440.00,
  "lines": [
    {
      "product_id": 11,
      "product_name": "Queso Cabrales",
      "quantity": 12,
      "unit_price": 14.00,
      "discount": 0.0,
      "line_total": 168.00
    },
    {
      "product_id": 42,
      "product_name": "Singaporean Hokkien Fried Mee",
      "quantity": 10,
      "unit_price": 9.80,
      "discount": 0.0,
      "line_total": 98.00
    }
  ]
}
```

## 🚀 Quickstart

### Requisitos Previos
- Docker y Docker Compose
- 10 minutos de tiempo

### Lanzamiento con un Solo Comando
```bash
# Clonar e iniciar todo
git clone https://github.com/yourusername/northwind-pipeline.git
cd northwind-pipeline
docker compose up -d

# Esperar a que los servicios estén saludables (30 segundos)
docker compose ps

# La API está disponible en http://localhost:8000
# Documentación de la API: http://localhost:8000/docs
```

### Ejecutar el Primer Pipeline
```bash
# Usando curl (reemplazar con tu API key del archivo .env)
curl -X POST "http://localhost:8000/pipeline/run?force=true" \
  -H "Authorization: Bearer demo-api-key-change-me"

# Verificar estado del pipeline
curl "http://localhost:8000/pipeline/status" \
  -H "Authorization: Bearer demo-api-key-change-me"

# Ver órdenes procesadas
curl "http://localhost:8000/orders?limit=10" \
  -H "Authorization: Bearer demo-api-key-change-me"

# Ver excepciones encontradas
curl "http://localhost:8000/exceptions?limit=10" \
  -H "Authorization: Bearer demo-api-key-change-me"
```

### Ejecutar Tests
```bash
# Dentro del contenedor
docker compose exec api pytest tests/ -v

# O localmente con Python
pip install -r requirements.txt
pytest tests/ -v
```

## 🎯 Reglas de Negocio Implementadas

### 1. Coherencia de Totales de Orden (Regla: FREIGHT)
**Qué**: Verifica que los cargos de envío sean razonables en relación con los totales de artículos
**Verificación**: El flete no debe exceder el 50% del total de líneas
**Severidad**: Advertencia - marca para revisión pero no bloquea el procesamiento

### 2. Consistencia de Estado (Regla: CANCELLED_STATE)
**Qué**: Asegura que el estado del pedido coincida con sus campos de fecha
**Verificación**: Las órdenes canceladas no deben tener fecha de envío
**Severidad**: Error para órdenes canceladas con envío, Advertencia para órdenes canceladas con artículos

### 3. Validez Temporal (Regla: SHIPPING_DATES)
**Qué**: Valida la lógica de fechas de envío
**Verificación**: La fecha de envío debe existir para pedidos enviados y ser posterior a la fecha del pedido
**Severidad**: Error - bloquea datos temporales inválidos

## 🔧 Decisiones y Supuestos

### Decisiones de Diseño
1. **PostgreSQL sobre SQLite**: Elegido por características de grado productivo (JSONB, acceso concurrente, migraciones)
2. **Modelo canónico con Pydantic**: Tipado fuerte y validación a nivel de modelo de datos
3. **Etapas del pipeline como componentes separados**: Cada etapa es independientemente testeable y mantenible
4. **Hashing basado en contenido**: SHA-256 de líneas de pedido ordenadas para deduplicación
5. **Idempotencia mediante hash + run_id**: Cada ejecución del pipeline se registra, las órdenes se deduplican por contenido

### Supuestos
1. **Moneda**: Todas las órdenes asumidas en USD a menos que se detecte multi-moneda (tasas mock proporcionadas)
2. **Ventana temporal para dedup**: 24 horas por defecto (configurable)
3. **Estado de orden**: Derivado de campos de fecha (shipped_date → SHIPPED)
4. **Razonabilidad del flete**: El umbral del 50% es un supuesto de negocio
5. **Detección de duplicados**: Basada en contenido, no en ID (mismo cliente pidiendo mismos artículos)

## ⚠️ Limitaciones

1. **Esquema Northwind**: Algunos conceptos de negocio (impuestos, multi-moneda, estado de pago) no están presentes en la fuente
2. **Procesamiento en tiempo real**: Orientado a lotes, no streaming
3. **Escala**: Probado con ~830 órdenes de Northwind, puede necesitar optimización para millones
4. **Multi-moneda**: Usa tasas de cambio simuladas (documentadas en código)
5. **Ejecuciones concurrentes del pipeline**: No completamente probado para ejecución paralela
6. **Cambios históricos**: Sin captura de datos de cambio - solo re-ingesta completa
7. **API Key estática**: Solución simple para demostración, no adecuada para producción sin HTTPS

## 🔒 Modelo de Amenazas

### Autenticación
- **API Key**: Autenticación simple por token bearer (no apto para producción)
- **Riesgo**: Clave en tránsito si no se usa HTTPS
- **Mitigación**: Usar HTTPS en producción, rotar claves regularmente

### Acceso a Datos
- **Pipeline de solo lectura**: Los datos fuente nunca se modifican
- **Inyección SQL**: Protegido por el ORM de SQLAlchemy
- **Exposición de datos**: La API devuelve datos limpios, excepciones solo a usuarios autenticados

### Prevención de Abuso
- **Rate limiting**: No implementado (añadir para producción)
- **Validación de entrada**: Modelos Pydantic validan todas las entradas
- **Límites de recursos**: Tamaños de lote configurables previenen agotamiento de memoria

### Integridad de Datos
- **Esquema versionado**: Esquema de base de datos versionado mediante migraciones
- **Idempotencia**: Hashing de contenido previene procesamiento duplicado
- **Registro de auditoría**: Cada ejecución del pipeline registrada con ID de correlación

## 🤖 Uso de IA

### Cómo se usó la IA en este proyecto:
1. **Generación de código**: Estructura inicial y código repetitivo
2. **Documentación**: Estructura del README y explicaciones
3. **Escenarios de prueba**: Identificación de casos límite para reglas de negocio
4. **Patrones de manejo de errores**: Manejo comprehensivo de excepciones

### Qué se validó manualmente:
1. **Lógica de negocio**: Las 3 reglas de negocio verificadas manualmente contra datos Northwind
2. **Consultas SQL**: Consultas de ingesta probadas contra la fuente SQLite real
3. **Tipos de datos**: Precisión decimal, manejo de fechas verificado
4. **Flujo del pipeline**: Salida de cada etapa validada independientemente
5. **Respuestas de API**: Esquemas de respuesta probados con datos reales
6. **Despliegue Docker**: Stack completo probado en máquina limpia

### Estrategia de Prompts de IA:
- Usado para patrones de código repetitivos
- NO usado para decisiones de lógica de negocio
- Todo el código generado fue revisado y probado
- Código sensible a seguridad (auth, SQL) escrito manualmente

## 📊 Detalle de Etapas del Pipeline

### Etapa 1: Ingesta
- Descarga Northwind SQLite a directorio temporal
- Extrae órdenes con JOINs (Order → OrderDetail → Product)
- Calcula totales de línea (cantidad * precio_unitario * (1 - descuento))
- Limpia archivos temporales después de la extracción

### Etapa 2: Validación
- Crea objetos canónicos Order/OrderLine
- Valida tipos de campo, rangos y campos requeridos
- Determina estado del pedido por fechas
- Captura errores de validación por orden/línea

### Etapa 3: Normalización
- Convierte multi-moneda a USD (tasas mock)
- Redondea todos los valores monetarios a 2 decimales
- Normaliza strings de estado de orden
- Maneja casos límite (fechas faltantes, valores nulos)

### Etapa 4: Deduplicación
- Hashing SHA-256 basado en contenido
- Verifica contra hashes existentes (idempotencia)
- Detección de similitud con ventana temporal (24h)
- Umbral de similitud de artículos del 80%

### Etapa 5: Verificaciones de Consistencia
- Ejecuta 3 reglas de negocio
- Separa errores (bloquean procesamiento) de advertencias (solo marcan)
- Registro detallado de excepciones con contexto

### Etapa 6: Persistencia
- Esquema con seguimiento de versión (pipeline_v1)
- Idempotencia mediante restricción única content_hash
- Seguimiento de excepciones con estado de resolución
- Registro de auditoría de ejecución del pipeline

## 📈 Monitoreo y Observabilidad

- **Logging JSON estructurado**: Cada entrada de log incluye correlation_id, timestamp, nivel
- **Seguimiento de ejecuciones**: Cada ejecución tiene UUID, estado, contadores
- **Seguimiento de excepciones**: Todos los problemas registrados con severidad y estado de resolución
- **Endpoint de salud**: `/health` para sistemas de monitoreo

## 🔄 Endpoints de la API

| Endpoint | Método | Descripción | Auth |
|----------|--------|-------------|------|
| `/pipeline/run` | POST | Disparar ejecución del pipeline | Sí |
| `/pipeline/status` | GET | Obtener estado de ejecución | Sí |
| `/orders` | GET | Listar órdenes procesadas | Sí |
| `/orders/{id}` | GET | Obtener detalle de orden | Sí |
| `/exceptions` | GET | Listar excepciones del pipeline | Sí |
| `/health` | GET | Verificación de salud | No |
| `/docs` | GET | Documentación OpenAPI | No |

## 📦 Estructura del Proyecto

```
northwind-pipeline/
├── README.md
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── requirements.txt
├── src/
│   ├── main.py              # Punto de entrada de la aplicación FastAPI
│   ├── config.py            # Gestión de configuración
│   ├── models/
│   │   ├── canonical.py     # Modelos canónicos Pydantic
│   │   └── database.py      # Modelos ORM SQLAlchemy
│   ├── pipeline/
│   │   ├── orchestrator.py  # Coordinador del pipeline
│   │   ├── ingest.py        # Etapa 1: Extracción de datos
│   │   ├── validator.py     # Etapa 2: Validación
│   │   ├── normalizer.py    # Etapa 3: Normalización
│   │   ├── deduplicator.py  # Etapa 4: Deduplicación
│   │   ├── consistency.py   # Etapa 5: Reglas de negocio
│   │   └── persister.py     # Etapa 6: Persistencia en BD
│   ├── api/
│   │   ├── routes.py        # Manejadores de rutas FastAPI
│   │   └── middleware.py    # Middleware de autenticación
│   └── utils/
│       └── logging.py       # Logging estructurado
└── tests/
    ├── test_deduplicator.py
    ├── test_consistency.py
    └── test_integration.py
```

## 🔍 Cómo Leer los Datos Procesados

### Opción 1: Usando la API (Más Fácil)
```bash
# Ver todas las órdenes procesadas
curl "http://localhost:8000/orders?limit=1000" \
  -H "Authorization: Bearer demo-api-key-change-me"

# Ver todas las excepciones
curl "http://localhost:8000/exceptions?limit=1000" \
  -H "Authorization: Bearer demo-api-key-change-me"

# Ver historial de ejecuciones
curl "http://localhost:8000/pipeline/status" \
  -H "Authorization: Bearer demo-api-key-change-me"
```

### Opción 2: Conectar Directamente a PostgreSQL
```bash
# Conectar al contenedor de PostgreSQL
docker compose exec db psql -U northwind -d northwind_pipeline
```

```sql
-- Ver todas las órdenes procesadas
SELECT order_id, customer_id, status, total_amount, currency 
FROM pipeline_v1.processed_orders;

-- Ver excepciones por orden
SELECT o.order_id, o.customer_id, e.exception_type, e.severity, e.message
FROM pipeline_v1.processed_orders o
JOIN pipeline_v1.order_exceptions e ON o.order_id = e.order_id;

-- Contar órdenes por estado
SELECT status, COUNT(*) as total 
FROM pipeline_v1.processed_orders 
GROUP BY status;
```

### Opción 3: Exportar a CSV
```bash
# Exportar órdenes a CSV
docker compose exec db psql -U northwind -d northwind_pipeline \
  -c "\COPY (SELECT * FROM pipeline_v1.processed_orders) TO '/tmp/orders.csv' WITH CSV HEADER"

# Copiar a tu máquina local
docker compose cp db:/tmp/orders.csv ./orders.csv

# Exportar excepciones a CSV
docker compose exec db psql -U northwind -d northwind_pipeline \
  -c "\COPY (SELECT * FROM pipeline_v1.order_exceptions) TO '/tmp/exceptions.csv' WITH CSV HEADER"
docker compose cp db:/tmp/exceptions.csv ./exceptions.csv
```

### Opción 4: Script Python para Lectura Programática
```python
# read_tables.py
from sqlalchemy import create_engine, text

engine = create_engine("postgresql://northwind:northwind@localhost:5432/northwind_pipeline")

with engine.connect() as conn:
    # Leer órdenes
    result = conn.execute(text("SELECT * FROM pipeline_v1.processed_orders LIMIT 5"))
    for row in result:
        print(f"Orden #{row.order_id}: {row.customer_id} - ${row.total_amount}")
    
    # Leer excepciones
    result = conn.execute(text("SELECT * FROM pipeline_v1.order_exceptions WHERE resolved = 'N'"))
    for row in result:
        print(f"Excepción: [{row.severity}] {row.exception_type} - {row.message}")
```

## 🎓 Aprendizajes del Proyecto

Este proyecto demuestra:
- **Arquitectura de pipeline de datos**: Separación clara de responsabilidades con etapas testeables
- **Implementación de reglas de negocio**: Lógica de validación del mundo real
- **Patrones de idempotencia**: Hashing de contenido y deduplicación
- **Diseño de API**: Endpoints RESTful con autenticación
- **Observabilidad**: Logging estructurado con IDs de correlación
- **Estrategia de testing**: Pruebas unitarias, de integración y de reglas de negocio
- **Prácticas de producción**: Docker, migraciones, versionado, modelo de amenazas