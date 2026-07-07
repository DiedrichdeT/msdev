# Azure-deployment — AI trading-adviseur

Infra als code in `main.bicep`: Log Analytics, Azure Container Registry,
Key Vault (RBAC), PostgreSQL Flexible Server (Burstable B1ms, TLS verplicht),
Container Apps Environment en twee Container Apps:

- **backend** — FastAPI, *alleen interne ingress*; `ANTHROPIC_API_KEY` en
  `DATABASE_URL` komen als Key Vault-referenties binnen via een user-assigned
  managed identity. `TRADING_MODE` staat hard op `paper` in de template.
- **frontend** — nginx met de Vite-build, externe ingress (HTTPS afgedwongen),
  proxyt `/api/` intern naar de backend.

De deployment gaat in **twee fasen**, omdat de Container Apps pas kunnen
starten als de secrets in Key Vault staan en de images in ACR.

## Vereisten

- Azure CLI (`az`) ingelogd met rechten op de subscription
- Docker (voor het bouwen van de images), of gebruik `az acr build`

```bash
export RG=rg-trader
export LOC=westeurope
```

## Fase 1 — basis-infra

```bash
az group create --name "$RG" --location "$LOC"

az deployment group create \
  --resource-group "$RG" \
  --template-file infra/azure/main.bicep \
  --parameters postgresAdminPassword='<sterk-wachtwoord>' \
  --query properties.outputs
```

Noteer uit de outputs: `acrLoginServer`, `keyVaultName`, `postgresFqdn`.

## Fase 2a — secrets in Key Vault

De Key Vault gebruikt RBAC; geef jezelf eerst schrijfrechten op secrets:

```bash
export KV=<keyVaultName-uit-output>

az role assignment create \
  --role "Key Vault Secrets Officer" \
  --assignee "$(az ad signed-in-user show --query id -o tsv)" \
  --scope "$(az keyvault show --name "$KV" --query id -o tsv)"
```

Zet daarna de twee secrets die de backend via Key Vault-referenties leest:

```bash
az keyvault secret set --vault-name "$KV" \
  --name anthropic-api-key \
  --value '<sk-ant-...>'

# TLS is verplicht op de server; sslmode=require hoort in de URL.
az keyvault secret set --vault-name "$KV" \
  --name database-url \
  --value 'postgresql+psycopg://trader:<sterk-wachtwoord>@<postgresFqdn>:5432/trading?sslmode=require'
```

## Fase 2b — images bouwen en naar ACR pushen

```bash
export ACR=<acrLoginServer-uit-output>       # bijv. acrtraderabc123.azurecr.io
az acr login --name "${ACR%%.*}"

docker build -t "$ACR/trader-backend:v1"  backend/
docker build -t "$ACR/trader-frontend:v1" frontend/
docker push "$ACR/trader-backend:v1"
docker push "$ACR/trader-frontend:v1"
```

Zonder lokale Docker-daemon kan het ook serverside:

```bash
az acr build --registry "${ACR%%.*}" --image trader-backend:v1  backend/
az acr build --registry "${ACR%%.*}" --image trader-frontend:v1 frontend/
```

## Fase 2c — Container Apps deployen

```bash
az deployment group create \
  --resource-group "$RG" \
  --template-file infra/azure/main.bicep \
  --parameters postgresAdminPassword='<sterk-wachtwoord>' \
               deployApps=true \
               backendImage="$ACR/trader-backend:v1" \
               frontendImage="$ACR/trader-frontend:v1" \
  --query properties.outputs.frontendUrl.value
```

De output `frontendUrl` is het publieke HTTPS-adres. De backend heeft geen
extern adres: de ingress is intern en alleen de frontend-nginx bereikt hem
(binnen de omgeving via de appnaam `backend`, poort 8000 — identiek aan
docker-compose, daarom heet de backend-app verplicht `backend`).

## Opmerkingen

- **Database-netwerk**: de firewallregel `AllowAzureServices` (0.0.0.0) laat
  alle Azure-diensten toe. Voor productie: VNet-integratie met private access.
- **Nieuwe release**: push een nieuwe tag (bijv. `:v2`) en herhaal fase 2c met
  de nieuwe image-parameters.
- **Kosten**: B1ms + Basic ACR + Consumption Container Apps is de kleinste
  redelijke footprint; Log Analytics bewaart 30 dagen.

## ⚠️ Waarschuwing: live trading

Deze infrastructuur deployt de adviseur **uitsluitend in paper-modus**.
`TRADING_MODE` staat hard op `paper` in `main.bicep` en is bewust **geen**
deploy-parameter.

Live handelen met echt geld vereist een **bewuste, aparte
configuratiewijziging** die niet per ongeluk kan gebeuren
(zie `backend/app/broker/safety.py`):

1. `TRADING_MODE=live` in de backend-app-configuratie, én
2. `LIVE_TRADING_ACK` gezet op de exacte acknowledgment-frase uit
   `safety.py` (`LIVE_ACK_PHRASE`), én
3. een IBKR-broker-backend met een *live*-poort — paper-poorten worden in
   live-modus geweigerd, en andersom.

Elk van deze sloten faalt afzonderlijk: een half-omgezette configuratie
blokkeert alle orders. Zet live trading nooit aan zonder expliciete,
menselijke beslissing en review van de risicolimieten.
