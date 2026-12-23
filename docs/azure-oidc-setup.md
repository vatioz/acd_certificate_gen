# Azure setup: OIDC deploys and managed identity

The deploy workflow (`.github/workflows/azure-container-deploy.yml`) signs in to Azure with GitHub's OIDC token, and the app reaches Blob Storage with its managed identity. No client secret, registry password or storage key is stored anywhere. These steps are manual Azure and GitHub setup; nothing in the repository changes when you do them.

Placeholders used below:

- `<app>`: your App Service name
- `<rg>`: its resource group
- `<acr>`: the container registry name (the part before `.azurecr.io`)
- `<storage>`: the storage account used for analyzer uploads
- `<sub>`: your Azure subscription ID
- `<appId>`: the application (client) ID of the deploy app registration from step 1

Do steps 1 to 3 **before merging the workflow change**: a push to `main` starts the workflow.

The commands are written for bash. In PowerShell, put each command on one line (or end lines with a backtick instead of `\`), and replace `$(...)` results with variables if you prefer.

## 1. App registration for GitHub Actions

```bash
az ad app create --display-name acd-certgen-deploy --query appId -o tsv   # prints <appId>
az ad sp create --id <appId>
```

Add a federated credential so only this repository's `main` branch can sign in. Save as `federated.json`:

```json
{
  "name": "github-main",
  "issuer": "https://token.actions.githubusercontent.com",
  "subject": "repo:vatioz/acd_certificate_gen:ref:refs/heads/main",
  "audiences": ["api://AzureADTokenExchange"]
}
```

```bash
az ad app federated-credential create --id <appId> --parameters "@federated.json"
```

## 2. Permissions for the deploy identity

```bash
# Push images
az role assignment create --assignee <appId> --role AcrPush \
  --scope $(az acr show --name <acr> --query id -o tsv)

# Change the App Service image tag (the workflow's deploy step)
az role assignment create --assignee <appId> --role "Website Contributor" \
  --scope $(az webapp show --name <app> --resource-group <rg> --query id -o tsv)
```

## 3. Repository variables

These are identifiers, not secrets, so they're plain Actions *variables*:

```bash
gh variable set AZURE_CLIENT_ID --body <appId>
gh variable set AZURE_TENANT_ID --body $(az account show --query tenantId -o tsv)
gh variable set AZURE_SUBSCRIPTION_ID --body <sub>
gh variable set ACR_LOGIN_SERVER --body <acr>.azurecr.io
gh variable set AZURE_WEBAPP_NAME --body <app>
gh variable set AZURE_RESOURCE_GROUP --body <rg>
```

If `AZURE_WEBAPP_NAME` or `AZURE_RESOURCE_GROUP` is unset, the deploy step is skipped and the image is only pushed to the registry.

## 4. Managed identity for the App Service

```bash
az webapp identity assign --name <app> --resource-group <rg> --query principalId -o tsv   # prints <principalId>

az role assignment create --assignee-object-id <principalId> --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" \
  --scope $(az storage account show --name <storage> --query id -o tsv)
```

Then remove the storage key from the app settings:

```bash
az webapp config appsettings delete --name <app> --resource-group <rg> --setting-names AZURE_STORAGE_ACCOUNT_KEY
```

The app needs `AZURE_STORAGE_ACCOUNT_NAME` and `AZURE_STORAGE_CONTAINER_NAME` only. Role assignments can take a few minutes to apply.

## 5. Let the App Service pull from the registry with its identity (optional)

This replaces the registry username and password on the App Service.

```bash
az role assignment create --assignee-object-id <principalId> --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope $(az acr show --name <acr> --query id -o tsv)

az webapp config set --name <app> --resource-group <rg> --generic-configurations acrUseManagedIdentityCreds=true
az webapp config appsettings delete --name <app> --resource-group <rg> \
  --setting-names DOCKER_REGISTRY_SERVER_USERNAME DOCKER_REGISTRY_SERVER_PASSWORD
az acr update --name <acr> --admin-enabled false
```

## 6. Clean up old credentials

After a successful deploy with the new workflow:

```bash
gh secret delete AZURE_CREDENTIALS
gh secret delete ACR_USERNAME
gh secret delete ACR_PASSWORD
gh secret delete ACR_LOGIN_SERVER
```

Also delete the old service principal (or its client secret) that `AZURE_CREDENTIALS` was created from, and rotate the storage account keys, since the old key was stored as an app setting.

## Checklist

- [ ] Federated credential subject matches `repo:vatioz/acd_certificate_gen:ref:refs/heads/main`.
- [ ] Repository variables from step 3 are set.
- [ ] A manual run of the workflow (Actions, *Run workflow*) logs in, pushes `latest` and a `build-NNNNNN` tag, and points the app at that tag (`az webapp config show -n <app> -g <rg> --query linuxFxVersion`).
- [ ] Analyzer upload works on the deployed app, with no `AZURE_STORAGE_ACCOUNT_KEY` setting.
- [ ] Old secrets are deleted and the storage keys rotated.
