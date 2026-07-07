// =============================================================================
// AI trading-adviseur — Azure-infra (Container Apps + PostgreSQL + Key Vault)
//
// Twee-fasen-deployment (zie README.md):
//   fase 1: deployApps=false  -> basis-infra (Log Analytics, ACR, Key Vault,
//                                PostgreSQL, Container Apps Environment)
//   fase 2: deployApps=true   -> de twee Container Apps, nadat de secrets in
//                                Key Vault staan en de images in ACR gepusht zijn
//
// VEILIGHEID: TRADING_MODE staat hieronder HARD op 'paper'. Live trading is
// bewust GEEN deploy-parameter; zie backend/app/broker/safety.py en README.md.
// =============================================================================

@description('Korte naamprefix voor alle resources (alleen kleine letters/cijfers). Max 7 tekens i.v.m. de Key Vault-naamlimiet van 24.')
@minLength(3)
@maxLength(7)
param namePrefix string = 'trader'

@description('Azure-regio.')
param location string = resourceGroup().location

@description('Admin-wachtwoord voor PostgreSQL Flexible Server.')
@secure()
param postgresAdminPassword string

@description('Fase 2: zet op true om de Container Apps te deployen (vereist secrets in Key Vault en images in ACR).')
param deployApps bool = false

@description('Volledige image-referentie voor de backend, bijv. <acr>.azurecr.io/trader-backend:v1.')
param backendImage string = ''

@description('Volledige image-referentie voor de frontend, bijv. <acr>.azurecr.io/trader-frontend:v1.')
param frontendImage string = ''

@description('Anthropic-model voor de adviseur.')
param anthropicModel string = 'claude-opus-4-8'

@description('Startkapitaal (paper).')
param startingCash string = '100000'

@description('Max. positiegrootte als fractie van de portefeuille.')
param riskMaxPositionPct string = '0.12'

@description('Max. sectorweging als fractie van de portefeuille.')
param riskMaxSectorPct string = '0.30'

var suffix = uniqueString(resourceGroup().id)
var pgAdminLogin = 'trader'
var pgDatabaseName = 'trading'
var kvName = 'kv-${namePrefix}-${suffix}' // max 24 tekens
var acrName = 'acr${namePrefix}${suffix}' // alleen alfanumeriek

// Ingebouwde Azure-roldefinities
var kvSecretsUserRoleId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6') // Key Vault Secrets User
var acrPullRoleId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d') // AcrPull

// -----------------------------------------------------------------------------
// Observability
// -----------------------------------------------------------------------------
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'log-${namePrefix}-${suffix}'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

// -----------------------------------------------------------------------------
// Container Registry
// -----------------------------------------------------------------------------
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false // pull via managed identity, geen admin-credentials
  }
}

// -----------------------------------------------------------------------------
// Managed identity voor de Container Apps (Key Vault-referenties + ACR-pull)
// -----------------------------------------------------------------------------
resource appIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${namePrefix}-apps-${suffix}'
  location: location
}

// -----------------------------------------------------------------------------
// Key Vault (RBAC-autorisatie; geen access policies)
// -----------------------------------------------------------------------------
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: kvName
  location: location
  properties: {
    sku: { family: 'A', name: 'standard' }
    tenantId: tenant().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 30
  }
}

resource kvSecretsUserAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, appIdentity.id, kvSecretsUserRoleId)
  scope: keyVault
  properties: {
    roleDefinitionId: kvSecretsUserRoleId
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource acrPullAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, appIdentity.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: acrPullRoleId
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// -----------------------------------------------------------------------------
// PostgreSQL Flexible Server — kleinste tier, TLS verplicht
// -----------------------------------------------------------------------------
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: 'pg-${namePrefix}-${suffix}'
  location: location
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    version: '16'
    administratorLogin: pgAdminLogin
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: 32 }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: { mode: 'Disabled' }
  }
}

resource postgresDb 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: postgres
  name: pgDatabaseName
}

