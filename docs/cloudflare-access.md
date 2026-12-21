# Putting the app behind Cloudflare Access

The app has no login of its own and holds Azure keys (Content Understanding and Blob Storage), so anyone who can reach the URL can use them. These steps put [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/policies/access/) in front of it and close the direct `*.azurewebsites.net` URL. Only the email addresses you list can get in.

This is manual setup in the Cloudflare and Azure portals. Nothing in the repository changes when you do it.

Placeholders used below:

- `certs.example.com`: the hostname you'll use for the app, on a domain whose DNS is hosted at Cloudflare
- `<app>`: your App Service name
- `<rg>`: its resource group

Requirements: an App Service plan of Basic or higher (custom domains with HTTPS aren't available on Free), and a Cloudflare account with Zero Trust enabled. The Free Zero Trust plan covers up to 50 users.

## 1. Add the custom domain in Azure

1. In Cloudflare, add two DNS records for the zone, both set to **DNS only** (grey cloud) for now:
   - `CNAME`: `certs` → `<app>.azurewebsites.net`
   - `TXT`: `asuid.certs` → the *Custom Domain Verification ID* shown on the App Service's **Custom domains** page
2. In the App Service, open **Settings → Custom domains → Add custom domain**, choose *All other domain services*, enter `certs.example.com` and validate.

## 2. Install an origin certificate

The free App Service managed certificate can't be used here. It only renews while the CNAME points straight at `<app>.azurewebsites.net`, and a proxied Cloudflare record doesn't. Use a Cloudflare Origin CA certificate instead. It's valid for up to 15 years and works with Cloudflare's *Full (strict)* mode.

1. In Cloudflare, open **SSL/TLS → Origin Server → Create Certificate**. Let Cloudflare generate the key, choose PEM, list `certs.example.com`, and pick a validity. Save the certificate as `origin.pem` and the private key as `origin.key`. The key can't be shown again.
2. Create a password-protected PFX:
   ```bash
   openssl pkcs12 -export -out origin.pfx -inkey origin.key -in origin.pem
   ```
3. In the App Service, open **Settings → Certificates → Bring your own certificates (.pfx) → Add certificate**, upload `origin.pfx` with its password.
4. Back on **Custom domains**, add a TLS/SSL binding for `certs.example.com` with that certificate (SNI SSL).
5. On **Settings → Configuration → General settings**, turn **HTTPS Only** on. Check that **Web sockets** is on, because Streamlit needs them.
6. Delete `origin.key` and `origin.pem` from your machine, or keep them in a password manager. Never commit them.

Cloudflare doesn't send expiry reminders for Origin CA certificates, so note the expiry date somewhere.

## 3. Turn on the Cloudflare proxy

1. Edit the `certs` CNAME record and set it to **Proxied** (orange cloud).
2. Under **SSL/TLS → Overview**, set the encryption mode to **Full (strict)**.

## 4. Create the Access application

1. In Cloudflare **Zero Trust**, open **Access → Applications → Add an application → Self-hosted**.
2. Set the application domain to `certs.example.com`.
3. Add a policy with action **Allow** and the rule **Emails**, listing the addresses that may use the app.
4. Under login methods, keep **One-time PIN**. Cloudflare emails a code and no identity provider is needed.
5. Save, and set a session duration you're comfortable with.

## 5. Close the direct azurewebsites.net URL

Without this step, `https://<app>.azurewebsites.net` still works and skips Cloudflare Access completely.

In the App Service, open **Networking → Public network access → Access restrictions** and add an *Allow* rule for each of Cloudflare's published ranges ([IPv4](https://www.cloudflare.com/ips-v4), [IPv6](https://www.cloudflare.com/ips-v6)). Once any Allow rule exists, everything else is denied. With the Azure CLI:

```powershell
$i = 100
foreach ($ip in (curl.exe -s https://www.cloudflare.com/ips-v4) + (curl.exe -s https://www.cloudflare.com/ips-v6)) {
    if ($ip) {
        az webapp config access-restriction add -g <rg> -n <app> --rule-name "cloudflare-$i" --action Allow --ip-address $ip --priority $i | Out-Null
        $i++
    }
}
```

Apply the same restriction to the `scm` (Kudu) site, or leave it denied for everyone.

## 6. Verify

- [ ] `https://<app>.azurewebsites.net` is refused (403) when opened directly.
- [ ] `https://certs.example.com` shows the Cloudflare Access login.
- [ ] An allowed address receives a code, signs in, and the app loads.
- [ ] An address that isn't on the list does not get in.
- [ ] Upload a template and generate a certificate (this also confirms WebSockets and uploads work through Cloudflare).

## Maintenance

- Cloudflare's IP ranges change rarely. Compare the lists in step 5 with your rules now and then.
- Renew the origin certificate before it expires (step 2).
- This setup trusts that only Cloudflare can reach the App Service. The app itself still has no login. If you later need stronger protection, validate the `Cf-Access-Jwt-Assertion` header inside the app.
