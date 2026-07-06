targetScope = 'resourceGroup'

@description('Fabric capacity name (lowercase alphanumeric, 3-63 chars)')
param name string

@description('Azure region')
param location string = resourceGroup().location

@description('Capacity admin UPN — a Fabric-enabled work account, e.g. you@contoso.onmicrosoft.com')
param adminUpn string

@description('Fabric SKU. F2 is the smallest (cheapest); scale up for real workloads.')
param skuName string = 'F2'

@description('Resource tags')
param tags object = {
  workload: 'fabric-analytics-e2e'
}

// The ONLY ARM/Bicep in a Fabric project: it provisions the capacity. Every Fabric *item*
// (lakehouse, dataflow, semantic model, report, reflex) lives as code under workspace/ and is
// deployed via Fabric Git integration + deployment pipelines — not Bicep.
resource capacity 'Microsoft.Fabric/capacities@2023-11-01' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: skuName
    tier: 'Fabric'
  }
  properties: {
    administration: {
      members: [
        adminUpn
      ]
    }
  }
}

output capacityId string = capacity.id
output capacityName string = capacity.name
