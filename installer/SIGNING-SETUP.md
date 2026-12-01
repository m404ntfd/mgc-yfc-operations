# CoastYouth Windows publisher signing

Status: build integration prepared; no Azure subscription, identity approval,
certificate profile, or signed production release has been created by this change.
Keep Windows Smart App Control and Defender enabled.

## Organization setup

Use Microsoft Azure Artifact Signing, Basic, with **Public Trust / Organization**
validation. Microsoft's published Basic price checked November 29, 2026 is
USD 9.99/month for 5,000 signatures, then USD 0.005 per extra signature. Confirm
the subscription's actual price and recurring charge before creating the resource.
The same organization profile can sign DESK, OFFICE, STORE OPS, the server,
Remote Manager, registration helper, and all installers.

1. The owner signs in at https://portal.azure.com/ with the intended YFC account.
   Create an Azure subscription if none exists. The owner handles passwords,
   multifactor checks, billing information, and subscription terms directly.
2. Confirm the exact legal organization name against its official records.
   The proposed publisher is **Mississippi Gulf Coast Youth for Christ**;
   do not substitute a product name or a DBA without supporting documentation.
3. Register the `Microsoft.CodeSigning` resource provider in the subscription.
   Create resource group `coastyouth-signing` in East US, then an Artifact Signing
   account such as `coastyouthsigning` (subject to availability), Basic tier.
4. Assign the person performing verification the **Artifact Signing Identity
   Verifier** role on that signing account. Create a **Public / Organization**
   identity validation. Supply the legal name/address/business identifier and
   `https://coastyfc.com`. Microsoft requires a monitored individual mailbox on
   the organization's domain for the primary email, not a shared mailbox; a
   different address on the same domain may be used as the secondary address.
   The owner submits any required identity or incorporation documents directly
   to Microsoft. Do not put those documents in GitHub or this repository.
5. After validation is **Completed**, create a **Public Trust** certificate
   profile named `coastyouth-retail`. Do not use Public Trust Test or Private Trust.
   Record the exact certificate publisher common name and regional endpoint.
   Microsoft lists 1–30 business days for validation, sometimes longer.

## Connect GitHub without a stored password or private key

Repository: `m404ntfd/mgc-yfc-operations`.

1. Create the GitHub environment **release-signing**. Restrict deployment branches
   to the protected `main` branch before granting cloud signing access. Require
   owner review for signing deployments if available on the repository's plan.
   Changes to this workflow and the signing scripts should receive owner review.
2. In Microsoft Entra, create a dedicated app registration
   `CoastYouth GitHub release signing`, with its service principal. Add a GitHub
   federated identity credential:
   - Issuer: `https://token.actions.githubusercontent.com`
   - Subject: `repo:m404ntfd/mgc-yfc-operations:environment:release-signing`
   - Audience: `api://AzureADTokenExchange`
   No client secret, user password, or exported certificate is needed.
3. Assign that app **Artifact Signing Certificate Profile Signer** only on the
   `coastyouth-retail` certificate profile. Do not grant subscription Owner or
   Contributor access. Review this persistent signing permission with the owner
   before applying it.
4. Add these non-secret GitHub environment variables:

| Variable | Value |
| --- | --- |
| `AZURE_CLIENT_ID` | Dedicated app registration's application/client ID |
| `AZURE_TENANT_ID` | YFC Microsoft Entra directory/tenant ID |
| `AZURE_SUBSCRIPTION_ID` | The subscription containing the signing account |
| `SIGNING_ENDPOINT` | The account's regional endpoint; East US is `https://eus.codesigning.azure.net` |
| `SIGNING_ACCOUNT` | Actual signing account name |
| `SIGNING_PROFILE` | `coastyouth-retail` |
| `SIGNING_PUBLISHER` | Exact common name shown in the approved certificate subject |

## Build and release behavior

- The release job requires signing configuration by default. The owner authorized
  v0.69.0 without signing on December 1, 2026 while Azure support is pending, following
  the prior unsigned v0.68.0 release. `release_policy.json` records the current
  exact-version exception; changing VERSION automatically restores required signing.
- `azure/login` obtains a short-lived identity token through GitHub OIDC.
- Microsoft Artifact Signing Client 1.0.151 and x64 Windows SDK SignTool are used
  with .NET 10. The Microsoft tools' signatures are checked before use.
- Each frozen app keeps its current one-file executable name and install path.
  Native dependencies are copied to build staging, signed if unsigned, and
  verified before packaging. Existing valid vendor signatures are preserved;
  invalid signatures cause a failure. UPX and stripping are disabled so they
  cannot invalidate signed files. Every packaged native payload is extracted
  again and verified after building the launcher.
- The separately installed server Python runtime is signed/verified too.
- Inno Setup invokes the same signer during compilation, covering its temporary
  executable copies and uninstallers as well as each final installer. Individual
  installers are signed before they are bundled in Computer Setup.
- Signatures require Windows trust validation and a timestamp. Newly signed and
  first-party files must match the approved publisher. Test/lifetime-only
  certificates are rejected. Missing signing configuration never silently switches
  to unsigned packaging; only the explicit version authorization permits that mode.
- Actual installed files and the final five installer assets are checked again.
  Existing data-preservation, populated upgrade, backup, and rollback tests remain.
- No signing keys, account passwords, business records, or databases are packaged.

After approval: perform the first authenticated build, resolve any dependency
signature failures, review the publisher shown by Windows, and test install/start
of every application on a Windows 11 computer with Smart App Control **On**.
Then bump the server and affected desktop versions and publish a new release.
Do not replace existing release assets in place: older clients use their digests.
The first signed update may require a manual install because Windows blocks the
old unsigned updater executable. Install over existing versions; preserve all
installation IDs, program-data paths, and business data.

Signing addresses publisher verification. It does not guarantee that a new
download will never receive a SmartScreen reputation prompt or that Defender
will never flag a file. Investigate detections separately; do not add exclusions.

## References

- https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart
- https://azure.microsoft.com/en-us/products/artifact-signing/
- https://learn.microsoft.com/en-us/azure/artifact-signing/how-to-signing-integrations
- https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control
- https://jrsoftware.org/inno-setup/documentation/topic_setup_signtool.htm
- https://www.nuget.org/packages/Microsoft.ArtifactSigning.Client/1.0.151
