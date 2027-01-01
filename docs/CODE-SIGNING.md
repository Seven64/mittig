# Signatur des Setups

Der Release-Ablauf kann alle Programmdateien, den Uninstaller und das Setup über [Azure Artifact Signing](https://learn.microsoft.com/azure/artifact-signing/)
signieren. Der private Schlüssel liegt bei Microsoft und nie im Repository. **Solange Azure nicht eingerichtet ist, bleibt das Setup
unsigniert.** Der Release-Text sagt bei jeder Version, was gilt.

## Prüfen

In PowerShell im Download-Ordner:

```powershell
Get-AuthenticodeSignature .\Mittig-Setup-2.0.0.exe | Format-List Status, SignerCertificate, TimeStamperCertificate
```

Bei einem signierten Setup ist `Status` gleich `Valid`. `HashMismatch` heißt: verändert, nicht installieren. Auch bei einem signierten Setup
kann Windows anfangs warnen, bis es den Herausgeber kennt.

## Ablauf

| Lauf | `SIGNATUR` | Ergebnis |
|---|---|---|
| Pull Request | `test` | Wegwerf-Zertifikat, prüft den ganzen Ablauf. Dieses Setup nicht weitergeben |
| Push auf `main` | leer | unsigniert |
| Tag `v*` ohne Azure | leer | unsigniertes Release |
| Tag `v*` mit Azure | `azure` | signiertes Release. Schlägt die Signatur fehl, gibt es kein Release |

[signieren.ps1](../tools/signieren.ps1) lässt gültig signierte Dateien anderer Hersteller unverändert und signiert den Rest. Danach prüft
`check_setup.py` das Setup, den Uninstaller und jede installierte Programmdatei. Das ist auch nötig für den Microsoft Store: Er
[verlangt](https://learn.microsoft.com/windows/apps/publish/publish-your-app/msi/app-package-requirements) bei EXE-Apps eine Signatur auf
allen enthaltenen Programmdateien.

## Einrichtung

### 1. Azure

Nötig sind ein Azure-Abonnement und ein Unternehmen in einem unterstützten Land. Privatpersonen nimmt Microsoft nur in den USA und Kanada an.
Kosten: etwa 10 US-Dollar im Monat. Ein Konto reicht für mehrere Projekte.

1. Im [Azure-Portal](https://portal.azure.com) beim Abonnement den Ressourcenanbieter `Microsoft.CodeSigning` registrieren.
2. Ein „Artifact Signing Account“ anlegen, zum Beispiel in der Region „West Europe“.
3. Sich selbst die Rolle „Artifact Signing Identity Verifier“ geben und unter „Identity validations“ eine öffentliche Prüfung für die
   Organisation beantragen. Das dauert laut Microsoft 1 bis 30 Werktage.
4. Danach ein Zertifikatprofil vom Typ „Public Trust“ anlegen.

### 2. Anmeldung für GitHub

1. In Microsoft Entra ID eine App-Registrierung anlegen, ohne Geheimnis.
2. Unter „Certificates & secrets“, „Federated credentials“ GitHub Actions eintragen: Repository `Seven64/mittig`, Entity type „Environment“,
   Name `signatur`.
3. Der App am Zertifikatprofil die Rolle „Artifact Signing Certificate Profile Signer“ geben.

### 3. GitHub

Unter Settings, Environments die Umgebung `signatur` anlegen, nur Tags `v*` zulassen und sich selbst als „Required reviewer“ eintragen. Dann
wartet jede Signatur auf eine Freigabe. Unter „Secrets and variables“, Actions, Variables:

| Variable | Inhalt |
|---|---|
| `AZURE_CLIENT_ID` | Anwendungs-ID der App-Registrierung |
| `AZURE_TENANT_ID` | Verzeichnis-ID |
| `AZURE_SIGNING_ENDPOINT` | Adresse der Region, für West Europe `https://weu.codesigning.azure.net` |
| `AZURE_SIGNING_ACCOUNT` | Name des Signing Accounts. Diese Variable schaltet die Signatur ein |
| `AZURE_SIGNING_PROFILE` | Name des Zertifikatprofils |
| `SIGNATUR_HERAUSGEBER` | Name (CN) im Zertifikat, der Lauf vergleicht ihn genau |

Keiner der Werte ist geheim. Ohne die Anmeldung aus der Umgebung `signatur` lässt sich damit nichts signieren.

## Grenzen

Gegen den echten Azure-Dienst ist der Ablauf noch nicht gelaufen, dafür fehlt das Konto.