// TLS afdwingen (staat standaard aan; hier expliciet vastgelegd).
resource postgresRequireTls 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2024-08-01' = {
  parent: postgres
  name: 'require_secure_transport'
  properties: {
    value: 'on'
    source: 'user-override'
  }
  dependsOn: [postgresDb]
}

// Laat Azure-diensten (waaronder de Container Apps-omgeving) verbinden.
// Voor strakkere netwerkisolatie: VNet-integratie + private access.
resource postgresAllowAzure 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2024-08-01' = {
  parent: postgres
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
  dependsOn: [postgresRequireTls]
}

// -----------------------------------------------------------------------------
// Container Apps Environment
// -----------------------------------------------------------------------------
resource containerEnv 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-${namePrefix}-${suffix}'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// -----------------------------------------------------------------------------
// Backend Container App — ALLEEN interne ingress; secrets via Key Vault
// -----------------------------------------------------------------------------
resource backendApp 'Microsoft.App/containerApps@2024-03-01' = if (deployApps) {
  name: 'backend' // vaste naam: de frontend-nginx proxyt naar http://backend:8000
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${appIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      ingress: {
        external: false // niet bereikbaar van buiten de omgeving
        targetPort: 8000
        transport: 'auto'
        // Extra TCP-poort zodat de frontend-nginx (proxy_pass backend:8000)
        // dezelfde host:poort kan gebruiken als in docker-compose.
        additionalPortMappings: [
          {
            external: false
            exposedPort: 8000
            targetPort: 8000
          }
        ]
      }
      registries: [
        {
          server: acr.properties.loginServer
          identity: appIdentity.id
        }
      ]
      secrets: [
        {
          name: 'anthropic-api-key'
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/anthropic-api-key'
          identity: appIdentity.id
        }
        {
          name: 'database-url'
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/database-url'
          identity: appIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'backend'
          image: backendImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            { name: 'ANTHROPIC_API_KEY', secretRef: 'anthropic-api-key' }
            { name: 'DATABASE_URL', secretRef: 'database-url' }
            { name: 'ANTHROPIC_MODEL', value: anthropicModel }
            { name: 'BROKER_BACKEND', value: 'sim' }
            // HARD op paper. Live trading vereist een bewuste, aparte
            // configuratiewijziging buiten deze template om
            // (TRADING_MODE=live + LIVE_TRADING_ACK, zie broker/safety.py).
            { name: 'TRADING_MODE', value: 'paper' }
            { name: 'LIVE_TRADING_ACK', value: '' }
            { name: 'STARTING_CASH', value: startingCash }
            { name: 'BASE_CURRENCY', value: 'EUR' }
            { name: 'RISK_MAX_POSITION_PCT', value: riskMaxPositionPct }
            { name: 'RISK_MAX_SECTOR_PCT', value: riskMaxSectorPct }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1 // stateful advies/orderflow: geen horizontale scaling
      }
    }
  }
  dependsOn: [
    kvSecretsUserAssignment
    acrPullAssignment
    postgresAllowAzure
  ]
}

// -----------------------------------------------------------------------------
// Frontend Container App — externe HTTPS-ingress
// -----------------------------------------------------------------------------
resource frontendApp 'Microsoft.App/containerApps@2024-03-01' = if (deployApps) {
  name: 'frontend'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${appIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 80
        transport: 'auto'
        allowInsecure: false // HTTPS afgedwongen door Container Apps-ingress
      }
      registries: [
        {
          server: acr.properties.loginServer
          identity: appIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'frontend'
          image: frontendImage
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 2
      }
    }
  }
  dependsOn: [
    backendApp
    acrPullAssignment
  ]
}

// -----------------------------------------------------------------------------
// Outputs
// -----------------------------------------------------------------------------
output acrLoginServer string = acr.properties.loginServer
output keyVaultName string = keyVault.name
output postgresFqdn string = postgres.properties.fullyQualifiedDomainName
output postgresDatabase string = pgDatabaseName
output containerAppsEnvironment string = containerEnv.name
output frontendUrl string = deployApps ? 'https://${frontendApp!.properties.configuration.ingress.fqdn}' : '(deploy fase 2 met deployApps=true)'
