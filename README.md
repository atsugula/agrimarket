# AgriMarket · Del campo a tu mesa

Aplicación web académica para conectar pequeños productores agrícolas y consumidores locales. Una sola implementación: React/Vite, Axios, React Router, FastAPI/OpenAPI y SQLite. El catálogo, los perfiles y las solicitudes operan sobre la API; no se simulan cuentas ni transacciones. Los pictogramas por categoría son ilustrativos, no fotos de productos. El catálogo empieza vacío.

## Organización

- `frontend/`: aplicación React, identidad visual recuperada de la maqueta y navegación.
- `backend/`: API, persistencia SQLite y prueba de integración.
- `docs/actividad-04/`: documento académico vigente.
- `docs/diseno/`: referencia de diseño (no es otra aplicación en servicio).
- `compose.yaml`: despliegue conjunto, con Nginx y volumen persistente.

La [maqueta original](https://github.com/atsugula/agrimarket/tree/880e1fe254fde4771f2a291ed4eea67886b87284) y la [entrega previa](https://github.com/atsugula/agrimarket/tree/ae5bd53c4962a94ec33815cfafaa804471ca0c37) permanecen en el historial; no son ramas de desarrollo paralelo. Las próximas actividades deben modificar este mismo código, conservar las reglas de negocio y registrar sus entregables en `docs/`.

## Desarrollo local

Requiere Python 3.10+ y Node.js 22.12+. Desde `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

Desde `frontend/`, en otra terminal:

```bash
npm install
npm run dev
```

Abrir http://localhost:5173. Swagger: http://127.0.0.1:8000/docs. Vite redirige `/api` al backend. Crear una cuenta de productor y publicar un producto; después, desde una cuenta de consumidor, solicitarlo y comprobar la respuesta del productor. La sesión se conserva en memoria, se pierde al recargar y caduca a las ocho horas; al salir se revoca en el servidor. Las solicitudes no descuentan inventario ni representan un pago.

## Despliegue unificado

Con Docker y Compose instalados, desde la raíz:

```bash
docker compose up --build -d
```

Abrir http://127.0.0.1:8080, Swagger en `/docs`, esquema en `/openapi.json`. Nginx sirve React y reenvía la API por el mismo origen, incluidas las rutas directas del navegador. SQLite reside en el volumen `agrimarket_data`. No ejecutar `docker compose down -v` si se quieren conservar los datos. En un servidor público, configurar un proxy HTTPS externo, DNS, respaldo del volumen y protección contra abuso antes de admitir usuarios reales. No existe un despliegue público certificado todavía. GitHub Pages no ejecuta FastAPI; la antigua maqueta estática queda disponible mediante su commit de referencia, no como segunda aplicación activa.

## Verificación y próximos pasos

Desde `backend/`, ejecutar `python -m pytest -q`. La prueba de integración pasó tras la reorganización. Se comprobó el análisis sintáctico del JSX; quedan pendientes el build con npm, la ejecución real de Compose, las pruebas de navegador, el contraste/accesibilidad y una revisión de seguridad antes del piloto. No se cambió el contrato de la API. Mantener el alcance: sin pagos, facturación, logística avanzada ni chat en tiempo real.
