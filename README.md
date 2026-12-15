# SmartTrip AI

Aplicación de itinerarios y presupuesto. Un orquestador coordina dos agentes: clima y rutas, y presupuesto. Si el costo se pasa del máximo, el orquestador pide hasta dos ajustes. Un plan aprobado cumple `total_cost <= max_budget_usd`. Si el mínimo de alojamiento, comida y transporte ya no cabe, el plan se rechaza.

Sin claves de API el sistema responde con un catálogo de respaldo. No convierte la caída de una API externa en un error 500.

## Un solo paso

```powershell
.\entregar.ps1
```

Lee funcionalidades.md, corre el arnés y, si pasa, enciende la EC2 de São Paulo y muestra la URL.

## Arquitectura

| Pieza | Puerto | Rol |
| --- | --- | --- |
| `frontend` | 80 | React, Vite, TypeScript y Tailwind, servido por Nginx |
| `orchestrator-service` | 8000 | `POST /api/v1/plan` y `GET /api/v1/health` |
| `weather-routes-agent` | 8001 | OpenWeatherMap, Geoapify y LLM, con respaldo |
| `budget-agent` | 8002 | Alojamiento, comida, transporte y entradas |
| Redis | 6379 | Caché de APIs externas y traza del plan |

Los contratos viven en `specs/`:

- `specs/agents/` define rol, herramientas, timeout, reintentos y el esquema de salida.
- `specs/openapi/` publica los contratos HTTP.
- `specs/schemas/` es la validación en tiempo de ejecución.

El frontend pide destino, días, presupuesto máximo en USD, estilo (`economico`, `equilibrado`, `confort`) y número de personas. Muestra la traza de cada agente (latencia y validaciones) y el itinerario día por día con el desglose de costos.

## Requisitos locales

- Docker Desktop en marcha.
- Opcional para desarrollar sin imagen: Python 3.11+ y Node.js 22.

Copia las claves si las tienes. Si las dejas vacías, los agentes usan el respaldo.

```powershell
cd C:\Users\Microsoft\Documents\proyecto-desarrollo\smarttrip-cloud-agents
copy .env.example .env
```

Variables: `LLM_PROVIDER` (`gemini` u `openai`), `LLM_MODEL`, `LLM_API_KEY`, `OPENWEATHER_API_KEY`, `GEOAPIFY_API_KEY`.

## Guía local con Docker Compose

Desde `smarttrip-cloud-agents`:

```powershell
docker compose -f docker-compose.yml up --build
```

- Interfaz: `http://127.0.0.1:8080`
- API: `http://127.0.0.1:8000/api/v1/plan`

El proyecto de Compose se llama `smarttrip-cloud-agents`. No usa el clúster Kind `billetera`.

Para correr el arnés dentro de Compose, con la pila ya levantada:

```powershell
docker compose -f docker-compose.yml --profile harness run --rm harness
```

El reporte queda en la salida del contenedor y en `harness_report.json` dentro de esa imagen.

Para bajar solo esta pila:

```powershell
docker compose -f docker-compose.yml down
```

## Arnés sin Docker

Con el orquestador escuchando en el puerto 8000:

```powershell
python -m pip install -r harness\requirements.txt
python harness\run_harness.py
```

`ORCHESTRATOR_URL` cambia el destino. El script escribe `harness/harness_report.json` y termina con código 1 si algún caso falla.

Los cinco casos cubren un mochilero con presupuesto ajustado, un viaje familiar, un destino lluvioso con APIs caídas, un presupuesto imposible y un cuerpo que no cumple el esquema.

## AWS EC2 `t3.medium` + K3s

Estos comandos van en la instancia Ubuntu. No los ejecutes contra el contexto `kind-billetera`.

1. Abre el puerto 80 del security group hacia la instancia.
2. Instala Docker y K3s:

```bash
sudo apt-get update
sudo apt-get install -y docker.io
sudo usermod -aG docker "$USER"
curl -sfL https://get.k3s.io | sh -
sudo k3s kubectl get nodes
```

3. Confirma el contexto antes de aplicar nada:

```bash
sudo k3s kubectl config current-context
```

Tiene que ser el contexto de K3s de esta máquina, no `kind-billetera`.

4. En el código de la instancia, construye las imágenes:

```bash
cd smarttrip-cloud-agents
docker build -f services/weather-routes-agent/Dockerfile -t smarttrip/weather-routes-agent:1.0.0 .
docker build -f services/budget-agent/Dockerfile -t smarttrip/budget-agent:1.0.0 .
docker build -f services/orchestrator/Dockerfile -t smarttrip/orchestrator:1.0.0 .
docker build -f services/frontend/Dockerfile -t smarttrip/frontend:1.0.0 .
docker build -f harness/Dockerfile -t smarttrip/harness:1.0.0 .
```

5. K3s usa containerd. Importa las imágenes locales:

```bash
docker save smarttrip/weather-routes-agent:1.0.0 | sudo k3s ctr images import -
docker save smarttrip/budget-agent:1.0.0 | sudo k3s ctr images import -
docker save smarttrip/orchestrator:1.0.0 | sudo k3s ctr images import -
docker save smarttrip/frontend:1.0.0 | sudo k3s ctr images import -
docker save smarttrip/harness:1.0.0 | sudo k3s ctr images import -
```

6. Aplica el manifiesto en orden. El secreto es opcional: sin él, los agentes usan el respaldo.

```bash
sudo k3s kubectl apply -f k8s/00-namespace.yaml
sudo k3s kubectl apply -f k8s/01-configmap.yaml
cp k8s/02-secrets.example.yaml k8s/secrets.local.yaml
# Edita k8s/secrets.local.yaml y sustituye replace-me. No lo subas al repositorio.
sudo k3s kubectl apply -f k8s/secrets.local.yaml
sudo k3s kubectl apply -f k8s/03-redis.yaml
sudo k3s kubectl apply -f k8s/04-weather-agent.yaml
sudo k3s kubectl apply -f k8s/05-budget-agent.yaml
sudo k3s kubectl apply -f k8s/06-orchestrator.yaml
sudo k3s kubectl apply -f k8s/07-frontend.yaml
sudo k3s kubectl apply -f k8s/08-ingress.yaml
sudo k3s kubectl apply -f k8s/09-hpa.yaml
sudo k3s kubectl -n smarttrip-cloud rollout status deployment/orchestrator-service
sudo k3s kubectl apply -f k8s/10-harness-job.yaml
sudo k3s kubectl -n smarttrip-cloud logs job/smarttrip-harness
```

El Ingress de Traefik envía `/` al frontend y `/api` al orquestador. El HPA escala el orquestador entre 1 y 3 réplicas al 70 % de CPU. K3s trae metrics-server en una instalación normal.

La interfaz queda en `http://<IP-pública-de-la-EC2>/`.

## Límites de esta entrega

Los manifiestos están listos para una EC2 nueva con K3s. No se aplicaron a ningún clúster, y el clúster Kind `billetera` no se modificó.
