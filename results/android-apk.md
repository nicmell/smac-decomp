# Apertura dei SAV dall’APK, 16 dicembre 2026

APK costruito sul Mac con lo script del commit `db21eb0` e verificato con `apksigner verify`. SHA-256 locale: `55f7990c78183ca2d7f4129119ec15a515c24682e45a7a335ec25756c8c9085f`. Dispositivo di prova: emulatore Pixel 8a ARM64, Android 16 (API 36). I due file di riferimento sono identificati nel [dump di selezione](tile-selection.md).

| File scelto dal selettore | Anno | Basi totali | Caselle conosciute | Schermata |
| --- | ---: | ---: | ---: | --- |
| Primo SAV | 2101 | 4 | 21 | Mappa visibile |
| Secondo SAV | 2102 | 5 | 21 | Mappa visibile |
| Prima metà del primo SAV | — | — | — | Errore, mappa nascosta |
| Primo SAV riaperto | 2101 | 4 | 21 | Mappa visibile |

Nel 2102, toccando (3,5) appare «sconosciuta». A (32,20) si legge «unità 6, nome non fornito». Aprendo il selettore e uscendo con Indietro, l’app conserva il 2102 e la selezione (32,20).

L’APK e i dati ospite rimangono in `build/app/`. I risultati testuali e le schermate sono in `.mac/apk-picker/acceptance-final.log` e `.mac/apk-picker/final/`. Il [README](../README.md#app-android) descrive compilazione, installazione e prova su un altro dispositivo.
