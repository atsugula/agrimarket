# AgriMarket · Del campo a tu mesa

Aplicación web académica para conectar pequeños productores agrícolas y consumidores locales. Una sola implementación: React/Vite, Axios, React Router, FastAPI/OpenAPI y SQLite. El catálogo, los perfiles y las solicitudes operan sobre la API; no se simulan cuentas ni transacciones. Los pictogramas por categoría son ilustrativos, no fotos de productos. El catálogo empieza vacío.

## Organización

- `frontend/`: aplicación React, identidad visual recuperada de la maqueta y navegación.
- `backend/`: API, persistencia SQLite y pruebas de integración.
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

Abrir http://localhost:5173. Swagger: http://127.0.0.1:8000/docs. Vite redirige `/api` al backend. Crear una cuenta de productor y publicar un producto; después, desde una cuenta de consumidor, solicitarlo y comprobar la respuesta del productor. La sesión se conserva en memoria, se pierde al recargar y caduca a las ocho horas; al salir se revoca en el servidor. Una sesión vencida se descarta cuando el servidor devuelve 401. El inicio de sesión recupera el destino permitido. Las solicitudes no descuentan inventario ni representan un pago. Las nuevas solicitudes conservan el nombre y la unidad del producto al momento de su creación; la migración de solicitudes anteriores usa los valores disponibles en la base. El catálogo permite buscar por nombre o productor, sin distinguir tildes o mayúsculas.

## Despliegue unificado

Con Docker y Compose instalados, desde la raíz:

```bash
docker compose up --build -d
```

Abrir http://127.0.0.1:8080, Swagger en `/docs`, esquema en `/openapi.json`. Nginx sirve React y reenvía la API por el mismo origen, incluidas las rutas directas del navegador. SQLite reside en el volumen `agrimarket_data`. No ejecutar `docker compose down -v` si se quieren conservar los datos. En un servidor público, configurar un proxy HTTPS externo, DNS, respaldo del volumen y protección contra abuso antes de admitir usuarios reales. No existe un despliegue público certificado todavía. GitHub Pages no ejecuta FastAPI; la antigua maqueta estática queda disponible mediante su commit de referencia, no como segunda aplicación activa.

## Despliegue público académico (Render + Neon)

El archivo `Dockerfile.render` compila React y lo sirve desde FastAPI bajo un único origen, sin cambiar la implementación local de Compose. Seleccionar un servicio Docker gratuito en Render, raíz del repositorio como contexto, `./Dockerfile.render` como Dockerfile. Configurar `DATABASE_URL` exclusivamente como variable privada del servicio con la conexión TLS a PostgreSQL (Neon); nunca registrarla en Git. El servidor escucha el puerto `PORT` asignado por Render. Sin la variable, el servicio cloud se niega a arrancar en lugar de escribir en un SQLite efímero.

PostgreSQL utiliza claves identity y transacciones con bloqueo de filas para las solicitudes; SQLite sigue disponible en desarrollo local. El esquema se inicializa sin borrar registros. La búsqueda en PostgreSQL usa unaccent. La base cloud comienza independiente del SQLite local: no se transfieren datos personales. La interfaz pública se identifica como demostración académica, sin pagos reales; utilizar datos ficticios. No se debe considerar un servicio comercial endurecido.

La CI incluye un PostgreSQL desechable, pruebas de los recorridos principales y arranque del contenedor cloud. El plan gratuito puede suspender el servicio cuando está inactivo; evitar pings artificiales.

## Verificación y próximos pasos

Desde `backend/`, ejecutar `python -m pytest -q`. Cuatro pruebas del backend aprobaron localmente: ciclo completo, búsqueda y validación, historial y propiedad, migración compatible. Desde `frontend/`, ejecutar `npm test` (cuatro pruebas de lógica aprobaron sin dependencias externas) y `npm run build`. La [ejecución 46101914337 de GitHub Actions](https://github.com/atsugula/agrimarket/actions/runs/46101914337) confirmó las pruebas del backend y frontend, la compilación de Vite y el arranque conjunto con Compose del commit `5d6af99`. La comprobación HTTP incluyó la API, Swagger y una ruta directa de React. La validación visual en navegador y el despliegue público siguen pendientes. Swagger incluye modelos de respuesta y etiquetas por módulo. `/api/health` comprueba el acceso a SQLite. Los datos existentes se conservan mediante una migración aditiva; realizar un respaldo antes de actualizar una instalación real. Mantener el alcance: sin pagos, facturación, logística avanzada ni chat en tiempo real.
