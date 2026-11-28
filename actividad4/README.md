# AgriMarket · Actividad 4

Implementación académica independiente del prototipo estático previo. React, Vite, React Router, Axios y FastAPI con SQLite. No incluye pagos, facturación ni logística. Los productos empiezan vacíos: crea una cuenta de productor y publica un producto; crea otra de consumidor para solicitarlo.

## Desarrollo local

Requiere Python 3.10+ y Node.js 22.12+.

Terminal 1, desde `actividad4/backend`:

```bash
python -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

Swagger UI: http://127.0.0.1:8000/docs ; esquema: http://127.0.0.1:8000/openapi.json.

Terminal 2, desde `actividad4/frontend`:

```bash
npm install
npm run dev
```

Abrir http://localhost:5173. Vite redirige `/api` al backend. La sesión se guarda en memoria del navegador y se pierde al recargar; al salir se revoca en el servidor. Los tokens caducan en ocho horas. Las solicitudes no reservan ni descuentan inventario, pues son intenciones de compra.

## Verificación

Desde `backend`: `python -m pytest -q`. Prueba integral: registro, login, propiedad de productos, filtros, solicitud, autorización, transición, visibilidad y revocación. Se ejecutó localmente con FastAPI 0.128.2: 1 prueba aprobada. La compilación de frontend y prueba visual quedaron pendientes por falta de acceso al registro npm en el entorno de elaboración.

## Publicación

`npm run build` genera `frontend/dist`. Alojar los archivos estáticos mediante un servidor HTTPS con fallback a `index.html` para las rutas de React, redirigir `/api` a Uvicorn, usar una base SQLite persistente fuera de la carpeta pública (`AGRIMARKET_DB`) y respaldarla. GitHub Pages sirve archivos estáticos, pero no ejecuta FastAPI. Antes de un piloto, incorporar límites de intentos, monitoreo, migraciones y verificación de accesibilidad y seguridad. No incluir bases de datos ni credenciales en Git.
